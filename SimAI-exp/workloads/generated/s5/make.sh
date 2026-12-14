#!/bin/bash
# S5 workloads (docs/s5-matrix.md section 4). Deterministic: every generator has a fixed seed.
#   bash SimAI-exp/workloads/generated/s5/make.sh            generate what is missing, then check SHA256SUMS
#   bash SimAI-exp/workloads/generated/s5/make.sh --save     generate, then write SHA256SUMS (only when a generator changed)
# The inference flow files (100+ MB) are not in git (.gitignore); this script regenerates them and the hashes in
# SHA256SUMS (tracked) prove they are the files the S5 runs used (the runner also records each run's flow_file hash).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../../../.." && pwd)
G=$ROOT/SimAI-exp/workloads/generators
D=$ROOT/SimAI-exp/workloads/generated/s5
cd "$D"
gen() {  # gen <dir> <command...>: run the command unless <dir> already holds its output (a fresh clone has only the
  local dir=$1; shift   # tracked manifest.json there: flow.txt is not in git, so it is regenerated)
  if [ ! -e "$dir/flow.txt" ] && [ ! -e "$dir/workload.txt" ]; then echo "generating $dir"; "$@" > /dev/null; fi
}
py() { python3 "$@"; }

# idle collective workload for injected-flow-only runs (128 GPUs), as tests/simlib.py idle_workload writes it
mkdir -p idle_128g
printf 'HYBRID_TRANSFORMER_FWD_IN_BCKWD model_parallel_NPU_group: 8 ep: 1 pp: 1 vpp: 8 ga: 1 all_gpus: 128 checkpoints: 0 checkpoint_initiates: 0\n1\nidle     -1 1  NONE   0      1       NONE 0        1      NONE   0      1 \n' > idle_128g/workload.txt

# 4.1 problem one: synchronized N-to-1 incast, 4 MiB and 16 MiB per sender
for size in 4 16; do
  for n in 4 8 15; do       # T-RO51: same-rail senders (GPU 8k) into GPU 0 through one ASW
    gen incast-ro51-n$n-${size}m py $G/incast_flows.py --senders $(seq -s, 8 8 $((8 * n))) --dst 0 --size $((size << 20)) --out incast-ro51-n$n-${size}m
  done
  for n in 16 32 64; do     # T-ToR: senders in other racks (GPU 16 on) into GPU 0
    gen incast-tor-n$n-${size}m py $G/incast_flows.py --senders 16-$((15 + n)) --dst 0 --size $((size << 20)) --out incast-tor-n$n-${size}m
  done
done

# 4.4 training parts of the mixed scenarios: TR-D 2 layers on 128 GPUs (MX-shared) and on GPUs 0-63 (MX-sep)
gen tr-d_128g_2l py $G/train_workload.py tr-d --gpus 128 --layers 2 --out tr-d_128g_2l
gen tr-d_64g_2l py $G/train_workload.py tr-d --gpus 64 --layers 2 --out tr-d_64g_2l

# 4.3 inference IN-128 (load 0.8, 2 decoding steps): dual micro-batch (mb2) and no overlap (mb1);
# -pg: dispatch/combine in pg 1, KV in pg 3 (static two priorities, ByteScheduler classes); -dec: decode only
for mb in 2 1; do
  gen in-mb$mb py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches $mb --out in-mb$mb
  gen in-mb$mb-pg py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches $mb --pg dispatch=1,combine=1,kv=3 --out in-mb$mb-pg
  gen in-mb$mb-dec py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches $mb --no-kv --out in-mb$mb-dec
done
# 7.3 KV-heavy IN (docs/s5-matrix.md section 7): no overlap, prefix cache hit 0.563 (DeepSeek's published rate)
gen in-mb1-ch py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches 1 --cache-hit 0.563 --out in-mb1-ch
gen in-mb1-ch-pg py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches 1 --cache-hit 0.563 --pg dispatch=1,combine=1,kv=3 --out in-mb1-ch-pg
gen in-mb1-ch-dec py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches 1 --cache-hit 0.563 --no-kv --out in-mb1-ch-dec
# 4.4 MX-sep: inference on servers 8-15 (prefill 64-95, decode 96-127), no overlap; MX-shared uses in-mb1 (prefill 0-63)
gen mxsep-in-mb1 py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches 1 --prefill 64-95 --decode 96-127 --out mxsep-in-mb1
gen mxsep-in-mb1-pg py $G/infer_flows.py --load 0.8 --steps 2 --micro-batches 1 --prefill 64-95 --decode 96-127 --pg dispatch=1,combine=1,kv=3 --out mxsep-in-mb1-pg

FILES=$(find . -name flow.txt -o -name workload.txt -o -name coflows.txt -o -name flows.csv | sort)
if [ "${1:-}" = "--save" ]; then
  sha256sum $FILES > SHA256SUMS; echo "wrote SHA256SUMS"
else
  sha256sum --quiet -c SHA256SUMS && echo "all files match SHA256SUMS"
fi
