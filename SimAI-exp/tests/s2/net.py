#!/usr/bin/env python3
"""S2.5 network-layer tests N2-N4 (docs/s2-network.md section 5.1). N1 is tests/s1/s1.py B1/B2 under the S2 configuration.

    python3 SimAI-exp/tests/s2/net.py <out dir> [n2] [n3] [n4]      (default: all)

The tests use CC_MODE 0, which is no congestion control at all (senders stay at line rate; CNPs are still logged).
It is a test device to see the network alone, not a baseline. The ECN maps come from configs/cc/dcqcn.conf.
Theory for the switch MMU follows switch-mmu.cc: a port pauses its upstream when its shared bytes reach
(B - total headroom - total reserve - all shared bytes) >> pfc_a_shift; with N symmetric ingress ports that gives
q = B' / (2^shift + N) per port. Prints one PASS/FAIL line per check and exits 1 if any check fails.
"""
import math
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import simlib  # noqa: E402
from simlib import Topo, read_conf_file  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1"
NO_CC = {"CC_MODE": 0}
RESERVE, RESUME_OFFSET, SHIFT = 4 * 1024, 3 * 1024, 3
MTU = int(read_conf_file(simlib.BASE_CONF)["PACKET_PAYLOAD_SIZE"])
check = simlib.Checks()


def leaf_of(t, gpu):
    return next(x for x, _, _ in t.adj[gpu] if t.type[x] == 1)


def mmu(t, sw, mb_per_tbps=None):
    """Buffer B, B' = B - headroom - reserve, and headroom per port of switch sw (common.h SetupNetwork)."""
    if mb_per_tbps is None:
        mb_per_tbps = float(read_conf_file(simlib.BASE_CONF)["BUFFER_MB_PER_TBPS"])
    links = t.adj[sw]
    buf = int(sum(bw * 1e9 for _, bw, _ in links) / 1e12 * mb_per_tbps * 1024 * 1024)
    hdrm = [int(bw * 1e9) * int(d) // 8 // 1000000000 * 3 for _, bw, d in links]
    return buf, buf - sum(hdrm) - RESERVE * len(links), max(hdrm)


def egress_port(out, sw, peer):
    return next(p for (n, p), (pr, _, _) in simlib.ports(out).items() if n == sw and pr == peer)


def time_mean(series, t0, t1, f=lambda q: q):
    """Time average of f(q) for a step series [(t, q)] over [t0, t1]; the value before the first row is 0."""
    total, prev_t, prev_q = 0.0, t0, 0
    for t, q in series:
        if t <= t0:
            prev_q = q
            continue
        if t >= t1:
            break
        total += f(prev_q) * (t - prev_t)
        prev_t, prev_q = t, q
    total += f(prev_q) * (t1 - prev_t)
    return total / (t1 - t0)


def end_times(r):
    return [f["start"] + f["fct"] for f in r["fct"]]


# ---- N2: N-to-1 incast through one ASW with PFC only
def n2(out):
    for topo_name, n in (("T-RO51_128g", 2), ("T-RO51_128g", 8), ("T-RO51_128g", 15), ("T-RO51_512g", 32), ("T-RO51_512g", 63)):
        path = TOPO / topo_name
        t = Topo(path)
        sw = leaf_of(t, 0)
        buf, bprime, hdrm = mmu(t, sw)
        q = bprime / (2 ** SHIFT + n)
        size = max(16 << 20, int(3 * q))
        flows = [(8 * k, 0, size, 0) for k in range(1, n + 1)]  # rail 0 of servers 1..n: one ASW hop
        name = f"N2 {topo_name} {n}-to-1"
        r = simlib.run(path, flows, out / f"n2_{topo_name}_{n}", cc="dcqcn",
                       settings={**NO_CC, "ENABLE_QCN": 0, "QLEN_MON_INTERVAL": 1})
        if not check(f"{name}: finished, no drop", simlib.finished(r, n), f"rc={r['rc']} {r['meta'].get('status')}"):
            continue
        ends = end_times(r)
        port = egress_port(r["dir"], sw, 0)
        rate = simlib.ports(r["dir"])[(sw, port)][1]
        series = simlib.qlen_series(r["dir"], sw, port)
        center = n * (q + RESERVE)
        # the senders stop about one queue's drain time before the flows end; measure before that
        sending_end = min(ends) - center * 8 / rate * 1e9
        t0, t1 = 0.3 * sending_end, 0.9 * sending_end
        mean = time_mean(series, t0, t1)
        lo, hi = n * (q - RESUME_OFFSET + RESERVE), n * (q + RESERVE + hdrm)
        check(f"{name}: steady egress queue {mean / 1e6:.3f} MB, theory n(B'/(8+n)+reserve) = {center / 1e6:.3f} MB "
              f"(B = {buf / 2**20:.1f} MiB, B' = {bprime / 2**20:.1f} MiB), error {100 * (mean / center - 1):+.2f}%",
              lo * 0.99 <= mean <= hi, f"allowed {lo / 1e6:.3f}-{hi / 1e6:.3f} MB")
        pfc = simlib.read_csv(r["dir"], "pfc", sort=True)
        pauses = {s: sum(1 for x in pfc if x[1] == s and x[4] == 1) for s, _, _, _ in flows}
        resumes = {s: sum(1 for x in pfc if x[1] == s and x[4] == 0) for s, _, _, _ in flows}
        check(f"{name}: every sender paused ({min(pauses.values())}-{max(pauses.values())} pauses each), "
              f"pauses and resumes pair up", all(pauses[s] > 0 and abs(pauses[s] - resumes[s]) <= 1 for s in pauses))
        # one flow alone takes `single` (base RTT + serialization); each further flow adds its serialization
        single = sum(f["standalone"] for f in r["fct"]) / n
        tx = simlib.port_bytes(r["dir"])[(sw, port)] / n * 8 / rate * 1e9
        ratio = max(ends) / (single + (n - 1) * tx)
        check(f"{name}: makespan {max(ends) / 1e6:.3f} ms = {ratio:.4f} x (single-flow time + (n-1) x serialization) "
              f"(egress fully used)", 0.98 <= ratio <= 1.02)


# ---- N3: ECN marking probability against the RED curve
def n3(out):
    path = TOPO / "T-RO51_128g"
    t = Topo(path)
    sw = leaf_of(t, 0)
    cc = read_conf_file(simlib.CC_DIR / "dcqcn.conf")
    kmap = lambda key: dict(zip(*[iter(cc[key].split()[1:])] * 2))
    kmin, kmax = float(kmap("KMIN_MAP")["400000000000"]) * 1000, float(kmap("KMAX_MAP")["400000000000"]) * 1000
    pmax = float(kmap("PMAX_MAP")["400000000000"])
    red = lambda q: 0.0 if q <= kmin else 1.0 if q > kmax else pmax * (q - kmin) / (kmax - kmin)
    n, size = 2, 32 << 20
    tbps = sum(bw for _, bw, _ in t.adj[sw]) / 1000
    for target in (2.5e6, 4.0e6, 5.5e6):
        # choose the buffer so that the PFC-limited queue settles at the target
        _, bp1, _ = mmu(t, sw, 1.0)
        fixed = (tbps * 2**20) - bp1  # headroom + reserve
        bprime = (target / n - RESERVE) * (2 ** SHIFT + n)
        v = (bprime + fixed) / (tbps * 2**20)
        flows = [(8, 0, size, 0), (16, 0, size, 0)]
        name = f"N3 queue ~{target / 1e6:.1f} MB"
        r = simlib.run(path, flows, out / f"n3_{int(target)}", cc="dcqcn",
                       settings={**NO_CC, "ENABLE_QCN": 1, "QLEN_MON_INTERVAL": 1, "BUFFER_MB_PER_TBPS": f"{v:.6f}"})
        if not check(f"{name}: finished, no drop", simlib.finished(r, n)):
            continue
        series = simlib.qlen_series(r["dir"], sw, egress_port(r["dir"], sw, 0))
        makespan = max(end_times(r))
        expected = time_mean(series, 0, makespan, red)
        marks = len([x for x in simlib.read_csv(r["dir"], "cnp") if x[2] == 0])
        packets = n * math.ceil(size / MTU)
        measured = marks / packets
        mean_q = time_mean(series, 0, makespan)
        check(f"{name}: mean queue {mean_q / 1e6:.2f} MB, marked {measured:.4f} of packets, RED curve gives {expected:.4f}",
              abs(measured - expected) <= max(0.1 * expected, 0.005))


# ---- N4: ECMP collisions of a permutation against balls-into-bins
def max_load_pmf(k, m):
    """P(max load = x) for k balls thrown uniformly into m bins (exact)."""
    def p_le(x):  # P(max <= x) = k! [t^k] (sum_{j<=x} t^j / j!)^m / m^k
        poly = [1.0]
        base = [1 / math.factorial(j) for j in range(x + 1)]
        for _ in range(m):
            nxt = [0.0] * (min(len(poly) + x, k + 1))
            for i, a in enumerate(poly):
                for j, b in enumerate(base):
                    if i + j <= k:
                        nxt[i + j] += a * b
            poly = nxt
        return poly[k] * math.factorial(k) / m ** k if len(poly) > k else 0.0
    cdf = [p_le(x) for x in range(k + 1)]
    return [cdf[0]] + [cdf[x] - cdf[x - 1] for x in range(1, k + 1)]


def n4(out, seeds=100):
    path = TOPO / "T-ToR_128g"
    t = Topo(path)
    tor_a, tor_b = leaf_of(t, 0), leaf_of(t, 16)
    k, size = 16, 8 << 20
    flows = [(i, 16 + i, size, 0) for i in range(k)]  # the two servers under ToR A to the two under ToR B
    m = sum(1 for x, _, _ in t.adj[tor_a] if t.type[x] == 1)

    def one(seed):
        r = simlib.run(path, flows, out / f"n4_s{seed}", threads=1, cc="dcqcn",
                       settings={**NO_CC, "ENABLE_QCN": 0, "SEED": seed})
        return seed, r

    with ThreadPoolExecutor(6) as ex:
        runs = list(ex.map(one, range(1, seeds + 1)))
    maxima, bad, ratios = [], [], []
    for seed, r in runs:
        if not simlib.finished(r, k):
            bad.append(f"s{seed}: not finished")
            continue
        pb, kinds = simlib.port_bytes(r["dir"]), simlib.ports(r["dir"])
        up = {p: b for (nd, p), b in pb.items() if nd == tor_a and kinds[(nd, p)][2] == "switch-switch"}
        wire = sum(up.values()) / k
        loads = [round(b / wire) for b in up.values()]
        if sum(loads) != k:
            bad.append(f"s{seed}: loads {loads}")
            continue
        lmax = max(loads)
        # the busiest uplink carries lmax flows: one flow's time plus lmax - 1 further serializations
        single = sum(f["standalone"] for f in r["fct"]) / k
        tx = wire * 8 / kinds[(tor_a, next(iter(up)))][1] * 1e9
        ratio = max(end_times(r)) / (single + (lmax - 1) * tx)
        if not 0.97 <= ratio <= 1.03:
            bad.append(f"s{seed}: makespan / (single + (max load - 1) x serialization) = {ratio:.3f}")
        ratios.append(ratio)
        maxima.append(lmax)
    check(f"N4 {seeds} SEEDs: all finished, flows per uplink add up, makespan = single-flow time + (max load - 1) x "
          f"serialization (+-3%; observed {min(ratios, default=0):.4f}-{max(ratios, default=0):.4f})",
          not bad, "; ".join(bad[:5]))
    pmf = max_load_pmf(k, m)
    # bins with expected count >= 5
    groups, cur = [], []
    for x in range(1, k + 1):
        cur.append(x)
        if sum(pmf[y] for y in cur) * len(maxima) >= 5:
            groups.append(cur)
            cur = []
    if cur:
        groups[-1] += cur
    obs = [sum(1 for v in maxima if v in g) for g in groups]
    exp = [sum(pmf[y] for y in g) * len(maxima) for g in groups]
    x2 = sum((o - e) ** 2 / e for o, e in zip(obs, exp))
    p = 1 - simlib_chi2_cdf(x2, len(groups) - 1)
    mean_th = sum(x * pmf[x] for x in range(k + 1))
    check(f"N4 {k} flows on {m} uplinks: max load observed {obs} vs expected {[round(e, 1) for e in exp]} "
          f"(groups {[f'{g[0]}-{g[-1]}' for g in groups]}), mean {sum(maxima) / len(maxima):.2f} vs {mean_th:.2f}, "
          f"chi-square p = {p:.3f}", p > 0.01)


def simlib_chi2_cdf(x, dof):
    sys.path.insert(0, str(ROOT / "SimAI-exp/tests/s1"))
    from s1 import gammainc_lower
    return gammainc_lower(dof / 2, x / 2)


def main():
    out = Path(sys.argv[1])
    which = sys.argv[2:] or ["n2", "n3", "n4"]
    for name in which:
        {"n2": n2, "n3": n3, "n4": n4}[name](out)
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
