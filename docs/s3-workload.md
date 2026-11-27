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
| **F9** | **TP=1 时 EP 组、DP_EP 组为空，`ALLTOALL_EP` 等静默出错**（S3.2 L1 实测） | SimCCL `src/mock/v2.30/MockNcclGroup.cc` 构造函数：EP、DP_EP 组从 TP 组拼出，TP 组只在 TP > 1 时建立 | TP=1、EP=8/64：`ALLTOALL_EP` 一条流都不发；TP=1、EP=8：`ALLGATHER_DP_EP` 落在 128 GPU 的错误组上；运行都显示 `finished`。DeepSeek 式 MoE（TP=1、EP 跨机）的 All-to-All 全部丢失 | **平台错误，S3 暂停，等用户决定修法**（第 6 节） |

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
| **S3.2** | 平台负载能力核查（ns-3，小规模） | 第 5.1 节 L1–L6 的结果 | S3.1 | **暂停**：L1 发现 F9（平台错误），等用户决定 |
| **S3.3** | 计算时间模型 | 每层 FLOPs 公式、H100 峰值与效率的来源、与公开训练吞吐的对照 | — | 未开始 |
| **S3.4** | 训练负载 TR-D、TR-M | 生成器 `train_workload.py`；128/256/512 GPU 的负载；5.2 节 T1–T4 通过 | S3.2、S3.3 | 未开始 |
| **S3.5** | 流级驱动按依赖触发（G1，平台修改） | `FLOW_FILE` 扩展（旧格式结果不变）；5.3 节 D1–D4 通过 | S3.2 | 未开始 |
| **S3.6** | 推理负载 IN | 轨迹与长度分布；生成器 `infer_flows.py`；5.4 节 I1–I4 通过 | S3.3、S3.5 | 未开始 |
| **S3.7** | 训推混合 MX（G3、G9） | 训练作业只占部分 GPU；MX-sep、MX-shared 跑通；5.5 节 M1–M3 | S3.4、S3.6 | 未开始 |
| **S3.8** | 指标、资源与定稿 | `SimAI-runs/analysis/metrics.py`（CCT、FCT slowdown、TTFT/TPOT、链路不均衡度）；资源估算表；回归（确定性、S2 测试、运行器）；第 7 节结果 | 全部 | 未开始 |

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
| T3 | 窗口时间 | 窗口完成时间与解析估算（计算时间 + 未被重叠的通信时间，通信按线速算）同量级，偏差有解释 |
| T4 | 资源 | 内存、耗时与估算一致（5.2 节资源估算的公式：0.2 GB + 每条流 2.4 KB） |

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
| 推理轨迹用 Azure 还是 Mooncake | S3.6 中定（Azure 2023 的对话、代码两份轨迹各约 2 万、9 千条请求，平均输入约 1K、2K token；Mooncake 是长上下文） |
| 训练只占部分 GPU（G3）的实现方式 | S3.2 的 L4 之后定 |
| **F9 怎么修（用户决定）** | SimCCL 是上游子模块（aliyun/SimCCL），没有 fork。可选：① fork SimCCL（像 ns-3 一样建 `SimCCL-e2e`），在构造函数里 TP=1 时把每个 rank 当作单独的“TP 组”来拼 EP、DP_EP 组（推荐，改动约 10 行，TP>1 时不变）；② 把 mock 复制进 SimAI 仓库，改 `build.sh` 的来源；③ 不修，TR-M 只用 TP≥2（DeepSeek-V3 实际训练是 TP=1，不推荐） |

## 7. 交付物与结果

### 7.1 S3.1 环境（完成，2026-11-27）

- `~/venvs/aicb-cpu`：`torch 2.5.1+cpu`、`numpy 1.26.4`、`pandas 2.2.3`；重建：`SimAI-exp/env/setup_aicb_venv.sh`（依赖 `requirements-aicb.txt`）。
- AICB 试生成：LLaMA-70B 类（`--frame Megatron`，128 GPU、TP8、GA4）1302 项，所有计算时间为 1，DP 通信只有第一项（F1、F3）；DeepSeek 模式崩溃（F2）；Megatron MoE（TP1、EP64）出现 TP=1 的 470 MB `ALLGATHER`（F4）。输出已移出子模块。

### 7.2 S3.2 平台负载能力（暂停，2026-11-27）

T-RO51_128g，HPCC，单层负载，每 GPU 16 MiB：

| 负载 | 流数 | 每条流 | 对端 | 结论 |
| --- | --- | --- | --- | --- |
| `ALLTOALL_EP`，TP=8、EP=8 | 896 = 128 × 7 | 2 MiB = 16 MiB / 8 | GPU 0 → 8、16…56（同 rail 8 台服务器） | 正确；完成 374.6 µs（最忙网卡 14 MiB，线速约 297 µs，HPCC η=0.95 约 313 µs） |
| `ALLTOALL_EP`，TP=1、EP=8 / 64 | **0** | — | — | **F9** |
| `ALLGATHER_DP_EP`，TP=8、EP=8 | 128 | 8 MiB | GPU 0 → 64（DP_EP 组 2 GPU） | 正确 |
| `ALLGATHER_DP_EP`，TP=1、EP=8 | **130,048** | 16 KB | GPU 0 → 1、9（128 GPU 的组） | **F9** |

