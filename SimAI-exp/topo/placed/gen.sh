#!/bin/bash
# Non-contiguous placements (G9, docs/s4-baselines.md section 8): S1 topologies with servers renumbered so that a job
# on GPUs 0..all_gpus-1 runs on the servers listed. Regenerate with this script; do not edit the files.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
S1=$HERE/../s1
PLACE=$HERE/../../tools/place_topology.py
# T-RO25_512g has 2 SUs of 32 servers (0-31, 32-63). A 128-GPU job (16 servers) split over both SUs:
python3 "$PLACE" "$S1/T-RO25_512g" --servers 0-7,32-39 --out "$HERE/T-RO25_512g_j16-halves"
# the same servers with the ranks alternating between the SUs (every ring hop between servers crosses the spine)
python3 "$PLACE" "$S1/T-RO25_512g" --servers 0,32,1,33,2,34,3,35,4,36,5,37,6,38,7,39 --out "$HERE/T-RO25_512g_j16-alt"
