# SimAI-runs：实验输出与数据处理

```text
SimAI-runs/
├── analysis/              指标库、汇总、绘图脚本；metrics.md 写明各指标口径
└── <exp-id>/<run-id>/
    ├── manifest.json      三个仓库的 commit + dirty 标志、spec、种子、环境变量、命令、主机、耗时
    ├── raw/               原始输出（fct / pfc / qlen / trace / log），git 忽略
    ├── summary.csv        该次运行的指标汇总（入库）
    └── figures/           图（入库）
```

论文里的每张图都必须能追溯到一个 run-id；working tree 不干净时不跑正式实验。
