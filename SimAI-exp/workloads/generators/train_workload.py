#!/usr/bin/env python3
"""Training workloads TR-D and TR-M for SimAI's ns-3 backend (docs/s3-workload.md S3.4).

    python3 SimAI-exp/workloads/generators/train_workload.py tr-d --gpus 128 --layers 4 --out <dir>
    python3 SimAI-exp/workloads/generators/train_workload.py tr-m --gpus 128 --layers 2 --out <dir> [--a2a nccl]

Writes <dir>/workload.txt (HYBRID_TRANSFORMER_FWD_IN_BCKWD) and <dir>/manifest.json (arguments, model, every
collective with its group and the bytes each GPU sends over the network and over NVLink, compute times).

Window: the last micro-batch of one iteration (forward, backward, gradient synchronisation) over --layers
transformer layers. Without pipeline parallelism the earlier micro-batches only carry TP traffic on NVLink; all
network traffic of an iteration falls into this window. Each layer's sizes are those of the full model.

Workload columns (Workload.cc): forward compute/comm (blocking), input-gradient compute/comm (blocking),
weight-gradient compute/comm (non-blocking; the next forward of that line waits for it). Backward walks the
lines bottom-up. A collective of size S: AllGather S = gathered output, ReduceScatter S = input, All-to-All
S = what one rank holds for all n ranks (S/n to each peer, its own share stays local).

TR-D, Llama 3 70B, Megatron-LM: TP inside a server with sequence parallelism (AllGather before the column-parallel
linear, ReduceScatter after the row-parallel one; the reverse in backward), DP across servers with the
distributed optimizer: per layer a ReduceScatter of the fp32 gradients (Megatron accumulates and reduces in fp32
when training in bf16) and an AllGather of the bf16 parameters.

TR-M, DeepSeek-V3 MoE layers on 128 GPUs, which is one pipeline stage of its 2048-GPU training (PP 16, EP 64 over
8 servers, attention data-parallel, no TP). --a2a deepep (default) follows DeepEP's internode kernels: a token
goes by RDMA once to each remote server that holds one of its experts, to the GPU with the same local index
(same rail), and is forwarded inside the server over NVLink; routing is node-limited to 4 servers. The header
therefore says TP 8 and EP 8, which makes SimCCL's groups match: "TP" = one server (never used for traffic),
"EP" = the same local index on the 8 servers of an EP-64 domain (DeepEP's RDMA peers), "DP" = the same local index
on all servers, "DP_EP" = the GPUs holding the same experts in the other EP domain. The NVLink forwarding runs
pipelined with RDMA in DeepEP and is not simulated. Gradients of the replicated weights (attention, shared
expert) are reduced over all GPUs in reality; only the network part is simulated: a ReduceScatter over the "DP"
group (one GPU per server) sized so that each NIC sends what an NCCL ring over all GPUs would send.
--a2a nccl uses a plain NCCL All-to-All over EP 64 consecutive GPUs (header TP 1), without node limits.
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import models as M  # noqa: E402

GPUS_PER_SERVER = 8
BF16, FP32 = 2, 4


def align(x, n):
    """Round a collective size up so that it splits evenly into n ranks (in 1 KiB units)."""
    unit = 1024 * n
    return max(unit, (int(x) + unit - 1) // unit * unit)


class Workload:
    def __init__(self, tp, ep, gpus):
        self.tp, self.ep, self.gpus = tp, ep, gpus
        self.lines, self.ops = [], []

    def line(self, name, fwd=(1, None), ig=(1, None), wg=(1, None)):
        """Each column is (compute_ns, (op, size, network_bytes_per_gpu, nvlink_bytes_per_gpu) or None)."""
        cols = []
        for col, (ns, comm) in zip(("fwd", "ig", "wg"), (fwd, ig, wg)):
            ns = max(1, int(round(ns)))
            if comm is None:
                cols += [str(ns), "NONE", "0"]
            else:
                op, size, net, nv = comm
                cols += [str(ns), op, str(size)]
                self.ops.append(dict(line=name, column=col, op=op, size=size, net_bytes=net, nvlink_bytes=nv))
        self.lines.append(f"{name} -1 " + " ".join(cols) + " 100")

    def text(self):
        head = (f"HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: {self.tp} ep: {self.ep} pp: 1 vpp: 1 "
                f"ga: 1 all_gpus: {self.gpus} checkpoints: 0 checkpoint_initiates: 0 pp_comm: 0")
        return "\n".join([head, str(len(self.lines))] + self.lines) + "\n"


def ring(op, size, n, network):
    """AllGather / ReduceScatter / AllReduce over an n-rank ring: bytes each rank sends."""
    sent = (2 if op.startswith("ALLREDUCE") else 1) * (n - 1) * size // n
    return (op, size, sent if network else 0, 0 if network else sent)


def tr_d(a):
    m = M.LLAMA3_70B
    tp, dp = 8, a.gpus // 8
    tokens = a.mbs * a.seq                     # per data-parallel rank and micro-batch
    act = BF16 * tokens * m.hidden             # full activation; SP AllGather output / ReduceScatter input
    ns = lambda flops: M.compute_ns(flops, "dense") * a.eff_scale
    lin, core = m.attn_flops(a.seq)
    attn_w, mlp_w = (m.attn_params() - m.hidden) // tp, (m.mlp_params() - m.hidden) // tp
    w = Workload(tp, 1, a.gpus)
    for i in range(a.layers):
        # forward: AG -> QKV, attention, output -> RS -> AG -> MLP -> RS. The bf16 parameter AllGather of the
        # distributed optimizer sits on its own line above the weights, so in backward it follows their gradients.
        w.line(f"L{i}_attn_pag", wg=(1, ring("ALLGATHER", align(BF16 * attn_w, dp), dp, True)))
        w.line(f"L{i}_attn_ag", fwd=(1, ring("ALLGATHER", act, tp, False)), ig=(1, ring("REDUCESCATTER", act, tp, False)))
        w.line(f"L{i}_attn", fwd=(ns(tokens * (lin + core) / tp), ring("REDUCESCATTER", act, tp, False)),
               ig=(ns(tokens * (lin + 2 * core) / tp), ring("ALLGATHER", act, tp, False)),
               wg=(ns(tokens * lin / tp), ring("REDUCESCATTER", align(FP32 * attn_w, dp), dp, True)))
        w.line(f"L{i}_mlp_pag", wg=(1, ring("ALLGATHER", align(BF16 * mlp_w, dp), dp, True)))
        w.line(f"L{i}_mlp_ag", fwd=(1, ring("ALLGATHER", act, tp, False)), ig=(1, ring("REDUCESCATTER", act, tp, False)))
        w.line(f"L{i}_mlp", fwd=(ns(tokens * m.mlp_flops() / tp), ring("REDUCESCATTER", act, tp, False)),
               ig=(ns(tokens * m.mlp_flops() / tp), ring("ALLGATHER", act, tp, False)),
               wg=(ns(tokens * m.mlp_flops() / tp), ring("REDUCESCATTER", align(FP32 * mlp_w, dp), dp, True)))
    info = dict(model=m.name, tp=tp, dp=dp, ep=1, tokens_per_rank=tokens,
                params_per_gpu_per_layer=attn_w + mlp_w,
                compute_ns_per_layer=dict(fwd=ns(tokens * (lin + core + m.mlp_flops()) / tp),
                                          bwd=2 * ns(tokens * (lin + core + m.mlp_flops()) / tp)))
    return w, info


def remote_servers(rng, samples, servers=8, experts=256, topk=8, max_nodes=4):
    """Mean number of other servers a token is sent to under DeepSeek-V3's node-limited routing: servers ranked by
    the sum of their two highest expert scores, the best max_nodes kept, top-k experts among them. Scores are
    i.i.d. uniform (balanced load), the source server is server 0."""
    per = experts // servers
    total = 0
    for _ in range(samples):
        scores = [[rng.random() for _ in range(per)] for _ in range(servers)]
        rank = sorted(range(servers), key=lambda s: -sum(sorted(scores[s])[-2:]))[:max_nodes]
        picks = sorted(((scores[s][e], s) for s in rank for e in range(per)), reverse=True)[:topk]
        total += len({s for _, s in picks} - {0})
    return total / samples


def tr_m(a):
    m = M.DEEPSEEK_V3
    tokens = a.mbs * a.seq                     # per GPU: attention is data-parallel, no TP
    ep_gpus = 64
    servers_per_domain = ep_gpus // GPUS_PER_SERVER
    ns = lambda flops: M.compute_ns(flops, "moe") * a.eff_scale
    lin, core = m.attn_flops(a.seq)
    local_experts = m.experts // ep_gpus
    disp_fp8 = m.hidden + m.hidden // 128 * 4  # DeepEP FP8 dispatch: 1 byte per element + one fp32 scale per 128
    tok_bf16 = BF16 * m.hidden
    expert_w = local_experts * (m.expert_params())
    dense_w = (m.attn_params() - m.hidden) + m.shared * m.expert_params()   # replicated on every GPU
    if a.a2a == "deepep":
        tp, ep = GPUS_PER_SERVER, servers_per_domain
        r = remote_servers(random.Random(a.seed), 20000, servers=servers_per_domain, experts=m.experts, topk=m.topk)
        # per peer server: tokens * r / 7 copies; S = n * per-peer
        a2a = lambda per_token: align(ep * tokens * r / (ep - 1) * per_token, ep)
        a2a_net = lambda size: (ep - 1) * size // ep
        a2a_nv = lambda size: 0
        extra = dict(remote_servers_per_token=round(r, 4))
    else:
        tp, ep = 1, ep_gpus
        a2a = lambda per_token: align(tokens * m.topk * per_token, ep)        # S/64 to each EP rank
        a2a_net = lambda size: (ep - GPUS_PER_SERVER) * size // ep
        a2a_nv = lambda size: (GPUS_PER_SERVER - 1) * size // ep
        extra = {}
    servers = a.gpus // GPUS_PER_SERVER
    dp_rail = servers                           # "DP" group with header TP 8: one GPU per server
    dp_ep = a.gpus // ep_gpus

    def dense_rs(per_gpu_bytes, op):
        # NCCL ring over all GPUs: each NIC sends (G-1)/G * S / 8; the rail group sends (n-1)/n of its size
        if tp == 1:
            return ring(op, align(per_gpu_bytes, a.gpus), a.gpus, True)
        size = align(per_gpu_bytes * (a.gpus - 1) / a.gpus / GPUS_PER_SERVER * dp_rail / (dp_rail - 1), dp_rail)
        return ring(op, size, dp_rail, True)

    def all2all(per_token):
        size = a2a(per_token)
        return ("ALLTOALL_EP", size, a2a_net(size), a2a_nv(size))

    def nccl_ring_tp1(info):
        # with TP 1 the ring over all GPUs also carries NVLink bytes; keep only the network share in the manifest
        op, size, sent, _ = info
        net = sent * (a.gpus // GPUS_PER_SERVER) // a.gpus
        return (op, size, net, sent - net)

    w = Workload(tp, ep, a.gpus)
    expert_fwd = tokens * (m.topk + m.shared) * m.expert_flops()   # balanced: tokens*topk pairs land on each GPU
    for i in range(a.layers):
        rs = dense_rs(FP32 * dense_w, "REDUCESCATTER")
        ag = dense_rs(BF16 * dense_w, "ALLGATHER")
        if tp == 1:
            rs, ag = nccl_ring_tp1(rs), nccl_ring_tp1(ag)
        w.line(f"L{i}_dense_pag", wg=(1, ag))
        w.line(f"L{i}_attn", fwd=(ns(tokens * (lin + core)), None), ig=(ns(tokens * (lin + 2 * core)), None),
               wg=(ns(tokens * lin), rs))
        # dispatch: FP8 forward; its backward carries bf16 gradients
        w.line(f"L{i}_dispatch", fwd=(1, all2all(disp_fp8)), ig=(1, all2all(tok_bf16)))
        # with one EP domain (64 GPUs) every expert has a single copy: no expert gradient synchronisation
        if dp_ep > 1:
            w.line(f"L{i}_experts_pag", wg=(1, ring("ALLGATHER_DP_EP", align(BF16 * expert_w, dp_ep), dp_ep, True)))
        # experts, then combine (bf16) back to the token owners
        w.line(f"L{i}_experts", fwd=(ns(expert_fwd), all2all(tok_bf16)), ig=(ns(expert_fwd), all2all(tok_bf16)),
               wg=(ns(expert_fwd), ring("REDUCESCATTER_DP_EP", align(FP32 * expert_w, dp_ep), dp_ep, True) if dp_ep > 1 else None))
    info = dict(model=m.name, a2a=a.a2a, header_tp=tp, header_ep=ep, ep_gpus=ep_gpus, dp_ep=dp_ep,
                tokens_per_gpu=tokens, local_experts=local_experts, expert_params_per_gpu_per_layer=expert_w,
                replicated_params_per_layer=dense_w,
                compute_ns_per_layer=dict(fwd=ns(tokens * (lin + core) + expert_fwd),
                                          bwd=2 * ns(tokens * (lin + core) + expert_fwd)), **extra)
    return w, info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scenario", choices=["tr-d", "tr-m"])
    ap.add_argument("--gpus", type=int, default=128)
    ap.add_argument("--layers", type=int, default=None, help="transformer layers in the window (tr-d 4, tr-m 2)")
    ap.add_argument("--seq", type=int, default=None, help="sequence length (tr-d 8192 as Llama 3, tr-m 4096 as DeepSeek-V3)")
    ap.add_argument("--mbs", type=int, default=1)
    ap.add_argument("--eff-scale", type=float, default=1.0, help="multiply compute times (sensitivity: 0.43/0.3 etc.)")
    ap.add_argument("--a2a", choices=["deepep", "nccl"], default="deepep")
    ap.add_argument("--seed", type=int, default=1, help="seed of the routing Monte Carlo (tr-m deepep)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.gpus % 64 or (a.scenario == "tr-d" and a.gpus < 16):
        sys.exit("--gpus must be a multiple of 64 (TR-M: whole EP-64 domains)")
    a.layers = a.layers or (4 if a.scenario == "tr-d" else 2)
    a.seq = a.seq or (8192 if a.scenario == "tr-d" else 4096)
    w, info = (tr_d if a.scenario == "tr-d" else tr_m)(a)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "workload.txt").write_text(w.text())
    totals = dict(net_bytes_per_gpu=sum(o["net_bytes"] for o in w.ops),
                  nvlink_bytes_per_gpu=sum(o["nvlink_bytes"] for o in w.ops),
                  compute_ns=sum(int(l.split()[2]) + int(l.split()[5]) + int(l.split()[8]) for l in w.lines))
    manifest = dict(generator="SimAI-exp/workloads/generators/train_workload.py", args=vars(a),
                    efficiency=M.EFFICIENCY, peak_bf16=M.PEAK_BF16, info=info, totals=totals, ops=w.ops)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps(dict(info=info, totals=totals), indent=1))


if __name__ == "__main__":
    main()
