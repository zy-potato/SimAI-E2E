# 实验拓扑、场景与平台路线图

> 用途：确定实验用什么拓扑、什么负载、复现哪个问题，以及把仿真平台修到能跑全部课题实验的路线。
> 依据：真实 AI 集群的公开设计（第 2 节，均核对过一手资料）和课题三项研究内容（拥塞控制、多路径、多流调度）。开题报告的拓扑与负载设置只作参考，不作约束。
> 配套文档：[research-plan.md](research-plan.md)（阶段计划）、[simai-fixes.md](simai-fixes.md)（平台修复与已知问题）。

## 1. 原则

1. **拓扑按真实集群的设计来，并写明对应的是哪一类真实网络。** 不追求“某个 GPU 数”，也不以“512 卡单 Ring”为目标（那只是平台压力测试）。
2. **每个问题只在它真实会出现的拓扑和放置方式下研究**：拓扑既要符合真实训推集群，又要让问题真实出现，再用算法解决它。
3. **先用简单流量把网络和基线验证清楚，再上真实负载。** 平台问题和负载问题分开排查。
4. 同一组对照实验的拓扑、负载、监控设置、SEED 集合必须相同（运行器会检查）。

## 2. 调研：真实集群里，128～512 GPU 的流量会不会遇到 ECMP

结论：**取决于网络架构、作业放置和流量类型，不取决于 GPU 数本身。** 三类有代表性的真实架构：

| 架构 | 代表 | 结构（一手资料） | 128～512 GPU 作业的 ECMP 情况 |
| --- | --- | --- | --- |
| **A. rail-optimized，64 口 400G 交换机** | NVIDIA DGX SuperPOD H100 参考架构 | 每个 SU 32 台服务器（256 GPU），8 台 leaf（每 rail 1 台），QM9700 64 口 NDR 400G；“同 SU 内同 rail 一跳可达”；“Traffic between nodes, or between rails, traverses the spine layer”；2 个 SU = 16 leaf + 8 spine | 256 GPU 以内、同 rail 的流量不经过 spine；**512 GPU = 2 个 SU**，跨 SU 和跨 rail 的流量经过 spine，存在多路径 |
| **B. rail-optimized，51.2T 交换机** | 阿里 HPN（SIGCOMM'24）；Spectrum-X SN5600 | HPN：一个 segment 1024 个 GPU（另有 64 个备份），基于 51.2T 芯片；约 96.3% 的生产训练作业不到 1K GPU，“can be put in one segment, achieving the utmost network performance”；双 ToR，网卡两个端口分别接两台 ToR、同时工作（active-active，Linux bond 模式 4 做负载分担）；segment 之间、Pod 之间的多层哈希造成 hash polarization | 一个 segment 能放下整个作业，**同 rail 流量没有 ECMP**。剩下的路径选择：双 ToR 网卡端口的哈希（2 选 1）、跨 rail 流量、跨 segment 的作业 |
| **C. 每个机架一台 ToR，非 rail-optimized** | Meta AI Zone（SIGCOMM'24） | 每台 RTSW 接一个机架的 2 台主机，RTSW→CTSW 两层 Clos；跨 AI Zone 经 ATSW，有超额订阅并用 ECMP | **任何跨机架流量都有 ECMP**。Meta 实测：128 GPU 生产作业流量熵低；16 条链路上 1,000 条流的 MMR 平均超过 1.2；路径固定（path pinning）在作业不完整占用机架时性能下降超过 30%；QP 扩展（每连接 16 个 QP）加增强 ECMP 使 AllReduce 最多提升 40%；最后把 RTSW 上行扩到 1:2 欠订阅才缓解 |

补充两点：

- **作业放置**：多作业集群里，作业经常不能占满连续的机架或 segment（Meta 的“fragmented job placement”），本来在 segment 内的流量会被迫经过上一层。
- **交换机侧方案**：Spectrum-X 交换机做逐包喷洒（adaptive routing），由 BlueField-3 网卡在主机内存中恢复顺序；InfiniBand 也有自适应路由。普通 RoCE 交换机（Meta、阿里的部署）仍用 ECMP。

**对课题的含义**：

- **RC2 的实验原则（用户决定，2026-11-25）**：只在“符合真实训推环境、并且会产生 ECMP 冲突”的拓扑和流量上做实验，用 RC2 解决这个冲突；不专门做“没有冲突的拓扑上 RC2 无收益”的适用边界实验。
- 选用的拓扑与流量（都已在 S1 中核对过等价路径数）：
  - **T-ToR**（主拓扑）：Meta 式每机架一台 ToR，任何跨机架流量都有 16 路 ECMP，128～512 GPU 都会冲突；训练的 DP/PP 大流天然跨机架。
  - **T-RO25**：DGX SuperPOD 式，512 GPU 为 2 个 SU，跨 SU 的流量有 32 路 ECMP。
  - **T-HPN**：阿里 HPN 式双 ToR，网卡两个端口按哈希选出口（2 选 1），跨 rail 流量再经 spine。
  - **跨 rail 流量**（T-RO51 上 16～64 路 ECMP）：真实训练栈通常会避开——NCCL 默认开启 PXN（先经 NVLink 转到同 rail 的 GPU 再发出），DeepEP 常规模式也先经 NVLink 转发；所以只在 PXN 关闭，或 DeepEP 低时延模式（推理 Decode 的 All-to-All 直接发往目标 GPU）时出现。T-RO51 上的 RC2 实验只用这类流量，并在论文中写明条件。
- RC2 定位为“**不依赖交换机支持、发送端自己解决 ECMP 冲突**”的方案，主要对照普通 ECMP 和 QP 扩展（Meta 的做法）；参考上界先用无冲突的单一路径结果和“理想 sport 分配”（发送端按全局流量最优分配 sport，只改发送端）；交换机侧逐包喷洒（G10，需要网卡乱序接收）为可选项，RC2 第一版之后视结果决定（2026-12-04）。
- RC1（同步 Incast）和 RC3（大小流冲突）发生在 ToR 出口和网卡上，在三类架构中都会出现，B 类拓扑是它们最干净的场景。

## 3. 拓扑

### 3.1 拓扑集合（参数都已用生成器生成并核对结构）

| 编号 | 对应真实架构 | 512 GPU 的生成参数 | 512 GPU 时的结构 | 主要用途 |
| --- | --- | --- | --- | --- |
| **T-RO51** | B：Spectrum-X / HPN 式单 segment | `-topo Spectrum-X -g 512 -bw 400Gbps -gt H100` | 8 台 ASW（每 rail 1 台，下行 64、上行 64），64 台 PSW；同 rail 流量只过 1 台 ASW | RC1、RC3、推理、训推混合的主结果；RC2 只用跨 rail 流量 |
| **T-HPN** | B：HPN 双 ToR | `-topo AlibabaHPN -g 512 -gt H100` | 每张网卡 2×200G 接 2 台 ASW；16 台 ASW，120 台 PSW | RC2：网卡端口哈希；验证 RC1/RC3 不依赖单 ToR |
| **T-RO25** | A：DGX SuperPOD 式 32 台服务器一个 SU | `-topo Spectrum-X -g 512 -bw 400Gbps -gt H100 -npa 32 -psn 32` | 2 个 SU，16 台 ASW（下行 32、上行 32，1:1），32 台 PSW；跨 SU 有 32 条等价路径 | RC2 主拓扑之一（512 GPU）；256 GPU 时只有 1 个 SU，需配合不连续放置 |
| **T-ToR** | C：Meta 式每机架一台 ToR | `-topo DCN+ -g 512 -gt H100 -bw 400Gbps -npa 16 -psn 16 -app 32` | 32 台 ToR（每台 2 台服务器、16 张网卡，上行 16，1:1），16 台 spine；任何跨机架流量 16 路 ECMP | RC2 主拓扑（128～512 GPU 都有 ECMP）；RC1 的跨机架 Incast |
| T-P0 | — | 现有 16 GPU、9 台交换机 | — | 冒烟与回归测试，不出论文结果 |

- 128、256 GPU 版本按同样的“每台交换机的下行数”生成（T-RO25 保持 `-npa 32`，T-ToR 保持 `-npa 16`），等价路径数随规模变化，比较不同规模时要注明。
- 默认上下行 1:1；超额订阅（如 Meta 跨 Zone、HPN 核心层 15:1）作为敏感性实验，用 `-psn`、`-apbw` 调整。
- 拓扑文件放 `SimAI-exp/topo/`，旁边写生成命令，不手改。

### 3.2 作业放置

| 放置 | 含义 | 用途 |
| --- | --- | --- |
| 连续 | 作业的 rank 顺序占满服务器（当前 SimAI 的唯一方式：rank i 就是拓扑中的 GPU i） | 默认 |
| 不连续 | 作业分散在多个机架、SU（模拟多作业集群的碎片化） | RC2 在 T-RO25、T-RO51 上出现跨层流量的现实来源；需要 G9 |

## 4. 场景

### 4.1 训练

| 编号 | 场景 | 并行方式（512 GPU 示例） | 主要通信 | 验证的问题 |
| --- | --- | --- | --- | --- |
| **TR-D** | 稠密大模型（LLaMA-70B 类，Megatron） | TP=8（机内）、PP=4、DP=16 | TP AllReduce（NVLink）；DP ReduceScatter/AllGather（跨机，少量 MB 级大流，每轮五元组不变）；PP 收发 | 问题二（T-ToR、T-RO25）；同步启动（RC1） |
| **TR-M** | MoE（Qwen3-MoE / DeepSeek 类） | EP 跨机（16～64）、TP=1～8、DP | EP All-to-All（多条中等流，跨 rail）；热点专家形成 Incast | 问题一（同步 Incast → PFC）；问题二（跨 rail 流量） |
| TR-μ | 微基准 | — | N 打 1 Incast；置换流量（每台发给另一台）；k 条大流共享 m 条路径（balls-into-bins 对照）；Ring AllReduce | 平台与基线验证、机制分析、参数扫描 |

负载来源（S3 定稿，见 [s3-workload.md](s3-workload.md)）：自写生成器 `SimAI-exp/workloads/generators/train_workload.py` 按公开模型结构与 Megatron/DeepEP 的通信方式直接写出 SimAI 负载（AICB 不开 aiob 时有多处不符，只作对照）；计算时间按 FLOPs × H100 峰值 × 公开 MFU。TR-D 定为 Llama 3 70B、TP 8 × DP（ns-3 路径不仿真 PP）；TR-M 定为 DeepSeek-V3 的 MoE 层在 128 GPU 上（其训练的一个 PP stage），All-to-All 按 DeepEP。只仿真最后一个微批（窗口），层数可调，每层通信量与完整模型相同。

### 4.2 推理（PD 分离）

| 编号 | 部署（参照 DeepSeek-V3：Prefill 最小单元 4 节点 32 卡，Decode 40 节点 320 卡） | 流量 |
| --- | --- | --- |
| **IN-128** | 2 个 Prefill 实例 × 32 GPU + 1 个 Decode 实例 × 64 GPU | KV Cache：Prefill→Decode，每个请求一次，按请求到达（泊松）随机产生 |
| **IN-512** | 6 个 Prefill 实例 × 32 GPU + 1 个 Decode 实例 × 320 GPU | Decode：每个解码步一次 EP All-to-All（dispatch + combine），KB 级小流，持续、时延敏感 |

- KV Cache 大小（按公开模型配置估算，BF16）：DeepSeek-V3（MLA，61 层 × 576 维）约 69 KB/token，4K token 的请求约 280 MB；Qwen3-235B-A22B（94 层、4 个 KV 头、头维 128）约 188 KB/token。
- Decode 小流：DeepSeek-V3 隐藏维 7168，top-8 专家，FP8 dispatch 每个 token 每个专家约 7 KB；每步每个 GPU 发往每个对端为 KB～数十 KB。
- 问题三的触发条件：KV Cache 大流与 Decode 小流共用网卡或交换机出口队列。PD 分离时它们在 Decode 节点的接收侧 ToR 出口和网卡上相遇；发送侧网卡共用需要训推混合共用网卡的场景。
- 指标：TTFT（含 KV 传输）、TPOT（每步通信时间）及 P99。
- AICB 的推理负载只能给 SimAI-Analytical 用（AICB README 明确说明），ns-3 包级仿真用 G1 的流级驱动：`SimAI-exp/workloads/generators/infer_flows.py` 生成依赖驱动的流文件（FIX-020），请求长度取 Azure LLM inference trace 2023，Decode 按 DeepSeek 推理系统的双微批与 DeepEP 低时延内核建模（S3.6）。

### 4.3 训推混合

| 编号 | 配置 | 干扰位置 |
| --- | --- | --- |
| **MX-sep** | 训练 : 推理 = 70:30、50:50，分用网卡（不同服务器，共用交换机） | 交换机：推理流量与训练大流哈希到同一路径、共用出口队列 |
| **MX-shared** | 同样配比，共用网卡（推理流量从训练服务器的网卡发出，如强化学习后训练中训练与 rollout 同机） | 网卡：QP 轮转，推理小流排在训练大流之后 |

### 4.4 研究内容与场景对照

三项内容按问题机理划分（发多快、走哪条路、谁先发），不按场景划分。第 3–5 章每项只做**一个主场景和一个次场景**（用户 2026-12-18 确定）；三个场景（训练、推理、训推混合）的全面覆盖由第 6 章联合评估完成。

| 研究内容 | 主场景（与三个基线完整对比，加消融、敏感性、机理分析） | 次场景（主要指标对比，证明通用） | 拓扑 | 主要指标 |
| --- | --- | --- | --- | --- |
| RC1 自适应 CC（第 3 章） | 训练：TR-M（同步 Incast）、TR-μ（N 打 1） | 推理：IN 的 P→D Incast（多个 Prefill 打一个 Decode） | T-RO51、T-ToR | CCT、队列峰值、PFC 暂停帧数；次场景用 KV 传输时间、TTFT |
| RC2 多路径（第 4 章） | 训练：TR-D、TR-M | 训推混合：MX-sep（T-ToR，推理与训练大流哈希到同一路径） | T-ToR（主）、T-RO25、T-HPN；T-RO51 只用跨 rail 流量 | 链路负载不均衡度、CCT、重传字节数 |
| RC3 多流调度（第 5 章） | 训推混合：MX-shared（S5 结论：纯推理的 TPOT 受 KV 占空比限制，问题在共用网卡时才突出，`s5-matrix.md` 第 7 节） | 推理：KV 加重（`--cache-hit 0.563`） | T-RO51 | 训练窗口与 CCT、Decode 小流 FCT P99、TPOT 均值与 P99；次场景另看 KV 传输时间 |
| 联合评估（第 6 章） | 训练（TR-D、TR-M）、推理（IN，含 KV 加重）、训推混合（MX-sep、MX-shared，70:30、50:50）三个场景都做，训推混合为重点 | — | T-RO51、T-ToR | 以上全部 |

第 6 章的配置：各自基线的组合、单独开启每一项（RC1 / RC2 / RC3）、三者全开、三者全开时逐一关闭。三者叠加的方式：RC2 的子流由 RC1 控速，RC3 在网卡上决定各 QP 的发送顺序。单独开启的配置同时证明每项在其主、次场景以外的场景中不劣于基线（部署后算法对所有流量生效），所以第 3–5 章不再单独做这一项。

## 5. 平台路线图：把仿真平台修到能跑全部课题实验

顺序：**拓扑定型 → 网络与拥塞控制基线验证 → 负载 → 其余全部基线 → 问题复现**。每个阶段有验收标准，通过后才进入下一阶段。

| 阶段 | 内容 | 验收标准 |
| --- | --- | --- |
| **S1 拓扑定型**（已完成，2026-11-25） | 生成 3.1 节四类拓扑的 128/256/512 版本，放入 `SimAI-exp/topo/` | 结构核对（链路数、带宽、上下行比）；路由核对（任意两 GPU 可达，各层 ECMP 扇出等于设计值）；单流跑满线速，基础 RTT 与计算值一致 |
| **S2 网络与 CC 基线**（**完成** 2026-11-27，见 [s2-network.md](s2-network.md)） | 在 TR-μ 微基准上跑通 DCQCN、TIMELY、HPCC（用户决定只用这三种，用 HPCC 仿真器的实现和 `run.py` 参数；DCTCP、HPCC-PINT 不作基线） | 单流线速；两流公平收敛；N 打 1 Incast 的队列增长与 PFC 触发与理论计算一致；置换流量下 ECMP 冲突与 balls-into-bins 模型一致；各 CC 的典型行为成立（如 HPCC 队列接近零、DCQCN 收敛）；无卡死；多 SEED 可复现 |
| **S3 负载**（完成 2026-11-30，见 [s3-workload.md](s3-workload.md)） | 训练：AICB 环境，生成 TR-D、TR-M；推理：流级驱动（G1）生成 IN；训推混合：两个作业同时运行（G3） | 每种负载的流数、字节数与理论值一致；训练迭代时间与分析值同量级；All-to-All、PP 在 ns-3 上跑通；资源估算与实测一致 |
| **S4 其余基线**（**完成** 2026-12-10，见 [s4-baselines.md](s4-baselines.md)） | RC2：ECMP、静态多 QP（QP 扩展）、持久 QP/固定 sport（G4），理想 sport 分配作参考上界（逐包喷洒 G10 可选）；RC3：网卡默认轮转、静态双优先级（G5）、框架层调度（ByteScheduler 式）、coflow 排序（Sincronia 式） | 每个基线有独立的功能测试，在 TR-μ 上行为符合其设计 |
| **S5 基线矩阵与问题复现**（完成，2026-12-14，见 [s5-matrix.md](s5-matrix.md)） | 在第 4 节的场景上把全部基线（RC1 三种 CC；RC2、RC3 基线 × 三种 CC）按 5 个 SEED 跑完并处理好，作为 RC 阶段共用的对照数据；用它复现问题一、二、三 | 三个问题的图可以一键复现；基线数据带平台版本和确定性参考哈希，进入 RC1 |

### 5.1 平台缺口

| 编号 | 缺口 | 阶段 | 现状 |
| --- | --- | --- | --- |
| G1 | 流级负载驱动：按请求轨迹生成 KV Cache、Decode All-to-All、Incast 流，并能与训练负载同时运行 | S3 | **完成**：FIX-014 注入流 + FIX-020 依赖驱动（DAG 与屏障）；`infer_flows.py`、`SimAI-runs/analysis/infer_metrics.py`（TTFT/TPOT）；流类别在生成器的 `flows.csv` 中，sport 可由文件顺序推出。优先级字段（pg）随 G5 在 S4 做 |
| G2 | 训练负载与 All-to-All 在 ns-3 上 | S3 | **完成**：自写生成器（TR-D、TR-M），TP=1 的 EP 组修复（FIX-019），多路径/NVLink incast 卡死修复（FIX-022、FIX-024）；每 GPU 网络字节与理论逐字节相同 |
| G3 | 只在部分 GPU 上跑一个作业（混合配比） | S3 | **完成**：FIX-021，作业占前 all_gpus 个 GPU，其余 GPU 只承载注入流（推理） |
| G4 | 持久 QP / 每连接固定 sport；S3 发现（F11）多路径下多步流在同一条边上平分带宽 | S4（第一项） | **完成**（FIX-025）：根因是同一连接上多步并发（NcclFlowModel 不检查忙标志、“发送完成”在第一个包就报告）；每个（通信器、通道、对端）一个 QP、sport 固定、按序发送。T-ToR 单个 RS 5.13 → 3.07–3.17 倍（= 实际 ECMP 冲突） |
| G5 | FlowAttr 通道；多优先级（pg 来自流属性，网卡按优先级调度） | S4 | **完成**（FIX-029）：`PRIORITY_SCHED`、`COLL_PG`、注入流的 pg；HPCC 与严格优先级的优先级反转、网卡限速问题见 `s4-baselines.md` 第 7 节 |
| G6 | 拓扑参数集固化 | S1 | 已完成：`SimAI-exp/topo/s1/`，验证结果见 [s1-topology.md](s1-topology.md) 第 6 节 |
| G7 | 仿真时长与速度：包级仿真每次只覆盖几毫秒（16 GPU 约 2–7 ms 仿真时间耗时 15 s），推理一个解码步本身几十毫秒；需要只仿真通信窗口、缩短预置计算时间或取稳态窗口；release 编译 | S2–S3 | 部分完成：release 编译快 5–6 倍（FIX-016）；512 GPU 置换（16 MiB/GPU）约 47 秒；多线程在此规模收益有限 |
| G8 | 丢包后的超时重传 | — | 不做：无损 RoCE（PFC）下实验，误码率一律为 0 |
| G9 | rank 到 GPU 的放置映射（不连续放置） | S4 | **完成**：`tools/place_topology.py` 生成按服务器换号的拓扑视图（`topo/placed/`），仿真器不改 |
| G10 | 交换机逐包喷洒 + 网卡乱序接收（RC2 的参考上界） | S4 | 可选（用户 2026-12-04）：S4 不做；上界用单一路径结果和理想 sport 分配。RC2 第一版之后，若与上界差距大或导师/评审要求和喷洒比较，再补 |

### 5.2 资源估算（本机 15 GB，必须加内存硬上限并禁用交换）

- 内存约为 0.2 GB + 每条流 2.4 KB（FIX-012 之后实测，峰值随整个仿真发出的流总数线性增长）。
- 已实测：TP8+DP 2 层，512 GPU 24 万条流，1.0 GB，257 s。
- 一次 EP All-to-All 约 EP² 条流（EP=64 约 4 千条）；推理负载的流数由请求数和解码步数决定，跑之前先估算。

## 6. 参考资料

- NVIDIA DGX SuperPOD H100 参考架构：[架构与规模表](https://docs.nvidia.com/dgx-superpod/reference-architecture-scalable-infrastructure-h100/latest/dgx-superpod-architecture.html)、[计算网络](https://docs.nvidia.com/dgx-superpod/reference-architecture-scalable-infrastructure-h100/latest/network-fabrics.html)
- Gangidi et al., *RDMA over Ethernet for Distributed AI Training at Meta Scale*, SIGCOMM 2024：[论文](https://engineering.fb.com/wp-content/uploads/2024/08/sigcomm24-final246.pdf)、[博客](https://engineering.fb.com/2024/08/05/data-center-engineering/roce-network-distributed-ai-training-at-scale/)
- Qian et al., *Alibaba HPN: A Data Center Network for Large Language Model Training*, SIGCOMM 2024：[论文](https://ennanzhai.github.io/pub/sigcomm24-hpn.pdf)
- NVIDIA，[Spectrum-X 与 SuperNIC（逐包喷洒与乱序恢复）](https://developer.nvidia.com/blog/powering-next-generation-ai-networking-with-nvidia-supernics/)
