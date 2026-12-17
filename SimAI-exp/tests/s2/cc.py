#!/usr/bin/env python3
"""S2.6 baseline behaviour C1-C4 (docs/s2-network.md section 5.2): DCQCN, TIMELY and HPCC with the parameters of
configs/cc/ as they are (CLAUDE.md rule 7). The point is to catch porting errors, not to tune anything.

    python3 SimAI-exp/tests/s2/cc.py <out dir> [c1] [c2] [c3]      (default: all; C4 is drawn from C3)

C1  one 64 MiB flow on a 400G NIC (T-RO51_128g) and a 200G NIC (T-HPN_128g)
C2  two flows into one port: A starts, B joins, A ends (fairness, convergence, recovery)
C3  N-to-1 incast, N = 2, 8, 15, compared with the PFC-only runs of net.py N2
C4  the mechanism of each CC: HPCC near-zero queue at about eta utilization; DCQCN rate cut by CNPs with the
    queue held below KMAX; TIMELY not cutting before the RTT passes T_low

The implementation is the HPCC simulator's own (tests/s2/upstream_diff.py compares the functions), so behaviour
that looks poor here (DCQCN's synchronized fast recovery into PFC, TIMELY dropping to MIN_RATE in one step at 400G)
comes from the algorithms with run.py's parameters and is recorded, not tuned (CLAUDE.md rule 7).

Checks that hold for any working CC (finished, no drop, no INT wrap, line rate when alone) are PASS/FAIL; the
behaviour numbers are printed as a table. Every simulation runs under a hard memory cap with swap disabled.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
sys.path.insert(0, str(ROOT / "SimAI-exp/tests/s2"))
import simlib  # noqa: E402
from simlib import Topo, read_conf_file  # noqa: E402
from net import RESERVE, SHIFT, egress_port, end_times, leaf_of, mmu, time_mean  # noqa: E402

TOPO = ROOT / "SimAI-exp/topo/s1"
MON = {"QLEN_MON_INTERVAL": 1, "QP_MON_INTERVAL": 1, "BW_MON_INTERVAL": 10}
BIN = MON["BW_MON_INTERVAL"] * 1000  # ns
ETA = float(read_conf_file(simlib.CC_DIR / "hpcc.conf")["U_TARGET"])
check = simlib.Checks()
table = []


def conf(cc, nic):
    values = {}
    for f in simlib.cc_files(cc, nic):
        values.update(read_conf_file(f))
    return values


def run_all(jobs):
    """jobs: (key, topo, flows, out) for every CC; runs them three at a time."""
    def one(job):
        cc, key, path, flows, out = job
        return cc, key, simlib.run(path, flows, out, cc=cc, settings=MON)
    with ThreadPoolExecutor(3) as ex:
        return {(cc, key): r for cc, key, r in ex.map(one, jobs)}


def host_rate(out, node):
    """{bin end time (ns): Gbps} sent by host `node` (all its ports; one flow per host here)."""
    rates = {}
    for t, nd, _, g in simlib.read_csv(out, "bw"):
        if nd == node:
            rates[t] = rates.get(t, 0) + g
    return rates


def qp_rates(out, src):
    return [(r[0], r[6]) for r in simlib.read_csv(out, "rate", sort=True) if r[1] == src]


def bdp(r):
    return int(r["log"].split("maxBdp=")[1].split()[0])


# ---- C1: one flow alone
def c1(out):
    cases = [("T-RO51_128g", 8, 0), ("T-HPN_128g", 8, 0)]
    size = 64 << 20
    jobs = [(cc, name, TOPO / name, [(s, d, size, 0)], out / f"c1_{name}_{cc}") for cc in simlib.CCS
            for name, s, d in cases]
    runs = run_all(jobs)
    for (cc, name), r in sorted(runs.items()):
        tag = f"C1 {cc} {name}"
        if not check(f"{tag}: finished, no drop", simlib.finished(r, 1)):
            continue
        f = r["fct"][0]
        line = simlib.nic_gbps(TOPO / name)
        rate = host_rate(r["dir"], f["src"])
        mid = [g for t, g in rate.items() if f["start"] + 0.25 * f["fct"] <= t - BIN and t <= f["start"] + 0.75 * f["fct"]]
        util = sum(mid) / len(mid) / line
        cnp = sum(1 for x in simlib.read_csv(r["dir"], "cnp") if x[1] == f["src"])
        qp = [b for _, b in qp_rates(r["dir"], f["src"])]
        # standalone (fct.txt column 8) counts 52 B of headers per packet but not the INT space: TIMELY's 8 B time
        # stamp shows as 1.0019 (8 / 4148) at line rate, HPCC's 42 B as about 1% (docs/s5-matrix.md 9.1)
        ratio = f["fct"] / f["standalone"]
        table.append(("C1", cc, name, f"FCT/ideal {ratio:.4f}", f"sender {util:.4f} of line",
                      f"QP rate {min(qp) / 1e9:.1f}-{max(qp) / 1e9:.1f} G", f"CNP {cnp}"))
        if cc == "hpcc":
            check(f"{tag}: sender holds eta x line ({util:.4f} of line, eta = {ETA})", abs(util - ETA) <= 0.02)
        else:
            check(f"{tag}: line rate, no slowdown (FCT/ideal {ratio:.4f}, sender {util:.4f} of line, "
                  f"min QP rate {min(qp) / 1e9:.1f} G, CNP {cnp})",
                  ratio <= 1.01 and util >= 0.98 and min(qp) == line * 1e9 and cnp == 0)


# ---- C2: two flows into one port
def c2(out):
    name = "T-RO51_128g"
    a, b, dst = 8, 16, 0
    size_a, size_b, start_b = 32 << 20, 64 << 20, 200000
    flows = [(a, dst, size_a, 0), (b, dst, size_b, start_b)]
    runs = run_all([(cc, name, TOPO / name, flows, out / f"c2_{cc}") for cc in simlib.CCS])
    line = simlib.nic_gbps(TOPO / name)
    res = {}
    for (cc, _), r in sorted(runs.items()):
        tag = f"C2 {cc}"
        if not check(f"{tag}: finished, no drop", simlib.finished(r, 2)):
            continue
        end_a = next(f["start"] + f["fct"] for f in r["fct"] if f["src"] == a)
        ra, rb = host_rate(r["dir"], a), host_rate(r["dir"], b)
        bins = sorted(t for t in set(ra) | set(rb) if start_b < t - BIN and t <= end_a)
        share = [(t, ra.get(t, 0), rb.get(t, 0)) for t in bins]
        conv = None
        for i in range(len(share) - 4):
            if all(abs(x - y) <= 0.1 * (x + y) for _, x, y in share[i:i + 5]):
                conv = share[i][0] - BIN - start_b
                break
        w = [s for s in share if conv is not None and s[0] - BIN >= start_b + conv] or share[len(share) // 2:]
        ma, mb = sum(x for _, x, _ in w) / len(w), sum(y for _, _, y in w) / len(w)
        jain = (ma + mb) ** 2 / (2 * (ma * ma + mb * mb))
        target = (ETA if cc == "hpcc" else 1.0) * line
        rec = next((t - BIN - end_a for t in sorted(rb) if t - BIN >= end_a and rb[t] >= 0.9 * target), None)
        fmt = lambda v: "never" if v is None else f"{v / 1000:.0f} us"
        table.append(("C2", cc, name, f"converge {fmt(conv)}", f"Jain {jain:.3f} ({ma:.0f} / {mb:.0f} G)",
                      f"B back to 0.9 x target {fmt(rec)}", f"total {(ma + mb) / line:.3f} of line"))
        res[cc] = dict(jain=jain, conv=conv, rec=rec)
    return res


# ---- C3: incast with CC
def c3(out):
    name = "T-RO51_128g"
    path = TOPO / name
    t = Topo(path)
    sw = leaf_of(t, 0)
    _, bprime, _ = mmu(t, sw)
    jobs = []
    for n in (2, 8, 15):
        flows = [(8 * k, 0, 16 << 20, 0) for k in range(1, n + 1)]
        jobs += [(cc, n, path, flows, out / f"c3_{n}_{cc}") for cc in simlib.CCS]
    runs = run_all(jobs)
    res = {}
    for (cc, n), r in sorted(runs.items(), key=lambda x: (x[0][1], x[0][0])):
        tag = f"C3 {cc} {n}-to-1"
        if not check(f"{tag}: finished, no drop", simlib.finished(r, n)):
            continue
        ends = end_times(r)
        port = egress_port(r["dir"], sw, 0)
        rate = simlib.ports(r["dir"])[(sw, port)][1]
        series = simlib.qlen_series(r["dir"], sw, port)
        t0, t1 = 0.2 * min(ends), 0.8 * min(ends)
        mean_q, peak_q = time_mean(series, t0, t1), max((q for _, q in series), default=0)
        pauses = sum(1 for x in simlib.read_csv(r["dir"], "pfc") if x[4] == 1)
        single = sum(f["standalone"] for f in r["fct"]) / n
        tx = simlib.port_bytes(r["dir"])[(sw, port)] / n * 8 / rate * 1e9
        ratio = max(ends) / (single + (n - 1) * tx)
        sent = [g for tt, nd, p, g in simlib.read_csv(r["dir"], "bw") if nd == sw and p == port and t0 <= tt - BIN and tt <= t1]
        util = sum(sent) / len(sent) / (rate / 1e9)
        pfc_q = n * (bprime / (2 ** SHIFT + n) + RESERVE)
        table.append(("C3", cc, f"{n}-to-1", f"queue mean {mean_q / 1e3:.0f} KB peak {peak_q / 1e3:.0f} KB",
                      f"(PFC only {pfc_q / 1e6:.1f} MB)", f"PFC pauses {pauses}", f"egress {util:.3f} of line",
                      f"makespan/model {ratio:.3f}"))
        cnps = len(simlib.read_csv(r["dir"], "cnp"))
        res[(cc, n)] = dict(mean_q=mean_q, peak_q=peak_q, util=util, pauses=pauses, bdp=bdp(r), rate=rate,
                            cnps=cnps, first_cut_q=first_cut_queue(r, series, rate))
    # INT carries qlen in 17 bits of 80 B x INT_MULTI. The largest queue one egress can hold is every other port
    # paused at the dynamic threshold, plus their reserve and headroom: P-1 ingress ports with shared bytes
    # B' (P-1) / (2^shift + P-1) in total.
    for nic in (400, 200):
        multi = int(conf("hpcc", nic)["INT_MULTI"])
        wrap = (2 ** 17 - 1) * 80 * multi
        worst = 0
        for p in sorted(TOPO.glob("T-*")):
            tp = Topo(p)
            if simlib.nic_gbps(tp) != nic:
                continue
            for sw_ in (x for x in range(len(tp.type)) if tp.type[x] == 1):
                _, bp, hd = mmu(tp, sw_)
                k = len(tp.adj[sw_]) - 1
                worst = max(worst, bp * k / (2 ** SHIFT + k) + k * (RESERVE + hd))
        check(f"C3 HPCC INT qlen cannot wrap ({nic}G NICs: INT_MULTI {multi} covers {wrap / 2**20:.1f} MiB, "
              f"largest possible egress queue {worst / 2**20:.1f} MiB)", worst < wrap)
    return res


def first_cut_queue(r, series, rate):
    """Largest egress queue in the 20 us before the first rate cut of any QP (None if no QP cut its rate)."""
    cuts = [x[0] for x in simlib.read_csv(r["dir"], "rate", sort=True) if x[6] < rate]
    if not cuts:
        return None
    t = min(cuts)
    return max((q for tt, q in series if t - 20000 <= tt <= t), default=0)


# ---- C4: typical behaviour, from C3
def c4(r3):
    kmax = float(dict(zip(*[iter(conf("dcqcn", 400)["KMAX_MAP"].split()[1:])] * 2))["400000000000"]) * 1000
    base_rtt = 5e-6  # about: 4 hops of 1 us each way plus serialization (maxRtt printed by the simulator)
    tlow_q = (50e-6 - base_rtt) * 400e9 / 8  # TIMELY T_low (50 us, the simulator default run.py keeps) at 400G
    for n in (2, 8, 15):
        h, d, tm = r3.get(("hpcc", n)), r3.get(("dcqcn", n)), r3.get(("timely", n))
        if h:
            check(f"C4 HPCC {n}-to-1: near-zero queue (mean {h['mean_q'] / 1e3:.0f} KB <= 1 BDP {h['bdp'] / 1e3:.0f} KB) "
                  f"at about eta (egress {h['util']:.3f})", h["mean_q"] <= h["bdp"] and abs(h["util"] - ETA) <= 0.03)
        if d:
            check(f"C4 DCQCN {n}-to-1: CNPs cut the rate ({d['cnps']} CNPs) and hold the mean queue below KMAX "
                  f"({d['mean_q'] / 1e3:.0f} KB < {kmax / 1e3:.0f} KB; PFC pauses {d['pauses']}, recorded)",
                  d["cnps"] > 0 and d["mean_q"] < kmax)
        if tm:
            q = tm["first_cut_q"]
            # TIMELY updates once per RTT, and during one RTT the queue grows by (N-1) x line, so the RTT can be
            # several times T_low by the time a sample above T_low is acted on: only the lower bound is a check
            check(f"C4 TIMELY {n}-to-1: no cut before the RTT passes T_low (queue before the first cut "
                  f"{(q or 0) / 1e3:.0f} KB >= 0.8 x (T_low - base RTT) x line = {0.8 * tlow_q / 1e3:.0f} KB)",
                  q is not None and q >= 0.8 * tlow_q)


def main():
    out = Path(sys.argv[1])
    which = sys.argv[2:] or ["c1", "c2", "c3"]
    if "c2" in which:
        c2(out)
    r3 = c3(out) if "c3" in which else {}
    if "c1" in which:
        c1(out)
    if r3:
        c4(r3)
    print("\nBehaviour table")
    for row in sorted(table):
        print("  " + " | ".join(row))
    sys.exit(check.summary())


if __name__ == "__main__":
    main()
