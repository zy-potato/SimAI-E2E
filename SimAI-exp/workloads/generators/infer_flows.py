#!/usr/bin/env python3
"""PD-disaggregated inference traffic IN as a dependency-driven FLOW_FILE (FIX-020; docs/s3-workload.md S3.6).

    python3 SimAI-exp/workloads/generators/infer_flows.py --load 0.8 --steps 3 --out <dir> [--trace conv|code]

Writes <dir>/flow.txt (DAG format), <dir>/flows.csv (what each line is), <dir>/coflows.txt (flow index, coflow; FIX-030), <dir>/requests.csv (one row per request
whose KV transfer falls in the window, with its analytic prefill times) and <dir>/manifest.json.

Deployment IN-128 (docs/scenario-plan.md 4.2) on a 16-server topology by default: prefill instances of 32 GPUs on
servers 0-3 and 4-7, one decode instance of 64 GPUs on servers 8-15 (--prefill 0-31,32-63 --decode 64-127; other
placements, e.g. next to a training job, are given the same way); DeepSeek-V3 (61 layers, the first 3 dense, MoE with 256
routed experts, top-8). Attention is data-parallel in both phases: a request lives on one prefill GPU and then on
one decode GPU.

Requests: input/output lengths drawn from the Azure LLM inference trace 2023; Poisson arrivals at rate
load x prefill capacity, where the capacity is 64 prefill GPUs x tokens/s per GPU from the FLOPs model (S3.3) at
the trace's mean input length. Each prefill GPU serves its requests first-come first-served for input x forward
FLOPs per token / (peak x efficiency); requests go to the prefill GPU that frees up first and to decode GPUs round
robin. When a prefill ends, its KV cache (input x 61 layers x (512 + 64) x 2 bytes) goes as one flow to the decode
GPU. The queue runs from -warmup so the window [0, window] starts in steady state.

Decode: --steps decoding steps from time 0 for every decode GPU, each a dual micro-batch pipeline as DeepSeek's
inference system runs it (attention A, attention B, experts A, experts B per layer; one micro-batch communicates
while the other computes). Per GPU the batch is Little's law: rate x mean output length x TPOT / 64 GPUs, split
into two micro-batches (--micro-batches 1: no overlap, one micro-batch with the whole batch and blocks twice as
long, so every layer waits for its All-to-All; S5 uses it to expose problem three in TPOT). Each token of a
micro-batch picks 8 distinct experts uniformly; a GPU holds 4 experts.
DeepEP's low-latency kernels send every (token, expert) copy to the expert's GPU: dispatch in FP8
(7168 + 56 x 4 bytes), combine in BF16 (14336 bytes); one flow per (source, destination, layer, micro-batch,
direction) that carries at least one copy. A compute block (barrier on the GPU) ends at
max(its inputs arrived, the GPU's previous block ended) + its duration. Decoding is memory-bound, so the block
durations are calibrated, not derived from FLOPs: the step's compute is DeepSeek's measured time per output token
(20-22 tokens/s per user, so 1/21 s), split equally over the 61 layers x 2 blocks x 2 micro-batches.
"""
import argparse
import bisect
import collections
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import models as M  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
TRACES = ROOT / "SimAI-exp/workloads/traces/azure-llm-2023"
DSV3 = M.DEEPSEEK_V3
KV_BYTES_PER_TOKEN = DSV3.layers * (DSV3.kv_lora + DSV3.qk_rope) * 2        # 70,272
DISPATCH_BYTES = DSV3.hidden + DSV3.hidden // 128 * 4                         # FP8 + one fp32 scale per 128
COMBINE_BYTES = 2 * DSV3.hidden
TPOT_COMPUTE_NS = round(1e9 / 21)
PREFILL_GPUS = [list(range(0, 32)), list(range(32, 64))]   # set from --prefill / --decode in main()
DECODE_GPUS = list(range(64, 128))
EXPERTS_PER_GPU = DSV3.experts // len(DECODE_GPUS)


def gpu_range(text):
    a, b = text.split("-")
    return list(range(int(a), int(b) + 1))


def read_trace(name):
    with open(TRACES / f"AzureLLMInferenceTrace_{name}.csv") as f:
        return [(int(r["ContextTokens"]), int(r["GeneratedTokens"])) for r in csv.DictReader(f)]


def prefill_ns(tokens):
    """Forward pass of one request on its prefill GPU (attention at the request's own length)."""
    return M.compute_ns(tokens * DSV3.flops_per_token(tokens) / 3, "moe")


class Dag:
    def __init__(self):
        self.lines, self.meta = [], []

    def add(self, src, dst, size, deps=(), delay=0, start=0, **meta):
        if size == 0 and not deps:            # a barrier without dependencies fires at its start time
            start, delay = start + delay, 0
        self.lines.append((src, dst, size, start, tuple(deps), delay))
        self.meta.append(meta)
        return len(self.lines) - 1

    def write(self, out, pg=None):
        """pg: kind -> priority group (FIX-029, G5); 3 for kinds not listed."""
        pg = pg or {}
        with open(out / "flow.txt", "w") as f:
            f.write(f"DAG {len(self.lines)}\n")
            for i, (src, dst, size, start, deps, delay) in enumerate(self.lines):
                f.write(f"{i} {src} {dst} {pg.get(self.meta[i].get('kind'), 3)} 100 {size} {start / 1e9:.9f} {len(deps)} "
                        + "".join(f"{d} " for d in deps) + f"{delay}\n")
        # FIX-030: coflows for the Sincronia-style baseline (COFLOW_FILE): a KV transfer is one coflow per request; the
        # dispatch (or combine) flows of one micro-batch of one layer in one step form one coflow
        ids = {}
        with open(out / "coflows.txt", "w") as f:
            for i, ((src, dst, size, *_), m) in enumerate(zip(self.lines, self.meta)):
                if size:
                    key = (m.get("kind"), m.get("request")) if m.get("kind") == "kv" else \
                        (m.get("kind"), m.get("step"), m.get("layer"), m.get("mb"))
                    f.write(f"{i} {ids.setdefault(key, len(ids))}\n")
        keys = ["kind", "step", "layer", "mb", "request"]
        ports = collections.Counter()
        with open(out / "flows.csv", "w") as f:
            f.write("index,src,dst,size,sport," + ",".join(keys) + "\n")
            for i, ((src, dst, size, *_), m) in enumerate(zip(self.lines, self.meta)):
                sport = ""
                if size:            # sport from the file position: per pair from 10000, 16 bits (FIX-014/020)
                    sport = (10000 + ports[(src, dst)]) % 65536
                    ports[(src, dst)] += 1
                f.write(f"{i},{src},{dst},{size},{sport}," + ",".join(str(m.get(k, "")) for k in keys) + "\n")


def requests(a, rng, lengths, rate):
    """Arrivals from -warmup to the window's end; returns requests whose KV transfer starts in the window."""
    free = [[-a.warmup * 1e9] * len(g) for g in PREFILL_GPUS]   # time each prefill GPU frees up (ns)
    t, n, out = -a.warmup * 1e9, 0, []
    while True:
        t += rng.expovariate(rate) * 1e9
        if t > a.window * 1e9:
            return out
        inp, outp = rng.choice(lengths)
        inst = n % len(PREFILL_GPUS)
        k = min(range(len(free[inst])), key=lambda j: free[inst][j])
        start = max(t, free[inst][k])
        end = start + (1 - a.cache_hit) * prefill_ns(inp) if a.cache_hit else start + prefill_ns(inp)
        free[inst][k] = end
        if 0 <= end <= a.window * 1e9:
            out.append(dict(request=n, arrival_ns=round(t), input=inp, output=outp, prefill_gpu=PREFILL_GPUS[inst][k],
                            prefill_start_ns=round(start), prefill_end_ns=round(end),
                            decode_gpu=DECODE_GPUS[n % len(DECODE_GPUS)], kv_bytes=inp * KV_BYTES_PER_TOKEN))
        n += 1


def decode(a, rng, dag, batch_mb):
    # --micro-batches 1: no dual micro-batch overlap; the whole batch in one micro-batch, blocks twice as long, so the
    # next layer's attention waits for the combine flows and the All-to-All is on the critical path of every step
    nmb = a.micro_batches
    dur = TPOT_COMPUTE_NS // (DSV3.layers * 2 * nmb)
    batch_mb = batch_mb * 2 // nmb
    owner = [DECODE_GPUS[e // EXPERTS_PER_GPU] for e in range(DSV3.experts)]
    prev = {g: None for g in DECODE_GPUS}       # each GPU's last compute block: blocks run one at a time
    inbound = collections.defaultdict(list)     # (g, mb) -> combine flows into g that its next attention waits for
    for step in range(a.steps):
        for layer in range(DSV3.layers):
            att = {}
            for mb in range(nmb):
                for g in DECODE_GPUS:
                    deps = ([prev[g]] if prev[g] is not None else []) + inbound.pop((g, mb), [])
                    att[(g, mb)] = prev[g] = dag.add(g, g, 0, deps, dur, kind="attn", step=step, layer=layer, mb=mb)
            for mb in range(nmb):
                if layer < DSV3.dense_layers:
                    for g in DECODE_GPUS:
                        prev[g] = dag.add(g, g, 0, [prev[g]], dur, kind="mlp", step=step, layer=layer, mb=mb)
                    continue
                # copies[g][h]: (token, expert) copies from g's micro-batch to experts held by GPU h
                copies = {g: collections.Counter(owner[e] for _ in range(batch_mb)
                                                 for e in rng.sample(range(DSV3.experts), DSV3.topk))
                          for g in DECODE_GPUS}
                arrived = collections.defaultdict(list)
                for g in DECODE_GPUS:
                    for h, n in sorted(copies[g].items()):
                        if h != g:
                            arrived[h].append(dag.add(g, h, n * DISPATCH_BYTES, [att[(g, mb)]], kind="dispatch",
                                                      step=step, layer=layer, mb=mb))
                experts = {}
                for g in DECODE_GPUS:
                    experts[g] = prev[g] = dag.add(g, g, 0, [prev[g]] + arrived[g], dur, kind="experts",
                                                   step=step, layer=layer, mb=mb)
                for g in DECODE_GPUS:                  # g returns the copies it processed to their owners
                    for h in DECODE_GPUS:
                        n = copies[h].get(g, 0)
                        if h != g and n:
                            inbound[(h, mb)].append(dag.add(g, h, n * COMBINE_BYTES, [experts[g]], kind="combine",
                                                            step=step, layer=layer, mb=mb))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trace", choices=["conv", "code"], default="conv")
    ap.add_argument("--load", type=float, default=0.8, help="arrival rate / prefill capacity")
    ap.add_argument("--steps", type=int, default=3, help="decoding steps in the window")
    ap.add_argument("--window", type=float, default=None, help="seconds of KV transfers (default: steps x TPOT)")
    ap.add_argument("--warmup", type=float, default=30.0, help="seconds of prefill queue before the window")
    ap.add_argument("--no-decode", action="store_true", help="KV flows only")
    ap.add_argument("--no-kv", action="store_true", help="decode only")
    ap.add_argument("--prefill", default="0-31,32-63", help="GPU ranges of the prefill instances")
    ap.add_argument("--decode", default="64-127", help="GPU range of the decode instance (experts spread over it)")
    ap.add_argument("--cache-hit", type=float, default=0.0,
                    help="fraction of input tokens whose KV comes from the prefix cache (DeepSeek reports 0.563): prefill "
                         "computes only the rest, the decode GPU still receives the whole KV")
    ap.add_argument("--micro-batches", type=int, choices=[1, 2], default=2,
                    help="2: DeepSeek's dual micro-batch overlap (default); 1: no overlap, communication exposed")
    ap.add_argument("--pg", default="", help="priority groups by kind, e.g. dispatch=1,combine=1,kv=3 (default 3)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.window = a.window or a.steps * TPOT_COMPUTE_NS / 1e9
    if not 0 <= a.cache_hit < 1:
        ap.error("--cache-hit must be in [0, 1)")
    global PREFILL_GPUS, DECODE_GPUS, EXPERTS_PER_GPU
    PREFILL_GPUS = [gpu_range(x) for x in a.prefill.split(",")]
    DECODE_GPUS = gpu_range(a.decode)
    if DSV3.experts % len(DECODE_GPUS):
        sys.exit(f"{DSV3.experts} experts do not spread evenly over {len(DECODE_GPUS)} decode GPUs")
    EXPERTS_PER_GPU = DSV3.experts // len(DECODE_GPUS)
    rng = random.Random(a.seed)
    lengths = read_trace(a.trace)
    mean_in = sum(i for i, _ in lengths) / len(lengths)
    mean_out = sum(o for _, o in lengths) / len(lengths)
    per_gpu = 1e9 / (prefill_ns(round(mean_in)) / round(mean_in))         # prefill tokens/s per GPU
    capacity = sum(map(len, PREFILL_GPUS)) * per_gpu / mean_in / (1 - a.cache_hit)   # requests/s
    rate = a.load * capacity
    batch_mb = max(1, round(rate * mean_out * TPOT_COMPUTE_NS / 1e9 / len(DECODE_GPUS) / 2))
    dag = Dag()
    reqs = [] if a.no_kv else requests(a, rng, lengths, rate)
    for r in reqs:
        r["flow"] = dag.add(r["prefill_gpu"], r["decode_gpu"], r["kv_bytes"], start=r["prefill_end_ns"], kind="kv",
                            request=r["request"])
    if not a.no_decode:
        decode(a, rng, dag, batch_mb)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pg = {k: int(v) for k, v in (x.split("=") for x in a.pg.split(",") if x)}
    if any(k not in ("kv", "dispatch", "combine") or not 1 <= v <= 7 for k, v in pg.items()):
        ap.error("--pg takes kv, dispatch, combine with groups 1-7")
    dag.write(out, pg)
    with open(out / "requests.csv", "w") as f:
        keys = ["request", "arrival_ns", "input", "output", "prefill_gpu", "prefill_start_ns", "prefill_end_ns",
                "decode_gpu", "kv_bytes", "flow"]
        f.write(",".join(keys) + "\n")
        for r in reqs:
            f.write(",".join(str(r[k]) for k in keys) + "\n")
    kinds = collections.Counter(m["kind"] for m in dag.meta)
    nbytes = collections.Counter()
    for (src, dst, size, *_), m in zip(dag.lines, dag.meta):
        nbytes[m["kind"]] += size
    manifest = dict(generator="SimAI-exp/workloads/generators/infer_flows.py", args=vars(a),
                    trace=dict(name=a.trace, mean_input=mean_in, mean_output=mean_out),
                    prefill_tokens_per_s_per_gpu=per_gpu, capacity_req_per_s=capacity, rate_req_per_s=rate,
                    tpot_compute_ns=TPOT_COMPUTE_NS, block_ns=TPOT_COMPUTE_NS // (DSV3.layers * 2 * a.micro_batches),
                    batch_per_gpu=2 * batch_mb, prefill_gpus=a.prefill, decode_gpus=a.decode, kv_bytes_per_token=KV_BYTES_PER_TOKEN,
                    dispatch_bytes=DISPATCH_BYTES, combine_bytes=COMBINE_BYTES,
                    lines=dict(kinds), bytes=dict(nbytes), requests_in_window=len(reqs))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "args"}, indent=1))


if __name__ == "__main__":
    main()
