#!/usr/bin/env python3
"""TR-mu synchronized incast as a FLOW_FILE (FIX-014 format): N senders start one flow each to one receiver at the
same time (docs/s5-matrix.md section 4.1, problem one).

    python3 incast_flows.py --senders 8,16,24 --dst 0 --size 4194304 --out <dir>
    python3 incast_flows.py --senders 16-79 --dst 0 --size 16777216 --out <dir>

--senders: comma-separated GPU ids or ranges a-b (inclusive); --start: seconds (default 0); --pg: priority group (3).
Writes <dir>/flow.txt and <dir>/manifest.json.
"""
import argparse
import json
from pathlib import Path


def gpus(text):
    res = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        res += list(range(int(a), int(b or a) + 1))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--senders", required=True)
    ap.add_argument("--dst", type=int, required=True)
    ap.add_argument("--size", type=int, required=True, help="bytes per sender")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--pg", type=int, default=3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    senders = gpus(a.senders)
    if a.dst in senders or len(set(senders)) != len(senders):
        ap.error("senders must be distinct and exclude the receiver")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [f"{s} {a.dst} {a.pg} 100 {a.size} {a.start:.9f}" for s in senders]
    (out / "flow.txt").write_text("\n".join([str(len(rows))] + rows) + "\n")
    manifest = dict(generator="SimAI-exp/workloads/generators/incast_flows.py", args=vars(a), n=len(senders),
                    senders=senders, total_bytes=a.size * len(senders))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")


if __name__ == "__main__":
    main()
