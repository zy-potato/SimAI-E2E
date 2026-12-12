"""Shared helpers for the simulation tests (tests/s1, tests/s2, tests/regress).

A run's configuration is built in the same order as the runner's conf_files (docs/s2-network.md 7):
configs/base.conf (environment), then configs/cc/<cc>.conf (the baseline's parameters), then
configs/cc/<cc>-nic200g.conf when the topology's NICs are 200G, then the test's own settings.
Point-to-point flows are injected through FLOW_FILE (FIX-014) next to an idle workload.
Every simulation runs under a hard memory cap with swap disabled (CLAUDE.md rule 4).
"""
import collections
import hashlib
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# SIMAI_SIM: another simulator binary (e.g. a saved older build behind a wrapper that sets LD_LIBRARY_PATH to its
# build/lib), to compare two versions with the same test
SIM = Path(os.environ["SIMAI_SIM"]) if os.environ.get("SIMAI_SIM") else ROOT / "SimAI/bin/SimAI_simulator"
BASE_CONF = ROOT / "SimAI-exp/configs/base.conf"
CC_DIR = ROOT / "SimAI-exp/configs/cc"
sys.path.insert(0, str(ROOT / "SimAI-exp/tools"))
from check_topology import GPS, NIC_DELAY_NS, NV_DELAY_NS, Topo  # noqa: E402,F401
from run_experiment import read_conf_file  # noqa: E402

CCS = ("dcqcn", "timely", "hpcc")
MEM_CAP = "6G"
# Monitor settings used unless a test overrides them (us); MON_END also ends a stalled run.
MONITOR = {"MON_START": 0, "MON_END": 1000000, "BW_MON_INTERVAL": 10, "QLEN_MON_INTERVAL": 1000, "QP_MON_INTERVAL": 1000}
OUTPUTS = {"FLOW_FILE": "flow.txt", "TRACE_FILE": "trace.txt", "TRACE_OUTPUT_FILE": "mix.tr", "FCT_OUTPUT_FILE": "fct.txt",
           "PFC_OUTPUT_FILE": "monitor/pfc.csv", "QLEN_MON_FILE": "monitor/qlen.csv", "BW_MON_FILE": "monitor/bw.csv",
           "RATE_MON_FILE": "monitor/rate.csv", "CNP_MON_FILE": "monitor/cnp.csv", "PORT_MON_FILE": "monitor/ports.csv",
           "META_MON_FILE": "monitor/meta.csv"}


def nic_gbps(topo):
    """NIC port rate of GPU 0 (all GPUs are alike in the S1 topologies)."""
    t = topo if isinstance(topo, Topo) else Topo(topo)
    return next(bw for x, bw, _ in t.adj[0] if t.type[x] == 1)


def cc_files(cc, nic):
    files = [CC_DIR / f"{cc}.conf"]
    if nic == 200:
        files.append(CC_DIR / f"{cc}-nic200g.conf")
    for f in files:
        if not f.is_file():
            raise FileNotFoundError(f)
    return files


def build_conf(cc, nic, settings=None):
    """run.conf text: base.conf with the CC files and settings applied (later wins), outputs relative to the run dir."""
    values = {}
    if cc:
        for f in cc_files(cc, nic):
            values.update(read_conf_file(f))
    values.update({**MONITOR, **(settings or {})})
    # SIMAI_SET="KEY=VALUE,KEY=VALUE": extra configuration for every run of a test (e.g. NIC_TOKEN_BUCKET=0 to check a
    # test against a reference saved before FIX-031); it wins over the test's own settings
    if os.environ.get("SIMAI_SET"):
        values.update(kv.split("=", 1) for kv in os.environ["SIMAI_SET"].split(","))
    values = {k: str(v) for k, v in values.items()}
    values.update(OUTPUTS)
    lines = []
    for line in BASE_CONF.read_text().splitlines():
        words = line.split()
        if words and words[0] in values:
            lines.append(f"{words[0]} {values.pop(words[0])}")
        else:
            lines.append(line)
    lines += [f"{k} {v}" for k, v in values.items()]
    return "\n".join(lines) + "\n"


def idle_workload(gpus, path):
    path.write_text(f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 1 pp: 1 vpp: 8 ga: 1 "
                    f"all_gpus: {gpus} checkpoints: 0 checkpoint_initiates: 0\n1\n"
                    f"idle     -1 1  NONE   0      1       NONE 0        1      NONE   0      1 \n")


def run(topo_path, flows, out, threads=8, cc="dcqcn", settings=None, workload=None, timeout=3600, sim=None):
    """flows: (src, dst, size_bytes, start_ns[, pg]), or the FLOW_FILE text itself (e.g. the DAG format of FIX-020).
    Returns a dict with the parsed outputs."""
    topo_path = Path(topo_path).resolve()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    (out / "monitor").mkdir()
    t = Topo(topo_path)
    if workload is None:
        idle_workload(t.gpus, out / "workload.txt")
        workload = out / "workload.txt"
    if isinstance(flows, str):
        (out / "flow.txt").write_text(flows)
    else:
        rows = [f"{f[0]} {f[1]} {f[4] if len(f) > 4 else 3} 100 {f[2]} {f[3] / 1e9:.9f}" for f in flows]
        (out / "flow.txt").write_text("\n".join([str(len(flows))] + rows) + "\n")
    (out / "trace.txt").write_text("0\n")
    (out / "run.conf").write_text(build_conf(cc, nic_gbps(t), settings))
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={MEM_CAP}", "-p", "MemorySwapMax=0",
           "/usr/bin/time", "-v", str(sim or SIM), "-t", str(threads), "-w", str(Path(workload).resolve()),
           "-n", str(topo_path), "-c", "run.conf"]
    start = time.time()
    with open(out / "stdout.log", "w") as log:
        rc = subprocess.run(["timeout", "-s", "KILL", str(timeout)] + cmd, cwd=out, stdout=log,
                            stderr=subprocess.STDOUT, env={**os.environ, "AS_SEND_LAT": "3000"}).returncode
    wall = time.time() - start
    log = (out / "stdout.log").read_text(errors="replace")
    rss = re.search(r"Maximum resident set size \(kbytes\): (\d+)", log)
    meta = {}
    if (out / "monitor/meta.csv").exists():
        meta = dict(l.split(",", 1) for l in (out / "monitor/meta.csv").read_text().splitlines()[1:])
    return dict(rc=rc, wall=wall, rss_kb=int(rss[1]) if rss else 0, meta=meta, dir=out, log=log,
                fct=read_fct(out), dropped="Drop:" in log)


def ip_to_node(hexip):
    ip = int(hexip, 16) - 0x0b000001
    return (ip >> 16) * 256 + ((ip >> 8) & 0xff)


def read_fct(out):
    fct = []
    path = Path(out) / "fct.txt"
    if path.exists():
        for l in path.read_text().splitlines():
            sip, dip, sport, dport, size, start, dur, standalone = l.split()
            fct.append(dict(src=ip_to_node(sip), dst=ip_to_node(dip), sport=int(sport), size=int(size),
                            start=int(start), fct=int(dur), standalone=int(standalone)))
    return fct


def read_csv(out, name, sort=False):
    """Rows of monitor/<name>.csv as tuples of numbers (sorted by time for the event logs)."""
    path = Path(out) / "monitor" / f"{name}.csv"
    rows = []
    with open(path) as f:
        next(f)
        for l in f:
            rows.append(tuple(float(x) if "." in x or "e" in x else int(x) for x in l.strip().split(",")))
    return sorted(rows) if sort else rows


def ports(out):
    """(node, port) -> (peer, rate_bps, kind)."""
    res = {}
    for l in (Path(out) / "monitor/ports.csv").read_text().splitlines()[1:]:
        node, port, peer, peer_port, rate, delay, kind = l.split(",")
        res[(int(node), int(port))] = (int(peer), int(rate), kind)
    return res


def port_bytes(out, interval_us=MONITOR["BW_MON_INTERVAL"]):
    total = collections.defaultdict(float)
    for _, node, port, g in read_csv(out, "bw"):
        total[(node, port)] += g * 1e9 / 8 * interval_us * 1e-6
    return total


def qlen_series(out, node, port, queue=3):
    """[(time_ns, qlen_bytes)] of one switch egress queue; the value holds until the next row."""
    return [(r[0], r[4]) for r in read_csv(out, "qlen") if r[1] == node and r[2] == port and r[3] == queue]


def content_hash(out):
    """Hash of a run's results for determinism checks: qlen/bw/rate are written by the public LP and hashed as they
    are; fct/cnp/pfc rows are written by whichever LP sees the event, so they are sorted first (FIX-009)."""
    out = Path(out)
    h = hashlib.sha256()
    for name in ("monitor/qlen.csv", "monitor/bw.csv", "monitor/rate.csv"):
        h.update((out / name).read_bytes())
    for name in ("fct.txt", "monitor/cnp.csv", "monitor/pfc.csv"):
        h.update("".join(sorted((out / name).read_text().splitlines(keepends=True))).encode())
    return h.hexdigest()[:16]


def finished(r, n):
    return r["rc"] == 0 and r["meta"].get("status") == "finished" and len(r["fct"]) == n and not r["dropped"]


class Checks:
    def __init__(self):
        self.results = []

    def __call__(self, name, ok, detail=""):
        self.results.append(bool(ok))
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"   [{detail}]" if detail else ""), flush=True)
        return ok

    def summary(self):
        print(f"\n{sum(self.results)}/{len(self.results)} passed")
        return 0 if all(self.results) else 1
