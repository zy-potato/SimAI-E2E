#!/usr/bin/env python3
"""S4.3 non-contiguous placement (G9, docs/s4-baselines.md section 8).

    python3 SimAI-exp/tests/s4/place.py <out dir> [g1] [g2]

G1  topo/placed/*: the same graph as the source topology under the server relabelling of its .placement file
    (every link maps to a link with the same rate and delay), and check_topology.py passes
G2  a 128-GPU job (TP 8, one DP ReduceScatter of 352 MiB over 16 servers), DCQCN, SEED 1, on T-RO25_512g:
    contiguous (servers 0-15, one SU), halves (0-7 and 32-39) and alternating (0, 32, 1, 33, ...). All finish with
    the same bytes per GPU; spine links carry no bytes when contiguous, 2 of the 16 ring hops per rail cross the
    spine for halves and all 16 for alternating; the window follows the busiest leaf uplink
"""
import collections
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simlib  # noqa: E402
from conn import RS_SIZE, workload  # noqa: E402

check = simlib.Checks()
S1 = ROOT / "SimAI-exp/topo/s1"
PLACED = ROOT / "SimAI-exp/topo/placed"


def links(path):
    t = simlib.Topo(path)
    return t, collections.Counter((min(a, b), max(a, b), bw, d) for a, b, bw, d, _ in t.links)


def g1():
    for p in sorted(PLACED.glob("*.placement")):
        topo = Path(str(p)[:-len(".placement")])
        meta = dict(l.split(" ", 1) for l in p.read_text().splitlines())
        order = list(map(int, meta["servers"].split()))
        src_t, src = links(S1 / meta["source"].split()[0])
        _, dst = links(topo)
        gps, g = src_t.gps, src_t.gpus
        pos = {s: i for i, s in enumerate(order)}

        def new(x):
            return pos[x // gps] * gps + x % gps if x < g else (g + pos[x - g] if x < g + src_t.nv else x)
        mapped = collections.Counter({(min(new(a), new(b)), max(new(a), new(b)), bw, d): c for (a, b, bw, d), c in src.items()})
        rc = subprocess.run([sys.executable, str(ROOT / "SimAI-exp/tools/check_topology.py"), str(topo)],
                            capture_output=True, text=True).returncode
        check(f"G1 {topo.name}: the source graph relabelled, check_topology passes", mapped == dst and rc == 0,
              f"{sum(dst.values())} links")


def leaf_uplinks(r, topo):
    t = simlib.Topo(topo)
    ports, pb = simlib.ports(r["dir"]), simlib.port_bytes(r["dir"])
    leaves = {x for x in t.switches if any(t.type[y] == 0 for y, _, _ in t.adj[x])}
    return [pb.get(k, 0) for k, (peer, _, _) in ports.items() if k[0] in leaves and peer not in leaves and t.type.get(peer) == 1]


def g2(out):
    conn = RS_SIZE / 16 * 15
    res = {}
    for name, topo in (("contiguous", S1 / "T-RO25_512g"), ("halves", PLACED / "T-RO25_512g_j16-halves"),
                       ("alt", PLACED / "T-RO25_512g_j16-alt")):
        d = out / "g2" / name
        d.mkdir(parents=True)
        workload(d / "workload.txt", [f"op -1 1 NONE 0 1 NONE 0 1 REDUCESCATTER {RS_SIZE} 100"])
        r = simlib.run(topo, [], d / "run", cc="dcqcn", workload=d / "workload.txt", settings={"SEED": 1}, timeout=1800)
        sent = collections.Counter()
        for f in r["fct"]:
            sent[f["src"]] += f["size"]
        up = leaf_uplinks(r, topo) if r["fct"] else [0]
        res[name] = r
        check(f"G2 {name}: finished, 128 GPUs send {int(conn)} bytes each", simlib.finished(r, 1920) and
              set(sent.values()) == {int(conn)} and len(sent) == 128, f"{sorted(set(sent.values()))[:2]}")
        crossing = sum(up) / conn / 1.03  # one leaf uplink per crossing connection; ~1.5% headers + ~1.5% reverse ACKs
        r["crossing"], r["busiest"] = crossing, max(up) / conn
    if all(r["fct"] for r in res.values()):
        c = {k: round(r["crossing"]) for k, r in res.items()}
        check("G2 ring hops through the spine: contiguous 0, halves 2 x 8 rails, alternating 16 x 8",
              c == {"contiguous": 0, "halves": 16, "alt": 128}, str(c))
        span = {k: (max(f["start"] + f["fct"] for f in r["fct"]) - min(f["start"] for f in r["fct"])) / 1e3
                for k, r in res.items()}
        for k in ("halves", "alt"):
            ratio = span[k] / span["contiguous"]
            check(f"G2 {k}: window / contiguous follows the busiest leaf uplink", 0.8 * max(1, res[k]["busiest"]) <= ratio
                  <= 1.25 * max(1, res[k]["busiest"]),
                  f"{span[k]:.0f} / {span['contiguous']:.0f} us = {ratio:.2f}, busiest uplink {res[k]['busiest']:.2f} connections")


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    for p in sys.argv[2:] or ["g1", "g2"]:
        g1() if p == "g1" else g2(out)
    return check.summary()


if __name__ == "__main__":
    sys.exit(main())
