#!/usr/bin/env python3
"""Determinism regression for the simulator (about 3 minutes).

    python3 SimAI-exp/tests/regress/determinism.py <out dir> [--save ref.txt | --compare ref.txt]

Runs the P0 topology and workload for DCQCN, HPCC, TIMELY, DCTCP and HPCC-PINT with 1 and 8 threads
(SEED 1, monitors on) and checks that both thread counts give the same content. With --save it
writes one content hash per CC; with --compare it checks the hashes against a saved file, which is
how to show that a change to SimAI leaves results unchanged: save with the old build, rebuild,
compare with the new one.

Content hash: qlen/bw/rate are written by the public LP and hashed as they are; fct/cnp/pfc rows
are written by whichever LP sees the event, so they are sorted first (FIX-009).
Every simulation runs under a hard memory cap with swap disabled.
"""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SIM = ROOT / "SimAI/bin/SimAI_simulator"
BASE_CONF = ROOT / "SimAI-exp/configs/base.conf"
TOPO = ROOT / "SimAI-exp/topo/Spectrum-X_16g_8gps_400Gbps_H100"
WORKLOAD = ROOT / "SimAI-exp/workloads/generated/p0-monitor/allreduce_16g.txt"
CCS = {"dcqcn": 1, "hpcc": 3, "timely": 7, "dctcp": 8, "hpcc-pint": 10}
OUTPUTS = {"FCT_OUTPUT_FILE": "fct.txt", "PFC_OUTPUT_FILE": "monitor/pfc.csv", "QLEN_MON_FILE": "monitor/qlen.csv",
           "BW_MON_FILE": "monitor/bw.csv", "RATE_MON_FILE": "monitor/rate.csv", "CNP_MON_FILE": "monitor/cnp.csv",
           "PORT_MON_FILE": "monitor/ports.csv", "META_MON_FILE": "monitor/meta.csv",
           "FLOW_FILE": "flow.txt", "TRACE_FILE": "trace.txt", "TRACE_OUTPUT_FILE": "mix.tr"}


def run(cc, threads, out):
    (out / "monitor").mkdir(parents=True)
    (out / "flow.txt").write_text("0\n")
    (out / "trace.txt").write_text("0\n")
    lines = [l for l in BASE_CONF.read_text().splitlines() if l.split()[:1] and l.split()[0] not in OUTPUTS]
    lines += [f"CC_MODE {cc}", "SEED 1", "MON_START 0", "MON_END 100000", "QLEN_MON_INTERVAL 1",
              "BW_MON_INTERVAL 10", "QP_MON_INTERVAL 1"] + [f"{k} {v}" for k, v in OUTPUTS.items()]
    (out / "run.conf").write_text("\n".join(lines) + "\n")
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", "MemoryMax=4G", "-p", "MemorySwapMax=0",
           str(SIM), "-t", str(threads), "-w", str(WORKLOAD), "-n", str(TOPO), "-c", "run.conf"]
    with open(out / "stdout.log", "w") as log:
        rc = subprocess.run(["timeout", "-s", "KILL", "1800"] + cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, "AS_SEND_LAT": "3000"}).returncode
    h = hashlib.sha256()
    for name in ("monitor/qlen.csv", "monitor/bw.csv", "monitor/rate.csv"):
        h.update((out / name).read_bytes())
    for name in ("fct.txt", "monitor/cnp.csv", "monitor/pfc.csv"):
        h.update("".join(sorted((out / name).read_text().splitlines(keepends=True))).encode())
    meta = dict(l.split(",") for l in (out / "monitor/meta.csv").read_text().splitlines()[1:])
    return rc, meta.get("status"), meta.get("end_ns"), h.hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--save", type=Path)
    group.add_argument("--compare", type=Path)
    args = ap.parse_args()
    if args.out.exists():
        sys.exit(f"error: {args.out} exists")
    ref = {}
    if args.compare:
        ref = dict(l.split() for l in args.compare.read_text().splitlines() if l.strip())
    ok, saved = True, []
    for name, cc in CCS.items():
        results = [run(cc, t, args.out / f"{name}_t{t}") for t in (1, 8)]
        good = all(r[0] == 0 and r[1] == "finished" for r in results) and results[0][3] == results[1][3]
        line = f"{name}: end_ns={results[0][2]} hash={results[0][3]} (t1) {results[1][3]} (t8)"
        if args.compare:
            same = ref.get(name) == results[0][3]
            good = good and same
            line += f", reference {ref.get(name)} {'same' if same else 'DIFFERENT'}"
        print(("PASS " if good else "FAIL ") + line, flush=True)
        ok = ok and good
        saved.append(f"{name} {results[0][3]}")
    if args.save:
        args.save.write_text("\n".join(saved) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
