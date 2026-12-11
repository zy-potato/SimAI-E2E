#!/usr/bin/env python3
"""Non-contiguous job placement (G9, docs/s4-baselines.md section 8) as a relabelled topology.

    python3 SimAI-exp/tools/place_topology.py <topology> --servers 0-7,32-39 --out <new topology>

A SimAI job always runs on GPUs 0..all_gpus-1 (FIX-021). To run it on other servers, this writes the same network
with the servers renumbered: the servers listed (in that order) become servers 0, 1, ..., the others follow in
their original order. A server's GPUs keep their local index and its NVSwitch moves with it (server s's NVSwitch is
node G + s, which the simulator assumes). Switch ids and the order of the link lines are unchanged, so every node
keeps its devices in the same order and the network is the same graph; only GPU and NVSwitch ids (and so their IP
addresses, which enter the ECMP hash) change. The first line of the output's companion file <out>.placement records
the source topology, its SHA-256 and the server order.
"""
import argparse
import hashlib
import sys
from pathlib import Path


def parse_servers(text, n):
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    if len(set(out)) != len(out) or not all(0 <= s < n for s in out):
        sys.exit(f"--servers must list distinct servers in 0..{n - 1}")
    return out


def place(text, order):
    """Relabel the topology text; order: servers that become 0, 1, ... (the rest follow)."""
    lines = text.split("\n")
    head = lines[0].split()
    nodes, gps, nv, sw = map(int, head[:4])
    gpus = nodes - nv - sw
    servers = gpus // gps
    if servers != nv or gpus % gps:
        sys.exit("expected one NVSwitch per server (GPUs 0..G-1, NVSwitches G..G+S-1)")
    order = order + [s for s in range(servers) if s not in order]
    pos = {s: i for i, s in enumerate(order)}

    def new(x):
        if x < gpus:
            return pos[x // gps] * gps + x % gps
        if x < gpus + nv:
            return gpus + pos[x - gpus]
        return x
    ids = [int(x) for x in lines[1].split()]
    if ids[:nv] != list(range(gpus, gpus + nv)):
        sys.exit("NVSwitch ids are not G..G+S-1 in order")
    out = [lines[0], lines[1]]
    for l in lines[2:]:
        if not l.strip():
            out.append(l)
            continue
        a, b, *rest = l.split()
        out.append(" ".join([str(new(int(a))), str(new(int(b)))] + rest))
    return "\n".join(out), order


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topology")
    ap.add_argument("--servers", required=True, help="servers that the job takes, in rank order, e.g. 0-7,32-39")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src = Path(a.topology)
    text = src.read_text()
    head = text.split("\n")[0].split()
    nodes, gps, nv, sw = map(int, head[:4])
    order = parse_servers(a.servers, (nodes - nv - sw) // gps)
    placed, full = place(text, order)
    out = Path(a.out)
    out.write_text(placed)
    Path(str(out) + ".placement").write_text(
        f"source {src.name} sha256 {hashlib.sha256(text.encode()).hexdigest()}\nservers {' '.join(map(str, full))}\n")
    print(f"{out}: servers {a.servers} first ({len(order)} of {len(full)})")


if __name__ == "__main__":
    main()
