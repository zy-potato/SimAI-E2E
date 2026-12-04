#!/usr/bin/env python3
"""S3.4 training workload checks T1-T4 (docs/s3-workload.md section 5.2).

    python3 SimAI-exp/tests/s3/train.py <out dir> [t1] [run] [--cc hpcc,dcqcn,timely] [--topo T-RO51_128g,T-ToR_128g]

t1: static checks, no simulation: every collective in the generated workloads has the size its formula gives,
    and the per-layer TP (SP AllGather/ReduceScatter) and EP (All-to-All, nccl mode) sizes follow AICB's formulas
    (2*s*h and 2*s*h*topk; the AICB value for the nccl case was taken from a run in ~/venvs/aicb-cpu, 7.1 of the doc).
run: T2-T4 on ns-3 for TR-D (4 layers), TR-M (2 layers) and TR-M with NCCL All-to-All (cross-rail, through
    ECMP; the regression case of F10 / FIX-022, FIX-023) on 128 GPUs: the run finishes without drops, each GPU sends
    over the network exactly the bytes the generator's manifest gives (and over NVLink, for TR-D; for the NCCL
    variant the network bytes of the 128-GPU ring are uneven across GPUs, so the total is compared), the window
    time is of the order of the analytic estimate, and memory/time are recorded.
Analytic estimate: compute time of all lines + the blocking collectives at line rate (network bytes / NIC rate,
NVLink bytes / NVLink rate, whichever is larger) + the gradient collectives of the last line of the backward pass,
which nothing overlaps. On a single path (T-RO51 with same-rail traffic) the simulated time must lie between 0.9
and 1.5 times this estimate. Where the traffic crosses ECMP (T-ToR, and the NCCL All-to-All variant on T-RO51) the
estimate ignores collisions and F11 (each ring step is a new QP, so steps share an edge; docs/s3-workload.md 7.4),
so only "not faster than 0.9 x the estimate" is checked and the ratio is recorded.
T4: peak memory within the 6 GB cap; the per-flow figure is recorded (it depends on the flow model: about 1.2 KB
for rings, 3 KB for SimCCL's All-to-All, which stores 63 predecessors per flow).
"""
import collections
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(ROOT / "SimAI-exp/workloads/generators"))
import models as M  # noqa: E402
import simlib  # noqa: E402

GEN = ROOT / "SimAI-exp/workloads/generators/train_workload.py"
TOPO = ROOT / "SimAI-exp/topo/s1"
NIC_BPS, NVLINK_BPS = 400e9, 2880e9
check = simlib.Checks()


def generate(out, scenario, *extra):
    d = out / "gen" / "-".join((scenario,) + extra).replace("--", "")
    subprocess.run([sys.executable, str(GEN), scenario, "--out", str(d), *extra], check=True, stdout=subprocess.DEVNULL)
    return d, json.loads((d / "manifest.json").read_text())


def t1(out):
    d, man = generate(out, "tr-d")
    m, tokens = M.LLAMA3_70B, 8192
    act = 2 * tokens * m.hidden
    ops = man["ops"]
    tp_ops = [o for o in ops if o["op"] in ("ALLGATHER", "REDUCESCATTER") and o["size"] == act]
    check("T1 tr-d: SP AllGather/ReduceScatter = 2*s*h bytes (128 MiB), 8 per layer (fwd + bwd)",
          len(tp_ops) == 8 * 4, f"{len(tp_ops)} ops of {act} B")
    rs = sum(o["size"] for o in ops if o["column"] == "wg" and o["op"] == "REDUCESCATTER")
    want = 4 * 4 * (m.attn_params() + m.mlp_params() - 2 * m.hidden) / 8
    check("T1 tr-d: gradient ReduceScatter = 4 B x (layer parameters / TP) per layer", abs(rs / want - 1) < 1e-4,
          f"{rs} vs {want:.0f}")
    d, man = generate(out, "tr-m")
    m = M.DEEPSEEK_V3
    info = man["info"]
    r = info["remote_servers_per_token"]
    disp = [o for o in man["ops"] if o["op"] == "ALLTOALL_EP" and o["column"] == "fwd" and o["line"].endswith("dispatch")]
    per_peer = disp[0]["size"] / 8
    want = 4096 * r / 7 * (m.hidden + m.hidden // 128 * 4)
    check("T1 tr-m deepep: dispatch per peer server = tokens x r/7 x (h + h/128 x 4) bytes", abs(per_peer / want - 1) < 1e-3,
          f"{per_peer:.0f} vs {want:.0f}, r = {r}")
    check("T1 tr-m deepep: remote servers per token within the node limit (<= 4)", 2.5 < r <= 4, f"r = {r}")
    d, man = generate(out, "tr-m", "--a2a", "nccl")
    a2a = [o for o in man["ops"] if o["op"] == "ALLTOALL_EP"]
    # AICB (Megatron frame, TP 1, EP 64, seq 4096, top-8, h 7168): ALLTOALL_EP 469762048 = 2*s*h*topk
    check("T1 tr-m nccl: bf16 All-to-All size equals AICB's (2*s*h*topk = 469762048)",
          any(o["size"] == 469762048 for o in a2a), f"sizes {sorted({o['size'] for o in a2a})}")


def estimate(man):
    """Analytic window time (ns), see the module docstring."""
    ops = man["ops"]
    lines = [l.split() for l in (Path(man["args"]["out"]) / "workload.txt").read_text().splitlines()[2:]]
    compute = sum(int(l[2]) + int(l[5]) + int(l[8]) for l in lines)
    t = lambda o: max(o["net_bytes"] * 8 / NIC_BPS, o["nvlink_bytes"] * 8 / NVLINK_BPS) * 1e9
    blocking = sum(t(o) for o in ops if o["column"] != "wg")
    first = lines[0][0][:lines[0][0].index("_")]     # the last layer of the backward pass, e.g. "L0"
    tail = sum(t(o) for o in ops if o["column"] == "wg" and o["line"].startswith(first + "_"))
    return compute, blocking, tail


def run(out, ccs, topos):
    for scenario, extra in (("tr-d", ()), ("tr-m", ()), ("tr-m-nccl", ("--a2a", "nccl"))):
        d, man = generate(out, scenario.replace("-nccl", ""), *extra)
        compute, blocking, tail = estimate(man)
        est = compute + blocking + tail
        for topo in topos:
            for cc in ccs:
                name = f"{scenario}_{topo}_{cc}"
                r = simlib.run(TOPO / topo, [], out / name, cc=cc, workload=d / "workload.txt", timeout=7200)
                net, nv = collections.Counter(), collections.Counter()
                for f in r["fct"]:
                    (net if f["src"] // 8 != f["dst"] // 8 else nv)[f["src"]] += f["size"]
                end = int(r["meta"].get("end_ns", 0))
                check(f"T2 {name} finished, no drop", r["rc"] == 0 and r["meta"].get("status") == "finished" and not r["dropped"],
                      f"{r['wall']:.0f} s, {r['rss_kb'] // 1024} MB, {len(r['fct'])} flows")
                want = man["totals"]["net_bytes_per_gpu"]
                want_nv = man["totals"]["nvlink_bytes_per_gpu"]
                if extra:
                    check(f"T2 {name} total network bytes = 128 x manifest ({128 * want})", sum(net.values()) == 128 * want,
                          f"{sum(net.values())}")
                    check(f"T2 {name} total NVLink bytes = 128 x manifest ({128 * want_nv})", sum(nv.values()) == 128 * want_nv,
                          f"{sum(nv.values())}")
                else:
                    check(f"T2 {name} network bytes per GPU = manifest ({want})", set(net.values()) == {want} and len(net) == 128,
                          f"{sorted(set(net.values()))[:3]}")
                    check(f"T2 {name} NVLink bytes per GPU = manifest ({want_nv})",
                          (set(nv.values()) == {want_nv} and len(nv) == 128) if want_nv else not nv, f"{sorted(set(nv.values()))[:3]}")
                single_path = topo.startswith("T-RO51") and not extra
                text = (f"T3 {name} window {end / 1e6:.2f} ms vs estimate {est / 1e6:.2f} ms "
                        f"(compute {compute / 1e6:.2f} + blocking comm {blocking / 1e6:.2f} + last gradients {tail / 1e6:.2f})")
                if single_path:
                    check(text, 0.9 <= end / est <= 1.5, f"ratio {end / est:.3f}")
                else:
                    check(text + " [ECMP: recorded]", end / est >= 0.9, f"ratio {end / est:.3f}")
                check(f"T4 {name} memory within the {simlib.MEM_CAP} cap", r["rss_kb"] * 1024 < 6 * 1024 ** 3,
                      f"{r['rss_kb'] // 1024} MB, {len(r['fct'])} flows, "
                      f"{max(0, r['rss_kb'] * 1024 - 0.2e9) / max(1, len(r['fct'])) / 1024:.2f} KB per flow above 0.2 GB")


def main():
    args = sys.argv[1:]
    opts = {}
    for k in ("--cc", "--topo"):
        if k in args:
            opts[k] = args.pop(args.index(k) + 1).split(","); args.remove(k)
    out = Path(args[0]); out.mkdir(parents=True, exist_ok=False)
    tests = args[1:] or ["t1", "run"]
    if "t1" in tests:
        t1(out)
    if "run" in tests:
        run(out, opts.get("--cc", ["hpcc"]), opts.get("--topo", ["T-RO51_128g"]))
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
