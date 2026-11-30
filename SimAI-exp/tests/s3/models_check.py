#!/usr/bin/env python3
"""S3.3 checks of the model table and the compute-time model (docs/s3-workload.md 7.3). No simulation, < 1 s.

    python3 SimAI-exp/tests/s3/models_check.py

Parameter counts against the published totals; FLOPs per token against NeMo's published Model TFLOP/s divided by
tokens/s (DGX-H100 pre-training, NeMo 24.12/25.04 performance summary).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "SimAI-exp/workloads/generators"))
sys.path.insert(0, str(ROOT / "SimAI-exp/tests"))
import models as m  # noqa: E402
import simlib  # noqa: E402

check = simlib.Checks()
for model, want, active in ((m.LLAMA3_70B, 70.6e9, None), (m.LLAMA3_8B, 8.03e9, None), (m.DEEPSEEK_V3, 671e9, 37e9)):
    got = model.params()
    check(f"{model.name} parameters {got / 1e9:.2f}B vs published {want / 1e9:.2f}B", abs(got / want - 1) < 0.01)
    if active:
        a = model.params(active=True)
        check(f"{model.name} active parameters {a / 1e9:.2f}B vs published {active / 1e9:.0f}B", abs(a / active - 1) < 0.02)
# (model, sequence length, NeMo Model TFLOP/s per GPU, tokens/s per GPU)
for model, s, tflops, tps in ((m.LLAMA3_70B, 8192, 780, 1621), (m.LLAMA3_70B, 8192, 786, 1633),
                              (m.LLAMA3_8B, 8192, 800, 13812), (m.LLAMA3_8B, 8192, 814, 14064)):
    ref = tflops * 1e12 / tps
    got = model.flops_per_token(s)
    check(f"{model.name} FLOPs/token {got:.4g} vs NeMo {tflops}/{tps} = {ref:.4g}", abs(got / ref - 1) < 0.005)
check(f"efficiencies {m.EFFICIENCY} within public MFU range 0.35-0.5", all(0.35 <= v <= 0.5 for v in m.EFFICIENCY.values()))
sys.exit(check.summary())
