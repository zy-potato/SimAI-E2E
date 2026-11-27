#!/usr/bin/env bash
# Rebuild the isolated CPU-only Python environment used to run AICB as a reference (docs/s3-workload.md 3.2).
# It never touches the system Python. torch only builds the mocked model; nothing runs on a GPU.
set -euo pipefail
VENV="${1:-$HOME/venvs/aicb-cpu}"
python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
"$VENV/bin/pip" install -q -r "$(dirname "$0")/requirements-aicb.txt"
"$VENV/bin/python" -c "import torch, numpy, pandas; print('ok', torch.__version__, numpy.__version__, pandas.__version__)"
