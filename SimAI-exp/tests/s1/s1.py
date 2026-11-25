#!/usr/bin/env python3
"""S1 dynamic topology tests B1-B7 (docs/s1-topology.md section 4.2).

    python3 SimAI-exp/tests/s1/s1.py <out dir> [topology ...]     (default: all of SimAI-exp/topo/s1)

Every test injects point-to-point flows through FLOW_FILE (FIX-014) next to an idle workload and
reads fct.txt and the port counters in monitor/bw.csv. Each simulation runs under a hard memory cap
with swap disabled. Prints one PASS/FAIL line per check and exits 1 if any check fails.
"""
import collections
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SIM = ROOT / "SimAI/bin/SimAI_simulator"
BASE_CONF = ROOT / "SimAI-exp/configs/base.conf"
TOPO_DIR = ROOT / "SimAI-exp/topo/s1"
sys.path.insert(0, str(ROOT / "SimAI-exp/tools"))
from check_topology import Topo, GPS  # noqa: E402

BW_INTERVAL_US = 10
MEM_CAP = "6G"
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"   [{detail}]" if detail else ""), flush=True)


def idle_workload(gpus, path):
    path.write_text(f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 1 pp: 1 vpp: 8 ga: 1 "
                    f"all_gpus: {gpus} checkpoints: 0 checkpoint_initiates: 0\n1\n"
                    f"idle     -1 1  NONE   0      1       NONE 0        1      NONE   0      1 \n")


def run(topo_path, flows, out, threads=8, cc=1, extra=None):
    """flows: list of (src, dst, size_bytes, start_ns). Returns dict with fct rows, port bytes, meta."""
    out.mkdir(parents=True, exist_ok=False)
    (out / "monitor").mkdir()
    t = Topo(topo_path)
    idle_workload(t.gpus, out / "workload.txt")
    lines = [f"{len(flows)}"] + [f"{s} {d} 3 100 {size} {start_ns / 1e9:.9f}" for s, d, size, start_ns in flows]
    (out / "flow.txt").write_text("\n".join(lines) + "\n")
    (out / "trace.txt").write_text("0\n")
    conf = [l for l in BASE_CONF.read_text().splitlines() if not re.match(r"\S*_FILE\b", l)]
    conf += [f"CC_MODE {cc}", "MON_START 0", "MON_END 1000000", f"BW_MON_INTERVAL {BW_INTERVAL_US}",
             "QLEN_MON_INTERVAL 1000", "QP_MON_INTERVAL 1000", "FLOW_FILE flow.txt", "TRACE_FILE trace.txt",
             "TRACE_OUTPUT_FILE mix.tr", "FCT_OUTPUT_FILE fct.txt"]
    conf += [f"{k}_MON_FILE monitor/{v}.csv" for k, v in
             (("QLEN", "qlen"), ("BW", "bw"), ("RATE", "rate"), ("CNP", "cnp"), ("PORT", "ports"), ("META", "meta"))]
    conf += ["PFC_OUTPUT_FILE monitor/pfc.csv"] + (extra or [])
    (out / "run.conf").write_text("\n".join(conf) + "\n")
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={MEM_CAP}", "-p", "MemorySwapMax=0",
           "/usr/bin/time", "-v", str(SIM), "-t", str(threads), "-w", "workload.txt", "-n", str(topo_path),
           "-c", "run.conf"]
    start = time.time()
    with open(out / "stdout.log", "w") as log:
        rc = subprocess.run(["timeout", "-s", "KILL", "3600"] + cmd, cwd=out, stdout=log,
                            stderr=subprocess.STDOUT, env={**os.environ, "AS_SEND_LAT": "3000"}).returncode
    wall = time.time() - start
    log = (out / "stdout.log").read_text()
    rss = int(re.search(r"Maximum resident set size \(kbytes\): (\d+)", log).group(1)) if "Maximum resident" in log else 0
    meta = {}
    if (out / "monitor/meta.csv").exists():
        meta = dict(l.split(",") for l in (out / "monitor/meta.csv").read_text().splitlines()[1:])
    fct = []
    for l in (out / "fct.txt").read_text().splitlines():
        sip, dip, sport, dport, size, start_t, dur, standalone = l.split()
        fct.append(dict(src=ip_to_node(sip), dst=ip_to_node(dip), sport=int(sport), size=int(size),
                        start=int(start_t), fct=int(dur), standalone=int(standalone)))
    port_bytes = collections.defaultdict(float)
    with open(out / "monitor/bw.csv") as f:
        next(f)
        for l in f:
            _, node, port, g = l.split(",")
            port_bytes[(int(node), int(port))] += float(g) * 1e9 / 8 * BW_INTERVAL_US * 1e-6
    ports = {}
    for l in (out / "monitor/ports.csv").read_text().splitlines()[1:]:
        node, port, peer, peer_port, rate, delay, kind = l.split(",")
        ports[(int(node), int(port))] = (int(peer), kind)
    return dict(rc=rc, wall=wall, rss_kb=rss, meta=meta, fct=fct, port_bytes=port_bytes, ports=ports, log=log)


def ip_to_node(hexip):
    ip = int(hexip, 16) - 0x0b000001
    return (ip >> 16) * 256 + ((ip >> 8) & 0xff)


def finished(r, n):
    return r["rc"] == 0 and r["meta"].get("status") == "finished" and len(r["fct"]) == n


def pick_pairs(t):
    """One representative GPU pair per path class present in this topology."""
    want = {}
    leaf ={g: {x for x, _, _ in t.adj[g] if t.type[x] == 1} for g in range(t.gpus)}
    for a in range(t.gpus):
        for b in (a + 1, a + GPS, a + GPS + 1, a + t.gpus // 2, a + t.gpus // 2 + 1):
            if b >= t.gpus:
                continue
            if a // GPS == b // GPS:
                c = "same server"
            elif leaf[a] & leaf[b]:
                c = "same leaf"
            elif a % GPS == b % GPS:
                c = "same rail, other leaf"
            else:
                c = "other rail"
            want.setdefault(c, (a, b))
    return want


def chi_square_uniform(counts):
    """p-value of a chi-square goodness-of-fit test against equal probabilities."""
    k, n = len(counts), sum(counts)
    e = n / k
    x2 = sum((c - e) ** 2 / e for c in counts)
    return 1 - gammainc_lower((k - 1) / 2, x2 / 2)


def gammainc_lower(s, x):
    """Regularized lower incomplete gamma P(s, x) by series expansion."""
    if x <= 0:
        return 0.0
    term = total = 1.0 / s
    for k in range(1, 1000):
        term *= x / (s + k)
        total += term
        if term < total * 1e-15:
            break
    return min(1.0, total * math.exp(-x + s * math.log(x) - math.lgamma(s)))


def test_topology(path, out):
    t = Topo(path)
    name = path.name
    leaf_of_gpu = {g: sorted(x for x, _, _ in t.adj[g] if t.type[x] == 1) for g in range(t.gpus)}
    leaves = sorted({l for ls in leaf_of_gpu.values() for l in ls})
    spines = sorted(s for s in t.switches if s not in leaves)
    pairs = pick_pairs(t)

    # B1/B2: one class at a time, single flow, nothing else in the network
    for c, (a, b) in sorted(pairs.items()):
        sizes = [1, 9000, 1 << 20, 64 << 20]
        flows = [(a, b, s, i * 50_000_000) for i, s in enumerate(sizes)]  # 50 ms apart: never overlap
        r = run(path, flows, out / f"{name}/single_{c.replace(' ', '_').replace(',', '')}")
        ok = finished(r, len(sizes))
        check(f"{name} B1/B2 {c}: run finished", ok, f"rc={r['rc']} status={r['meta'].get('status')}")
        if not ok:
            continue
        by = {f["size"]: f for f in r["fct"]}
        hops = 2 if c in ("same server", "same leaf") else 4
        rtt1 = by[1]["fct"]
        prop = 2 * hops * (25 if c == "same server" else 500)
        # a 1-byte packet and its ACK are under 100 bytes: at most 4 ns per link traversal at 200 Gbps
        check(f"{name} B1 {c}: 1-byte FCT {rtt1} ns, propagation {prop} ns, serialization {rtt1 - prop} ns",
              0 <= rtt1 - prop <= 4 * 2 * hops)
        big = by[64 << 20]
        ratio = big["fct"] / big["standalone"]
        bw = 2880 if c == "same server" else (200 if "HPN" in name else 400)
        goodput = (64 << 20) * 8 / (big["fct"] - rtt1)  # bits per ns = Gbps
        check(f"{name} B2 {c}: 64 MiB FCT / ideal = {ratio:.4f}, goodput {goodput:.1f} of {bw} Gbps",
              0.99 <= ratio <= 1.01)

    # B3/B4: many equal flows through one class; count flows per port from byte counters
    rnd = random.Random(1)
    classes = [c for c in ("other rail", "same rail, other leaf") if c in pairs]
    for c in classes + ["same leaf"]:
        a0, b0 = pairs[c]
        src_leaf, dst_leaf = leaf_of_gpu[a0], leaf_of_gpu[b0]
        srcs = [g for g in range(t.gpus) if leaf_of_gpu[g] == src_leaf]
        dsts = [g for g in range(t.gpus) if leaf_of_gpu[g] == dst_leaf]
        n = 64 * max(1, len(spines)) if c != "same leaf" else 256
        size = 256 * 1024
        flows = []
        for i in range(n):
            s = rnd.choice(srcs)
            d = rnd.choice([x for x in dsts if x // GPS != s // GPS])
            flows.append((s, d, size, rnd.randrange(0, 2_000_000)))
        r = run(path, flows, out / f"{name}/spread_{c.replace(' ', '_').replace(',', '')}")
        ok = finished(r, n)
        check(f"{name} B3 {c}: {n} flows finished", ok, f"rc={r['rc']} status={r['meta'].get('status')} fct={len(r['fct'])}")
        if not ok:
            continue
        used_leaves = set(src_leaf) | set(dst_leaf)
        stray = {k: v for k, v in r["port_bytes"].items() if v > 0 and t.type.get(k[0]) == 1 and k[0] not in used_leaves
                 and (c == "same leaf" or k[0] not in spines)}
        check(f"{name} B3 {c}: no bytes outside the designed path", not stray, str(list(stray.items())[:3]))
        if c == "same leaf":
            continue
        # flows per uplink of the source leaves (towards spines)
        per_up = collections.Counter()
        for (node, port), v in r["port_bytes"].items():
            peer, kind = r["ports"][(node, port)]
            if node in src_leaf and peer in spines:
                per_up[(node, peer)] += v
        wire = sum(per_up.values()) / n
        counts = [round(v / wire) for v in per_up.values()]
        expect_links = len(src_leaf) * len(spines)
        check(f"{name} B4 {c}: all {expect_links} source uplinks carry traffic", len(per_up) == expect_links,
              f"used {len(per_up)}")
        p = chi_square_uniform(counts + [0] * (expect_links - len(counts)))
        check(f"{name} B4 {c}: flows per uplink min {min(counts)} max {max(counts)} mean {n / expect_links:.1f}, "
              f"chi-square p = {p:.3f}", p > 0.01)
        if "HPN" in name:
            nic = collections.Counter()
            for (node, port), v in r["port_bytes"].items():
                peer, kind = r["ports"][(node, port)]
                if node in srcs and kind == "host-switch":
                    nic[port] += v
            shares = [round(v / wire) for _, v in sorted(nic.items())]
            check(f"{name} B5 NIC ports carry {shares} flows", len(shares) == 2 and chi_square_uniform(shares) > 0.01)

    # B6/B7: every NIC sends to a NIC on the opposite half of the cluster, same rank and next rank
    half = t.gpus // 2
    flows = [(g, (g + half) % t.gpus, 4 << 20, 0) for g in range(t.gpus)]
    flows += [(g, (g + half + 1) % t.gpus if (g + 1) % GPS else (g + half - GPS + 1) % t.gpus, 4 << 20, 0)
              for g in range(t.gpus)]
    hashes = []
    for th in (1, 8):
        r = run(path, flows, out / f"{name}/full_t{th}", threads=th)
        ok = finished(r, len(flows))
        check(f"{name} B6 full load t{th}: {len(flows)} flows finished in {r['meta'].get('end_ns')} ns", ok,
              f"rc={r['rc']} status={r['meta'].get('status')}")
        hashes.append(sorted((f["src"], f["dst"], f["sport"], f["start"], f["fct"]) for f in r["fct"]))
        if th == 8:
            check(f"{name} B7 resources: wall {r['wall']:.1f} s, peak {r['rss_kb'] / 1024 / 1024:.2f} GB", ok)
    check(f"{name} B6 same result with 1 and 8 threads", hashes[0] == hashes[1])


def main():
    out = Path(sys.argv[1])
    topos = [Path(p) for p in sys.argv[2:]] or sorted(p for p in TOPO_DIR.glob("T-*"))
    for p in topos:
        test_topology(p, out)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
