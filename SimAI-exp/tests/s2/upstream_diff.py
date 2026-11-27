#!/usr/bin/env python3
"""Compare the CC and switch code of SimAI's ns-3 with the HPCC simulator it was ported from (S2.6, CLAUDE.md rule 7).

    python3 SimAI-exp/tests/s2/upstream_diff.py <dir with the upstream files> [--show]

The upstream files come from https://github.com/alibaba-edu/High-Precision-Congestion-Control (master):
simulation/src/point-to-point/model/{rdma-hw.cc,switch-node.cc,switch-mmu.cc} and simulation/scratch/third.cc,
all in one directory. Functions are compared with comments and whitespace removed. Every difference found on
2026-11-27 is a recorded change (docs/s2-network.md 7.6): 64-bit sequence numbers, NVLS routing, monitor output
(FIX-007/008), INT offset (FIX-002), per-switch RNGs (FIX-010), the removed m_bytes array (FIX-012), exact
serialization times (FIX-018). With --show the differing lines are printed.
"""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODEL = ROOT / "SimAI/ns-3-alibabacloud/simulation/src/point-to-point/model"
FRONTEND = ROOT / "SimAI/astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h"
# CC algorithms: must be identical apart from the recorded changes
CC = ["ReceiveCnp", "CheckRateDecreaseMlx", "ScheduleDecreaseRateMlx", "UpdateAlphaMlx", "ScheduleUpdateAlphaMlx",
      "cnp_received_mlx", "RateIncEventTimerMlx", "RateIncEventMlx", "FastRecoveryMlx", "ActiveIncreaseMlx",
      "HyperIncreaseMlx", "HandleAckHp", "UpdateRateHp", "FastReactHp", "HandleAckTimely", "UpdateRateTimely",
      "FastReactTimely", "ReceiveAck", "ReceiveUdp", "AddQueuePair", "UpdateNextAvail", "ChangeRate"]


def functions(path):
    s = Path(path).read_text(errors="replace")
    out = {}
    for m in re.finditer(r"^[\w:<>\*\s]*?\b(\w+)::(\w+)\s*\(([^)]*)\)\s*(const)?\s*\{", s, re.M):
        depth = 0
        for j in range(m.end() - 1, len(s)):
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            if depth == 0:
                break
        out.setdefault(m.group(2), s[m.start():j + 1])
    return out


def norm(code):
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return [l.strip() for l in code.splitlines() if l.strip()]


def compare(up_file, our_file, names, show):
    up, ours = functions(up_file), functions(our_file)
    for n in names or sorted(up):
        if n not in up:
            print(f"  {n}: not in upstream")
            continue
        if n not in ours:
            print(f"  {n}: MISSING in SimAI")
            continue
        diff = [l for l in difflib.unified_diff(norm(up[n]), norm(ours[n]), lineterm="", n=0)
                if not l.startswith(("---", "+++"))]
        changed = [l for l in diff if not l.startswith("@@")]
        print(f"  {n}: {'identical' if not changed else f'{len(changed)} lines differ'}")
        if show and changed:
            print("    " + "\n    ".join(diff))


def attributes(path):
    s = Path(path).read_text(errors="replace")
    return {m.group(1): re.sub(r"\s+", "", m.group(2)) for m in
            re.finditer(r'AddAttribute\s*\(\s*"(\w+)".*?,\s*(\w+Value\s*\([^)]*\))', s, re.S)}


def main():
    up = Path(sys.argv[1])
    show = "--show" in sys.argv
    print("rdma-hw.cc (CC algorithms)")
    compare(up / "rdma-hw.cc", MODEL / "rdma-hw.cc", CC, show)
    for f in ("switch-mmu.cc", "switch-node.cc"):
        print(f)
        compare(up / f, MODEL / f, None, show)
    a, b = attributes(up / "rdma-hw.cc"), attributes(MODEL / "rdma-hw.cc")
    print("RdmaHw attribute defaults: "
          + ("same" if all(b.get(k) == v for k, v in a.items()) else
             "DIFFER " + str({k: (v, b.get(k)) for k, v in a.items() if b.get(k) != v}))
          + f" (SimAI adds {sorted(set(b) - set(a))})")
    calls = lambda p: sorted(set(re.findall(r'rdmaHw->SetAttribute\(\s*"(\w+)"\s*,\s*([^;]*?)\)\s*;',
                                            Path(p).read_text(errors="replace"), re.S)))
    up_calls = {k: re.sub(r"\s+", "", v) for k, v in calls(up / "third.cc")}
    our_calls = {k: re.sub(r"\s+", "", v) for k, v in calls(FRONTEND)}
    diff = {k: (v, our_calls.get(k)) for k, v in up_calls.items() if our_calls.get(k) != v}
    print("RdmaHw attributes set by the frontend (third.cc vs common.h): "
          + ("same" if not diff else f"DIFFER {diff}") + f" (SimAI adds {sorted(set(our_calls) - set(up_calls))})")


if __name__ == "__main__":
    main()
