#!/bin/bash
# One command for the S5 problem reproduction (docs/s5-matrix.md): per-run summaries (from raw/ where they are
# missing), the tables (SimAI-runs/p0-done/problems.md, s5_cases.csv) and the figures (SimAI-runs/p0-done/figures/).
# Summaries are tracked in git, so without raw/ the tables and figures are still rebuilt from them.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
python3 "$ROOT/SimAI-runs/analysis/s5.py" metrics "$@"
python3 "$ROOT/SimAI-runs/analysis/s5.py" report "$@"
"${ANALYSIS_PY:-$HOME/venvs/analysis/bin/python}" "$ROOT/SimAI-runs/analysis/s5_figures.py"
