# S4 其余基线：范围、拆分、测试方案

> 上游：[scenario-plan.md](scenario-plan.md) 第 5 节（S4 的内容与验收标准）、[s3-workload.md](s3-workload.md) 7.4 节（F11）。
> 平台修改登记在 [simai-fixes.md](simai-fixes.md)。

## 1. S4 要回答什么

1. 集合通信在多路径拓扑上的结果是否可信（F11 / G4：持久连接、按序发送、固定 sport）。
2. RC2 的基线能否在平台上运行、行为是否符合各自的设计：普通 ECMP（每连接固定 sport）、静态多 QP（QP 扩展）、理想 sport 分配（参考上界）。逐包喷洒（G10）可选，S4 不做。
3. RC3 的基线能否运行：网卡默认轮转、静态双优先级（G5：pg 来自流属性、网卡按优先级调度）、框架层调度（ByteScheduler 式）、coflow 排序（Sincronia 式）。
4. 不连续放置（G9）。

验收（`scenario-plan.md` 第 5 节）：每个基线有独立的功能测试，在 TR-μ 上行为符合其设计。

## 2. 拆分

| 编号 | 内容 | 状态 |
| --- | --- | --- |
| S4.1 | G4 / F11：持久连接（每个通信器、通道、对端一个 QP，sport 固定），消息在 QP 上按序发送；“发送完成”按每条消息的最后一个包判定 | **完成**（FIX-025；期间 FIX-026、027） |
| S4.2 | RC2 基线：ECMP（S4.1 的默认行为）、静态多 QP、理想 sport 分配；功能测试 | **完成**（FIX-028，`tests/s4/rc2.py` 22/22） |
| S4.3 | G9 不连续放置（按服务器换号的拓扑视图） | **完成**（`tools/place_topology.py`、`topo/placed/`，`tests/s4/place.py` 8/8） |
| S4.4 | G5 优先级通道：注入流的 pg 生效、网卡与交换机按优先级调度；静态双优先级 | **完成**（FIX-029，`tests/s4/prio.py` 12/12）；网卡限速模型待用户决定（第 7 节） |
| S4.5 | RC3 框架层基线：ByteScheduler 式、Sincronia 式 | **完成**（FIX-030，`tests/s4/fw.py` 11/11） |
| S4.6 | 回归、T-RO51/T-ToR 训练矩阵重跑、文档定稿 | **完成**（第 10 节；矩阵 90/90） |

## 3. S4.1 F11 的根因（2026-12-10）

S3 的推测是“每步一个新 QP，各 QP 在网卡上轮转、平分带宽”。读代码并实测后确认，**直接原因是 SimAI 自己的按连接串行机制没有生效**：

1. NcclFlowModel 有按连接串行的设计：`pQps->peer_qps[(通道, 源, 目的)]` 是忙标志，`peer_wating_tasks` 是等待队列，收到 `PacketSentFinshed`（发送完成）后才发同一连接上的下一条流。但这只用于集合通信开始时同一通道的后续 chunk；**环上收到上一步数据后触发的下一步**（`PacketReceived` → `insert_packets`）不检查忙标志，直接发出。
2. 前端的“发送完成”也不对：`QbbNetDevice` 对“包长 < 9000 字节”的包调用发送回调，前端在一条流的**第一个**这种包发出时就报告发送完成。原设计依赖 9000 字节的包长（只有最后一个不满的包小于 9000；流长恰好是 9000 的整数倍时永远不报告），S2 把包长改为 4096（RoCE MTU）后，每个数据包都满足条件，于是第一个包发出就算发送完成。
3. 实测（DCQCN，单个 DP ReduceScatter 352 MB，16 个 rank，SEED 1）：T-ToR_128g 上同一对 GPU 的相邻两步流有 1118/1792 次在时间上重叠，后一步最早在前一步开始后 40 ns 就开始；T-RO51_128g 上 0 次。窗口 36.98 ms 对 7.21 ms（5.13 倍）。

真实 NCCL：每个通道对每个对端一个连接（IB/RoCE 上为一个或 `NCCL_IB_QPS_PER_CONNECTION` 个 QP），同一连接上的消息按提交顺序发送，后一步排在前一步之后；RoCE v2 的 UDP 源端口由 QP 决定，QP 存活期间不变，所以同一连接的各步走同一条路径（ECMP 冲突逐步重复）。

## 4. S4.1 的修改方案（FIX-025）

- **连接**：前端按（通信器 `comm_ps`、通道、源、目的、是否 NVLS）建立连接，第一次使用时分配 sport（从 `portNumber` 计数器取，跳过注入流的端口），之后不变。通信器身份由 `Sys.cc` 传给 NcclFlowModel，写入 `ncclFlowTag.comm`。
- **消息按序**：ns-3 的 `RdmaQueuePair` 增加消息队列。新消息提交到已存在（还有未确认数据）的 QP 时追加到它的字节流末尾，CC 状态、序号、接收端 QP 都延续；QP 的全部数据被确认后照旧结束并删除，之后的新消息用同一个 sport 新建 QP（与原来每条流从线速开始的行为相同）。包不跨消息（每条消息单独分段，最后一个包可以不满），与 RDMA 的 WQE 一致。
- **完成**：每条消息的最后一个包发出时报告发送完成，ACK 越过消息末尾时报告该消息完成（`fct.txt` 每条消息一行，开始时刻为提交时刻）。接收端 QP 只在整个 QP 结束时删除。
- 注入流（FLOW_FILE）不变：每条流一个 QP、各自的 sport。

验收：单个 ReduceScatter 在 T-ToR 上相对 T-RO51 接近 ECMP 冲突的期望（约 2.9 倍）或更低；同一连接上的流不再重叠；单一路径结果的变化要解释；全部回归。

## 5. S4.1 的验证（2026-12-10）

检查：`python3 SimAI-exp/tests/s4/conn.py <输出目录> [k1] [k2] [k3] [k4]`，约 20 分钟，**22/22**。

| 编号 | 内容 | 结果 |
| --- | --- | --- |
| K1 | 只有注入流的运行（3 种 CC 的 15 打 1、T-ToR 置换、DAG）与 FIX-025 之前逐字节相同（`tests/s4/k1-ref.txt`，用修改前的二进制保存） | 5/5 相同 |
| K2 | 单个 DP ReduceScatter（352 MB），T-RO51_128g 与 T-ToR_128g，DCQCN，SEED 1–3 | 全部完成；每对 GPU 只有 1 个 sport（一个通道）；每个 QP 上的消息按提交顺序完成。T-ToR / T-RO51 = **3.17、3.09、3.07**（修改前 SEED 1 为 5.13），对应每个 SEED 实际的 ECMP 冲突：最忙的 ToR 上行口上有 3 条连接（3.07、3.05、3.04，按端口字节折算，含包头约 1.5%）。剩下的慢只来自 ECMP 冲突本身 |
| K3 | TP 8、EP 8 时，EP All-to-All 与 DP AllReduce 经过同样的 112 对 GPU | 各自 1 个 sport，同时运行时每对 2 个：不同通信器不共用连接 |
| K4 | T-ToR 的 ReduceScatter，1 线程与 8 线程 | 内容相同 |

T-RO51 上的窗口与修改前完全相同（7213.19 µs，三个 SEED 相同）：同 rail 时环上各 rank 步调一致，同一连接上本来就只有一步在发。

**单一路径结果的变化**（`determinism.py`，P0 拓扑，16 GPU 的 TP AllReduce，每对 GPU 240 条 chunk 流）：DCQCN 1.971 → 1.944 ms（−1.3%），TIMELY 1.966 → 1.946 ms（−1.0%），HPCC 2.488 → 2.039 ms（−18%）。原因：修改前即使在单一路径上，每对 GPU 也平均有约 5 个 QP 同时在发（按时间加权，DCQCN 4.7、HPCC 5.1，最多 16 个），每个新 QP 都从线速和满 BDP 窗口起步；HPCC 对这种人为的并发反应最重。修改后一对 GPU 一个连接，消息排队按序发送，与 NCCL 一致。参考哈希已按新二进制重存（`determinism-ref.txt`，旧参考在修改前的二进制上复现过）。

**多路径上结果的变化方向**：凡是集合通信经过 ECMP 的场景，修改前的“每步、每个 chunk 一个新 sport”相当于把一个连接的流量逐流喷洒到所有等价路径上，掩盖了 ECMP 冲突。例：`platform.py` L2 的 `ar_dp_tp1`（TP=1，128 GPU 一个环，每 8 步有一跳跨服务器且跨 rail，经过 spine），T-RO51_128g、HPCC：修改前 1.230 ms，修改后 1.863 ms（+51%）。修改前每个跨服务器连接用了 254 个不同的 sport，最忙的 ASW 上行口只承载约 1.2 个连接的字节；修改后每个连接 1 个 sport，128 个连接按哈希落到上行口，最忙的承载 5 个（128 个球放进约 128 个桶，最大值的期望约 4–5）。即：修改后多路径上的集合通信变慢是 ECMP 冲突如实出现；单一路径上基本不变（K2 的 T-RO51 完全相同）。

| 测试（FIX-025、FIX-026 之后） | 结果 |
| --- | --- |
| `determinism.py` | 三种 CC 1/8 线程相同；与修改前不同（见上），已存新参考 |
| `platform.py l1 --compare l1-ref.txt` | 13 个用例中 10 个与修改前逐字节相同；3 个（`rs_dpep_tp8_ep4`、`ag_dpep_tp1_ep8`、`rs_dpep_tp1_ep16`）的结束时刻、流数、字节都与修改前相同，只是 `fct.txt` 的 sport 列不同（修改前每对 GPU 用 3–15 个 sport，修改后 1 个）。已存新参考（`--save`），其余 L1 检查 35/35 |
| `platform.py` L2–L6 | 31/31 |
| S2 `cc.py`、`net.py`、`hpcc_int_sync.py` | 35/35、28/28、3/3（只用注入流，与修改前相同） |
| `models_check.py`、`dag.py` | 9/9、20/20（D1 用新的确定性与 L1 参考） |
| `infer.py` | I1–I4 通过，数值与 S3 相同（注入流） |
| `tests/runner/test_runner.py` | 144/144；加 `sport_plan` 后 149/149 |

**期间发现并修复的两处 MTP 竞争**（SimAI 原有）：第一轮回归中 `platform.py` L2 出现过两次段错误、一次卡死（同一配置是确定的，只能来自线程竞争）。逐一检查前端的全局容器后发现 `SendFlow` 末尾一条调试日志在临界区外用 `operator[]` 往共享 `std::map` 插入（FIX-027），另有 `boostedTick()` 的检查-使用竞争（FIX-026）。两处都修复，结果不变；之后完整回归中没有再出现（专门复现 132 次也未出现，不能逐次确认原因，登记在 `simai-fixes.md` 待处理问题中继续观察）。

## 6. S4.2 RC2 基线（FIX-028）

RC2 的定位是“发送端自己解决 ECMP 冲突、不依赖交换机”（`scenario-plan.md` 第 2 节）。基线都建在 S4.1 的持久连接上，只改发送端：

| 基线 | 做法 | 平台开关（run.conf，运行器 spec 的 `conf`） |
| --- | --- | --- |
| ECMP（默认） | 每个连接一个 QP，sport 在第一次使用时按计数器分配，路径由交换机哈希决定（不同 SEED 哈希种子不同） | 默认 |
| 静态多 QP（QP 扩展，Meta 的做法） | 每个连接 K 个 QP、各自的 sport；每条消息平分到 K 个 QP（NCCL `NCCL_IB_SPLIT_DATA_ON_QPS=1`），或整条消息轮流放到各 QP（`=0`） | `QPS_PER_CONNECTION K`、`QP_SPLIT 1/0` |
| 理想 sport 分配（参考上界） | 两遍：第一遍用 `CONN_OUTPUT_FILE` 写出本负载全部连接的每个 QP 及其字节数；第二遍以它为 `SPORT_PLAN_FILE`，仿真开始前按字节从大到小，给每个跨服务器的 QP 在 32768 起的 256 个空闲 sport 中选一个，使其路径（按网卡选口和各交换机的 ECMP 哈希逐跳推出）上负载最大的链路在加上它之后最小。结果确定、与线程数无关 | `CONN_OUTPUT_FILE`、`SPORT_PLAN_FILE` |

说明：理想分配按整个运行的总字节平衡，不看时间上的先后，是贪心近似（不是最优解）；作参考上界用。平台只加了两个只读查询（`SwitchNode::EcmpEgress`、`RdmaHw::NicIdxFor`，与转发时的计算相同），不改变转发。

**验证**（`python3 SimAI-exp/tests/s4/rc2.py <输出目录>`，约 50 分钟；单个 DP ReduceScatter 352 MB，DCQCN，T-ToR_128g 对 T-RO51_128g）：

| 编号 | 内容 | 结果 |
| --- | --- | --- |
| Q1 | 静态多 QP，`QPS_PER_CONNECTION 4`、`QP_SPLIT 1` | 每对跨机架 GPU 4 个 sport，每个 QP 承载每条消息的 1/4。T-ToR / T-RO51 = 1.92、1.42、1.91（SEED 1–3；1 个 QP 时 3.17、3.09、3.07），对应最忙上行口 1.78、1.28、1.78 个连接的字节：QP 扩展把冲突摊薄但不能消除 |
| Q2 | `QP_SPLIT 0` | 每个连接的消息按提交顺序轮流使用 4 个 QP |
| Q3 | 理想 sport 分配（以 SEED 1 的 `conn.txt` 为计划） | `conn.txt` 的 128 个 QP 字节与 `fct.txt` 逐一相同；T-ToR / T-RO51 = **1.06、1.01、1.06**，最忙上行口 1.04–1.06 个连接（含包头与反向 ACK）：达到无冲突的上界 |
| Q4 | Q1、Q3 的设置下 1 与 8 线程 | 见下 |

## 7. S4.4 优先级通道（G5，FIX-029）

- **开关**：`PRIORITY_SCHED 1` 时网卡在可发送的 QP 中先发 pg 小的（同一 pg 内仍轮转），交换机出口队列 1–7 按严格优先级（小的先发，队列 0 仍最高，留给 ACK 等控制包）；`0`（默认）为原来的轮转，结果与修改前逐字节相同。`COLL_PG`（默认 3）是集合通信流的 pg；注入流的 pg 写在 FLOW_FILE 中，`infer_flows.py --pg dispatch=1,combine=1,kv=3` 按类别指定。PFC、ECN 本来就按队列（pg）工作。
- **RC3 的“静态双优先级”基线** = `PRIORITY_SCHED 1` + 推理小流（Decode 的分发/合并）pg 1、其余 pg 3；“网卡默认轮转”= `PRIORITY_SCHED 0`。

验证（`python3 SimAI-exp/tests/s4/prio.py <输出目录>`，约 10 分钟，12/12；T-RO51_128g，SEED 1）：

| 编号 | 场景 | DCQCN | TIMELY | HPCC |
| --- | --- | --- | --- | --- |
| P1 网卡 | GPU 0 先发 64 MiB（pg 3）给 GPU 8，100 µs 后发 16 MiB（pg 1）给 GPU 16，交换机上不共用端口 | pg 1 减速比 轮转 1.99 → 严格 **1.00** | 1.99 → **1.00** | 2.01 → 1.34 |
| P2 交换机 | GPU 8（pg 3）与 GPU 16（pg 1）发往 GPU 0，共用 ASW 的一个出口 | 2.39 → **1.00** | 3.06 → **1.00** | 1.98 → **3.65**（变差） |
| P3 | `COLL_PG 2` 的 ReduceScatter | 交换机上只有队列 2 有数据 | | |

**HPCC 的两个现象**（基线固有，按规则 7 不改，记录）：

1. P2：HPCC 的 INT 记录整个出口端口的队列字节和发送字节（`switch-node.cc` `PushHop(..., GetNBytesTotal(), ...)`，与 HPCC 原版仿真器相同；HPCC 论文假设每个端口一个队列）。严格优先级下被饿住的 pg 3 队列持续积压，pg 1 流的 HPCC 看到的是这部分积压，于是把 pg 1 的速率压低——优先级反转。这说明 HPCC 与多优先级队列直接组合有冲突，RC3（及与 RC1 联合）要处理。
2. P1：网卡按“上一个包的**实际**开始时刻 + 间隔”给 QP 限速（HPCC 原版仿真器的语义，FIX-018 保留）。pg 1 的 HPCC 速率约 393 Gbps（略低于线速）时，间隔里留出的空隙会让网卡插发一个 pg 3 的包，pg 1 要等它发完，这段等待不补回：pg 1 实得约 293 Gbps。DCQCN、TIMELY 在无拥塞时速率就是线速，没有空隙，不受影响。真实网卡的令牌桶限速会把等待期间的令牌攒下来（突发至少一个包），长期速率不受影响——这是网卡模型的局限。**已由 FIX-031 解决**（2026-12-11，令牌桶、桶深一个包，默认）：P1 HPCC 的 pg 1 减速比 1.34 → 1.07（= HPCC 单流自身）。

## 8. S4.3 不连续放置（G9）

SimAI 的作业总在 GPU 0..all_gpus−1 上（FIX-021），而 SimCCL 的组、NVSwitch 编号（服务器 s 的 NVSwitch 是 G+s）都按节点号推出，直接在前端做 rank → GPU 映射要改很多处。**做法：不改仿真器，给拓扑换编号**。`SimAI-exp/tools/place_topology.py <拓扑> --servers 0-7,32-39 --out <新拓扑>` 把列出的服务器依次编为 0、1、…，其余按原顺序排在后面；每台服务器的 GPU 保持本地序号、NVSwitch 随之换号；交换机编号和链路行的顺序不变，所以每个节点的设备顺序不变、网络是同一张图，只有 GPU/NVSwitch 的编号（以及由编号决定、进入 ECMP 哈希的 IP）变了。按服务器粒度放置（调度器分配整台服务器，TP 组仍在服务器内）。旁边的 `.placement` 文件记录源拓扑的 SHA-256 与服务器顺序。

放置视图放在 `SimAI-exp/topo/placed/`，由该目录的 `gen.sh` 生成（不手改）：

| 文件 | 含义 |
| --- | --- |
| `T-RO25_512g_j16-halves` | 128 GPU 的作业占 SU0 的服务器 0–7 和 SU1 的 32–39（每个 rail 的 DP 环有 2 跳经过 spine） |
| `T-RO25_512g_j16-alt` | 同样的服务器，rank 在两个 SU 之间交替（环上每一跳都经过 spine） |

验证（`python3 SimAI-exp/tests/s4/place.py <输出目录>`，约 30 分钟，8/8）：

| 编号 | 内容 | 结果 |
| --- | --- | --- |
| G1 | 两个视图与源拓扑在换号下同构 | 1536 条链路逐一对应（速率、时延相同），`check_topology.py` 通过 |
| G2 | 128 GPU 作业（TP 8）的单个 DP ReduceScatter（352 MB），DCQCN，SEED 1，T-RO25_512g | 三种放置都完成，128 个 GPU 各发 346,030,080 字节。经过 spine 的连接数：连续 0、两半 16（每个 rail 2 跳 × 8）、交替 128（16 × 8），与设计一致。窗口：连续 7213 µs；两半 7222 µs（1.00，16 个连接落在不同上行口）；交替 16712 µs（2.32，最忙上行口 2.04 个连接）——不连续放置使 RC2 的 ECMP 冲突出现在 T-RO25 上 |

## 9. S4.5 RC3 框架层基线（FIX-030）

| 基线 | 平台做法 | 开关 |
| --- | --- | --- |
| ByteScheduler 式（框架层调度） | 每个 GPU 一个发送调度器（“门”）：注入流切成 `FW_CHUNK_BYTES` 的块，集合通信的消息整条；按类别优先级（注入流用 FLOW_FILE 中的 pg，集合通信用 `COLL_PG`，小的先）再按就绪顺序放行，已放行未确认的字节不超过 `FW_CREDIT_BYTES`（ByteScheduler 的 credit）。网络只看到一个优先级（pg 3）。块提交到该流自己的 QP（持久，sport 不变）；一条注入流在 `fct.txt` 中仍是一行（开始 = 就绪时刻，大小 = 整条流） | `FW_SCHED 1`、`FW_CHUNK_BYTES`（默认 1 MiB）、`FW_CREDIT_BYTES`（默认 4 MiB） |
| Sincronia 式（coflow 排序） | 中心协调器每 `FW_TICK_NS`（默认 1 µs）运行一次（公共 LP 上的事件，决策与线程数无关）：对活跃 coflow 按其未完成流在各 GPU 上行、下行上还要传的字节用 BSSI（Bottleneck-Select-Scale-Iterate，单位权重）排序；这期间就绪的流取其 coflow 名次对应的 pg（名次 0–4 → pg 1–5，其后 pg 6），由网卡和交换机的严格优先级执行（需 `PRIORITY_SCHED 1`）；集合通信保持 `COLL_PG`（建议 7）。coflow 来自 `COFLOW_FILE`（`infer_flows.py` 输出 `coflows.txt`：KV 按请求，分发/合并按（步、层、微批））；`SINC_LOG_FILE` 可记录每个决策 | `FW_SCHED 2`、`COFLOW_FILE`、`FW_TICK_NS`、`SINC_LOG_FILE` |

简化（与原论文的差别）：ByteScheduler 的 credit 与块大小在原系统中用贝叶斯优化自动调，这里是固定参数；集合通信的消息不再切块。Sincronia 的流一经开始就保持自己的 pg（原系统在 coflow 顺序变化时会改在途流的优先级），且协调器有 1 µs 的决策间隔；coflow 的“剩余字节”在流完成时整条扣除。

验证（`python3 SimAI-exp/tests/s4/fw.py <输出目录>`，约 15 分钟，11/11；T-RO51_128g，DCQCN）：

| 编号 | 内容 | 结果 |
| --- | --- | --- |
| F1 | ByteScheduler 式，块 512 KiB、credit 2 MiB：GPU 0 先发 128 MiB（类别 pg 3）给 GPU 8，100 µs 后发 32 MiB（pg 1）给 GPU 16 | pg 1 流减速比 1.99（不加门，网卡轮转）→ **1.10**（上界 (32+2×2)/32 = 1.125）；网络上只有队列 3 有数据；每条流一行 `fct.txt` |
| F2 | 集合通信经过门 | DP ReduceScatter 窗口 7213 → 7213 µs、字节相同；EP All-to-All（TP 1、EP 8）896 条流相同、42 → 136 µs（credit 2 MiB 时每个 GPU 的消息基本逐条放行，是 credit 的代价） |
| F3 | Sincronia 式：X = {0→8 10 MiB}，Y = {0→16 6 MiB，24→8 6 MiB}，Z = {32→8 3 MiB} 同时就绪 | 协调器给出 Z、Y、X → pg 1、2、3（BSSI 手算一致；按总字节最小优先会是 Z、X、Y）；Z 减速比 1.01。Y 的 24→8 为 4.13、X 为 1.66：Z 占用 GPU 8 的端口时 Y 的这条流在交换机排队、被 ECN 标记，DCQCN 把它压下去且恢复慢；X 稍后以线速开始，用掉了 Y 没用上的带宽（交换机严格优先级是“可发就发”）——拥塞控制与严格优先级的相互作用，RC3 要面对 |
| F4 | 600 条流的随机 DAG（含 coflow），两种模式，1 与 8 线程 | 都完成，内容相同 |

第一次运行 F1、F3 的判据写错（F1 漏算了 pg 1 流尾部与低优先级块共享网卡的部分，F3 没考虑拥塞控制），已按上面的机制改判据；F4 的 ByteScheduler 模式第一次断言失败，是我写的放行在 QP 完成回调中同步提交了同一 QP 的下一块（QP 已全部确认、尚未删除），改为零延迟的新事件后通过。

## 10. S4.6 最终回归与训练矩阵

**最终回归**（2026-12-10，`build.sh` 完整编译的二进制，含 FIX-025–030，全部默认设置下）：

| 测试 | 结果 |
| --- | --- |
| `determinism.py --compare`（FIX-025 后的参考） | 三种 CC、1/8 线程相同 |
| `platform.py l1 --compare`（FIX-025 后的参考）、L2–L6 | 48/48、31/31 |
| `tests/s4/conn.py`、`rc2.py`、`prio.py`、`place.py`、`fw.py` | 22/22、22/22、13/13、8/8、11/11 |
| S2 `cc.py`、`net.py`、`hpcc_int_sync.py` | 35/35、28/28、3/3 |
| `models_check.py`、`dag.py`、`infer.py` | 9/9、20/20、16/16 |
| `tests/runner/test_runner.py` | 149/149 |

本轮没有再出现段错误或卡死（FIX-026/027 之后）。

**训练矩阵**（`train.py run --cc hpcc,dcqcn,timely --topo T-RO51_128g,T-ToR_128g`，在冻结的 FIX-029 二进制上运行；FIX-030 只改 `FW_SCHED` 非 0 的路径，默认设置结果相同）：**90/90**，18 个运行全部完成、无丢包，每 GPU 网络与 NVLink 字节与理论值相同。窗口（ms，括号内为 S3 的值，即 FIX-025 之前）：

| 负载 | 拓扑 | HPCC | DCQCN | TIMELY | 内存 |
| --- | --- | --- | --- | --- | --- |
| TR-D（4 层） | T-RO51 | 86.73（86.73） | 83.00（82.93） | 83.04（83.03） | 0.41 GB（0.50） |
| TR-D | T-ToR | **193.79**（454.15） | **182.75**（322.89） | **218.19**（338.89） | 0.41 GB |
| TR-M（DeepEP） | T-RO51 | 123.53（124.05） | 119.56（119.56） | 119.63（119.63） | 0.18 GB |
| TR-M | T-ToR | 197.60（223.82） | 236.64（250.36） | 213.32（231.70） | 0.17–0.20 GB |
| TR-M（NCCL，跨 rail） | T-RO51 | 229.17（247.00） | 234.56（253.37） | 227.58（228.60） | 1.80 GB（1.95） |
| TR-M（NCCL） | T-ToR | 297.16（320.00） | 299.49（313.52） | 303.27（308.09） | 1.77–1.80 GB |

- 单一路径（T-RO51 上的 TR-D、TR-M）基本不变（≤ 0.4%）：同 rail 时环上各 rank 步调一致，同一连接上原本就只有一步在发。
- T-ToR 上的 TR-D：估算的 5.70/4.05/4.25 倍 → **2.43/2.29/2.74 倍**，剩下的慢是 ECMP 冲突（DP 环跨机架的连接落在同一上行口；RC2 要解决的问题）。TR-M 变化较小：T-ToR 上的 TR-M 主要慢在 All-to-All 的 ECMP 冲突，F11 只影响其中的 DP 环。
- 内存下降（TR-D 0.50 → 0.41 GB）：集合通信不再为每条流装一个 RdmaClient。

**S4 的结论**：F11 解决，多路径拓扑上的集合通信结果可信；RC2（ECMP、静态多 QP、理想 sport 分配）与 RC3（网卡轮转、静态双优先级、ByteScheduler 式、Sincronia 式）的基线都已在平台上实现并有独立的功能测试；不连续放置可用。遗留：网卡限速模型（待用户决定，第 7 节）；HPCC 与严格优先级的优先级反转（基线固有，记录）。
