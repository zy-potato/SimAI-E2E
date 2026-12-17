# S2 网络与拥塞控制基线：范围、拆分、测试方案

> 上级文档：[scenario-plan.md](scenario-plan.md) 第 5 节。前一阶段：[s1-topology.md](s1-topology.md)。
> 本文件记录 S2 的范围、拆分成的步骤、参数审查表、测试方案与验收标准，以及结果。

## 1. S2 要回答什么

S2 结束时要能回答三个问题：

1. **基线就是 HPCC 论文中的基线**：DCQCN、TIMELY、HPCC 用 HPCC 开源仿真器中的实现，参数取 HPCC 论文实验脚本中的设置；SimAI 移植后的行为与原版一致。
2. **网络环境参数有依据**：包长、交换机缓存与 PFC、链路与端点时延等不属于基线算法的参数，取值来自真实部署或厂商文档，不再沿用没有依据的 SimAI 默认值。
3. **网络层行为与理论一致**：PFC、ECN、ECMP 在微基准上的结果与理论计算一致，长时间、大规模、多 SEED 运行不卡死、可复现。

S2 的产出是**定稿的配置**（`base.conf` 放环境参数，每种 CC 一份参数）和**微基准测试集**（`SimAI-exp/tests/s2/`）。之后 S3–S5 和全部课题实验都用这套配置；配置再改，就要重跑 S2 的测试。

## 2. 基线原则（用户决定，2026-11-25）

1. **RC1 的基线只有 DCQCN、TIMELY、HPCC 三种**。DCTCP、HPCC-PINT 不作为基线，S2 不验证。
2. **实现用 HPCC 开源仿真器中的版本，不改算法逻辑，不自己调参。** 参数取 HPCC 论文实验脚本 `simulation/run.py`（[alibaba-edu/High-Precision-Congestion-Control](https://github.com/alibaba-edu/High-Precision-Congestion-Control)）中的设置；脚本里参数随网卡带宽 `bw` 按公式变化的，代入本平台的网卡带宽（400G；T-HPN 为 200G）。这样三种基线与 HPCC 论文的对比实验完全同源，论文中写“基线实现与参数同 HPCC [SIGCOMM'19]”即可。
3. **S2 只关注平台**：环境参数、平台缺陷、SimAI 移植后的行为是否与原版一致。基线的行为如果在 400G、几微秒 RTT 下不理想，如实记录，不改参数。
4. 本项目自己的算法（RC1–RC3）的参数不受第 2 条约束，可以调，但要报告敏感性。

## 3. 拆分

| 步骤 | 内容 | 产出 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| **S2.1** | release 编译评估（G7） | release 与 debug 结果逐字节相同的证据、提速倍数；决定是否切换 | — | **完成**（2026-11-25，已切换，FIX-016） |
| **S2.2** | 参数审查（纸面） | 4.1 节基线参数按 HPCC 论文正文和脚本定稿（已完成）；4.3 节环境参数的建议值和来源 | — | **完成**（缓存、链路时延 2026-11-27 按推荐定稿，见 4.3 节） |
| **S2.3** | 平台修改 | 4.2 节中确认要做的修改，每项登记 FIX；新增的配置项未设置时结果不变（`determinism.py --compare`） | S2.2 | **完成**（FIX-015、FIX-017） |
| **S2.4** | 微基准工具 | `tests/s2/` 的公共模块（从 `tests/s1/s1.py` 抽出 `run()`、读 fct 和监控文件）、理论值计算、画图 | — | **完成**：`tests/simlib.py`（运行、读结果、内容哈希），`tests/s2/net.py`、`cc.py`、`stress.py`、`upstream_diff.py`；`s1.py`、`determinism.py` 改用它 |
| **S2.5** | 网络层验证（与 CC 无关） | 5.1 节 N1–N4 通过 | S2.3、S2.4 | **完成**（2026-11-26）：N1 发现串行化时间截断并修复（FIX-018，7.4 节）；N1–N4 全部通过（7.5 节） |
| **S2.6** | 基线行为验证（参数固定，不调） | 5.2 节 C1–C4 的结果 | S2.5 | **完成**（2026-11-27）：35/35；实现与 HPCC 原版逐函数一致（7.6 节） |
| **S2.7** | 定稿与回归 | 配置定稿；S1 回归、512 GPU 压力测试、更新确定性参考哈希；第 7 节结果 | S2.6 | **完成**（2026-11-27）：R1–R4 全部通过（7.7 节） |

合计约 1.5–2 周。S2.1、S2.2、S2.4 互不依赖，可以交替做。

**S2.1 放在最前面的理由**：S2.5、S2.6 要跑很多多 SEED 的运行，debug 编译下很慢。切换 release 会改变模拟器指纹，之前的批次不能再追加运行；但 S2 之前只有 S1 的检查结果（通过/不通过，不是实验数据），现在切换代价最小。切换前要证明 release 与 debug 在 3 种 CC 上输出逐字节相同。

## 4. 参数与平台审查（S2.2）

### 4.1 基线参数（S2.2 已定稿）

**来源的优先顺序**：① HPCC 论文第 5.1 节正文（“Parameters”段）；② 正文没写的，取 HPCC 实验脚本 `simulation/run.py`（[alibaba-edu/High-Precision-Congestion-Control](https://github.com/alibaba-edu/High-Precision-Congestion-Control)）；③ 正文说“用某篇论文建议的参数”的（TIMELY），核对那篇论文，并以 `run.py` 的写法为准。随带宽变化的值代入网卡带宽 Bw = 400G（T-HPN 为 200G，括号内）。

HPCC 论文第 5.1 节原文要点：

- “For DCQCN, we use the parameters suggested by a major NIC vendor”——即 `run.py` 的 `--cc dcqcn`（定时器 1/4/300 µs）。`dcqcn_paper`（Ti = 55 µs、Td = 50 µs，DCQCN 原论文的值）只在第 2 节的动机实验中用来说明调参困难，不是对比基线。
- “For TIMELY, we use the parameters suggested in [31]”——TIMELY 原论文第 6 节：Tlow 50 µs、Thigh 500 µs、加性步长 δ = 10 Mbps、β = 0.8；HAI 在连续 5 次梯度为负后启动（算法 1）。
- “For DCQCN … Kmin = 100KB × Bw/25Gbps and Kmax = 400KB × Bw/25Gbps”。
- “For HPCC, we set W_AI = 80 bytes, maxStage = 5, and η = 95%”；脚注：W_AI 按 100 条并发流、100 Gbps 计算，规则是 W_AI = W_init × (1 − η) / N（第 3.3 节）；“We set T … 13µs for simulations, which are slightly greater than the maximum RTT”。
- “We set the dynamic PFC threshold so that the PFC is triggered when an ingress queue consumes more than 11% of the free buffer”——与本平台 α = 1/8 一致（暂停时 q = (F − q)/8，即 q = F/9 ≈ 11%）。
- 论文还比较了加窗口的 “DCQCN+win”“TIMELY+win”。本项目的基线用不加窗口的原版；需要时再补这两个变体（只是 `HAS_WIN`/`VAR_WIN` 不同）。

| 配置项 | 现值（`base.conf`） | DCQCN | TIMELY | HPCC | 来源 |
| --- | --- | --- | --- | --- | --- |
| `CC_MODE` | 1 | 1 | 7 | 3 | |
| `RATE_AI` | 50 Mb/s | **80**（40）Mb/s | **400**（200）Mb/s | **200**（100）Mb/s | DCQCN：`run.py` 5·Bw/25；TIMELY：δ = 10 Mbps × Bw/10G（`run.py`）；HPCC：正文规则 W_AI = W_init(1−η)/N，N = 100，代码以速率表示，W_init = Bw × T，所以 `RATE_AI` = Bw(1−η)/N |
| `RATE_HAI` | 100 Mb/s | **800**（400）Mb/s | **2000**（1000）Mb/s | 同 AI（不使用） | DCQCN：`run.py` 50·Bw/25；TIMELY：5δ（`run.py` 50·Bw/10） |
| `MI_THRESH` | 0 | — | 0（HAI 的 N = 5 写死在代码中） | **5** | HPCC 正文 maxStage = 5（`run.py` 默认 0，与正文不同，以正文为准） |
| `U_TARGET` | 0.95 | — | — | 0.95 | HPCC 正文 |
| `RP_TIMER` | 900 µs | **300 µs** | — | — | `run.py` `dcqcn` |
| `ALPHA_RESUME_INTERVAL`、`RATE_DECREASE_INTERVAL` | 1、4 µs | 1、4 µs | — | — | `run.py` `dcqcn` |
| `EWMA_GAIN`、`FAST_RECOVERY_TIMES`、`CLAMP_TARGET_RATE` | 1/256、1、0 | 1/256、1、0 | — | — | `run.py` |
| `MIN_RATE` | 100 Mb/s | **1000 Mb/s** | **1000 Mb/s** | **1000 Mb/s** | `run.py` |
| `HAS_WIN`、`VAR_WIN` | 1、1 | **0、0** | **0、0** | 1、1 | `run.py`；正文“neither of them limits inflight bytes” |
| `GLOBAL_T` | 0 | **1** | **1** | **1** | `run.py`；T 取全网最大 RTT（正文：略大于最大 RTT）。FIX-032 之前平台读入后强制为 1，配 0 也不生效；基线本就配 1，不受影响 |
| `FAST_REACT` | 1 | **0** | **0** | 1 | `run.py` |
| `ACK_HIGH_PRIO` | 0 | **1** | **1** | 0 | `run.py` |
| `INT_MULTI` | 1 | — | — | **16**（8） | `run.py` Bw/25 |
| `MULTI_RATE`、`SAMPLE_FEEDBACK`、`RATE_BOUND` | 0、0、1 | 0、0、1 | 0、0、1 | 0、0、1 | `run.py` |
| `KMIN_MAP` | 400G：800 KB；200G：300 KB | **400G：1600 KB；200G：800 KB** | 同左（不使用 ECN） | 同左（不使用 ECN） | HPCC 正文：100 KB × 端口速率/25G |
| `KMAX_MAP` | 400G：3200 KB；200G：1200 KB | **400G：6400 KB；200G：3200 KB** | 同左 | 同左 | HPCC 正文：400 KB × 端口速率/25G |
| `PMAX_MAP` | 200G 为 0.8，其余 0.2 | **0.2** | 0.2 | 0.2 | `run.py`（正文未写） |
| TIMELY `TLow`/`THigh`/`beta` | 代码默认 50 µs/500 µs/0.8 | — | 同左 | — | TIMELY 原论文第 6 节 |
| TIMELY `alpha`/`MinRtt` | 代码默认 0.875/20 µs | — | 同左 | — | TIMELY 原论文未在参数表中给出；HPCC 代码默认值，`run.py` 未改 |

说明：

- 粗体是与现值不同的项。最要紧的是 HPCC 的 **`INT_MULTI`**：INT 头中队列长度字段 17 位、单位 80 B × `INT_MULTI`，取 1 时最多表示约 10.5 MB，**超过后回绕成小值**（`int-header.h`）；400G 下 incast 的出口队列可以超过这个值，HPCC 会误以为队列很短。按 HPCC 的公式取 16 时上限约 168 MB。
- **正文与 `run.py` 默认值不一致的两处（HPCC 的 maxStage 和 W_AI）按正文取**，因为正文是发表的设置；`run.py` 的值在表中注明，供对照。
- ECN 阈值按交换机端口速率设置（`KMIN_MAP` 等按速率查表），T-HPN 上 200G 端口和 400G 端口各取各的值。
- T-HPN 的网卡是 200G，`RATE_AI` 等按 200G 代入（括号内），需要单独一份参数。
- `run.py` 中的 `PACKET_PAYLOAD_SIZE 1000`、`BUFFER_SIZE = 16·Bw/50 MB`、链路时延 1 µs 是 HPCC 论文的网络环境，不属于算法参数，按 4.3 节由真实部署决定。
- 几种 CC 共用同一个配置项（`RATE_AI` 在三种 CC 中含义各不相同），每次仿真只运行一种 CC，每种 CC 单独一份参数；不能把一种 CC 的值留在 `base.conf` 里给另一种 CC 用。

### 4.2 平台问题

| 编号 | 问题 | 位置 | 影响 | 处理 |
| --- | --- | --- | --- | --- |
| P1 | `get_nic_rate()` 取主机的第一条链路（NVLink 2880G） | `common.h` | T-HPN（网卡 200G、上行 400G）的 400G 端口 PFC 动态阈值没有按设计放大（`pfc_a_shift` 应为 2，实为 3）；全 400G 拓扑无影响。已登记在待处理问题 | **已修复（FIX-015）**：交换机端口与网卡速率比较，NVSwitch 端口与 NVLink 速率比较 |
| P2 | 交换机缓存全局统一 | `common.h` `ConfigBufferSize` | 见 4.3 节 `BUFFER_SIZE` | **已完成（FIX-017）**：新增 `BUFFER_MB_PER_TBPS`，缓存 = 端口速率之和 × 该值；取值见 4.3 节 |
| P3 | PFC 常数：动态阈值 α = 1/8（`shift 3`）、每端口保留 4 KB、恢复偏移 3 KB、headroom = 3 × 速率 × 链路时延 | `switch-mmu.cc`、`common.h` | 这些与 HPCC 原版相同；headroom 没有计入包长，包长改变后要确认不丢包（丢包后流会卡住） | 不改，用 5.1 节 N2 验证不丢包 |
| P4 | INT 的线速表只到 400G | `int-header.cc` `lineRateValues` | 现有拓扑的交换机端口最高 400G，无影响；以后出现 800G 链路时 HPCC 会出错 | 记录；出现 800G 链路前修 |
| P6 | 包的串行化时间和发包间隔向下取整到整纳秒（S2.5 N1 发现） | `data-rate.cc`、`qbb-net-device.cc`、`rdma-hw.cc` | 包长 4096 时 400G 快 1.2%、NVLink 快 4.5%，拥塞控制设定的速率与实际发送速率不一致 | **已修复（FIX-018）**：端口和 QP 记录精确到飞秒的真实时间，事件仍在整纳秒上，长期速率精确 |
| P5 | 端点（网卡）没有处理时延 | — | 见 4.3 节链路时延 | 生成器只有一个链路时延参数，不能单独给网卡加时延；所有网卡、交换机链路设为 1 µs（4.3 节，已定稿），在论文中说明 |

每项修改按硬规则 1：确认不影响已有实验后再改，登记 `docs/simai-fixes.md`；新增的配置项未设置时，`determinism.py --compare` 必须与修改前完全相同。

### 4.3 环境参数（所有 CC 共用，按真实部署确定）

| 参数 | 现值 | 问题 | 建议值 | 来源 |
| --- | --- | --- | --- | --- |
| `PACKET_PAYLOAD_SIZE` | 9000 | RoCE 的 MTU 最大 4096（HPCC 论文用 1000）；包长同时影响串行化时延、BDP 窗口、PFC headroom 是否够用、仿真事件数（改为 4096 后约多 2.2 倍） | **4096**（定稿，用户决定） | InfiniBand/RoCE 的最大 MTU |
| `BUFFER_SIZE` | 32 MB，所有交换机相同 | HPCC 脚本按带宽放大（400G 时 128 MB）；真实交换机缓存随芯片不同，T-RO51 的 ASW（128 口）与 T-ToR 的 ToR（32 口）用同一个值不合理（P2） | **`BUFFER_MB_PER_TBPS 3.125`（定稿，2026-11-27）**：缓存 = 端口速率之和 × 3.125 MB/Tbps，即每个 400G 端口 1.25 MB；51.2T 交换机 160 MB，T-ToR 的 32 口 ToR 40 MB。`BUFFER_SIZE 32` 只用于 NVSwitch | NVIDIA Spectrum-4 SN5600（51.2 Tbps）160 MB 共享缓存（[datasheet](https://www.delltechnologies.com/asset/en-us/products/networking/technical-support/nvidia-spectrum-sn5600-datasheet.pdf)；NVIDIA 的 SN5000 手册写 128 MB，两者不一致；取 160 MB，S2 中曾标暂定，用户授权按推荐定稿）。注意：仿真中小规模拓扑的交换机只用了芯片的一部分端口，按端口折算会低估真实设备的缓存 |
| 链路时延 | 每条链路 500 ns（拓扑文件） | 包含线缆和交换机转发时延；网卡没有处理时延（P5），S1 实测同 leaf 基础 RTT 约 2 µs、经过 spine 约 4 µs，比真实 RDMA 的基础 RTT 小。基础 RTT 会进入 BDP 窗口和 HPCC 的 T | **网卡和交换机链路一律 1 µs（定稿，2026-11-27）**，NVLink 仍为 25 ns；同 leaf 基础 RTT 4 µs、经过 spine 8 µs。写在 `topo/s1/gen.sh` 的 `LINK_LATENCY`，全部 S1 拓扑已重新生成（只有时延一列改变） | HPCC 论文的仿真设置（每条链路 1 µs）；HPCC 测试床实测基础 RTT 机架内 5.4 µs、跨机架 8.5 µs（25G 网卡），与之接近。公开资料中没有找到 400G 网卡小消息时延的权威数字 |
| `L2_ACK_INTERVAL`、`L2_CHUNK_SIZE` | 1、4000 | 与 HPCC 脚本相同；每个包一个 ACK（HPCC 需要逐包 INT 反馈），真实网卡会合并 ACK。记录为建模假设 | 不改 | HPCC 脚本 |
| 监控间隔 | `QLEN_MON_INTERVAL 1` 等 | 监控事件会改变仿真轨迹；所有对照组用同一套监控设置 | 每个实验在 spec 中写明，同一组对照相同 | 平台要求 |

定稿的 `configs/base.conf` 只含本表的环境参数；CC 参数（含 ECN 阈值）全部在 `configs/cc/` 中，实验用 `conf_files` 引用（运行器新增功能，见 `SimAI-exp/README.md`）。

## 5. 测试方案与验收标准

拓扑用 S1 的 128 GPU 版本（主要是 T-RO51_128g 和 T-HPN_128g，ECMP 测试用 T-ToR_128g），流量用 `FLOW_FILE` 注入（FIX-014），每项至少 5 个 SEED。

### 5.1 网络层（S2.5，与 CC 无关）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| N1 | 单流线速（定稿包长下重测 S1 的 B1、B2） | 完成时间与理论值（基础 RTT + 字节数 / 有效带宽，计入包头）相差不超过 1% |
| N2 | N 打 1 Incast，关闭 ECN（只有 PFC），同 rail 经过 1 台 ASW，N = 2…64 | 稳态时各入端口的队列与动态阈值公式 `q = B' / (2^shift + N)` 一致；PFC 暂停与恢复成对出现；**无丢包**（日志无 `Drop`）；总完成时间 = 单流时间 + (N − 1) × 一条流在出口上的串行化时间（出口跑满） |
| N3 | ECN 标记曲线（4.1 节的 DCQCN 阈值） | 一个瓶颈出口、队列维持在 KMIN–KMAX 之间时，标记比例与 RED 曲线一致 |
| N4 | 置换流量的 ECMP 冲突（T-ToR_128g，k 条等大的流经过 m 条等价上行） | 每条上行承载的流数、最大负载和完成时间的分布与 balls-into-bins 模型一致（多 SEED 汇总后做拟合优度检验）；完成时间 = 单流时间 + (最大负载 − 1) × 串行化时间 |

### 5.2 基线行为（S2.6，3 种 CC，参数固定）

目的是确认 SimAI 移植后的实现没有引入错误（FIX-002 就是移植中引入的 INT 写入错误），**不根据结果调参数**。行为异常时查实现，不改参数。

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| C1 | 单流线速 | DCQCN、TIMELY 达到线速；HPCC 稳定在 η × 线速；无多余降速 |
| C2 | 两流公平与收敛：A 先发，B 中途加入，之后 A 结束 | 记录两流速率能否收敛到各自一半（Jain 指数）、收敛时间、A 结束后 B 恢复到线速的时间 |
| C3 | N 打 1 Incast，打开 CC | 记录队列峰值、稳态队列、PFC 暂停次数、完成时间；与 5.1 节 N2 的纯 PFC 结果对比；HPCC 的 INT 队列长度与交换机实际队列一致（检查 `INT_MULTI` 无回绕） |
| C4 | 典型行为（机制） | HPCC 稳态队列不超过 1 个 BDP、利用率在 η ± 0.03；DCQCN 由 CNP 降速、平均队列低于 KMAX（PFC 暂停只记录）；TIMELY 在 RTT 超过 T_low 之前不降速。不一致时如实记录并查原因（先查实现是否与 HPCC 原版一致） |

### 5.3 稳定性与回归（S2.7）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| R1 | 512 GPU 满载置换，3 种 CC × 5 个 SEED | 全部完成，无卡死、无丢包；资源在内存上限内 |
| R2 | 多线程确定性 | 同 SEED、1 线程与 8 线程输出相同 |
| R3 | S1 回归 | 定稿配置下 `tests/s1/s1.py` 全部通过 |
| R4 | 确定性参考 | 用定稿配置重新生成 `determinism.py` 的参考哈希，供 S3 之后的修改对比 |

## 6. 待决定

| 事项 | 说明 |
| --- | --- |
| 何时切换 release 编译 | **已决定**：S2.1 切换（FIX-016），release 与 debug 输出逐字节相同 |
| 交换机缓存是否按交换机区分（P2）、网卡处理时延是否建模（P5） | **已决定**：缓存按端口速率折算 3.125 MB/Tbps（FIX-017）；网卡时延不单独建模，所有网卡、交换机链路 1 µs（2026-11-27 定稿） |
| 串行化时间截断怎么修（P6） | **已决定**（用户，2026-11-26）：累积不足 1 ns 的部分（FIX-018） |
| TIMELY 的 T_low/MinRtt、DCQCN 的定时器是否随速率缩放 | **不缩放**（CLAUDE.md 规则 7：取 `run.py` 原值、不调参）。代价是 TIMELY 在 400G 下利用率低（7.6 节），写论文时说明 |

## 7. 交付物与结果

交付物：

- `docs/s2-network.md`（本文件）：审查表、测试结果。
- `SimAI-exp/configs/base.conf`（环境参数）定稿；DCQCN、TIMELY、HPCC 各一份参数（注释写明对应 `run.py` 的哪一行和代入的 `bw`），供实验 spec 引用。运行器现在只支持一个 conf 模板加 spec 内覆盖，引用方式在 S2.7 确定（需要时扩展运行器并补回归测试）。
- `SimAI-exp/tests/s2/`：微基准测试脚本，与 `tests/s1/` 共用公共模块。
- 平台修改的 FIX 条目（预计 P1，视审查结果还有 P2）。

### 7.1 S2.1 release 编译（完成，2026-11-25）

编译方式改为 `-d release --enable-asserts --enable-mtp`（`-O3`，保留 `NS_ASSERT`），登记为 FIX-016。同一份源码的 debug 与 release 两个二进制并存于同一编译目录时对比：

| 测试 | debug | release | 输出 |
| --- | --- | --- | --- |
| `determinism.py`（P0 拓扑，5 种 CC × 1/8 线程） | 162.7 s | 26.5 s | 内容哈希逐一相同 |
| T-RO51_128g 置换流量（128 条 × 32 MiB），DCQCN / HPCC，1 线程 | 22.0 / 24.0 s | 3.7 / 4.5 s | 哈希相同（1、8 线程也相同） |
| T-RO51_128g 15 打 1 Incast（每条 8 MiB），1 线程 | 2.3–2.4 s | 0.5 s | 哈希相同 |

结论：release 快 5–6 倍，输出逐字节相同。上游 SimAI 在 `356c990` 中从 `optimized` 改回 debug，没有说明原因；本平台实测没有差异。

### 7.2 S2.2 参数（完成，2026-11-25）

- 基线参数：4.1 节，文件 `configs/cc/{dcqcn,timely,hpcc}.conf` 与 `*-nic200g.conf`。
- 环境参数：4.3 节，`configs/base.conf`（包长 4096、`BUFFER_MB_PER_TBPS 3.125`）和 `topo/s1/gen.sh`（链路 1 µs）。缓存和链路时延 2026-11-27 按推荐定稿（用户授权自主决定）；有更可靠的数据时改这两处并重跑 S2 测试。
- 运行器新增 `conf_files`；同一批次中模板或参数文件内容改变时拒绝追加（运行器回归 137/137 通过）。

### 7.3 S2.3 平台修改（完成，2026-11-25）

| 编号 | 内容 | 验证 |
| --- | --- | --- |
| FIX-015 | PFC 动态阈值按网卡速率（交换机）和 NVLink 速率（NVSwitch）调整 | P0 拓扑 5 种 CC 与修改前相同；128 GPU 基准 8 组相同；埋点确认 T-HPN 400G 端口 `shift 2`、200G 端口 `shift 3`，其余拓扑全为 3 |
| FIX-017 | `BUFFER_MB_PER_TBPS` | 不设置时 P0 拓扑 5 种 CC 与修改前相同；埋点确认缓存按端口速率之和折算 |

### 7.4 S2.5 N1：发现串行化时间截断，已修复（FIX-018，2026-11-25 至 26）

定稿配置下重跑 S1 回归（N1 = B1/B2，同时是 R3）：244 项中 216 项通过，**B2 的 28 项失败**，B1、B3–B7 全部通过。

| 路径 | 64 MiB 单流 FCT / 理论值 | 有效吞吐 | 按整纳秒截断推算 |
| --- | --- | --- | --- |
| 400G 网络路径 | 0.9884 | 399.5 Gbps（计入包头的上限约 395） | 4148 B：82.96 ns → 82 ns，4096 × 8 / 82 = 399.6 |
| NVLink 2880G | 0.9546 | 2978.7 Gbps（**超过链路速率**） | 11.52 ns → 11 ns，4096 × 8 / 11 = 2978.9 |
| 200G（T-HPN 网络路径） | 0.994，通过 | — | 165.92 ns → 165 ns，快 0.6% |

原因：ns-3 的 `DataRate::CalculateBytesTxTime` 写作 `Seconds(bytes * 8) / m_bps`，以纳秒为单位做整数除法，每个包的串行化时间向下取整。包长 9000 时只快 0.02%（S1 实测 397.6–397.7 Gbps 与此一致），所以 S1 没有发现。用户决定（2026-11-26）：累积不足 1 ns 的部分，使长期速率精确。实现为 FIX-018：端口和 QP 记录精确到飞秒的真实时间，一个包的真实开始时刻 = max（当前时刻，端口上一个包的真实结束时刻，QP 的真实可发时刻），QP 的发包间隔从同一个开始时刻算起，事件仍排在整纳秒上。第一版让端口和 QP 各自累积余数，速率相同时两边取整的相位错开，NVLink 单流慢了 2.4%（S1 回归 10 项 B2 不通过），所以改为共用开始时刻。

修复后（2026-11-26）：

| 检查 | 结果 |
| --- | --- |
| S1 回归（N1、R3） | **221/221 通过**；B2 的 FCT/理想值：NVLink、400G、200G 都是 0.9999 |
| 发包间隔（DCQCN 2 对 1 Incast，QP 速率不变的区间） | 实测 / 设定 = 0.99995、0.99951（逐包截断时应为 1.0032、1.0035） |
| 单流线速（T-RO51_128g，64 MiB，NVLink / 网卡） | DCQCN 0.9994 / 0.9970，TIMELY 0.9975 / 0.9951，HPCC 0.9894 / 0.9369（HPCC 按设计把利用率控制在 η = 95%） |
| 确定性（P0 拓扑，1 线程与 8 线程） | 三种 CC 都相同；新参考哈希 DCQCN `5f1eaf94ad9ecb6f`、TIMELY `dde6c7d61949d80d`、HPCC `90c825235f280345`（替换修复前的 `f36af5be…`、`851a446a…`、`61597358…`） |

修复前后的 P0 结束时间：DCQCN 1955288 → 1970554 ns（+0.8%），TIMELY 1963803 → 1966404 ns（+0.1%），HPCC 2423954 → 2488435 ns（+2.7%）。链路不再超速，结束时间都变长。S2.5 的其余测试（`tests/s2/net.py`，N2–N4）接着运行。

### 7.5 S2.5 N2–N4（完成，2026-11-26）

`python3 SimAI-exp/tests/s2/net.py <输出目录> [n2] [n3] [n4]`，约 1 分钟，28/28 通过。不开拥塞控制（`CC_MODE 0`，只用来单独观察网络，不是基线）。

| 测试 | 结果 |
| --- | --- |
| N2 纯 PFC Incast（T-RO51_128g N = 2、8、15；T-RO51_512g N = 32、63） | 全部跑完、无丢包；每个发送端都被暂停过，暂停与恢复成对出现。稳态出口队列与 `N × (B'/(8+N) + 保留)` 相比：+0.0%、+2.8%、+5.3%、+1.8%、+4.4%；偏高的部分是暂停帧在途期间多进来的包，入端口越多越明显，都在 headroom 上限内。完成时间 / 模型 = 1.0000–1.0004 |
| N3 ECN 标记（调缓存使队列稳定在约 2.5、4、5.5 MB） | 标记比例 0.0341、0.0909、0.1426，RED 曲线给出 0.0351、0.0915、0.1451 |
| N4 ECMP 冲突（T-ToR_128g，16 条流经 16 条上行，100 个 SEED） | 最大负载分布与 balls-into-bins 的精确分布一致（观测 [19, 59, 22]，期望 [19.5, 57.4, 23.1]，卡方 p = 0.946；均值 3.06，理论 3.08）；完成时间 / 模型 = 1.0000–1.0008 |

第一次运行有 3 项失败，都是测试本身写错，已改，平台没问题：

- N2 的稳态窗口取到“最早完成时间的 90%”，落进了发送结束后的排空阶段（2 对 1 时排空约 0.15 ms，占总时间的 22%），均值被拉低。改为在发送结束前（完成时间减去排空时间）取窗口；稳态部分本来就与理论一致（2 对 1：7.41 MB 对 7.41 MB）。
- N2、N4 的完成时间模型原来是 `最大负载 × 单流时间`，把基础 RTT 多算了“最大负载 − 1”次；改为 `单流时间 + (最大负载 − 1) × 串行化时间`，串行化时间用端口实测的字节数计算。

### 7.6 S2.6 基线行为 C1–C4（完成，2026-11-27）

`python3 SimAI-exp/tests/s2/cc.py <输出目录>`，约 30 秒，35/35 通过。三种 CC 都用 `configs/cc/` 的参数，不调。

**实现与 HPCC 原版一致。** `python3 SimAI-exp/tests/s2/upstream_diff.py <HPCC 原版文件目录>` 逐函数比较（去掉注释和空白）`rdma-hw.cc` 中 DCQCN/HPCC/TIMELY 的全部函数、`switch-mmu.cc` 和 `switch-node.cc` 的全部函数、`RdmaHw` 的属性默认值、前端传给 `RdmaHw` 的属性（`third.cc` 对 `common.h`）。算法函数（`*Mlx`、`*Hp`、`*Timely`）除序号由 32 位改为 64 位外完全相同；其余差异都是已登记的修改：NVLS 路由、监控输出（FIX-006/007/008）、INT 偏移（FIX-002）、随机数（FIX-010）、删除 `m_bytes`（FIX-012）、精确串行化时间（FIX-018）。属性默认值相同，前端传入的属性相同（SimAI 多 `GPUsPerServer`、`TotalPauseTimes`）。原版文件取自 GitHub `alibaba-edu/High-Precision-Congestion-Control` master。

| 测试 | DCQCN | TIMELY | HPCC |
| --- | --- | --- | --- |
| C1 单流（400G / 200G 网卡） | FCT/理想 0.9999，线速，无 CNP | FCT/理想 1.0019，线速（0.19% 来自第 8 列的“理想”不计 TIMELY 每包 8 B 的时间戳头：8 / 4148；2026-12-18 核对） | 发送速率 0.9497 / 0.9496 × 线速（η = 0.95） |
| C2 两流（A 先发，B 在 200 µs 加入，A 先结束） | 380 µs 收敛，Jain 1.000，两流合计 0.85 × 线速；A 结束后 B 在剩余时间内未回到 0.9 × 线速 | 10 µs 收敛，Jain 1.000，合计 0.77；B 626 µs 回到 0.9 × 线速 | 20 µs 收敛，Jain 1.000，合计 0.93；B 30 µs 回到 0.9 × η × 线速 |
| C3 2/8/15 打 1：平均队列 | 249 KB / 1.9 MB / 2.1 MB | 129 KB / 1.2 MB / 1.7 MB | 1 / 4 / 6 KB |
| C3：峰值队列（纯 PFC 稳态 7.4 / 18.5 / 24.2 MB） | 3.0 / 8.2 / 20.9 MB | 6.6 / 19.3 / 25.7 MB | 0.4 / 2.4 / 4.7 MB |
| C3：PFC 暂停次数 | 0 / 0 / 39 | 0 / 115 / 28 | 0 / 0 / 0 |
| C3：出口利用率 | 0.66 / 0.76 / 0.80 | 0.45 / 0.75 / 0.76 | 0.95 / 0.95 / 0.95 |
| C4 机制 | CNP 降速、平均队列 < KMAX（6.4 MB） | 降速前的队列 6.6 / 19.3 / 25.2 MB，都高于 (T_low − 基础 RTT) × 线速 ≈ 2.25 MB | 平均队列 ≤ 1 BDP（416 KB），利用率 0.950–0.951 |

C3 中 HPCC 的 INT 队列长度不会回绕：单个出口最大可能队列（其余端口都在动态阈值暂停，加保留和 headroom）400G 拓扑 151.5 MiB < `INT_MULTI 16` 可表示的 160 MiB；200G 拓扑 79.0 MiB < `INT_MULTI 8` 可表示的 80 MiB。

**DCQCN、TIMELY 表现差的原因都在算法和 `run.py` 参数，不是移植错误：**

- DCQCN 15 打 1：开始时速率每 4 µs 降一次，几十微秒内降到 `MIN_RATE` 1 Gbps；约 300 µs 后（`RP_TIMER`）快速恢复 `rate = (rate + target)/2`，而 `CLAMP_TARGET_RATE 0` 使目标速率一直是 400G，15 条流同时从 1G 跳到 200G，约 3 Tbps 涌入 400G 出口，队列冲到 20.9 MB 触发 PFC（暂停都在 664–754 µs），之后再次降到 1G。两流时 B 恢复慢是因为加速步长小（`RATE_AI` 80 Mb/s、`RATE_HAI` 800 Mb/s）。
- TIMELY：降速公式 `rate × (1 − β × 梯度)`（β = 0.8，梯度 = RTT 差 / `MinRtt` 20 µs，结果小于 0 时取 0）与 TIMELY 论文相同。`T_low` 50 µs、`MinRtt` 20 µs 是 HPCC 仿真器的默认值（`run.py` 不设置），远大于本平台约 5 µs 的基础 RTT：RTT 超过 50 µs 时，一个 RTT 内的 RTT 增量就有几十微秒，梯度大于 1.25，速率一步降到 `MIN_RATE`，之后按 `RATE_AI`/`RATE_HAI` 慢慢加回，短时间的多打一利用率只有 0.45–0.76。TIMELY 每个 RTT 才更新一次，降速前队列已超过 T_low 对应值数倍（2 打 1 约 2.9 倍，8 打 1 约 8.6 倍，15 打 1 先到 PFC）。
- 这些参数按 CLAUDE.md 规则 7 不改。写论文时要说明：TIMELY 的时延阈值和 DCQCN 的定时器是 HPCC 原文的设置，没有随链路速率缩放。

第一次运行的 6 项失败都是测试写错，已改：INT 回绕上界原来用整台交换机的缓存（160 MiB，恰好等于可表示范围），改为单个出口最大可能队列；C4 原来按我预估的数值判定（DCQCN 不触发 PFC、TIMELY 队列约等于 T_low × 线速），改为按机制判定。

### 7.7 S2.7 定稿与回归（完成，2026-11-27）

配置定稿：`configs/base.conf`（包长 4096、`BUFFER_MB_PER_TBPS 3.125`）、`topo/s1/gen.sh`（链路 1 µs）、`configs/cc/`（三种基线）。最终二进制含 FIX-015 至 FIX-018。

| 编号 | 命令 | 结果 |
| --- | --- | --- |
| R1 | `tests/s2/stress.py <输出目录> r1`：4 个 512 GPU 拓扑（T-RO51、T-HPN、T-RO25、T-ToR）× 3 种 CC × SEED 1–5，服务器间满载置换，每 GPU 16 MiB | **60 次全部跑完，无卡死、无丢包**；内存峰值 629–753 MB（上限 6 GB）；每次约 47 秒（3 个并行，各 8 线程）。完成时间 / 单流时间：HPCC 2.5–6.5，DCQCN 3.0–8.1，TIMELY 3.4–7.7；PFC 暂停：HPCC 全部 0，DCQCN 0–7085，TIMELY 0–5885（T-HPN 暂停最少，原因未单独分析） |
| R2 | `stress.py <输出目录> r2`：T-RO51_512g SEED 1，1 线程重跑 | 三种 CC 与 8 线程的内容哈希完全相同；1 线程约 40 秒（并行 3 个时多线程没有加速，见下） |
| R3 | `tests/s1/s1.py` | 221/221 |
| R4 | `tests/regress/determinism.py --compare SimAI-exp/tests/regress/determinism-ref.txt` | 三种 CC 与参考哈希相同，1 与 8 线程相同 |
| — | `tests/runner/test_runner.py` | 137/137 |

另记：512 GPU 置换在 3 个仿真并行时，1 线程（约 40 秒）比 8 线程（约 48 秒）还快，说明这种规模下 MTP 多线程收益有限（G7 速度问题，S3 之后按需要再评估）。

### 7.8 补记：HPCC 在多跳路径上的利用率（2026-11-28，S3.6 发现）

S3.6 的推理测试中，只有 KV 流、互不重叠时，HPCC 的跨 rail 传输减速比 1.058–1.114（DCQCN 0.997–1.000），而 C1 单流测得约 1.064（0.94 × 线速）。二分定位到：**只要路径上某一跳此前走过其他流量（哪怕 1 个包），HPCC 就稳定在更低的速率。**

机制：INT 中每跳的累计发送字节以 128 B × `INT_MULTI` 为单位截断（400G 时 `INT_MULTI 16`，即 2 KiB），相邻两个 INT 样本之间隔一个约 4148 B 的包，读数在 2 和 3 个单位之间跳动。`MULTI_RATE 0`（HPCC 论文的设置）时，网卡对每个 ACK 取各跳瞬时利用率的**最大值**再平滑。全新网络上各跳计数器同步，读数一起跳，取最大没有偏差；任何一跳的计数器错开后，“某一跳读 3”的概率变大，最大值系统性偏高，速率降到约 0.90–0.92 × 线速。代码与 HPCC 原版逐函数相同（7.6 节 `upstream_diff.py`），`INT_MULTI` 按 `run.py` 的公式（Bw/25）取，所以这是 HPCC 基线在 400G 下的固有行为，按规则 7 不改。

复现：`python3 SimAI-exp/tests/s2/hpcc_int_sync.py <输出目录>`（约 20 秒，3/3）：T-RO51_128g 上 74 MB 跨 rail 流单独运行 1.0634；之前有一个包经过它的一跳时 1.0888；DCQCN 两种情况都是 1.000。

影响：C1、C4 中“HPCC 利用率 η ± 0.03”是在全新网络上测的；真实实验中网络里一直有流量，HPCC 的单流利用率约 0.90，写论文时要按这个数说明 HPCC 的效率，不要引用 0.95。
