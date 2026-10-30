# SimAI-exp：实验输入

只放“定义一次实验所需的一切”，不写任何结果（结果写到 `../SimAI-runs/`）。

| 目录 | 内容 |
| --- | --- |
| `env/` | 编译脚本、环境变量（`AS_SEND_LAT` 等，单位 µs）、Python 依赖 |
| `configs/` | `SimAI.conf` 模板与各 CC / 算法参数片段（输出路径由运行器填写，不再使用 `/etc/astra-sim`） |
| `topo/` | 拓扑生成参数 `topo.yaml` 与生成的拓扑文件（T-mech / T-main / T-stress） |
| `workloads/generators/` | 负载生成器：微基准、AICB 训练、Incast、推理（PD 分离）、训推混合 |
| `workloads/generated/` | 生成结果，每份附带参数清单 |
| `experiments/<id>/` | `README.md`（假设、自变量、预期、结论）+ `spec.yaml`（拓扑、负载、conf、变量矩阵、种子） |
| `tools/` | `run_experiment.py`：生成 `SimAI-runs/<id>/<run-id>/`、写 manifest、多进程运行 |

实验编号：`P0-xx`（平台与问题验证）、`RC1-xx`、`RC2-xx`、`RC3-xx`、`JE-xx`（联合评估）。
