#!/usr/bin/env python3
"""HPCC on multi-hop paths: utilisation depends on whether the hops' INT byte counters are in step
(docs/s2-network.md 7.8; found in S3.6). Records baseline behaviour; the algorithm is not changed (CLAUDE.md rule 7).

    python3 SimAI-exp/tests/s2/hpcc_int_sync.py <out dir>          (about 20 s)

INT carries each hop's transmitted bytes in units of 128 B x INT_MULTI (2 KiB at 400G), so the bytes between two
INT samples (one 4148-byte packet) read as 2 or 3 units. With MULTI_RATE 0 (HPCC paper) the NIC takes the largest
utilisation over the hops for every ACK and smooths that. On a fresh network all hops start at 0 and read the same
units, so the maximum is unbiased; once any hop has carried other traffic the hops read 2 and 3 at different
packets, the per-ACK maximum is biased upwards and the flow settles lower.
Cases on T-RO51_128g, one 74 MB cross-rail flow 34 -> 77 (four hops), alone or 3 ms after a one-packet flow
35 -> 69 that shares one hop (PSW -> rail-5 leaf) with it; and the same with DCQCN as a control.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1/T-RO51_128g"
check = simlib.Checks()


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
    size = 74418048
    res = {}
    for cc in ("hpcc", "dcqcn"):
        for name, flows in (("alone", [(34, 77, size, 3_000_000)]),
                            ("after_one_packet", [(35, 69, 4096, 0), (34, 77, size, 3_000_000)])):
            r = simlib.run(TOPO, flows, out / f"{cc}_{name}", cc=cc, timeout=600)
            f = [x for x in r["fct"] if x["src"] == 34][0]
            res[(cc, name)] = f["fct"] / f["standalone"]
    print({f"{k[0]} {k[1]}": round(v, 4) for k, v in res.items()})
    check("HPCC alone on a fresh network: about 0.94 of line rate (slowdown 1.05-1.07)", 1.05 <= res[("hpcc", "alone")] <= 1.07)
    check("HPCC after one packet on one shared hop: settles lower (slowdown at least 0.015 higher)",
          res[("hpcc", "after_one_packet")] >= res[("hpcc", "alone")] + 0.015)
    check("DCQCN: line rate in both cases (slowdown <= 1.01)", max(res[("dcqcn", "alone")], res[("dcqcn", "after_one_packet")]) <= 1.01)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
