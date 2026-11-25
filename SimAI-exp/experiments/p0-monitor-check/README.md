# p0-monitor-check 监控流水线检查

- **目的**：确认五种拥塞控制都能跑完，且监控文件齐全、可分析。
- **负载**：16 GPU（2 台服务器）跨服务器 AllReduce，`model_parallel_NPU_group: 16`，流量经过网卡和交换机。
- **运行**：`python3 SimAI-exp/tools/run_experiment.py p0-monitor-check`
- **查看**：`python3 SimAI-runs/analysis/monitor.py SimAI-runs/<YYYYMM>/<MMDD>-p0-monitor-check/dcqcn/s1`
- **结论**：（运行后填写）
