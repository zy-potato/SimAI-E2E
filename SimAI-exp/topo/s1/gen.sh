#!/bin/bash
# Regenerates every S1 topology in this directory with SimAI's gen_Topo_Template.py.
# Uplink counts give 1:1 leaf oversubscription (see docs/s1-topology.md section 3).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
GEN=$HERE/../../../SimAI/astra-sim-alibabacloud/inputs/topo/gen_Topo_Template.py
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# NIC and switch links: 1 us each (provisional, S2 / docs/s2-network.md 4.3): the same as the HPCC paper's simulations,
# giving a base RTT of 4 us within a leaf and 8 us through a spine, close to HPCC's testbed (5.4 / 8.5 us).
# ns-3 has no NIC or switch processing delay, so the link delay stands for cable + switch + NIC.
LINK_LATENCY=0.001ms

gen() {  # gen <id> <gpus> <generator arguments...>
  local id=$1 g=$2; shift 2
  (cd "$TMP" && python3 "$GEN" -g "$g" -gt H100 -l "$LINK_LATENCY" "$@" > /dev/null)
  mv "$TMP"/* "$HERE/${id}_${g}g"
  echo "${id}_${g}g: $*"
}

for g in 128 256 512; do
  gen T-RO51 $g -topo Spectrum-X -bw 400Gbps -psn $((g / 8))
  gen T-HPN  $g -topo AlibabaHPN -psn $((g / 16))
  gen T-ToR  $g -topo DCN+ -bw 400Gbps -npa 16 -psn 16 -app 32
done
# DGX SuperPOD style: 32 servers per SU. Only 512 GPUs differs from T-RO51 (256 GPUs is one full SU,
# which is exactly T-RO51_256g).
gen T-RO25 512 -topo Spectrum-X -bw 400Gbps -npa 32 -psn 32
