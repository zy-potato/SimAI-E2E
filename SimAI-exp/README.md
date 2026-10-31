# SimAI-exp：实验输入

只放“定义一次实验所需的一切”，不写任何结果（结果写到 `../SimAI-runs/`）。

| 目录 | 内容 |
| --- | --- |
| `env/` | 编译脚本、环境变量（`AS_SEND_LAT` 等，单位 ns）、Python 依赖 |
| `configs/` | `base.conf` 模板（由上游 `SimAI.conf` 去掉输出路径并开启监控而来，输出路径由运行器填写） |
| `topo/` | 拓扑生成参数 `topo.yaml` 与生成的拓扑文件（T-mech / T-main / T-stress） |
| `workloads/generators/` | 负载生成器：微基准、AICB 训练、Incast、推理（PD 分离）、训推混合 |
| `workloads/generated/` | 生成结果，每份附带参数清单 |
| `experiments/<id>/` | `README.md`（假设、自变量、预期、结论）+ `spec.yaml`（拓扑、负载、conf、变量矩阵、种子） |
| `tools/` | `run_experiment.py`：生成 `SimAI-runs/<id>/<run-id>/`、写 manifest、运行 |

实验编号：`P0-xx`（平台与问题验证）、`RC1-xx`、`RC2-xx`、`RC3-xx`、`JE-xx`（联合评估）。

## 新建并运行一个实验

1. 复制 `experiments/P0-00-monitor-check/`，改目录名，并把 `spec.yaml` 的 `id` 改成相同的名字。
2. 编辑 `spec.yaml`：路径相对于 `SimAI-exp/`；`conf` 是所有 case 共用的配置，每个 case 的 `conf` 覆盖它；case 里也可以写 `topology`、`workload`、`env`、`threads`、`timeout_s`。
3. 提交代码（三层仓库都要干净），然后运行：

```bash
python3 SimAI-exp/tools/run_experiment.py <exp-id>                 # 全部 case
python3 SimAI-exp/tools/run_experiment.py <exp-id> --only dcqcn,hpcc --jobs 2
python3 SimAI-exp/tools/run_experiment.py <exp-id> --dry-run       # 只看将生成哪些目录
```

| 参数 | 作用 |
| --- | --- |
| `--only a,b` | 只跑指定的 case |
| `--seeds 1-10` | 为每个 case 生成 `_s1` 到 `_s10`。**`SEED` 实现前只是编号，不是独立样本** |
| `--tag v2` | 写到 `<case>_s<seed>_v2`，旧目录不动 |
| `--force` | 把旧目录改名为 `<run-id>.old-<时间>` 后再运行，不删除任何数据 |
| `--jobs N` | 同时跑 N 个仿真。总线程数（N × `threads`）不要超过 CPU 核数 |
| `--allow-dirty` | 允许有未提交修改或二进制过期，仅用于调试，会记入 manifest |

运行器依赖 Python 的 `yaml` 模块，其余只用标准库。**默认从不覆盖已有数据**：只要有一个目录已存在，整批都不运行。
