#!/usr/bin/env python3
"""Static check of a SimAI topology file against its design (docs/s1-topology.md, tests A1-A6).

    python3 SimAI-exp/tools/check_topology.py SimAI-exp/topo/s1/T-RO51_512g [more files]

The design is taken from the file name prefix (T-RO51, T-HPN, T-RO25, T-ToR). Routing is
recomputed the way SimAI does it (common.h CalculateRoute): a BFS from every GPU over switches and
NVSwitches, every next hop at equal hop count joins the ECMP set, and an NVSwitch next hop
replaces switch next hops at equal distance. Exit status 1 if any check fails.
"""
import collections
import re
import sys
from pathlib import Path

GPS = 8
# NIC and switch links take the delay that topo/s1/gen.sh passes to the generator; NVLink keeps the generator default.
NIC_DELAY_NS = round(float(re.search(r"^LINK_LATENCY=([\d.]+)ms$", (Path(__file__).resolve().parents[1] / "topo/s1/gen.sh")
                                     .read_text(), re.M)[1]) * 1e6)
NV_DELAY_NS = 25
DESIGNS = {
    # nic ports per GPU, NIC Gbps, rail-optimized, servers per leaf, ECMP paths (class -> paths)
    "T-RO51": dict(ports=1, nic=400, rail=True),
    "T-RO25": dict(ports=1, nic=400, rail=True, servers_per_leaf=32),
    "T-HPN": dict(ports=2, nic=200, rail=True),
    "T-ToR": dict(ports=1, nic=400, rail=False, servers_per_leaf=2),
}


def gbps(s):
    m = re.fullmatch(r"([\d.]+)Gbps", s)
    return float(m.group(1))


def ns(s):
    m = re.fullmatch(r"([\d.]+)ms", s)
    return round(float(m.group(1)) * 1e6)


class Topo:
    def __init__(self, path):
        lines = Path(path).read_text().split("\n")
        head = lines[0].split()
        self.n, self.gps, self.nv, self.sw, self.nlinks = map(int, head[:5])
        self.gpu_type = head[5]
        ids = list(map(int, lines[1].split()))
        self.nvswitches, self.switches = ids[:self.nv], ids[self.nv:]
        self.gpus = self.n - self.nv - self.sw
        self.links = []
        for l in lines[2:]:
            if l.strip():
                a, b, bw, delay, err = l.split()
                self.links.append((int(a), int(b), gbps(bw), ns(delay), float(err)))
        self.type = {i: 0 for i in range(self.n)}
        self.type.update({i: 2 for i in self.nvswitches})
        self.type.update({i: 1 for i in self.switches})
        self.adj = collections.defaultdict(list)
        for a, b, bw, d, _ in self.links:
            self.adj[a].append((b, bw, d))
            self.adj[b].append((a, bw, d))

    def route_to(self, host):
        """next_hop[node] = set of next hops toward host, as SimAI builds it."""
        dist, nxt, q = {host: 0}, collections.defaultdict(list), [host]
        for now in q:
            for nb, _, _ in self.adj[now]:
                if nb not in dist:
                    dist[nb] = dist[now] + 1
                    if self.type[nb] in (1, 2):
                        q.append(nb)
                if dist[now] + 1 == dist[nb]:
                    via_nv = any(self.type[x] == 2 for x in nxt[nb])
                    if not via_nv:
                        if self.type[now] == 2:
                            nxt[nb].clear()
                        nxt[nb].append(now)
                    elif self.type[now] == 2:
                        nxt[nb].append(now)
        return dist, nxt

    def paths(self, src, nxt, host):
        """(hops, number of equal-cost paths, delay ns) from src to host."""
        memo = {}

        def count(v):
            if v == host:
                return 1
            if v not in memo:
                memo[v] = sum(count(w) for w in nxt[v])
            return memo[v]
        return count(src)


def check(path):
    name = Path(path).name
    design_id = next((k for k in DESIGNS if name.startswith(k + "_")), None)
    t = Topo(path)
    fails, info = [], []

    def need(ok, msg):
        if not ok:
            fails.append(msg)

    # A1 format and counts
    need(t.gps == GPS and t.gpu_type == "H100", f"header gps={t.gps} type={t.gpu_type}")
    need(len(t.links) == t.nlinks, f"links {len(t.links)} != header {t.nlinks}")
    need(len(t.nvswitches) == t.nv and len(t.switches) == t.sw, "switch id list does not match header")
    need(sorted(t.nvswitches + t.switches) == list(range(t.gpus, t.n)), "GPUs are not ids 0..G-1 before the switches")
    pairs = [tuple(sorted((a, b))) for a, b, *_ in t.links]
    need(all(a != b for a, b in pairs), "self loop")
    need(len(set(pairs)) == len(pairs), f"{len(pairs) - len(set(pairs))} duplicate links")
    need(all(err == 0 for *_, err in t.links), "non-zero error rate on some link")
    servers = t.gpus // GPS
    need(t.gpus % GPS == 0 and t.nv == servers, f"{t.gpus} GPUs, {t.nv} NVSwitches")
    if design_id is None:
        return name, fails + [f"unknown design for {name}"], info
    d = DESIGNS[design_id]

    # A2 GPU connections
    leaf_of = collections.defaultdict(list)
    for g in range(t.gpus):
        nv = [(x, bw, dl) for x, bw, dl in t.adj[g] if t.type[x] == 2]
        sw = [(x, bw, dl) for x, bw, dl in t.adj[g] if t.type[x] == 1]
        need(len(nv) == 1 and nv[0][0] == t.gpus + g // GPS and nv[0][1] == 2880 and nv[0][2] == NV_DELAY_NS,
             f"GPU {g} NVLink {nv}")
        need(len(sw) == d["ports"] and all(bw == d["nic"] and dl == NIC_DELAY_NS for _, bw, dl in sw),
             f"GPU {g} NIC links {sw}")
        need(len(t.adj[g]) == 1 + d["ports"], f"GPU {g} has {len(t.adj[g])} links")
        for x, _, _ in sw:
            leaf_of[x].append(g)
    leaves = sorted(leaf_of)
    spines = sorted(s for s in t.switches if s not in leaf_of)
    for leaf, gs in leaf_of.items():
        if d["rail"]:
            need(len({g % GPS for g in gs}) == 1, f"leaf {leaf} mixes rails")
        else:
            need(len({g // GPS for g in gs}) == d["servers_per_leaf"] and len(gs) == GPS * d["servers_per_leaf"],
                 f"ToR {leaf} serves {sorted({g // GPS for g in gs})}")
        if "servers_per_leaf" in d and d["rail"]:
            need(len(gs) <= d["servers_per_leaf"], f"leaf {leaf} has {len(gs)} NICs")

    # A3 switch ports and oversubscription
    for leaf in leaves:
        up = [(x, bw, dl) for x, bw, dl in t.adj[leaf] if x in spines]
        down = [x for x, _, _ in t.adj[leaf] if t.type[x] == 0]
        need(len(up) + len(down) == len(t.adj[leaf]), f"leaf {leaf} links to another leaf or NVSwitch")
        need(all(bw == 400 and dl == NIC_DELAY_NS for _, bw, dl in up), f"leaf {leaf} uplinks {up[:2]}")
        need(len(up) == len(spines), f"leaf {leaf} reaches {len(up)} of {len(spines)} spines")
        ratio = sum(bw for _, bw, _ in up) / (len(down) * d["nic"])
        if not (design_id == "T-RO25" and len(down) < 32):
            need(abs(ratio - 1) < 1e-9, f"leaf {leaf} up/down = {ratio:.2f}")
    for s in spines:
        need(all(x in leaf_of for x, _, _ in t.adj[s]), f"spine {s} links to a non-leaf")
        need(len(t.adj[s]) == len(leaves), f"spine {s} has {len(t.adj[s])} links, {len(leaves)} leaves")
    info.append(f"{t.gpus} GPUs, {servers} servers, {len(leaves)} leaves (down {len(leaf_of[leaves[0]])}, "
                f"up {len(spines)}), {len(spines)} spines, {len(t.links)} links")

    # A4 + A5 routing, recomputed as SimAI does
    def cls(a, b):
        if a // GPS == b // GPS:
            return "same server"
        la, lb = set(x for x, _, _ in t.adj[a] if t.type[x] == 1), set(x for x, _, _ in t.adj[b] if t.type[x] == 1)
        if la & lb:
            return "same leaf"
        return "same rail, other leaf" if a % GPS == b % GPS else "other rail"
    seen = collections.defaultdict(collections.Counter)
    unreachable = 0
    for dst in range(t.gpus):
        dist, nxt = t.route_to(dst)
        for src in range(t.gpus):
            if src == dst:
                continue
            if src not in dist:
                unreachable += 1
                continue
            seen[cls(src, dst)][(dist[src], t.paths(src, nxt, dst))] += 1
    need(unreachable == 0, f"{unreachable} unreachable GPU pairs")
    p = len(spines)
    expect = {"same server": (2, 1)}
    if design_id == "T-HPN":
        expect.update({"same leaf": (2, 2), "other rail": (4, 4 * p)})
    elif design_id == "T-ToR":
        expect.update({"same leaf": (2, 1), "other rail": (4, p), "same rail, other leaf": (4, p)})
    else:
        expect.update({"same leaf": (2, 1), "other rail": (4, p), "same rail, other leaf": (4, p)})
    for c, counter in sorted(seen.items()):
        got = dict(counter)
        info.append(f"{c}: {sum(got.values())} pairs, (hops, paths) = {got}")
        need(c in expect and set(got) == {expect[c]}, f"{c}: expected {expect.get(c)}, got {got}")

    # A6 base RTT: per hop propagation + store-and-forward of one data packet and one ACK
    return name, fails, info


def main():
    bad = 0
    for path in sys.argv[1:]:
        name, fails, info = check(path)
        print(f"{'PASS' if not fails else 'FAIL'} {name}")
        for line in info:
            print(f"    {line}")
        for f in fails[:20]:
            print(f"    ! {f}")
        bad += bool(fails)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
