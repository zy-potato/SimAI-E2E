# SimAI-exp：实验输入

只放“定义一次实验所需的一切”，不写任何结果（结果写到 `../SimAI-runs/`）。

| 目录 | 内容 |
| --- | --- |
| `env/` | 编译脚本、环境变量（`AS_SEND_LAT` 等，单位 ns）、Python 依赖 |
| `configs/` | `base.conf` 模板（由上游 `SimAI.conf` 去掉输出路径并开启监控而来，输出路径由运行器填写） |
| `topo/` | 拓扑生成参数 `topo.yaml` 与生成的拓扑文件（T-mech / T-main / T-stress） |
| `workloads/generators/` | 负载生成器：微基准、AICB 训练、Incast、推理（PD 分离）、训推混合 |
| `workloads/generated/` | 生成结果，每份附带参数清单 |
| `experiments/<id>/` | `README.md`（假设、自变量、预期、结论）+ `spec.yaml`（拓扑、负载、conf、case、重复次数） |
| `tools/` | `run_experiment.py`：创建 `SimAI-runs/<YYYYMM>/<MMDD>-<id>/<case>/s<N>/`、写 manifest、运行 |

实验 id 写成 `<阶段>-<名字>`，全小写，例如 `rc1-cc-baseline`。阶段是 `p0`（平台与问题验证）、`rc1`、`rc2`、`rc3`、`je`（联合评估），不符合时运行器拒绝运行。实验定义不带日期，可以反复运行；日期只出现在结果目录。

## 新建并运行一个实验

**只有新建实验时才手动建目录，且只建一次；结果目录都由运行器创建。**

1. 复制 `experiments/p0-monitor-check/`，改目录名，并把 `spec.yaml` 的 `id` 改成相同的名字（两者不同时运行器会报错，防止复制后忘改）。
2. 编辑 `spec.yaml`：路径相对于 `SimAI-exp/`；`conf` 是所有 case 共用的配置，每个 case 的 `conf` 覆盖它；case 里也可以写 `topology`、`workload`、`env`、`threads`、`timeout_s`；`repeats: 5` 表示每个 case 跑 5 次。写错键名（比如 `seeds`）时运行器会报错。
3. 提交代码（三层仓库都要干净），然后运行：

```bash
python3 SimAI-exp/tools/run_experiment.py <exp-id>                 # 全部 case
python3 SimAI-exp/tools/run_experiment.py <exp-id> --only dcqcn,hpcc --jobs 2
python3 SimAI-exp/tools/run_experiment.py <exp-id> --dry-run       # 只看将生成哪些目录，不运行
```

| 参数 | 作用 |
| --- | --- |
| `--only a,b` | 只跑指定的 case；同一天可以用它把没跑过的 case 补进同一个目录 |
| `--repeats 5` | 每个 case 跑 `s1` 到 `s5`；`--repeats 6-10` 只跑 `s6` 到 `s10`。`sN` 自动用 `SEED N` 运行（spec 里不能写 `SEED`） |
| `--date 1102` | 写回已存在的 `1102-<id>`，用于第二天补跑；该目录不存在时报错 |
| `--tag v2` | 另起一批，写到 `<MMDD>-<id>-v2/`，旧目录不动 |
| `--force` | 把旧的 `s1` 改名为 `s1.old-<时间>` 后再运行，不删除任何数据 |
| `--jobs N` | 同时跑 N 个仿真。总线程数（N × `threads`）不要超过 CPU 核数 |
| `--allow-dirty` | 允许有未提交修改或二进制过期，仅用于调试，会记入 manifest |

运行器依赖 Python 的 `yaml` 模块，其余只用标准库。**默认从不覆盖已有数据**：这条命令要跑的目录只要有一个已存在，整条命令都不运行。详细规则见 [SimAI-runs/README.md](../SimAI-runs/README.md)。
