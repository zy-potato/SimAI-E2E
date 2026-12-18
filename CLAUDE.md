# CLAUDE.md

硕士课题“基于发送端控制的 AI 训推场景 RDMA 网络传输优化”的工作仓库。在 SimAI（ns-3 后端）上研究三项内容：RC1 自适应拥塞控制、RC2 多路径、RC3 多流调度，第 3–5 章各做一个主场景和一个次场景，第 6 章在训练、推理、训推混合三个场景联合评估（`docs/scenario-plan.md` 4.4 节）。用户：王志勇（导师栗蔚）。

**每次会话先读 [HANDOFF.md](HANDOFF.md)**：当前进度、未提交的改动、下一步从哪里开始。本文件只放不常变的规则和命令。

## 回复

- 用中文，直接给结论；做了什么、改了哪里、影响是什么、怎么用、怎么跑，要说清楚。
- 用户输入法出问题时会用拼音输入，照常理解。

## 硬规则（用户明确要求，必须遵守）

1. **改 SimAI / ns-3 之前，先确认不会出错、不影响实验和数据分析。** 确认无影响可以直接改，不用询问；但必须登记到 `docs/simai-fixes.md`（`FIX-NNN`，六段格式：标题、出错位置、出错原因、出错后果、修改方案、原代码与修复后的代码），结束后向用户说明内容、位置、影响、用法和运行方法。
2. **先做大量验证；发现错误立刻停下**，不要在错误的方法上继续改；改完要审阅。
3. **git（含提交、推送、tag）由 Claude 执行**（用户 2026-12-17 授权）：顺序 ns-3 / SimCCL → SimAI → 根仓库，见 `docs/git-guide.md`；提交前看 `git st-all`、只加相关文件；推送后三层都要干净；不改写已推送的历史、不 `--force`。
4. **本机 15 GB 内存。所有仿真都必须加内存硬上限并禁用交换**：
   `systemd-run --user --scope -q -p MemoryMax=6G -p MemorySwapMax=0 <命令>`。
   不要用 `ulimit -v`（2026-11-02 因此耗尽内存，整机卡死、输入法崩溃）。编译也这样包一层（`MemoryMax=7G`）。
5. **文件归属**：算法和平台代码只在 `SimAI/`（含 `SimAI/ns-3-alibabacloud/`）里改；实验输入放 `SimAI-exp/`；实验输出和分析放 `SimAI-runs/`。不手改拓扑文件（改 `gen.sh` 重新生成），不覆盖实验数据（运行器会拒绝）。
6. 开题报告只是参考：拓扑、负载按真实 AI 集群的部署来设计（依据见 `docs/scenario-plan.md`）。
7. **RC1 基线只有 DCQCN、TIMELY、HPCC，用 HPCC 开源仿真器中的实现，参数取 HPCC 论文实验脚本 `run.py` 的设置（按公式代入本平台网卡带宽），不改算法、不调参。** S2 只关注平台（环境参数、平台缺陷、移植后行为是否一致）。细则见 `docs/s2-network.md` 第 2 节。

## 仓库

| 路径 | 内容 | 远端 / 分支 |
| --- | --- | --- |
| `.`（根仓库） | 文档、`SimAI-exp/`、`SimAI-runs/`、子模块指针 | `origin` zy-potato/SimAI-E2E `main` |
| `SimAI/` | astra-sim 前端（`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/` 的 `entry.h`、`common.h`、`AstraSimNetwork.cc`） | `sender` zy-potato/SimAI-Sender `e2e-main` |
| `SimAI/ns-3-alibabacloud/` | 网络层：`simulation/src/point-to-point/model/`（`rdma-hw`、`switch-node`、`qbb-net-device`…） | `e2e` zy-potato/ns-3-alibabacloud-e2e `e2e-main` |
| `SimAI/SimCCL/` | NCCL 通信组与流模型（`src/mock/v2.30/`，编译时复制进 ns-3） | `e2e` zy-potato/SimCCL-e2e `e2e-main`（FIX-019 起 fork） |

- ns-3 代码**只改** `SimAI/ns-3-alibabacloud/`，SimCCL 只改 `SimAI/SimCCL/src/mock/v2.30/`。编译会删除并重新复制 `astra-sim-alibabacloud/extern/network_backend/ns3-interface/`，在那里改的东西会丢。
- `git st-all`（根仓库别名）一次看三层的状态。

## 常用命令

```bash
# 编译（约 6 分钟；release -O3 + 断言 + MTP，FIX-016）
cd SimAI && systemd-run --user --scope -q -p MemoryMax=7G -p MemorySwapMax=0 ./scripts/build.sh -c ns3

# 跑实验（目录自动建在 SimAI-runs/<YYYYMM>/<MMDD>-<exp-id>/<case>/s<N>/；三层仓库不干净时拒绝运行）
python3 SimAI-exp/tools/run_experiment.py <exp-id> [--repeats 5] [--only a,b] [--dry-run]
python3 SimAI-runs/analysis/monitor.py <运行目录>

# 测试
python3 SimAI-exp/tests/runner/test_runner.py                       # 运行器回归，149 项，约 3 分钟
python3 SimAI-exp/tests/regress/determinism.py <输出目录> --compare SimAI-exp/tests/regress/determinism-ref.txt  # 改 SimAI 后确认结果不变（约 30 秒）
python3 SimAI-exp/tests/regress/determinism.py <输出目录> --save ref.txt     # 有意改变结果、或改了 base.conf / configs/cc 后：存新参考
SIMAI_SET=NIC_TOKEN_BUCKET=0 python3 SimAI-exp/tests/<任一测试> ...          # 给测试的每次运行加配置键；SIMAI_SIM=<包装脚本> 换用另一个二进制（新旧对照）
python3 SimAI-exp/tests/s2/net.py <输出目录>        # 网络层 N2–N4（PFC、ECN、ECMP），约 1 分钟
python3 SimAI-exp/tests/s2/cc.py <输出目录>         # 三种基线 C1–C4，约 30 秒
python3 SimAI-exp/tests/s2/stress.py <输出目录>     # 512 GPU 压力 R1 与 1/8 线程 R2，约 20 分钟
python3 SimAI-exp/tests/s2/upstream_diff.py <HPCC 原版文件目录>   # CC 实现与 HPCC 原版逐函数比较
python3 SimAI-exp/tests/s3/platform.py <输出目录> l1 --compare SimAI-exp/tests/s3/l1-ref.txt   # 负载能力 L1（EP/DP_EP 组、All-to-All），约 1 分钟
python3 SimAI-exp/tests/s3/platform.py <输出目录> l2 l3 l4 l5 l6   # 集合通信字节、PP/部分 GPU、注入流规模、计算与重叠，约 3 分钟
python3 SimAI-exp/tests/s3/dag.py <输出目录>        # 依赖驱动的注入流（FIX-020）D2–D4，约 5 分钟
python3 SimAI-exp/tests/s3/infer.py <输出目录>      # 推理负载 I1–I4，约 10 分钟
python3 SimAI-exp/tests/s3/train.py <输出目录> run --cc hpcc,dcqcn,timely --topo T-RO51_128g,T-ToR_128g   # 训练负载 18 个运行，约 4 小时
python3 SimAI-exp/tests/s3/mixed.py <输出目录>      # 训推混合 M1–M3，约 1 小时
python3 SimAI-exp/tests/s4/conn.py <输出目录>       # 持久连接 K1–K4（FIX-025，K1 对比注入流的修改前参考），约 20 分钟
python3 SimAI-exp/tests/s4/rc2.py <输出目录>        # RC2 基线 Q1–Q4：多 QP、轮转、理想 sport 分配、线程数，约 50 分钟
python3 SimAI-exp/tests/s4/prio.py <输出目录>       # 优先级 P1–P3（FIX-029），约 10 分钟
python3 SimAI-exp/tests/s4/place.py <输出目录>      # 不连续放置 G1–G2（G9），约 30 分钟
python3 SimAI-exp/tests/s4/fw.py <输出目录>         # RC3 框架层基线 F1–F4（FIX-030），约 15 分钟
python3 SimAI-exp/tools/place_topology.py <拓扑> --servers 0-7,32-39 --out <新拓扑>   # 放置视图（放进 topo/placed/ 并写进其 gen.sh）
python3 SimAI-runs/analysis/metrics.py <运行目录> [--flows <生成目录>]      # CCT、FCT 减速比、链路不均衡度
python3 SimAI-runs/analysis/infer_metrics.py <生成目录> <运行目录>          # TTFT、TPOT、KV 传输
bash SimAI-exp/workloads/generated/s5/make.sh        # 重新生成 S5 负载并校验 SHA256SUMS（推理流文件不进 git）
bash SimAI-runs/analysis/s5_reproduce.sh             # S5 一键复现：每次运行的 summary.json → SimAI-runs/p0-done/（表与图，需 ~/venvs/analysis）
python3 SimAI-exp/tools/check_topology.py SimAI-exp/topo/s1/T-*      # 拓扑静态检查
python3 SimAI-exp/tests/s1/s1.py <输出目录> [拓扑的绝对路径...]       # 拓扑仿真检查，全部约 30 分钟
```

## 验证规范

- **结果是确定的**（FIX-009 至 FIX-011）：同一配置、同一 SEED、任意线程数，结果完全相同。比较两次运行时，`qlen/bw/rate.csv` 逐字节比较；`fct.txt`、`cnp.csv`、`pfc.csv` 的行序随 LP 顺序变化，**先排序再比较**。
- 独立样本靠不同 SEED：运行器把 `sN` 映射为 `SEED N`，spec 里不能写 SEED。不要拿单次运行比较算法。
- **修改前后对比**：二进制动态链接 `ns3-interface/simulation/build/lib/libns3*.so`，只复制二进制保存不了旧版本，下一次编译会把它弄坏。做法是改之前用 `determinism.py --save` 存参考哈希，编译后 `--compare`；需要两个版本同时可用时，连同 `build/lib` 一起复制。
- 要看仿真内部的量（如丢包数）时，只在编译副本 `ns3-interface/` 里临时埋点、增量编译（`cd .../ns3-interface/simulation && ./ns3 build`），测完从源码复制回去重新编译，并确认编译产物的哈希恢复。
- 统计口径：每组配置至少 5 个 SEED，报告均值、P50、P99 和置信区间；对照组的拓扑、负载、监控设置、SEED 集合必须相同。

## 文档地图

| 文档 | 内容 |
| --- | --- |
| [HANDOFF.md](HANDOFF.md) | 当前状态、未提交改动、下一步、待决定事项、会话日志 |
| [docs/research-plan.md](docs/research-plan.md) | 研究计划、阶段里程碑、平台架构与一条流的生命周期 |
| [docs/scenario-plan.md](docs/scenario-plan.md) | 拓扑与场景设计（含真实集群调研）、平台路线图 S1–S5、平台缺口 G1–G10 |
| [docs/s1-topology.md](docs/s1-topology.md) | S1 拓扑定型的测试方案与结果 |
| [docs/s4-baselines.md](docs/s4-baselines.md) | S4 其余基线：持久连接（F11）、RC2/RC3 基线、不连续放置的方案与验证 |
| [docs/s5-matrix.md](docs/s5-matrix.md) | S5 基线矩阵与问题复现：设计、原型发现、矩阵、FIX-031 摘要 |
| [docs/simai-fixes.md](docs/simai-fixes.md) | 全部 SimAI 修改（FIX-NNN）和待处理问题 |
| [docs/git-guide.md](docs/git-guide.md) | 三层仓库的提交流程 |
| `SimAI-exp/README.md`、`SimAI-runs/README.md` | 实验定义写法、运行器参数、结果目录与监控文件格式 |
| `docs/王志勇-开题报告-1027.pdf` | 开题报告（与答辩 PPT 有出入时以报告为准） |

## 平台要点（细节见 simai-fixes.md）

- `AS_SEND_LAT` 单位是 ns（FIX-003）。不设置时按 NCCL 的表取值；P0 实验在 spec 的 `env` 里设为 3000，写进 spec 才会记入 manifest。
- `FLOW_FILE` 可注入点对点流（FIX-014），格式 `src dst pg dport size_bytes start_s`，可与集合通信负载同时运行；以 `DAG <n>` 开头时流可依赖前面的流，`size 0` 且 `src = dst` 的行是屏障（FIX-020）。运行器 spec 用 `flow_file` 指定。
- 负载由 `SimAI-exp/workloads/generators/` 生成：`train_workload.py`（TR-D、TR-M）、`infer_flows.py`（IN，Azure 轨迹）；AICB 只作对照（`~/venvs/aicb-cpu`）。ns-3 路径不仿真 PP；负载的 `all_gpus` 小于拓扑时作业只占前 all_gpus 个 GPU（FIX-021）；集合通信按发起顺序执行（FIX-022）。
- **集合通信走持久连接**（FIX-025）：每个（通信器、通道、对端）一个 QP，sport 第一次使用时分配后不变，消息在 QP 上按序发送；`fct.txt` 中集合通信每行是一条消息（开始 = 提交时刻，含在 QP 上排队的时间）。F11 已解决，多路径拓扑上的集合通信可以做实验。注入流不变（每条流一个 QP）。
- RC2/RC3 基线的开关都是配置键（spec 的 `conf`）：`QPS_PER_CONNECTION`、`QP_SPLIT`（FIX-028）；理想 sport 分配用 spec 的 `sport_plan`（另一次运行的 `raw/monitor/conn.txt`）；`PRIORITY_SCHED`、`COLL_PG`（FIX-029，注入流的 pg 在流文件里，`infer_flows.py --pg`）；`FW_SCHED 1/2` 及 `FW_CHUNK_BYTES`、`FW_CREDIT_BYTES`、`COFLOW_FILE`、`FW_TICK_NS`（FIX-030）。默认值下结果与 FIX-025 之后相同。细则见 `docs/s4-baselines.md`。
- HPCC 与严格优先级组合时有优先级反转（INT 记录端口总队列，基线固有）。网卡限速为令牌桶、桶深一个包（FIX-031，`NIC_TOKEN_BUCKET 1` 默认；0 为 HPCC 原版语义，与修改前逐字节相同）。
- 误码率一律为 0：丢包后没有超时重传，流会卡住（待处理问题）。
- 监控事件会改变仿真轨迹（不改变分布），对照组的监控设置必须相同。
- 编译方式为 release 加断言（FIX-016，比 debug 快 5–6 倍，输出相同）；拓扑解析只认 A100/A800/H100/H800。
- 环境参数在 `configs/base.conf`（包长 4096、缓存 3.125 MB/Tbps）和 `topo/s1/gen.sh`（链路 1 µs）；基线参数在 `configs/cc/<cc>.conf`（200G 网卡另加 `<cc>-nic200g.conf`），spec 用 `conf_files` 引用。
- 包的串行化时间和发包间隔按飞秒精确累积（FIX-018）；新增按包计时的代码要走 `QbbNetDevice::ExactTxTime` / `DataRate::CalculateBytesTxFs`，网卡端口和 QP 必须共用同一个精确开始时刻。
- `model_parallel_NPU_group: 8` 在 8 卡服务器上只走 NVLink，不经过网卡；跨机测试要 16 以上。

## 会话结束前

更新 `HANDOFF.md`（可用 `/handoff`）：改了什么、验证到哪一步、未提交的改动、下一步。
