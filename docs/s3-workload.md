# S3 负载：范围、拆分、测试方案

> 上级文档：[scenario-plan.md](scenario-plan.md) 第 4、5 节。前一阶段：[s2-network.md](s2-network.md)。
> 本文件记录 S3 的范围、开工前的平台调查、拆分成的步骤、每步的验收标准，以及结果。

## 1. S3 要回答什么

S3 结束时要能回答四个问题：

1. **训练负载可信**：TR-D（稠密）、TR-M（MoE）在 ns-3 上跑通；每种集合通信的流数、每张网卡的收发字节数与理论值一致；计算时间有可查的依据，迭代（或仿真窗口）时间与解析估算同量级。
2. **推理负载可信**：PD 分离推理（IN）的请求按真实轨迹的输入/输出长度和泊松到达生成；KV Cache 大流与 Decode All-to-All 小流的大小、时序与模型一致；能按请求统计 TTFT、TPOT。
3. **训推混合能跑**：训练作业只占一部分 GPU（G3），推理流量与训练流量同时在网络中运行（MX-sep、MX-shared）。
4. **规模与时长可控**：每种负载在 15 GB 内存、单次 6 GB 上限下能跑完；仿真窗口的取法（G7）有依据，资源估算与实测一致。

S3 的产出是**负载生成器**（`SimAI-exp/workloads/generators/`）、**生成的负载**（`workloads/generated/`，带参数清单）、**验证脚本**（`SimAI-exp/tests/s3/`）和**指标汇总脚本**（`SimAI-runs/analysis/`）。

## 2. 原则与已定事项

用户已定（2026-11-27，HANDOFF 5.1 节）：

- 其余事项由 Claude 按推荐决定，标准是实验能正常运行、结果和数据符合实际；不可逆或可能搞坏项目的操作先问。
- CPU 版 `torch` 装在独立虚拟环境里，只用于 AICB；不用 `--aiob_enable`（需要目标 GPU），计算时间用可查来源的估算（FLOPs、H100 峰值、公开的效率数据）。
- 推理请求的输入/输出长度取公开 LLM 推理轨迹（Azure 或 Mooncake）的分布；到达过程为泊松，负载可调。输入长度 → KV Cache 大小 → Prefill→Decode 的 KV 流；输出长度 → 解码步数 → 每步的 EP All-to-All；对应指标 TTFT（含 KV 传输）、TPOT（含 All-to-All）。

Claude 按推荐决定（理由见第 3 节的调查结果；用户可以改）：

1. **训练负载用自写生成器**按公开的模型结构和 Megatron-LM 的通信方式直接写出 SimAI 负载文件；AICB（已装 CPU `torch`）只作为每层 TP/EP 通信量的对照。原因：AICB 不开 aiob 时有多处与真实训练不符的地方（3.1 节 F1–F4），修补的工作量比自写大，而且自写的每个数都能对应到公式。
2. **TR-D 不用 PP**：SimAI 的 ns-3 路径不仿真 PP（3.1 节 F5）。TR-D 改为 TP=8（机内）× DP（跨机，分布式优化器），这是 70B 级模型在 128～512 张 H100 上可行的真实配置（显存估算见 S3.4）。生成器拒绝 `pp > 1`。PP 的点对点流量如果以后需要，用 S3.5 的流级驱动补。
3. **仿真窗口**：完整迭代的流量是 TB 级（3.1 节 F8），包级仿真跑不完。训练只仿真少数几层（每层的通信量与真实模型完全相同，层数是参数），推理只仿真一段时间窗口（若干个解码步）。论文中报告的是窗口内的通信时间、CCT、TTFT/TPOT，并注明窗口。

## 3. 开工前的调查（2026-11-27）

### 3.1 发现

| 编号 | 发现 | 位置 | 影响 | 处理 |
| --- | --- | --- | --- | --- |
| F1 | AICB 不开 aiob 时所有计算时间都是 1 ns | `aicb/workload_generator/SimAI_training_workload_generator.py` `workload_generate()` | 负载变成纯通信、背靠背发出，没有计算与通信重叠，迭代时间和流量的时间分布都不真实 | 自写生成器按 FLOPs 填计算时间（S3.3） |
| F2 | AICB 的 DeepSeek 模式不开 aiob 直接崩溃（`compute_cache` 为 `None`） | 同上，第 669 行 `_get_aiob_compute_time` | TR-M 不能用 AICB 的 DeepSeek 模型生成 | 自写生成器 |
| F3 | AICB 的梯度同步全部放在第一项 `grad_norm`：前向 `ALLGATHER` 2×参数量字节（落在 **TP 组**，即 NVLink），DP 的 `REDUCESCATTER` 4×参数量字节一次发出，不按层、不与反向重叠 | 同上，`workload_generate()` | 70B 稠密模型（128 GPU、TP8）时：NVLink 上 16 GB AllGather、DP 上 32 GB ReduceScatter 一次发出；真实 Megatron 的分布式优化器是按桶在 DP 组上 ReduceScatter（与反向重叠）、AllGather 参数 | 自写生成器按层放 DP 通信（S3.4） |
| F4 | AICB 的 Megatron 模型没有 GQA（K/V 头数 = 注意力头数）；TP=1 时仍对 TP 组发 470 MB 的 `ALLGATHER`/`REDUCESCATTER` | `MockedMegatron.py` `MegatronAttention`；`workload_generate()` 的 MoE 分支 | 参数量（进而 DP 通信量）偏大；TP=1 的 MoE 负载多出不存在的通信 | 自写生成器 |
| F5 | **ns-3 路径不仿真 PP**：组的划分把 PP 写死为 1，`pp:`、`pp_comm:` 只用于结束时报告里的解析公式；`pp > 1` 时 DP 组按 `all_gpus/TP` 划分，比真实的 DP 大 PP 倍 | SimAI `astra-sim/system/Sys.cc` `mock_nccl_grobal_group_init()`、`mock_nccl_comms_init()`（`int PP_size = 1;`）；SimCCL `MockNcclGroup.cc`（`// init PP group` 为空） | 用 AICB 的 `pp > 1` 负载会得到错误的 DP 通信，且没有 PP 流量 | 不修；生成器只产出 `pp: 1`；登记到 `simai-fixes.md` 待处理问题 |
| F6 | **训练作业总是占满拓扑中的全部 GPU**（G3）：前端按拓扑的 GPU 数建 `Sys` 和通信组，负载文件里的 `all_gpus` 不起作用 | SimAI `network_frontend/ns3/AstraSimNetwork.cc` `main1()`（`{gpu_num}` 传入 `Sys`） | 训推混合（部分 GPU 训练）现在做不到 | S3.7 中修改平台（先在 S3.2 中确认行为） |
| F7 | `FLOW_FILE` 的流只能按固定时刻开始（开环）；同一对 GPU 之间最多 65536 条（sport 16 位）；所有流在建网时安装 | `entry.h` `start_injected_flows()` | 推理的解码步之间、层与层之间有依赖：网络变慢时下一步应该推后，开环注入做不到，TPOT 会被低估或重叠 | S3.5 扩展为按依赖触发（平台修改） |
| F8 | 完整迭代的流量太大：70B（128 GPU、TP8、DP16）每次迭代每张网卡 DP 流量约 GB 级，全网 TB 级；按 S2 的实测速度（512 GPU 置换约 170 MB/s 仿真流量），一个迭代要数小时 | — | 包级仿真只能覆盖窗口 | 第 2 节第 3 条 |
| **F9** | **TP=1 时 EP、DP_EP 通信静默出错**（S3.2 L1 实测） | 两处：SimCCL `MockNcclGroup.cc` 的 EP、DP_EP 组从 TP 组拼出，TP=1 时没有 TP 组；SimAI `Workload.cc` 中 TP=1 时前向、输入梯度两列没有参与维度，EP 通信不建 phase | TP=1、EP=8/16/64：`ALLTOALL_EP` 一条流都不发；TP=1 时 `*_DP_EP` 落在 128 GPU 的错误组上；运行都显示 `finished`。DeepSeek 式 MoE（TP=1、EP 跨机）的 All-to-All 全部丢失 | **已修复（FIX-019，2026-11-28）**：用户决定 fork SimCCL 为 `SimCCL-e2e` |
| **F10** | **集合通信在多路径或 NVLink incast 下卡死**（S3.4 T2 实测，2026-11-28） | 两个独立原因（逐流确认，2026-11-30）：① astra-sim 默认 LIFO 调度让同一通信组的各 rank 以不同顺序执行集合通信，多路径下相互等待；② `NVSwitchNode` 从不发 PFC，NVLink incast 时丢包，丢包后流卡死 | TR-D、TR-M 在 T-ToR_128g 上 3 种 CC 全部 `incomplete`（原因 ①）；T-RO51 上跨 rail 的 `tr-m-nccl` 也卡住（① 和 ②）。最初推测的“接收匹配单槽覆盖”经埋点否定 | **已修复**：FIX-022（调度改 FIFO）、FIX-024（NVSwitch 发 PFC），另 FIX-023（headroom 计入包长） |
| **F11** | **多路径下环形集合通信被“每步一个新 QP”拖慢 4–5 倍**（S3.4 矩阵，2026-12-02） | SimAI 前端 `SendFlow`：环的每一步（chunk）都新建一个 QP（sport 递增）；同一条边上的多步流平分带宽 | T-ToR 上单个 352 MB DP ReduceScatter 是 T-RO51 的 4.4–5.1 倍，ECMP 冲突只解释约 2.9 倍；每条边只在 1/4 的时间里有流、忙时 330–390 Gbps，66% 的忙碌时间同一条边上同时有 2–9 步的流。真实 NCCL 每个通道一个固定 QP、按序发送 | **移交 S4 的第一项（G4：持久 QP / 每连接固定 sport）**，修好之前不做多路径拓扑上的集合通信实验 |

SimAI 本身已有、经核对可用的能力：

- **All-to-All**：SimCCL v2.30 `genAlltoAllFlowModels()` 让组内每个 rank 同时向其余每个 rank 发 `S/n`（S 为每个 rank 的发送总量），与 NCCL 的直接 All-to-All（逐对 send/recv）一致；同机的对走 NVLink，跨机的走网卡。在 ns-3 上的流数、字节数在 S3.2 中实测。
- **EP 组**：由 TP 组拼成，TP=1 时是连续的 EP 个 rank，TP=8 时是相邻 EP 台服务器上同一个本地序号的 GPU（同 rail）。
- **反向与梯度同步的重叠**：负载格式中每层的权重梯度通信（`wg`）是非阻塞的，下一次前向用到该层时才等待，天然就是 Megatron 按层（桶）的重叠方式。

### 3.2 环境

- 虚拟环境：`~/venvs/aicb-cpu`（Python 3.10，`torch 2.5.1+cpu`、`numpy 1.26.4`、`pandas 2.2.3`），不动系统 Python。重建命令见 `SimAI-exp/env/setup_aicb_venv.sh`。
- AICB 的输出默认写进子模块 `SimAI/aicb/results/workload/`，会让子模块变脏、运行器拒绝运行；对照脚本把输出写到临时目录。

## 4. 拆分

| 步骤 | 内容 | 产出 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| **S3.1** | 环境与工具链 | 虚拟环境脚本；生成器公共模块（模型结构表、负载文件读写、参数清单）；AICB 对照脚本 | — | **完成**（2026-11-27）：虚拟环境与重建脚本；生成器公共模块随 S3.4 写 |
| **S3.2** | 平台负载能力核查（ns-3，小规模） | 第 5.1 节 L1–L6 的结果 | S3.1 | **完成**（2026-11-28）：L1 发现并修复 F9（FIX-019）；L2–L6 通过；L5 发现 sport 回绕问题（S3.5 修）（7.2 节） |
| **S3.3** | 计算时间模型 | 每层 FLOPs 公式、H100 峰值与效率的来源、与公开训练吞吐的对照 | — | **完成**（2026-11-28，7.3 节） |
| **S3.4** | 训练负载 TR-D、TR-M | 生成器 `train_workload.py`；128/256/512 GPU 的负载；5.2 节 T1–T4 通过 | S3.2、S3.3 | **完成**（2026-12-02）：3 种 CC × 2 拓扑 × 3 种负载 18 个运行全部完成、字节与理论值相同；多路径的窗口受 F11 影响，移交 S4（7.4 节） |
| **S3.5** | 流级驱动按依赖触发（G1，平台修改） | `FLOW_FILE` 扩展（旧格式结果不变）；5.3 节 D1–D4 通过 | S3.2 | **完成**（2026-11-28，FIX-020，7.5 节） |
| **S3.6** | 推理负载 IN | 轨迹与长度分布；生成器 `infer_flows.py`；5.4 节 I1–I4 通过 | S3.3、S3.5 | **完成**（2026-11-28）：I1–I4 通过（7.6 节） |
| **S3.7** | 训推混合 MX（G3、G9） | 训练作业只占部分 GPU；MX-sep、MX-shared 跑通；5.5 节 M1–M3 | S3.4、S3.6 | **完成**（2026-11-30）：FIX-021，M1–M3 8/8（7.7 节） |
| **S3.8** | 指标、资源与定稿 | `SimAI-runs/analysis/metrics.py`（CCT、FCT slowdown、TTFT/TPOT、链路不均衡度）；资源估算表；回归（确定性、S2 测试、运行器）；第 7 节结果 | 全部 | **完成**（2026-12-02）：指标脚本、资源表、全部回归（7.8 节） |

S3.3 与 S3.2 互不依赖；S3.5 可以与 S3.4 交替做。

## 5. 测试方案与验收标准

拓扑用 S1 的 128 GPU 版本（主要是 T-RO51_128g、T-ToR_128g），CC 用 `configs/cc/` 的三种基线；需要多 SEED 的项至少 5 个 SEED。

### 5.1 平台负载能力（S3.2）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| L1 | All-to-All（`ALLTOALL_EP`），EP = 8、16、64，TP = 1 与 8 | 每次操作的流数 = 组内对数 × 分块数；每条流的字节数 = S/n/分块数；每张网卡的发送字节 = 跨机对端数 × S/n；只有网卡流量时，完成时间与“最忙网卡的字节数 / 线速”相差不超过 5% |
| L2 | AllReduce、AllGather、ReduceScatter 在 TP、DP、EP、DP_EP 组上；组大小为 1 时 | 每张网卡的收发字节与 NCCL 环形算法的理论值一致（AllReduce 2(n−1)/n·S，AG/RS (n−1)/n·S 的相应定义）；组大小为 1 的操作不产生流量、不卡住 |
| L3 | PP（确认 F5） | 记录 `pp: 2` 的负载在 ns-3 上的 DP 组大小和流量，确认没有 PP 流量；结论写进 `simai-fixes.md` 待处理问题 |
| L4 | 负载的 `all_gpus` 小于拓扑 GPU 数（确认 F6） | 记录实际行为（组的划分、哪些 GPU 发流量），作为 S3.7 修改的依据 |
| L5 | `FLOW_FILE` 的规模：10⁴、10⁵、10⁶ 条流 | 内存、建网时间、仿真时间随流数的关系；同一对 GPU 超过 65536 条时的行为；集合通信流的 sport 超过 65535 时是否回绕（`entry.h` 用 32 位计数，传给 16 位端口） |
| L6 | 计算时间与重叠的语义 | 只有计算（无通信）的负载，结束时间 = 各项计算时间之和；`wg` 通信与后续层的反向计算重叠 |

### 5.2 训练负载（S3.4）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| T1 | 负载文件静态检查 | 每层每种通信的字节数与公式一致（公式写在生成器旁）；参数量与公开模型一致（误差 < 1%）；TP/EP 通信量与 AICB 对照一致（F3、F4 列出的差异除外） |
| T2 | ns-3 上跑通（T-RO51_128g、T-ToR_128g，3 种 CC） | 不卡死、无丢包；每张网卡的发送字节 = 生成器给出的理论值（误差 < 0.1%）；流数 = 理论值 |
| T3 | 窗口时间 | 单一路径（T-RO51 同 rail）：窗口 / 解析估算（计算 + 未被重叠的通信，通信按线速）∈ [0.9, 1.5]；经过 ECMP 的（T-ToR、跨 rail 的 NCCL All-to-All）：不快于 0.9 × 估算，记录倍数并解释（2026-12-02 修订，见 7.4 节） |
| T4 | 资源 | 峰值内存在 6 GB 上限内，记录每条流的内存（原判据“0.2 GB + 2.4 KB/流”对 SimCCL 的 All-to-All 不成立，2026-12-02 修订） |

### 5.3 流级驱动（S3.5）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| D1 | 旧格式不变 | 不用新字段时，`determinism.py --compare` 与参考哈希相同；S2 的 `net.py`、`cc.py` 通过 |
| D2 | 依赖语义 | 链（A 完成 + 延迟后 B 开始）：B 的开始时刻 = A 的完成时刻 + 延迟（误差 ≤ 1 ns）；扇入（多个前驱）取最晚完成者；扇出 |
| D3 | 确定性 | 同 SEED，1 线程与 8 线程结果相同（fct 排序后比较） |
| D4 | 与集合通信负载同时运行 | 训练负载 + 依赖流同时运行，各自完成；sport 分配可由文件顺序推出（分析脚本据此把 fct 对回流编号） |

### 5.4 推理负载（S3.6）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| I1 | 长度分布 | 生成的请求输入/输出长度与轨迹的经验分布一致（KS 检验）；到达间隔为指数分布 |
| I2 | 流量 | KV 流大小 = 输入长度 × 每 token KV 字节；每个解码步每层的 All-to-All 字节 = 批大小 × top-k × 每 token 字节，流数与理论值一致 |
| I3 | 无干扰时的 TTFT、TPOT | 只有推理负载、低负载时，TTFT = 排队 + Prefill 计算 + KV 传输（线速），TPOT = 计算 + All-to-All（线速），与解析值相差不超过 5% |
| I4 | 负载扫描 | 负载从 0.2 到 0.9，TTFT/TPOT 的 P50、P99 单调变化，无卡死 |

### 5.5 训推混合（S3.7）

| 编号 | 测试 | 验收标准 |
| --- | --- | --- |
| M1 | 训练只占部分 GPU | 训练作业占前 K 台服务器（或按放置表），其余 GPU 不发集合通信流量；结果与“拓扑只有这 K 台服务器”时的训练流量一致（字节数相同） |
| M2 | MX-sep | 训练与推理分用服务器，在交换机上相遇；两者都完成，指标可分别统计 |
| M3 | MX-shared | 推理流量从训练服务器的网卡发出，与训练流量共用网卡 |

## 6. 待决定

| 事项 | 状态 |
| --- | --- |
| 训练负载用 AICB 还是自写生成器 | **按推荐**：自写，AICB 作对照（第 2 节） |
| PP | **按推荐**：TR-D 不用 PP（TP8 × DP，分布式优化器）；不修 SimAI 的 PP（F5）。用户如要求 PP 流量，在 S3.5 的流级驱动上补 |
| 推理轨迹用 Azure 还是 Mooncake | **已定**（用户，2026-11-28）：Azure 2023（对话为主，代码作对照）；S3 其余事项都按推荐决定，记录在本文件 |
| 训练只占部分 GPU（G3）的实现方式 | S3.2 的 L4 之后定 |
| F11 怎么处理 | **按推荐**（用户授权，2026-12-02）：S3 不修，作为 S4 的第一项与 G4（持久 QP / 固定 sport）一起做；修好之前不做多路径拓扑上的集合通信实验；S3 的 T3 判据对多路径只记录 |
| F10 怎么修 | **已定**（用户，2026-11-30）：按推荐先逐流确认根因再修复；结果见 7.4 节末尾与 FIX-022/023/024 |
| F9 怎么修 | **已定**（用户，2026-11-28）：fork SimCCL 为 `zy-potato/SimCCL-e2e`（分支 `e2e-main`），修复见 FIX-019；其余事项按推荐 |

## 7. 交付物与结果

### 7.1 S3.1 环境（完成，2026-11-27）

- `~/venvs/aicb-cpu`：`torch 2.5.1+cpu`、`numpy 1.26.4`、`pandas 2.2.3`；重建：`SimAI-exp/env/setup_aicb_venv.sh`（依赖 `requirements-aicb.txt`）。
- AICB 试生成：LLaMA-70B 类（`--frame Megatron`，128 GPU、TP8、GA4）1302 项，所有计算时间为 1，DP 通信只有第一项（F1、F3）；DeepSeek 模式崩溃（F2）；Megatron MoE（TP1、EP64）出现 TP=1 的 470 MB `ALLGATHER`（F4）。输出已移出子模块。

### 7.2 S3.2 平台负载能力（完成，2026-11-28）

**L1（完成，2026-11-28）**：`python3 SimAI-exp/tests/s3/platform.py <输出目录> l1 [--compare SimAI-exp/tests/s3/l1-ref.txt]`，约 1 分钟。T-RO51_128g，HPCC，单层负载，每 GPU 16 MiB。下表是第一次运行（修复前，2026-11-27）：

| 负载 | 流数 | 每条流 | 对端 | 结论 |
| --- | --- | --- | --- | --- |
| `ALLTOALL_EP`，TP=8、EP=8 | 896 = 128 × 7 | 2 MiB = 16 MiB / 8 | GPU 0 → 8、16…56（同 rail 8 台服务器） | 正确；完成 374.6 µs（最忙网卡 14 MiB，线速约 297 µs，HPCC η=0.95 约 313 µs） |
| `ALLTOALL_EP`，TP=1、EP=8 / 64 | **0** | — | — | **F9** |
| `ALLGATHER_DP_EP`，TP=8、EP=8 | 128 | 8 MiB | GPU 0 → 64（DP_EP 组 2 GPU） | 正确 |
| `ALLGATHER_DP_EP`，TP=1、EP=8 | **130,048** | 16 KB | GPU 0 → 1、9（128 GPU 的组；应为 16 GPU 的 DP_EP 组） | **F9** |

F9 有两个原因（SimCCL 不建 EP/DP_EP 组；SimAI 在 TP=1 时不给前向、输入梯度列参与维度），只修第一个时 DP_EP 已正确，All-to-All 仍为 0 条流，两处都修后（FIX-019）：

| 用例（共 13 个） | 结果 |
| --- | --- |
| TP=8：EP=8/16 的 All-to-All（前向列、输入梯度列），DP_EP 的 AllGather（EP=8）、ReduceScatter（EP=4） | 组成员、流数、每个 GPU 的字节 = (n−1)/n × S 全部正确；与修复前逐字节相同 |
| TP=1：EP=8/16/64 的 All-to-All，输入梯度列的 All-to-All，DP_EP 的 AllGather（EP=8，组 16 GPU）、ReduceScatter（EP=16，组 8 GPU） | 全部正确（修复前全错） |
| TP=1 时 TP 组的 AllReduce、AllGather | 不发流、不卡住（组只有 1 个 rank） |

回归：`determinism.py --compare` 相同；`tests/s2/cc.py` 35/35，`net.py` 28/28。

**对 S3.4 的提示**：TP=1、EP=16 时 All-to-All 用 432 µs，是按线速算的 2.6 倍；EP=64 为 1.9 倍。原因是 TP=1 时 EP 组是连续的 rank，跨机的对大多跨 rail，要经过 spine，ECMP 冲突使上行不均衡。真实的 DeepEP 跨机时先用 RDMA 发到目标服务器上同一本地序号的 GPU（同 rail），再经 NVLink 转发，网络上只有同 rail 流量。TR-M 要决定按哪种方式建模（S3.4 中定，依据 DeepEP 的实现）。

**L2–L6（2026-11-28）**：`python3 SimAI-exp/tests/s3/platform.py <输出目录> l2 l3 l4 l5 l6`，约 2 分钟（L5 另约 40 秒），全部通过。

| 编号 | 结果 |
| --- | --- |
| L2 | 64 MiB 的 AllReduce、AllGather、ReduceScatter：TP 组（8 GPU，NVLink）、DP 组（TP=8 时 16 GPU 跨机；TP=1 时 128 GPU）。流都在组内，每个 GPU 的发送字节**恰好**等于环形算法的理论值（AllReduce 2(n−1)/n·S，AG/RS (n−1)/n·S），比值全部为 1.0000。DP16 的 AllReduce 3.00 ms（每 GPU 120 MiB，按 HPCC 的 η 计约 2.68 ms，另有每步约 10 µs 的时延，共 30 步） |
| L3 | `pp: 2`（AICB 的写法）：DP 组仍是 16 GPU（真实 PP=2 时应为 8），没有 PP 流量。确认 F5 |
| L4 | `all_gpus: 64` 放在 128 GPU 拓扑上：128 个 GPU 全部运行负载，DP 组跨 16 台服务器。确认 F6 |
| L5 | 注入流规模（T-RO51_128g，4 KB 小流，10 ms 内随机开始）：1 万条 0.9 s / 141 MB；10 万条 3.5 s / 194 MB；**100 万条 29.8 s / 724 MB（每条流边际约 0.6 KB）**。同一对超过 65536 条时报错退出。**发现**：集合通信流的 sport（16 位，与注入流共用计数器）回绕到注入流用过的端口时被当成注入流，负载收不到完成通知，运行以 `incomplete` 结束（0→8 注入 65536 条时复现，65535 条时正常）。只在同一对的注入流与集合通信流合计超过 65536 条时出现，不静默；登记为待处理问题，S3.5 修改 `FLOW_FILE` 时一起修 |
| L6 | 只有计算：3 层 × (10 + 20 + 30) µs，结束于 180,009 ns（理论 180,000 ns，每步多 1 ns 的事件间隔）。重叠：一层的权重梯度 AllReduce（单独 3.00 ms）与下一层 1 ms 的输入梯度计算同时进行，结束时间不变（3.00 ms，不是 4.00 ms） |

S3.2 的结论：TP=1/8 下 EP、DP_EP、TP、DP 组的划分和流量都与 Megatron/NCCL 一致（FIX-019 之后）；PP 和部分 GPU 运行做不到（F5、F6，分别按第 2 节和 S3.7 处理）；百万级注入流在内存上可行。

### 7.3 S3.3 计算时间模型（完成，2026-11-28）

文件：`SimAI-exp/workloads/generators/models.py`（模型结构表、参数量、每 token FLOPs、计算时间）；检查：`python3 SimAI-exp/tests/s3/models_check.py`（9/9，不需要仿真）。

**公式**：计算时间 = FLOPs / (989.4 TFLOPS × 效率)。989.4 TFLOPS 是 H100 SXM 的稠密 BF16 峰值（H800 相同）。FLOPs 只计矩阵乘（每次乘加 2 FLOPs），注意力的 QKᵀ 与 AV 按完整 s × s 计（Megatron-LM、NeMo 统计模型 FLOPs 的口径，因果掩码不减半）；反向 = 2 × 前向；范数、激活、softmax、路由不计（< 1%）。

**模型结构**（取自各模型公开的 `config.json`），参数量与公开值核对：

| 模型 | 结构 | 参数量（计算 / 公开） |
| --- | --- | --- |
| Llama 3 70B（TR-D） | 80 层，h 8192，64 头 / 8 个 KV 头（GQA），头维 128，SwiGLU 28672，词表 128256，嵌入不共享 | 70.55B / 70.6B |
| Llama 3 8B（对照） | 32 层，h 4096，32 / 8 头，FFN 14336 | 8.03B / 8.03B |
| DeepSeek-V3（TR-M） | 61 层（前 3 层稠密 FFN 18432），h 7168，MLA（128 头，q_lora 1536，kv_lora 512，nope 128 + rope 64，v 128），256 个路由专家 + 1 个共享专家，专家 FFN 2048，top-8，词表 129280 | 671.03B / 671B；激活 37.55B / 37B（不含 MTP 模块） |

**FLOPs 口径的核对**：NeMo 性能表（DGX-H100 预训练，FP8）给出的“Model TFLOP/s/GPU ÷ tokens/s/GPU”就是它统计的每 token FLOPs：Llama3-70B 780/1621 = 4.812×10¹¹（24.12 版 786/1633 = 4.813×10¹¹），本模型 4.814×10¹¹；Llama3-8B 800/13812 = 5.792×10¹⁰，本模型 5.791×10¹⁰。相差不超过 0.05%。按因果掩码减半计时会低 7–11%，所以采用上面的口径，与下面的效率数据一致。

**效率**（端到端的 MFU，按同一口径）：

| 负载 | 效率 | 来源 |
| --- | --- | --- |
| 稠密（TR-D） | 0.43 | Llama 3 技术报告（Dubey et al., 2024）表 4：405B 模型在 8,192 张 H100 上 BF16 MFU 43%（430 TFLOP/s/GPU），全部配置 38–43% |
| MoE（TR-M） | 0.438 | 由 DeepSeek-V3 技术报告反推：预训练 14.8T token、序列长度 4K、2,664K H800 GPU 小时；本模型的每 token FLOPs（2.81×10¹¹，不含 MTP）× 14.8T ÷（2,664K × 3600 s × 989.4 TFLOPS）。DeepSeek 用 FP8 计算，这里仍按 BF16 峰值折算，即“与 BF16 峰值相比的等效效率” |

说明：MFU 是端到端的值，含没有被掩盖的通信和流水线气泡，用作纯计算的效率会使计算时间略偏长（通信显得更容易被掩盖）。两个独立来源都在 0.43 左右，取这个值；S3.4 的窗口实验另做 0.3、0.6 的敏感性。NeMo 表中的数是 FP8（780 TFLOP/s ≈ FP8 峰值 1979 的 39%），只用于核对 FLOPs 口径，不用作效率。

来源：[Llama 3 技术报告](https://arxiv.org/abs/2407.21783)；[NeMo 25.04 性能表](https://docs.nvidia.com/nemo-framework/user-guide/25.11/performance/archive/25.04-performance-summary.html)、[24.12 性能表](https://docs.nvidia.com/nemo-framework/user-guide/25.11/performance/archive/24.12-performance-summary.html)；DeepSeek-V3 技术报告（arXiv 2412.19437）表 1 与第 4.2 节；H100 SXM 规格（NVIDIA H100 datasheet）。

### 7.4 S3.4 训练负载（进行中，2026-11-28）

文件：生成器 `SimAI-exp/workloads/generators/train_workload.py`；负载 `SimAI-exp/workloads/generated/s3-train/`（128/256/512 GPU，附 `manifest.json`）；检查 `python3 SimAI-exp/tests/s3/train.py <输出目录> [t1] [run] [--cc …] [--topo …]`。

**建模决定**（按推荐，理由附后）：

| 事项 | 决定 | 理由 |
| --- | --- | --- |
| 仿真窗口 | 一次迭代的**最后一个微批**（前向、反向、梯度同步），层数可调（TR-D 4 层，TR-M 2 层），每层的通信量与完整模型相同 | 没有 PP 时，前面的微批只有 NVLink 上的 TP 通信，一次迭代的全部网络流量（DP 梯度同步）都在最后一个微批；完整迭代 TB 级流量跑不完（F8） |
| TR-D 并行 | Llama 3 70B，TP 8（服务器内，序列并行）× DP（16/32/64），分布式优化器，序列 8192，微批 1 | F5（不仿真 PP）；显存：权重 bf16 17.6 GB + fp32 梯度 35 GB + 优化器状态 / DP 6.6 GB（DP 16）+ 激活（SP、选择性重算）约 11 GB，单卡约 71 GB < 80 GB，是可行的真实配置 |
| TR-D 通信 | 每层 4 行：SP 的 AllGather（前向）/ ReduceScatter（反向）与 ReduceScatter / AllGather 成对，每次 2·s·h 字节（128 MiB）；梯度按层 ReduceScatter（fp32，4 B/参数），参数按层 AllGather（bf16，2 B/参数），放在各自权重行的上一行，使反向时先 RS 后 AG，下一次前向等它完成 | Megatron-LM 的序列并行与分布式优化器（bf16 训练时梯度累加与规约用 fp32）；按层（桶）与反向重叠。AG 实际发生在优化器更新后、下一迭代前向时，这里在反向末尾就发出，重叠略多 |
| TR-M 规模 | DeepSeek-V3 的 MoE 层在 128 GPU 上 = 其 2048 GPU 训练（PP 16、EP 64）的**一个流水线 stage**；注意力 DP，无 TP；专家 DP 2（256/512 GPU 时 4/8） | 671B 模型放不进 128 张卡，但一个 stage 正好 128 张卡，流量形态与真实训练一致（PP 流量不仿真，F5） |
| TR-M 的 All-to-All | **默认 DeepEP 式**：跨机时每个 token 只经 RDMA 发到持有其专家的每台其他服务器一次（同一本地序号的 GPU，即同 rail），再在服务器内经 NVLink 转发；路由按 DeepSeek-V3 的节点限制（最多 4 台服务器）。每 token 平均发往其他服务器 3.46 台（蒙特卡洛，均匀打分）。分发 FP8（7168 + 每 128 个元素一个 fp32 缩放 = 7392 B/token），合并与反向 bf16（14336 B）。NVLink 转发与 RDMA 流水并行，不仿真 | DeepSeek-V3 训练用的就是 DeepEP 的 internode 内核；S3.2 L1 显示按 NCCL 直接 All-to-All（跨 rail）建模会经过 spine、比线速慢 2–2.6 倍，与真实部署不符。另提供 `--a2a nccl`（TP 1、EP 64 个连续 GPU）作对照 |
| TR-M 的负载头 | 写 TP 8、EP 8，借 SimCCL 的组结构：“TP 组”= 一台服务器（不发流量），“EP 组”= EP 域内 8 台服务器上同一本地序号（DeepEP 的 RDMA 对端），“DP 组”= 所有服务器上同一本地序号，“DP_EP 组”= 另一个 EP 域中持有相同专家的 GPU | SimAI 只有这几种组；L1 已验证这些组的成员 |
| TR-M 的梯度 | 专家：DP_EP 组上 ReduceScatter（fp32）/ AllGather（bf16）；所有 GPU 都有副本的权重（注意力、共享专家）：只仿真网络部分，“DP 组”上的 ReduceScatter / AllGather，大小取成使每张网卡发送的字节等于 NCCL 环在 128 GPU 上的值（(G−1)/G·S/8） | 真实是 128 GPU 的环，大部分在 NVLink 上；网络上每张网卡的字节数与之相同 |
| 计算时间 | S3.3 的 FLOPs 模型；反向的输入梯度 = 线性层前向 + 2 × 注意力核心，权重梯度 = 线性层前向；`--eff-scale` 做敏感性 | 7.3 节 |

**T1–T4，HPCC，T-RO51_128g（2026-11-28）**：15/15。

| 负载 | 仿真耗时 / 内存 | 流数 | 每 GPU 网络字节（实测 = 理论） | NVLink 字节 | 窗口 / 估算 |
| --- | --- | --- | --- | --- | --- |
| TR-D 128g（4 层） | 510 s / 502 MB | 260,096 | 2,406,481,920，128 个 GPU 全相同 | 3,758,096,384，全相同 | 86.73 ms / 79.65 ms（计算 57.18 + 阻塞通信 10.44 + 最后一层梯度 12.03），1.09 |
| TR-M 128g（2 层） | 256 s / 179 MB | 15,360 | 2,829,737,984，全相同 | 0 | 124.05 ms / 127.79 ms（计算 85.21 + 阻塞 All-to-All 28.57 + 最后一层梯度 14.01），0.97 |

T1 另核对：SP 通信每次 2·s·h = 128 MiB、每层 8 次；梯度 RS = 4 B × 每层参数 / TP；DeepEP 每对端字节 = tokens × r/7 × 7392；`--a2a nccl` 的 bf16 All-to-All 大小与 AICB 相同（469,762,048 = 2·s·h·top-k）。TR-M 的窗口比估算略短，是因为最后一层的几个梯度同步实际并行（不同的组），估算按串行加。

**3 种 CC × 2 个拓扑（2026-11-28，`train.py run --cc hpcc,dcqcn,timely --topo T-RO51_128g,T-ToR_128g`）**：T-RO51 上 6 个运行全部通过（每 GPU 网络字节都与理论值相同）；**T-ToR 上 6 个全部没跑完**（F10）。

| 负载 | 拓扑 | HPCC | DCQCN | TIMELY |
| --- | --- | --- | --- | --- |
| TR-D 128g | T-RO51 | 86.73 ms（1.09 × 估算），508 s | 82.93 ms（1.04），395 s | 83.03 ms（1.04），404 s |
| TR-M 128g | T-RO51 | 124.05 ms（0.97），234 s | 119.56 ms（0.94），193 s | 119.63 ms（0.94），202 s |
| TR-D 128g | T-ToR | 卡住：每 GPU 只发出约 333 MB（应为 2.41 GB） | 同左 | 同左 |
| TR-M 128g | T-ToR | 卡住：约 1.79 GB（应为 2.83 GB） | 同左（跑满 2 小时超时） | 同左 |

**F10 的调查（2026-11-28）**：

- 卡住时网络中已经没有 QP（QP 速率监控在 160 ms 后为空），没有丢包、没有 PFC；rank 0 报告 pass 完成，但后续的权重梯度集合通信没有完成。缺的流**从未发出**：TR-D 2 层时，同一负载在 T-RO51 上完成的流与 T-ToR 上完成的流逐一对比，T-ToR 缺 6296 条，全部是本地序号 4–7 的 GPU 的 DP 环上的跨服务器流（本地序号 0–3 的环全部完成）。
- 缩小：TR-D 1 层在 T-ToR 上能完成（87 ms，比 T-RO51 慢，ECMP 冲突），2 层、3 层卡住；单个 AllReduce / ReduceScatter / All-to-All、两个并发 RS、T-RO51 上 3–8 个并发 RS 都能完成。
- 交叉验证：T-RO51 上的 `tr-m-nccl`（TP 1、EP 64 连续 GPU，跨 rail 流量经 spine 的 ECMP）**也卡住**；同一拓扑上同 rail 的负载都能完成。所以与拓扑类型无关，与“同一对 GPU 之间的流是否走多条路径、乱序完成”有关。
- 当时推测的根因（2026-11-30 经埋点**否定**，见下）：SimAI 前端按 (`tag_id`, 源, 目的) 把收到的数据配给等待的接收（`sim_recv` / `notify_receiver_receive_data`），`tag_id` = 层号 × chunk 数 × 通道数 + chunk 数 × 通道 + chunk 号（`NcclFlowModel.cc`）；还没被认领的到达只在 `receiver_pending_queue[(收, 发), tag]` 里存一个 `flowTag`，同一对、同一 tag 再到达时覆盖前一个。单一路径下同一对之间的流按发出顺序完成，配对总是对的；多路径下后发的流可能先完成，NcclFlowModel 据以触发后续流的 `current_flow_id` 就可能配错或丢失，环上的后续流永远不被触发。
- 影响：凡是集合通信流量走多条等价路径的实验都可能卡死（不静默，状态为 `incomplete`）。RC2 的主拓扑 T-ToR、T-RO25，以及 T-RO51 的跨 rail 流量都在其中；S1/S2 在这些拓扑上只用注入流测试（注入流不经过接收匹配），所以没有暴露。注入流（推理负载）不受影响。

**F10 的根因与修复（2026-11-30，用户决定按推荐：先逐流确认根因，再修复）**：

1. **否定最初的推测**：在编译副本的接收匹配 6 个分支（未认领到达被覆盖、部分到达、拆分、无 tag、登记被丢、数据不足）埋点，重跑 TR-D 2 层 / T-ToR：卡住，但 6 个埋点一次都没触发。
2. **原因 ①：执行顺序不一致**。在 `StreamBaseline::init()` 埋点记录每个 rank 启动 stream 的顺序：T-ToR 上本地序号 4 的 DP 环中，14 个 rank 按 stream 20 → 22 → 23 启动，2 个 rank 按 20 → 19 → 22 启动；19 需要整个环参与，于是互相等死。T-RO51 上同一负载的顺序也被重排（20、19、22、23、21、17），但 16 个 rank 一致。机制：astra-sim 默认 LIFO，新集合通信插到同一队列中尚未开始的旧集合通信前面，是否插队取决于本地时序；ECMP 使时序在 rank 间错开。**FIX-022**：ns-3 前端把调度改为 FIFO（与 NCCL 在同一通信器上按发起顺序执行一致）。之后 TR-D 2 层在 T-ToR 上完成（130,048 条流，与 T-RO51 相同）。
3. **原因 ②：NVSwitch 不发 PFC**。FIX-022 之后 `tr-m-nccl` 仍卡住：各 rank 顺序已一致，卡在 128 GPU 环的 AllGather，stdout 中 1202 条 `Drop: … Headroom full`，全在服务器 13 的 NVSwitch（节点 141），丢包时入端口积了 3.47 MB、`pfc.csv` 无记录。读代码：`NVSwitchNode` 有入口记账和准入检查，但从不调用暂停/恢复。先把 headroom 计入包长（**FIX-023**，NVLink 端口 27 → 34.6 KB，网络端口不变），仍在同一时刻、同一位置丢 1313 个包，确认是没有反压；**FIX-024**：给 `NVSwitchNode` 加上与 `SwitchNode` 相同的 PFC 暂停/恢复。之后 `tr-m-nccl` 完成：247.0 ms、585,216 条流、无丢包，NVSwitch 发出 7106 次 PFC。
4. 每次埋点都在编译副本中进行，测完撤回并增量编译，二进制与库的哈希恢复到埋点前（另存于临时目录核对）。
5. 回归（最终二进制）：`determinism.py --compare` 三种 CC、1/8 线程与参考相同；`platform.py` 75/75（L1 的 13 个用例与参考逐字节相同，L4 体现 FIX-021）；S2 `cc.py` 35/35、`net.py` 28/28；`dag.py` 20/20；`hpcc_int_sync.py` 3/3。训练矩阵（含 T-ToR 与 `tr-m-nccl`）见下文重跑结果。

**最终训练矩阵（2026-11-30 至 12-02，FIX-021–024 之后，`train.py run --cc hpcc,dcqcn,timely --topo T-RO51_128g,T-ToR_128g`，18 个运行）**：全部跑完、无丢包；TR-D、TR-M 每 GPU 的网络（与 NVLink）字节与理论值相同，`tr-m-nccl` 全网总字节相同。按原判据 73/90（T3 的 15 项、T4 的 6 项未过）；按修订后的判据（5.2 节）90/90。

| 负载 | 拓扑 | HPCC | DCQCN | TIMELY | 内存 |
| --- | --- | --- | --- | --- | --- |
| TR-D（4 层） | T-RO51 | 86.73 ms（1.09 × 估算） | 82.93（1.04） | 83.03（1.04） | 0.50 GB |
| TR-D | T-ToR | 454.15（5.70） | 322.89（4.05） | 338.89（4.25） | 0.51 GB |
| TR-M（2 层，DeepEP） | T-RO51 | 124.05（0.97） | 119.56（0.94） | 119.63（0.94） | 0.18 GB |
| TR-M | T-ToR | 223.82（1.75） | 250.36（1.96） | 231.70（1.81） | 0.18–0.20 GB |
| TR-M（NCCL All-to-All，跨 rail） | T-RO51 | 247.00（1.57） | 253.37（1.61） | 228.60（1.46） | 1.94–1.98 GB |
| TR-M（NCCL） | T-ToR | 320.00（2.04） | 313.52（2.00） | 308.09（1.96） | 1.94–1.96 GB |

（T-RO51 上 TR-D、TR-M 的数值与 FIX-022 之前完全相同：同 rail 时 LIFO 重排虽然改变了执行顺序，但所有 rank 一致，结束时间没有变。）

**多路径下窗口偏长的分析（F11，2026-12-02）**：

1. 单个 DP ReduceScatter（352 MB，16 个 rank 的环，每 rank 15 步、每步 23.5 MB）：T-ToR / T-RO51 = DCQCN 4.70、3.67、4.90（SEED 1–3，均值 4.42），TIMELY 均值 5.07，HPCC 均值 5.08。
2. 只算 ECMP 冲突的期望：T-ToR_128g 每对相邻机架之间每一步有 8 条流，哈希到 16 个 spine，单对最大负载期望 2.07，一步由 8 对中最坏的决定，期望 2.89 倍。实测多出约 1.5 倍。
3. 链路并不忙：spine 端口有流时平均只跑 104–116 Gbps，最忙的端口在 32 ms 里只传了相当于 6.3 ms 线速的数据。按边统计：每条边在 32 ms 中只有 7–8 ms 有流；忙时同机架边 390 Gbps、跨机架边 328 Gbps（最低 252）——ECMP 冲突只让跨机架边降到约 0.8 × 线速。T-RO51 上每条边 6.9 ms 中忙 6.8 ms、386 Gbps。
4. 原因：同一条边上同时有多步的流。T-ToR 上按时间加权，边忙碌时只有 1 条流的占 34%，2 条 27%，3 条 14%，最多 9 条（T-RO51 上始终 1 条）。SimAI 的 `SendFlow` 每一步都建一个新 QP（sport 递增），各 QP 在网卡上轮转发送、平分带宽：上游一旦送得快，这条边上的几步流一起变慢，第一步也要等到很晚才全部到达，下游收不齐就不能发下一步，于是空等，扎堆沿环传播。真实 NCCL 每个通道对每个对端用一个固定的连接（QP）按序发送，后一步排在前一步之后，不会分走前一步的带宽。单一路径下各边速度相同，各 rank 步调一致，问题不出现。
5. `tr-m-nccl` 在 T-RO51 上的 1.46–1.61 倍来自跨 rail All-to-All 经过 spine 的 ECMP 冲突（与 S3.2 L1 中 TP=1、EP=64 的 All-to-All 比线速慢 1.9 倍一致），All-to-All 每对只有一条流，不受 F11 影响；T-ToR 上的 TR-M 同时有 All-to-All 冲突和 DP 环的 F11。
6. 决定（按推荐）：F11 与 S4 计划中的 G4（持久 QP / 每连接固定 sport，`scenario-plan.md` 5.1 节）是同一个建模缺口——真实的 QP 既保证按序，又使路径（sport）固定。S3 不临时修；G4 作为 S4 的第一项，验收时用本节的单个 ReduceScatter（T-ToR / T-RO51 应接近 ECMP 冲突的期望 2.9 倍或更低）与 T-ToR 训练矩阵。**修好之前不在多路径拓扑上做集合通信实验**；单一路径（T-RO51 同 rail）的训练结果、全部推理结果（注入流）不受影响。

**FIX-025 之后（S4.1，2026-12-10）**：F11 的根因是同一连接上多步并发（NcclFlowModel 收到上一步后不检查连接忙标志；包长改为 4096 后“发送完成”在第一个包就报告），按 G4 改为持久连接后重跑本矩阵 90/90：T-ToR 上 TR-D 为 193.79 / 182.75 / 218.19 ms（HPCC / DCQCN / TIMELY，估算的 2.29–2.74 倍，原 4.05–5.70 倍），单个 RS 为 T-RO51 的 3.07–3.17 倍（= 实际 ECMP 冲突）；T-RO51 上基本不变。完整表格与解释见 [s4-baselines.md](s4-baselines.md) 第 3–5、10 节。**上表 T-ToR 与 `tr-m-nccl` 的数值以 s4-baselines.md 为准。**

### 7.5 S3.5 流级依赖驱动（完成，2026-11-28，FIX-020）

`FLOW_FILE` 以 `DAG <n>` 开头时，每行 `id src dst pg dport size start_s ndeps dep… delay_ns`：有依赖的流在 max(`start_s`，最晚依赖完成 + `delay_ns`) 开始；`size 0` 且 `src = dst` 的行是该 GPU 上的屏障（不发数据，用来表示“收齐输入 → 计算 → 发出”）。旧格式不变。所有注入流在建网时按文件顺序分配 sport（每对 GPU 从 10000 起，16 位），分析脚本据此在 `fct.txt` 中找到每条流（生成器把 sport 直接写进 `flows.csv`）。依赖的记账只在子流源 GPU 的 LP 上做，结果与线程数无关。同时修了 S3.2 L5 发现的 sport 回绕问题（集合通信流跳过注入流的端口；端口全被占用时报错）。详见 `simai-fixes.md` FIX-020。

检查：`python3 SimAI-exp/tests/s3/dag.py <输出目录>`，约 5 分钟，20/20：

| 编号 | 结果 |
| --- | --- |
| D1 | 旧格式不变：`determinism.py --compare` 相同，`platform.py l1 --compare` 13 个用例相同，`tests/s2/cc.py` 35/35、`net.py` 28/28 |
| D2 | 链、扇入、扇出、释放时刻、屏障：9 条依赖流的开始时刻与公式逐纳秒相同 |
| D3 | 3000 条流的随机 DAG：1 线程、8 线程、重跑结果相同（哈希 `aeacb203e8e628c9`） |
| D4 | 与 All-to-All 负载同时运行都完成，注入流的 sport 全部可由文件顺序推出；端口回绕时跳过（141,800 条流完成），端口全满时报错 |

第一次运行时 D4 卡住：我写的跳过端口的循环没有上限，测试用例恰好让一对 GPU 的 65536 个端口全被注入流占用，循环找不到空闲端口。加上限和报错后通过；测试改为“留 536 个空闲端口 + 600 次 All-to-All 使端口回绕”和“端口全满时报错”两个用例。

**运行器的配合（S3.8 做）**：运行器现在把 `FLOW_FILE` 固定为空的 `flow.txt`，正式实验要用依赖驱动的推理负载时，需要 spec 能指定流文件（并把它的哈希记入 manifest、参与批次比较）。

### 7.6 S3.6 推理负载（进行中，2026-11-28）

文件：轨迹 `SimAI-exp/workloads/traces/azure-llm-2023/`（CC-BY 4.0，原样复制，附来源 commit 与 SHA-256）；生成器 `SimAI-exp/workloads/generators/infer_flows.py`；指标 `SimAI-runs/analysis/infer_metrics.py`；检查 `python3 SimAI-exp/tests/s3/infer.py <输出目录> [i1] [i2] [i3] [i4]`。

**建模决定**（按推荐）：

| 事项 | 决定 | 依据 |
| --- | --- | --- |
| 轨迹 | Azure LLM inference trace 2023（用户决定）。默认对话轨迹（19,366 个请求，输入均值 1155、输出均值 211 token），`--trace code` 用代码轨迹。只取输入/输出长度，有放回抽样；到达为泊松过程 | Splitwise（ISCA 2024）发布的轨迹 |
| 部署（IN-128） | Prefill：2 个实例 × 32 GPU（服务器 0–3、4–7）；Decode：1 个实例 × 64 GPU（服务器 8–15）；DeepSeek-V3；注意力数据并行（一个请求只在一个 Prefill GPU、一个 Decode GPU 上），MoE 专家并行 | `scenario-plan.md` 4.2 节；DeepSeek 推理系统（Prefill 每单元 4 节点 EP32、DP32，Decode 18 节点 EP144、DP144） |
| 负载 | `--load` = 到达率 / Prefill 能力；能力 = 64 个 Prefill GPU × 每 GPU 吞吐（FLOPs 模型，按轨迹平均输入长度）÷ 平均输入长度 = 305 请求/s（对话轨迹） | 7.3 节 |
| Prefill | 只算时间，不仿真 Prefill 实例内部的 All-to-All：每个请求在其 Prefill GPU 上先来先服务，时长 = 输入 × 每 token 前向 FLOPs / (峰值 × 0.438)。从 −30 s 开始排队，使窗口处于稳态 | FLOPs 模型给出约 5.5k token/s/GPU；DeepSeek 公布每节点 73.7k token/s（含 56.3% 缓存命中），折算实际计算约 4.0k token/s/GPU，同量级 |
| KV Cache | 每个请求一条流，Prefill GPU → Decode GPU，大小 = 输入 × 61 层 × (512 + 64) × 2 B = 输入 × 70,272 B，在 Prefill 结束时开始；Decode GPU 轮转分配 | MLA 的压缩 KV（BF16） |
| Decode | 每个 Decode GPU 跑 `--steps` 个解码步，DeepSeek 的双微批流水（每层：注意力 A、注意力 B、专家 A、专家 B；一个微批通信时另一个计算），用屏障表达“输入到齐且 GPU 空闲 → 计算 → 发出”。分发（FP8，7392 B）与合并（BF16，14336 B）按 DeepEP 低时延内核：每个（token，专家）副本直接发往专家所在 GPU；每个 token 均匀选 8 个不同专家，每 GPU 4 个专家 | DeepSeek 推理系统概述：“dispatch FP8、combine BF16”“dual-batch overlap” |
| Decode 的计算时间与批大小 | 解码受显存带宽限制，计算时间不按 FLOPs 推，而按 DeepSeek 实测标定：每步计算 = 1/21 s（每用户 20–22 token/s），平均分到 61 层 × 2 块 × 2 个微批（每块 195 µs）；每 GPU 批大小按 Little 定律 = 到达率 × 平均输出长度 × TPOT / 64（load 0.8 时 38） | DeepSeek 推理系统概述 |
| 窗口 | 默认 3 个解码步（143 ms），KV 流取 Prefill 结束落在窗口内的请求。3 步约 256 万条流（流文件 150 MB），生成 33 s | 解码每步约 85 万条流，内存约 0.6 KB/流（S3.2 L5） |
| 指标 | KV 传输时间与减速比（相对 `fct.txt` 的独立完成时间）；TTFT = Prefill 结束 − 到达（解析）+ KV 传输时间（即可以开始解码的时刻，按用户的定义含 KV 传输）；TPOT = GPU 在相邻两步最后一层的合并流全部到齐的时间差 | — |

已知简化：Prefill 内部的 All-to-All 不仿真（关注点是 Decode 侧 KV 大流与 All-to-All 小流的冲突）；Decode 批在窗口内固定（新请求加入不改变 All-to-All 的大小分布）；Decode 实例内同一服务器的 GPU 之间走 NVLink。

I1–I2（不需要仿真）6/6：生成的输入/输出长度与轨迹的 KS 距离 0.0070 / 0.0098（1% 临界值 0.0190）；到达间隔与指数分布的 KS 0.0098 < 0.0172；KV 流大小 = 输入 × 70,272；每条合并流的副本数等于对应分发流；每个微批发出约 batch × 8 × 63/64 个副本。

I3–I4（ns-3，T-RO51_128g，2026-11-28）：

| 编号 | 结果 |
| --- | --- |
| I3 只有 KV 流（load 0.2，2 s 窗口，133 次传输） | DCQCN：不与其他传输重叠的 104 次减速比 0.997–1.000（判据 ≤ 1.01）。HPCC：孤立的 99 次 1.058–1.114，均值 1.092——这是 HPCC 在多跳路径上的固有行为（见下），不是负载的问题 |
| I3 只有 Decode（load 0.8，3 步，256 万条流，91 s、731 MB） | TPOT 均值 47.619 ms、P99 47.624 ms，等于标定的计算时间 47.62 ms：双微批流水完全掩盖了 All-to-All |
| I4 KV + Decode，HPCC | load 0.2 / 0.5 / 0.9：每 GPU 批 10 / 24 / 44，窗口内 KV 传输 11 / 19 / 30 次，132 万 / 220 万 / 264 万条流，31 / 62 / 105 s，449 / 650 / 748 MB，全部完成。KV 减速比均值 1.24 / 1.40 / 1.64，P99 1.27 / 1.63 / 1.99；TPOT 均值都是 47.619 ms（P99 ≤ 47.628 ms）。TTFT 主要由 Prefill 排队决定（P50 0.07–0.21 s，P99 0.9–2.0 s） |

**第一次运行 I3 失败（7/8）的原因**：判据“孤立 KV 传输减速比 ≤ 1.05”是按 HPCC 单流 0.94 × 线速定的，实测孤立传输到 1.114。二分把原因缩小到“目标流之前有一个包经过它的某一跳”，进一步定位到 HPCC 的 INT 量化与“取各跳最大值”（`s2-network.md` 7.8 节，`tests/s2/hpcc_int_sync.py`）。代码与 HPCC 原版相同，参数来自 `run.py`，所以是基线的固有行为，不改。I3 改为用 DCQCN 检验“无干扰时按线速传输”，HPCC 只记录。

**观察**（S5 / RC3 要用）：在本窗口、本部署下，Decode 的 All-to-All 每层每个微批只有约 1 MB/GPU，被双微批流水完全掩盖，TPOT 对 KV 大流不敏感；KV 传输本身被 Decode 的 All-to-All 拖慢（load 0.9 时 P99 减速比约 2）。问题三（KV 大流拖慢 Decode 小流）要在更大的 Decode 批、更长的上下文或不掩盖通信的部署下才会体现在 TPOT 上；这是 S5 复现问题三时要设计的条件，不在 S3 解决。

### 7.7 S3.7 训推混合（完成，2026-11-30）

文件：FIX-021（作业只占前 all_gpus 个 GPU）；`infer_flows.py --prefill/--decode` 指定推理所用的 GPU；`train_workload.py` 允许 64 卡（TR-M 为一个 EP 域、没有专家 DP）；检查 `python3 SimAI-exp/tests/s3/mixed.py <输出目录>`（约 1 小时），8/8。T-RO51_128g，HPCC。

| 编号 | 配置 | 结果 |
| --- | --- | --- |
| M1 | TR-D（`all_gpus: 64`）在 128 GPU 拓扑上 | 只有 GPU 0–63 有流量，每 GPU 网络字节 2,246,049,792 = 理论值；窗口 82.22 ms；651 s、306 MB |
| M2 MX-sep | TR-D 在服务器 0–7（64 GPU），推理在服务器 8–15（Prefill 32 GPU、Decode 32 GPU，load 0.8，3 个解码步） | 都完成（807,195 条流，823 s、467 MB）；训练字节 = 理论值。训练窗口 82.22 → 82.22 ms，推理 TPOT P99 47.624 → 47.624 ms，KV 减速比均值 1.585 → 1.586：在 rail-optimized 拓扑上，两个作业的流量走不同的端口，互不干扰 |
| M3 MX-shared | TR-D 在全部 128 GPU，推理流量从同一批 GPU 发出（Prefill 0–63、Decode 64–127） | 都完成（2,818,771 条流，2347 s、1.10 GB）；训练字节 = 理论值。**训练窗口 86.73 → 441.08 ms（5.1 倍）**：每个 DP 集合通信慢约 10 倍（如 L3_mlp 的 ReduceScatter 7.4 → 72.3 ms），环上 22 MB 流的减速比中位数 1.6、P90 10.4、最大 22，环形集合通信被最慢的一步决定。推理 TPOT P50/P99 47.619/47.640 ms（几乎不受影响），KV 减速比均值 2.54、P99 8.96 |

M3 的训练变慢是否真实：采样时刻 HPCC 速率低于 100 Gbps 的训练流，其源网卡平均正在发送 353 Gbps，且这些流都流向 Decode GPU，后者的下行端口同时承受 56 路 All-to-All 扇入和 KV 大流；HPCC 是对真实拥塞的反应，不是链路空闲时压速率。即：共用网卡时，训练大流与推理流量（Decode All-to-All 扇入、KV 大流）在 Decode GPU 的下行端口上争用，同步的环形集合通信把尾部放大。这是 RC3 / 联合评估要研究的现象；倍数受 CC（HPCC 的多跳利用率，`s2-network.md` 7.8）和窗口长度影响，S5 复现问题时再按 3 种 CC、多 SEED 定量。

### 7.8 S3.8 指标、资源与定稿

**指标脚本**：

- `python3 SimAI-runs/analysis/metrics.py <运行目录> [--flows <生成目录>] [--json 输出]`：窗口状态与结束时间；按负载行和列（前向 / 输入梯度 / 权重梯度）的集合通信总时间（CCT）与未被掩盖的部分（读 SimAI 自己的 `ncclFlowModel_EndToEnd.csv`）；按大小和类别（集合通信 / KV / 分发 / 合并）的 FCT 减速比 P50/P99；交换机间端口的不均衡度（每台交换机最忙端口字节 / 平均，1 为均衡）。
- `python3 SimAI-runs/analysis/infer_metrics.py <生成目录> <运行目录>`：KV 传输时间与减速比、TTFT（Prefill 结束 − 到达 + KV 传输）、TPOT（相邻两步最后一层合并流全部到齐的时间差）。

**资源估算**（本机，8 线程；内存为单次运行的峰值，上限 6 GB）：

| 负载 | 拓扑 | 流数 | 内存 | 耗时 |
| --- | --- | --- | --- | --- |
| TR-D 128g，4 层 | T-RO51 | 26 万 | 0.50 GB | 400–520 s（单独运行；与其他仿真并行时约 2 倍） |
| TR-D 128g，2 层 | T-ToR | 13 万 | 0.33 GB | 273 s |
| TR-M 128g，2 层（DeepEP） | T-RO51 | 1.5 万 | 0.18 GB | 190–260 s |
| TR-M 128g，2 层（NCCL All-to-All，跨 rail） | T-RO51 / T-ToR | 59 万 | 1.94–1.98 GB（约 3 KB/流：SimCCL 的 All-to-All 流模型每条流存 63 个前驱） | 780–1055 s |
| IN，3 个解码步，load 0.8–0.9 | T-RO51 | 256–264 万 | 0.73–0.75 GB | 90–105 s |
| MX-shared（TR-D 128g 4 层 + IN 3 步） | T-RO51 | 282 万 | 1.10 GB | 2347 s |
| 100 万条 4 KB 注入流 | T-RO51 | 100 万 | 0.72 GB | 30 s |

内存不再是限制：每条流的边际约 0.25 KB（注入流）、1.2 KB（环）、3 KB（SimCCL 的 All-to-All），本机 6 GB 上限内可跑约 500 万条流。耗时由包数和事件数决定（约 1.6 GB/s 仿真流量），是 S5 与课题实验规模的主要约束：一组“3 CC × 5 SEED”的 TR-D 4 层实验约 2 小时，MX-shared 约 10 小时，可以用更少层数或更短窗口折中（层数、解码步数都是生成器参数）。

**S3.8 回归（最终二进制：FIX-019–024，2026-12-02）**：

| 测试 | 结果 |
| --- | --- |
| `determinism.py --compare SimAI-exp/tests/regress/determinism-ref.txt` | 三种 CC、1/8 线程与参考相同（参考不需要更新） |
| `tests/s3/platform.py`（L1 `--compare l1-ref.txt`、L2–L6） | L1 48/48（13 个用例与参考逐字节相同）；L2–L6 31/31（L4 体现 FIX-021） |
| `tests/s2/cc.py`、`net.py`、`hpcc_int_sync.py` | 35/35、28/28、3/3 |
| `tests/s3/models_check.py`、`dag.py`、`mixed.py` | 9/9、20/20、8/8 |
| `tests/s3/train.py run`（18 个运行） | 按修订判据 90/90（上表） |
| `tests/s3/infer.py` | I1–I4 全部通过（I3 的 DCQCN 判据与 HPCC 记录、I4 三档负载），数值与 FIX-022/024 之前相同 |
| `tests/runner/test_runner.py` | 144/144 |

**S3 的结论**：训练（TR-D、TR-M）、推理（IN）、训推混合（MX-sep、MX-shared）四类负载都能在 ns-3 上生成、运行和统计，流量与理论值逐字节相同，计算时间有公开数据支撑，资源可控。S3 期间修复的平台错误：FIX-019（TP=1 的 EP 组）、FIX-020（依赖驱动与 sport 回绕）、FIX-021（作业只占部分 GPU）、FIX-022（集合通信执行顺序）、FIX-023（PFC headroom）、FIX-024（NVSwitch 的 PFC）。移交 S4：F11 / G4（持久 QP、按序发送、固定路径），以及 G5（优先级）、G9（不连续放置）。
