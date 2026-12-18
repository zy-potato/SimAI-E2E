# 研究计划：基于发送端控制的AI训推场景RDMA网络传输优化

> 依据：[开题报告（2026-10-27，权威版本）](王志勇-开题报告-1027.pdf)、[答辩PPT（2026-10-26）](王志勇-答辩PPT-1026.pptx)，以及对 SimAI 源码的阅读和实测（2026-10-30）。
> 本文是活文档：研究推进中有调整就直接改这里，用 git 记录变化。

---

## 0. 研究内容凝练

### 0.1 一句话

在**不改动交换网络**的前提下，于**发送端网卡传输层**，结合两类信息：一是集合通信层在发送前即可获知的**流属性先验**（消息大小、Incast 规模 N、所属集合通信、流量类别、时延要求、迭代周期），二是**运行时反馈**（ECN、RTT、各子流拥塞信号）。用这两类信息协同决定每条流的**发送速率（拥塞控制）**、**传输路径（多路径）**与**发送顺序（多流调度）**，以缩短训练 CCT、降低推理 TTFT/TPOT 尾时延，并减少训推相互干扰。

### 0.2 问题 → 研究内容 → 验证

| | 问题（前期已复现） | 研究内容 | 核心机制 | 基线 | 指标 | 主要场景（主/次，见 `scenario-plan.md` 4.4 节） |
| --- | --- | --- | --- | --- | --- | --- |
| 一 | 同步启动触发链路拥塞：反馈滞后 ≥1 RTT，队列先堆满、触发 PFC | **自适应拥塞控制** | 先验定起点（≈C_recv/N）→ RTT+ECN 预测排队时延闭环调速 → 训/推分参数 → 先验一致性校验与回退 → 按“通信对+阶段号”保存状态、跨迭代热启动 | DCQCN、TIMELY、HPCC | CCT、队列峰值、PFC 暂停帧数、TTFT | 训练同步 Incast（主）；推理 P→D Incast（次） |
| 二 | ECMP 冲突：少量大流哈希到同一路径，五元组每轮不变，冲突逐轮重复 | **多 QP 子流多路径** | 大流按偏移拆成 k 个 QP 子流（不同 UDP sport）→ ECMP 分散 → 慢子流换 sport，无冲突映射跨迭代复用 → 按子流 ECN/RTT 把后续数据分给轻载子流（子流内有序，兼容 go-back-N） | ECMP、多 QP 静态分配 | 链路负载不均衡度、CCT、重传字节（可补 goodput） | 训练少量大流（主）；训推混合分用网卡 MX-sep（次） |
| 三 | 大小流冲突：解码小流排在 KV Cache 大流之后，TPOT 上升 | **训推优先级多流调度** | 按类别/关键路径/所属集合通信/时延要求打标签 → 映射到高/中/低 3 级队列 → 网卡按优先级发送，同一集合通信内协调使其同时完成 → 接近 SLO 时提级，低优先级按等待时间老化 | 网卡 RR、静态双优先级、框架层调度、coflow 排序 | TTFT、TPOT 及 P99、CCT | 训推混合共用网卡 MX-shared（主）；推理 KV 加重（次） |
| 综合 | — | **联合评估** | 三者叠加：内容二的子流由内容一控速，内容三的调度叠加其上 | 各自基线组合 | CCT、TTFT、TPOT(P99)、链路利用率 | 训练、推理、训推混合三个场景，训推混合（70:30、50:50；分用/共用网卡）为重点 |

**三个拟解决的关键问题**（开题报告新增，PPT 中没有，论文各章的“设计难点”就是它们）：

1. 先验与反馈的融合：先验可能不准或已过期，要求先验准时增益明显、失效时不劣于纯反馈。
2. 仅凭主机侧反馈判断路径负载并做有序分配：避免“降速→误判轻载→回迁→再拥塞”的振荡；受 QP 资源限制；子流内要保序。
3. 多维流属性映射到有限优先级队列：无损优先级少；严格优先级会饿死低优先级流；高优先级流量过大也会触发 PFC。

### 0.3 开题报告与答辩 PPT 的出入（以开题报告为准）

| 项 | 答辩PPT（1026） | 开题报告（1027） | 处理 |
| --- | --- | --- | --- |
| 拟解决的关键问题 | 无 | 新增 1.3 节，共三项 | 作为各章难点 |
| 研究方法 | 无 | 文献、理论建模（balls-into-bins、首 RTT 队列增长、队头阻塞）、仿真、对比+消融 | 理论建模要落到每章 |
| 内容二指标 | 含 goodput | 不均衡度、CCT、重传字节 | 以报告为准，goodput 作辅助 |
| 创新点三高优先级 | 推理小流 | 推理解码小流**与关键路径通信** | 以报告为准，需定义“关键路径” |
| 推理负载来源 | 注明“AICB 推理负载仅支持解析模式” | 由新增“流级负载驱动”在 ns-3 中生成，计算时间用预置值 | 必须自建流级负载驱动 |
| 研究对象 | 端到端传输时延 | 明确为同一数据中心内**跨服务器** RDMA（PCIe→NIC→Clos→NIC→GPU） | 指标聚焦 scale-out，NVLink 流量排除在统计外 |
| 三者协同 | 未展开 | 写明：子流由内容一控速，内容三叠加其上，算法均在网卡传输层 | 代码架构按此分层 |
| 章节映射 | 第1、2章平台与问题；3/4/5章三项内容；6章联合；7章总结 | 同阶段划分 | 沿用 PPT 的章节映射 |

### 0.4 前期工作的处理口径

- **前期工作二（三类问题复现）**：代码和实验脚本不在本项目树中，不再追回。P0 在新流水线上按统一的拓扑、负载和指标口径**重新复现**，第 2 章的数据以新结果为准，保证每张图都能追溯到 `SimAI-runs/` 中的一次运行。
- **前期工作三（CC-pre 移植）**：不再沿用。内容一与内容二、三的口径一致：从问题机理（首 RTT 队列增长模型）出发重新设计算法，以平台已有算法为基线（DCQCN、TIMELY、HPCC，必要时加 DCTCP），在 SimAI 中新增一个 `CC_MODE` 实现。

---

## 1. 熟知平台：架构、组成、运行逻辑

### 1.1 四层架构与职责

| 层 | 组件 | 位置 | 你需要关心的 |
| --- | --- | --- | --- |
| 负载层 | AICB | `SimAI/aicb` | 训练负载生成（Megatron/DeepSpeed/DeepSeek/Qwen3-MoE）；推理负载只支持 analytical 模式 |
| 集合通信层 | SimCCL（mock NCCL） | `SimAI/SimCCL/src/mock/v2.30`（编译时复制进 ns-3） | 把集合通信拆成点对点流和 chunk，并生成 `flowTag` 与流间依赖 |
| 系统层 | astra-sim-alibabacloud | `SimAI/astra-sim-alibabacloud/astra-sim` | 按层、并行组、依赖编排计算与通信；输出 EndToEnd |
| 网络层 | ns-3-alibabacloud | `SimAI/ns-3-alibabacloud/simulation/src/point-to-point/model` | RDMA 网卡（QP、CC、go-back-N）、交换机（PFC/ECN/ECMP/INT）、NVSwitch。**三种算法的实现位置** |
| 胶水层 | ns3 前端 | `SimAI/astra-sim-alibabacloud/astra-sim/network_frontend/ns3/{AstraSimNetwork.cc,entry.h,common.h}` | 配置解析、组网、路由、流→QP 映射、完成回调 |

### 1.2 一条流的生命周期（运行逻辑主线）

```text
workload.txt ─► Workload::fire（各 GPU 一个 Sys）
   └─ 层的 fwd/ig/wg 计算 → 产生集合通信
       └─ SimCCL：集合通信 → 若干 flow（ncclFlowTag：channel/chunk/algorithm/protocol/prev_flow_ids…）
           └─ ASTRASimNetwork::sim_send ─► entry.h SendFlow
               ├─ sport = portNumber[src][dst]++（从 10000 起，每条流递增）
               ├─ 延迟 send_lat 后启动 RdmaClient（pg=3 写死）
               └─ RdmaHw::AddQueuePair → GetNicIdxOfQp 选出口 → QbbNetDevice
                   └─ RdmaEgressQueue::GetNextQindex：ACK 队列优先，数据 QP 间轮询，受 m_rate/窗口约束
                       └─ SwitchNode：EcmpHash(sip,dip,sport,dport) 选端口；MMU 判 PFC；出队打 ECN / 插 INT
                           └─ 接收端 ACK/NACK/CNP → RdmaHw::ReceiveAck/ReceiveCnp → 按 CC_MODE 调速
   QP 完成 → qp_finish（写 fct）→ notify_receiver → astra-sim 触发依赖它的下一条 flow
   全部层完成 → ncclFlowModel_EndToEnd.csv
```

### 1.3 与三项研究内容直接相关的平台事实（已核实）

| 事实 | 位置 | 对研究的影响 |
| --- | --- | --- |
| 一条 flow 对应一个 QP（`_QPS_PER_CONNECTION_=1`），**sport 每条流递增** | entry.h `SendFlow` | **默认行为不是“五元组每轮不变”**：每个新 flow 都会重新哈希。内容二的 ECMP 基线必须先实现“持久 QP / 固定 sport”（NCCL 的真实行为），否则问题二无法如实复现。上游有 `SimAI_qpReuse` 分支和 ns-3 `dev/qp` 分支可参考 |
| CC 按 `CC_MODE` 分派：1 DCQCN、3 HPCC、7 TIMELY、8 DCTCP、10 HPCC-PINT | rdma-hw.cc `ReceiveAck/ReceiveCnp/AddQueuePair` | 内容一新增一个 CC_MODE（如 12=本文算法） |
| 数据流的优先级组写死为 `pg=3`，交换机按 pg 入 8 个队列，PFC 按优先级生效 | entry.h、switch-node.cc、qbb-net-device.cc | 内容三需要把优先级从 flowTag 传到 pg，并让网卡按优先级调度、交换机按优先级出队 |
| 网卡在 QP 之间做简单轮询 | qbb-net-device.cc `RdmaEgressQueue::GetNextQindex` | 内容三的网卡侧调度改这里 |
| 结果不确定、没有种子参数（已修复，FIX-009 至 FIX-011）：现在同一 SEED 结果完全确定，与线程数无关；`SEED` 扰动 ECMP 种子与 ns-3 RNG，SEED=1 与原 ECMP 相同 | entry.h `qp_finish`、switch-mmu.cc、common.h | 运行器把 `sN` 映射为 `SEED N`；各 CC 用同一组 SEED 做成对比较 |
| `ncclFlowTag` 定义在 astra-sim | `astra-sim/system/AstraNetworkAPI.hh` | 流属性先验（FlowAttr）的通道：flowTag → SendFlow → RdmaClient → QP |
| Rail-optimized 拓扑中，同 rail 的跨机流量只过 ASW，不经过 PSW | gen_Topo_Template.py | 要复现 ECMP 冲突，流量必须经过 PSW（跨 rail / 跨 segment / 非 rail 拓扑），而且 `-psn ≥ 2` |

### 1.4 已知坑（详见第 1 次分析）

> 已修复的问题按统一格式记录在 [simai-fixes.md](simai-fixes.md)（FIX-001 起，以该文索引为准），未修复的问题见该文的“待处理问题”。

1. ~~`AS_SEND_LAT` 实际单位是 µs~~ **已在 SimAI `fix/send-lat-unit` 中修正**：上游 1.7 在把延迟表改为 ns 时保留了多余的 `×1000`。修正后查表值和 `AS_SEND_LAT` 统一按 **ns** 计，并改用 `NanoSeconds()`。验证结果：新的 `AS_SEND_LAT=3000` 与旧的 `=3` 完全一致（1606.549 µs）；不设置时迭代时间从 389,322 µs 降到 1,910 µs；`=0` 为 1,522.5 µs；负值直接报错退出。**旧脚本、教程和上游文档中的 `AS_SEND_LAT=N`（按 µs 写的）需改为 `N×1000`**，修正前的实验结果不能和修正后直接比较。实验约定：训练端到端实验不设置（使用查表值），机理实验显式设置（如 `0` 或 `1000`），取值写入 manifest。
2. ~~默认 conf 输出到 `/etc/astra-sim/simulation/`~~ **由运行器解决**：`run_experiment.py` 为每次运行生成 conf，输出都在运行目录下；路径打不开时立即报错。
3. ~~监控从未启动、命名错误、数值截断~~ **已修复**（FIX-004 至 FIX-008）。监控文件的位置和格式见 `SimAI-runs/README.md`。
4. `scripts/build.sh -c ns3` 会删除 `extern/.../ns3-interface` 并从 `ns-3-alibabacloud` 重新复制。**只改 `ns-3-alibabacloud`**。
5. 编译方式已改为 release 加断言（`-d release --enable-asserts --enable-mtp`，FIX-016），输出与 debug 逐字节相同，快 5–6 倍。
6. 拓扑解析只认 A100/A800/H100/H800；实验统一使用其中一种型号。
7. **仿真结果对极小扰动非常敏感**：`AS_SEND_LAT` 只改 1 ns 或开关监控，单次结果都会变化（HPCC 结束时间实测在 2.32–2.45 ms 之间），但没有系统性偏差。因此不能用单次运行比较算法，对照组的监控设置必须相同（详见 simai-fixes.md“监控对仿真轨迹的影响”）。FIX-009 至 FIX-011 之后，同一配置、同一 SEED 的结果完全确定，与线程数无关；独立样本靠不同 SEED。

### 1.5 熟悉平台的练习（建议 1–2 周，结果记入 `SimAI-exp/experiments/p0-*`）

| # | 练习 | 目标产出 |
| --- | --- | --- |
| L1 | 跑通 16 卡 microAllReduce（已完成冒烟测试） | 认识四类输出文件 |
| L2 | `AS_LOG_LEVEL=DEBUG` 跟踪一个 chunk，从 SendFlow 到 qp_finish | 能画出 1.2 的时序图 |
| L3 | 用 `detailed_flows.csv` 把 fct.txt 聚合回集合通信，算出 CCT | 第一个分析脚本 |
| L4 | 同一负载切换 CC_MODE 1/3/7/8 | 理解 CC 参数和 KMIN/KMAX |
| L5 | 打开监控、`printRoutingEntries()`，确认 PSW 路径数和 ECMP 行为 | 拓扑认知 |
| L6 | 改一行 `GetNextQindex`（比如固定优先 QP0），重编译并观察变化 | 掌握“改代码→编译→实验”闭环 |

---

## 2. 搭建仿真拓扑与流量负载

### 2.1 拓扑

> **2026-11-25 更新**：拓扑已定型为 4 类 × 3 个规模（T-RO51、T-HPN、T-RO25、T-ToR），文件在 `SimAI-exp/topo/s1/`，设计依据见 [scenario-plan.md](scenario-plan.md) 第 2–3 节，验证见 [s1-topology.md](s1-topology.md)。本节下面的“三档规模”是早期方案，以那两份文档为准。

- **生成方式**：`gen_Topo_Template.py`（Spectrum-X / AlibabaHPN / DCN+）。报告设定为两层 Clos，8 GPU/服务器，8 NIC，200/400 Gb/s，规模 128–512 GPU。
- **文件格式**：第一行 `节点数 GPU/服务器 NVSwitch数 交换机数 链路数 GPU型号`，第二行为 NVSwitch 和交换机 ID 列表，其余每行一条链路 `src dst 带宽 时延 误码率`。节点编号依次为 GPU → NVSwitch → ASW → PSW。
- **三档规模**（统一放在 `SimAI-exp/topo/`，用 `topo.yaml` 记录生成参数）：

| 档 | 用途 | 建议 |
| --- | --- | --- |
| T-mech | 机理分析、快速迭代、参数扫描 | 16–32 台服务器（128–256 GPU）；Incast 实验对齐前期设置（144 主机、400G、32 MB 缓存）；ECMP 实验确保 `-psn ≥ 4` 且流量经过 PSW |
| T-main | 论文主实验 | 256–512 GPU，Spectrum-X 与 AlibabaHPN 各一套 |
| T-stress | 敏感性分析 | 改变超分比（`-apbw`）、缓存（`BUFFER_SIZE`）、链路速率 200/400G |

- 每个拓扑生成后要校验：节点和链路数、ECMP 下一跳数（printRoutingEntries）、maxRtt/maxBdp（运行日志第一行）。

### 2.2 负载

| 场景 | 来源 | 需要做的 | 可调参数 |
| --- | --- | --- | --- |
| 微基准 | 手写 workload.txt（单个/多个 AllReduce、AllToAll） | 生成器脚本 | 消息大小、并发组数 |
| 训练 | AICB：`aicb/scripts/megatron_workload_with_aiob.sh` / `SimAI_training_workload_generator.py` 生成 DeepSeek、Qwen3-MoE | 无 GPU 时用预置计算时间（不启用 AIOB），并记录所用参数 | TP/EP/PP/DP、专家数、热点专家 |
| Incast | **新增流级负载驱动** | N→1 同步注入，可设热点专家数和 ToR 分布 | N、消息大小、热点数 |
| 推理（PD 分离） | **新增流级负载驱动**（AICB 推理负载只支持解析模式） | KV Cache 大流（P→D，数十至数百 MB，按到达率 λ 泊松到达）；解码 EP 小流（KB 级，每个 decode step 在 D 节点之间做 all-to-all） | λ、KV 大小、decode 步长、D 节点数 |
| 训推混合 | astra-sim 训练负载 + 流级驱动，在同一个 ns-3 仿真中并行运行 | 两者共享仿真时钟；按 GPU 配比划分节点 | 配比 70:30 / 50:50；分用/共用 NIC |

**流级负载驱动的设计要点**（阶段 0 的核心开发项）：

- 入口复用 conf 中闲置的 `FLOW_FILE`。**已实现底层（FIX-014）**：格式沿用 HPCC，每行 `src dst pg dport size_bytes start_s`，可与集合通信负载同时运行。还要加的字段：`class prio deadline tag`（与 FlowAttr 通道一起做）。
- 直接安装 RdmaClient，绕过 astra-sim；完成时写带 class/tag 的 FCT 记录，便于计算 TTFT/TPOT 的网络部分。
- 与 astra-sim 共存时，sport 区间与 portNumber 要错开。

### 2.3 流属性先验通道（三项内容共用的基础设施）

`ncclFlowTag` 新增 FlowAttr 字段：`traffic_class`（train/infer-kv/infer-decode）、`incast_n`、`msg_size`、`coll_id/phase_id`、`priority`、`deadline`。传递路径为 SimCCL/astra-sim 填写 → `SendFlow` → `RdmaClientHelper` 属性 → `RdmaQueuePair`。流级驱动从 trace 文件直接填写。
**这条通道要在阶段 0 打通**，之后内容一、二、三都只“读” FlowAttr。

### 2.4 指标与数据处理

| 层次 | 指标 | 数据源 |
| --- | --- | --- |
| 应用 | 迭代时间、暴露通信时间 | `ncclFlowModel_EndToEnd.csv` |
| 集合通信 | CCT（实际时间；含包头的线速理想值只放括号内作参考） | `detailed_flows.csv` + fct（按 flow_id/tag 聚合） |
| 推理 | TTFT、TPOT 的网络部分，P50/P99，SLO 达标率 | 流级驱动的 FCT 记录 |
| 流 | FCT slowdown（FCT/standalone_fct）分布 | fct.txt 第 7、8 列（第 8 列含包头与基线 RTT，但不含 INT 头：HPCC 每包少算 42 B、TIMELY 8 B） |
| 网络 | 队列峰值和时序、PFC 暂停帧数和时长、CNP 数 | `raw/monitor/` 下的 qlen、pfc、cnp |
| 路径 | 链路负载不均衡度（如同层上行链路字节数的 max/mean、CoV）、重传字节 | bw 监控（端口级）、NACK/重传计数（需埋点） |
| 开销 | QP 数、每流状态量、仿真耗时 | 埋点 + manifest |

统计口径：每组配置跑多个种子（≥5），报告均值、P50、P99 和置信区间；完成时间一律用实际时间陈述（如“5.63 ms（理想 5.44 ms）”），理想值是含包头的线速下界、只作参考，不用比值下结论（用户 2026-12-18）；Incast 理想值的口径见 `SimAI-runs/analysis/s5.py` 开头说明与 `docs/s5-matrix.md` 9.1 节勘误。

---

## 3. 项目文件管理

### 3.1 目录职责（硬规则）

```text
network-sim/                 ← Git 仓库 SimAI-E2E（main）
├── docs/                    开题报告、PPT、本计划、平台笔记、论文素材
├── SimAI/                   子模块 → SimAI-Sender（e2e-main）：只放“算法与平台代码”
│   └── ns-3-alibabacloud/   嵌套子模块 → ns-3-alibabacloud-e2e（e2e-main）：网络层算法
├── SimAI-exp/               实验“输入”：环境、拓扑、负载、配置、实验规格、运行器
│   ├── env/                 编译脚本、环境变量（AS_SEND_LAT 等）、Python 依赖
│   ├── configs/             SimAI.conf 模板 + 各 CC/算法参数片段
│   ├── topo/                拓扑生成参数（topo.yaml）+ 生成的拓扑文件
│   ├── workloads/           generators/（生成器）+ generated/（生成结果，带参数清单）
│   ├── experiments/         每个实验一个目录：spec.yaml（变量矩阵、重复次数）+ README（假设与预期）
│   └── tools/               run_experiment.py 等运行器（生成独立运行目录、并行调度）
└── SimAI-runs/              实验“输出”及其处理
    ├── analysis/            指标库、汇总与绘图脚本（metrics.md 写明口径）
    └── <YYYYMM>/<MMDD>-<exp-id>/<case>/s<N>/   manifest.json + raw/（git 忽略）+ summary.csv + figures/
```

**规则**：

1. **算法只在 SimAI（及其 ns-3 子模块）中修改**。新算法通过 `CC_MODE` 或新配置开关启用；默认行为保持不变，保证基线随时可复现。
2. **SimAI-exp 不写结果，SimAI-runs 不写配置**。运行器从 exp 读取规格，把输出写进 runs。
3. 每次运行都生成独立目录和 `manifest.json`，内容包括：根仓库、SimAI、ns-3 三个仓库的 commit；是否有未提交修改（dirty 标志）；spec；重复编号；环境变量；命令行；主机名；耗时。**working tree 不干净时不允许跑正式实验**。
4. 实验 id 写成 `<阶段>-<名字>`（如 `rc1-cc-baseline`），阶段为 `p0`（平台与问题验证）、`rc1`、`rc2`、`rc3`、`je`（联合评估）；结果目录由运行器按运行日期创建，规则见 `SimAI-runs/README.md`。
5. 原始数据（fct/trace/log/监控文件）不进 git；`summary.csv`、图和 manifest 进 git。论文里的每张图都能追溯到一个 run-id。

### 3.2 一次实验的标准流程

1. 在 `experiments/<id>/README.md` 写假设、自变量、预期结果。
2. 写 `spec.yaml`：拓扑、负载、conf 片段、变量矩阵、重复次数。
3. `python3 SimAI-exp/tools/run_experiment.py <id>` 创建 `SimAI-runs/<YYYYMM>/<MMDD>-<id>/<case>/s<N>/` 并运行（`--jobs N` 并行）。
4. `SimAI-runs/analysis/` 的脚本生成 summary 和图。
5. 在实验 README 中补上结论，然后 commit。

---

## 4. 研究线（2026.10 — 2027.12）

### 4.1 总体逻辑

```text
阶段0 基础设施与问题验证 ──► RC1 拥塞控制 ──► RC2 多路径（子流由 RC1 控速） ──► RC3 多流调度（叠加在前两者之上） ──► 联合评估 ──► 论文
        │                                                                                                         ▲
        └── FlowAttr 通道 / 流级驱动 / 持久QP基线 / 监控与指标 / 随机种子 —— 关键路径，三项内容都依赖 ──────────────┘
```

每项内容按“**机理分析（理论模型）→ 算法设计 → 代码实现 → 实验评估（对比/消融/敏感性）→ 章节初稿**”推进。

### 4.2 阶段与里程碑

| 阶段 | 时间 | 关键任务 | 里程碑与产出 | 论文 |
| --- | --- | --- | --- | --- |
| **P0 平台与问题验证** | 2026.10–12 | ①平台修复：send_lat 单位、监控、输出路径、SEED、release 编译 ②FlowAttr 通道 ③持久 QP / 固定 sport 基线 ④流级负载驱动（Incast/推理/混合）⑤指标流水线 ⑥校准 DCQCN/TIMELY/HPCC/DCTCP 基线 ⑦三类问题在新流水线上复现（替换前期数据） | tag `p0-done`；问题一/二/三的图可一键复现 | 第1章绪论、第2章相关工作与问题分析 |
| **RC1 自适应 CC** | 2027.01–03 | 首 RTT 队列增长模型 → 基础闭环控制器（RTT+ECN 预测排队时延调速）→ +先验起点 → +训/推分参数 → +一致性校验与回退 → +热启动；消融每一步；先验误差敏感性（N 偏差 ×0.5/×2、过期状态）；收敛性和公平性 | tag `rc1-v1`；可整理论文 1 | 第3章 |
| **RC2 多路径** | 2027.04–06 | balls-into-bins 模型与仿真对照（表5）→ 静态多 QP 基线 → k 子流拆分 → sport 重映射与跨迭代复用 → 反馈分配；研究振荡、k 上限与 QP 开销、PFC 下的扩散（参考 FLB） | tag `rc2-v1`；**中期检查（2027.04–06）** | 第4章 |
| **RC3 多流调度** | 2027.07–09 | 多优先级支持（pg 来自 FlowAttr、网卡优先级调度、交换机多队列）→ 分类与 3 级映射 → 集合通信内协同 → 动态提级与老化；饥饿、PFC 波及分析 | tag `rc3-v1`；可整理论文 2 | 第5章 |
| **联合评估** | 2027.10 | 训练、推理、训推混合三个场景（重点为训推混合 70:30、50:50，分用/共用 NIC）；基线组合、单独开启每一项、三者全开、逐一关闭消融；开销分析 | tag `joint-v1` | 第6章 |
| **整理与撰写** | 2027.11–12 | 复核指标口径，补实验，统稿定稿；专利 1–2 项 | tag `thesis-final` | 第7章 |

### 4.3 建议的近期待办（P0，按依赖顺序）

1. 搭好 git 结构（本次完成）。
2. 修复 `AS_SEND_LAT` 单位（已完成）、打开监控并统一格式（已完成）、规范输出路径（已完成）、查清结果不确定的根因并加 SEED（已完成，FIX-009 至 FIX-011）、降低内存占用以支持 512 GPU 分层并行负载（已完成，FIX-012）。
3. `run_experiment.py`、manifest、`analysis/monitor.py` 已完成；流注入（FIX-014）已完成。
4. 之后按 [scenario-plan.md](scenario-plan.md) 第 5 节的 S1–S5 推进：S1 拓扑定型已完成（2026-11-25），S2 网络与 CC 基线已完成（2026-11-27，[s2-network.md](s2-network.md)）；S3 负载、S4 其余基线、S5 问题复现（[s5-matrix.md](s5-matrix.md)）已于 2026-12-14 完成，下一步 RC1。当前进度和下一步以根目录 `HANDOFF.md` 为准。

---

## 5. Git 规范

> 逐场景的操作步骤、检查清单和故障救援见 [git-guide.md](git-guide.md)，本节只列要点。

### 5.1 仓库拓扑

| 本地路径 | GitHub 仓库 | 分支 | 改什么 |
| --- | --- | --- | --- |
| `network-sim/` | zy-potato/SimAI-E2E | `main` | docs、SimAI-exp、SimAI-runs，以及子模块指针 |
| `network-sim/SimAI/` | zy-potato/SimAI-Sender | `e2e-main`（`master` 跟随 upstream） | astra-sim 前端、FlowAttr、子模块指针 |
| `SimAI/ns-3-alibabacloud/` | zy-potato/ns-3-alibabacloud-e2e | `e2e-main` | RdmaHw / QbbNetDevice / SwitchNode 等网络层算法 |
| `SimAI/aicb`、`SimCCL`、`SimAI-CLEM` | aliyun 上游 | 固定 commit | 需要修改时（例如 SimCCL 要填 FlowAttr）先 fork，再改子模块 URL |

### 5.2 日常操作

- **分支**：各子仓库开功能分支 `feat/rc1-prior-init`、`fix/send-lat-unit` 等，验证后合入 `e2e-main`。根仓库直接在 `main` 上提交实验和文档。
- **提交顺序**（由内向外）：ns-3 提交并 push → SimAI 中 `git add ns-3-alibabacloud` 更新指针，提交并 push → 根仓库 `git add SimAI` 更新指针，提交并 push。**一定先 push 内层**，否则外层指针会指向远端不存在的 commit。
- **提交信息**：`type(scope): 描述`。type 取 feat/fix/exp/data/docs/chore；scope 取 rc1/rc2/rc3/infra/exp/runs/docs。
- **里程碑 tag** 打在根仓库上（它通过子模块指针锁定三个仓库的状态）：`p0-done`、`rc1-v1`……。论文中的图注明 run-id。
- **克隆与更新**：`git clone --recursive https://github.com/zy-potato/SimAI-E2E.git`；更新用 `git submodule update --init --recursive`。
- **同步上游**：在 SimAI 中 `git fetch upstream`，更新 `master` 后再 merge 进 `e2e-main`，并单独跑一次回归实验（P0 冒烟）。
- **不进 git**：`build/`、编译产物、`SimAI-runs/**/raw/`、日志。

---

## 6. 风险与对策

| 风险 | 对策 |
| --- | --- |
| 平台默认行为与真实网卡不符（sport 每流递增、pg 写死） | 阶段 0 明确基线建模，并在论文中说明 |
| 前期结果无法在新流水线上复现 | 先复现再推进；结论差异记录在 P0 实验 README |
| 大规模包级仿真太慢 | 用 T-mech 规模迭代，只对主图跑 T-main；用 release 编译加 MTP 多线程；多进程跑实验矩阵 |
| 先验信息在真实 NCCL 中能否获得 | 论文说明 FlowAttr 的来源（NCCL 插件 / 网卡驱动扩展），并做先验误差敏感性实验 |
| 优先级队列有限、PFC 波及 | 内容三设计时只用 ≤3 个无损优先级，并评估 PFC 暂停的影响 |
