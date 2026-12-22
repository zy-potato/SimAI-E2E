# HANDOFF：当前状态与下一步

> 最后更新：2026-12-22。新会话先读本文件；规则和命令见 [CLAUDE.md](CLAUDE.md)。
> 维护方式：每次会话结束前更新第 1、2、5、6 节，并在第 8 节最上面加一条日志（可用 `/handoff`）。

## 1. 一句话状态

**P0（S1–S5）完成，下一步 RC1**。S5 共 720 次运行全部完成、无失败（`SimAI-runs/202612/1212-p0-s5-train`、`1213-p0-s5-incast`、`1213-p0-s5-infer`、`1213-p0-s5-mixed`、`1214-p0-s5-inferkv`），问题一、二、三都已复现，结果见 [docs/s5-matrix.md](docs/s5-matrix.md) 第 9、10 节，表与图 `SimAI-runs/p0-done/`（`s5_reproduce.sh` 一键生成）。已提交、推送并打 tag `p0-done`（2026-12-17）。RC1 算法 Pronoia 在 `~/research/projects/SimAI-Pronoia` 中推敲（第 5 节）。
- 问题一：Incast 的队列峰值只取决于 N（头几个 RTT 堆起）；TR-M 在 T-RO51 上没有 Incast（DeepEP），在 T-ToR 上 DCQCN 平均 24 万个 PFC 暂停帧。
- 问题二：ECMP 使训练窗口为单一路径的 1.6–2.5 倍；静态 4 QP 约 1.3–1.5 倍、方差大；理想 sport 分配 TR-D 1.02–1.05、TR-M 1.05–1.18 倍。
- 问题三：撞上 KV 的小流 P99 约 1.4–2 倍；不重叠时 TPOT +0.6–1.8%，KV 加重时 +2.8–4.3%；静态双优先级在 DCQCN/TIMELY 下消除但饿住 TIMELY 的 KV（KV 加重时减速比 2.6 → 6.5），HPCC 下因优先级反转变差。
- 训推混合（RC3 主场景）：共用网卡时训练窗口 +18–75%；保护 TPOT 的基线都让训练再慢 7–22%，没有两全的基线。
- 遗留（不阻塞 RC1）：ByteScheduler 式在 KV 加重负载下异常（TPOT +14–18%、CNP 约 25 倍），疑为固定 credit 4 MiB 小于每步小流字节，待查（`s5-matrix.md` 9.5 节）。

## 2. 提交状态

- 已推送（2026-11-27，S2 全部改动）：ns-3 `2e4b5d4`（FIX-018），SimAI `c10ca9c`（FIX-015/016/017 与 ns-3 指针），根仓库 `a3a48d4`。
- FIX-015 至 FIX-018 的 commit ID 与 S3 已定事项已提交（根仓库 `97d5886`）。
- S3 开工的文档已提交（根仓库 `5ed4a76`）。
- 已提交（用户，2026-11-28/30）：SimCCL `c5a5538`（FIX-019），SimAI `6ec7803`（FIX-019）、`1b733b7`（FIX-020），根仓库 `20272f8`。
- 已提交（用户，2026-11-30 至 12-02）：ns-3 `312a719`（FIX-024），SimAI `555378b`（FIX-021–023 与 ns-3 指针），根仓库 `9be29ca`。
- 已提交（用户，2026-12-03/04）：根仓库 `36401a8`、`93fdc02`（S3 完成的文档、T3/T4 判据、G10 可选）。
- 已提交（用户，2026-12-11）：ns-3 `3b53891`（FIX-025、028、029），SimAI `4a767c2`（FIX-025–030），根仓库 `ab6aa68`（S4 全部）。
- 已提交（用户，2026-12-12）：ns-3 `2d84199`、SimAI `d855c03`（FIX-031），根仓库 `037b9bb`（FIX-031 与 S5 准备）。
- 已提交（用户）：根仓库 `ce98963`（2026-12-14，S5 主矩阵 585 次运行与文档）、`7b59710`（2026-12-16，理想 sport 与 `p0-s5-inferkv` 的 105 次运行、重新生成的表与图）。**`7b59710` 尚未推送**（`main` 领先 `origin/main` 1 个提交）。ns-3、SimAI、SimCCL 干净且与远端一致。
- 已提交并推送（2026-12-17，Claude 经用户授权执行 git）：S5 收尾（`s5-matrix.md` 9.2/9.5/第 10 节、图的新样式与 PDF、状态更新），打 tag `p0-done`。此后 git 操作（含 push）由 Claude 执行，保持三层仓库干净（用户 2026-12-17 授权）。
- 已提交并推送（2026-12-17）：SimAI `8d4d801`（FIX-032：`GLOBAL_T` 按配置使用），根仓库登记 FIX-032 与指针。
- 已提交并推送（2026-12-18）：根仓库，S5 Incast 理想时间勘误（只改分析脚本与文档，SimAI 三层未动）。
- 已提交并推送（2026-12-18，Pronoia 推敲中发现的平台缺陷，CLAUDE.md 规则 1 的例外）：ns-3 `52fe1cb`（FIX-033：MTP 非相邻 LP 的事件并发插入对方信箱 `std::map`，偶发卡住或段错误；结果逐字节不变），SimAI `a8ba6ac`（指针），根仓库登记 FIX-033。
- 已提交并推送（2026-12-22）：根仓库，上游 PR 清单与登记（只改文档与备用补丁，SimAI 三层源码未动）。上游 PR 分支在 `zy-potato/SimAI-Sender`、`zy-potato/ns-3-alibabacloud` 的 `pr/*`。

## 3. 平台状态（相对课题实验）

| 能力 | 状态 | 依据 |
| --- | --- | --- |
| 基础正确性（PFC、HPCC INT、send_lat 单位） | 可用 | FIX-001 至 FIX-003 |
| 监控（队列、带宽、速率、CNP、PFC） | 可用，已逐点对照真值 | FIX-004 至 FIX-008 |
| 结果可复现、SEED（扰动 ECN、PINT、ECMP） | 可用；同 SEED 任意线程数结果相同 | FIX-009 至 FIX-011；`tests/regress/determinism.py` |
| 内存 | 512 GPU 分层负载 1.0 GB；每条流约 2.4 KB | FIX-012 |
| 误码模型 | 正确，但丢包后会卡住，实验一律不丢包 | FIX-013；待处理问题 |
| 注入任意点对点流 | 可用，可与集合通信负载同时运行；可按依赖触发（DAG 与屏障），运行器用 `flow_file` 指定 | FIX-014、FIX-020 |
| 拓扑 | **S1 完成**：T-RO51、T-HPN、T-RO25、T-ToR × 128/256/512 | `docs/s1-topology.md` 第 6 节 |
| 运行器与结果目录 | 可用，149 项回归测试；spec 用 `conf_files` 引用 `configs/cc/`，`sport_plan` 指定理想 sport 分配 | `tests/runner/` |
| RC1 基线 CC（DCQCN、TIMELY、HPCC） | 参数按 HPCC 论文定稿（`configs/cc/`）；实现与 HPCC 原版一致，行为验证通过（S2.6）。注意：TIMELY 在 400G 下利用率低、DCQCN 多打一会同步恢复触发 PFC，是原参数未随速率缩放所致（`s2-network.md` 7.6 节） | S2 |
| 训练负载（TR-D、TR-M） | **可用**：自写生成器，每 GPU 字节与理论值逐字节相同，计算时间按公开 MFU；只仿真最后一个微批的窗口；不仿真 PP。多路径拓扑上的结果 FIX-025 后可信（矩阵重跑 90/90） | S3（`s3-workload.md` 7.3、7.4）；FIX-019、022、024 |
| 推理、训推混合负载 | **可用**：IN（Azure 轨迹、DeepSeek 式 PD 分离、双微批 Decode）、MX-sep、MX-shared；TTFT/TPOT 统计 | S3（7.6、7.7）；FIX-020、021 |
| 部分 GPU 运行作业、rank 放置 | 可用：作业占前 all_gpus 个 GPU（FIX-021）；不连续放置用按服务器换号的拓扑视图（`topo/placed/`） | FIX-021、S4.3 |
| 集合通信的连接（持久 QP、固定 sport、按序） | **可用**：FIX-025；多路径上的集合通信结果可信 | S4.1 |
| RC2 基线（ECMP、静态多 QP、理想 sport 分配） | **可用**：FIX-028；逐包喷洒（G10）可选、不做 | S4.2 |
| RC3 基线（网卡轮转、静态双优先级、ByteScheduler 式、Sincronia 式） | **可用**：FIX-029、FIX-030；HPCC + 严格优先级有优先级反转；网卡令牌桶限速（FIX-031） | S4.4、S4.5、FIX-031 |
| 指标汇总（CCT、TTFT/TPOT、链路不均衡度） | 可用：`SimAI-runs/analysis/metrics.py`、`infer_metrics.py` | S3.8 |
| 速度 | release 编译（FIX-016），比 debug 快 5–6 倍；512 GPU 置换（16 MiB/GPU）约 47 秒 | G7 |

## 4. 开始三项课题实验之前要做的工作

路线和验收标准见 `docs/scenario-plan.md` 第 5 节。按依赖顺序：

### S2 网络与 CC 基线（完成，2026-11-27）

**结果见 [docs/s2-network.md](docs/s2-network.md) 第 7 节**；下面是最初的问题清单，均已处理。

1. **配置审查**（`SimAI-exp/configs/base.conf`，现在是 SimAI 默认值，没有依据）：
   - `PACKET_PAYLOAD_SIZE 9000`：超过 RoCE 的 MTU 上限 4096；
   - ECN：`KMIN_MAP`/`KMAX_MAP`/`PMAX_MAP`，400G 的 KMIN 为 800 KB；200G 的 PMAX 为 0.8，其他速率为 0.2，不一致；
   - DCQCN：`RATE_AI 50Mb/s`、`RATE_HAI 100Mb/s` 对 400G 偏小，`RP_TIMER`、`ALPHA_RESUME_INTERVAL` 等需查依据；
   - `HAS_WIN 1`、`VAR_WIN 1`：窗口限制对所有 CC 都生效，需确认是否应该；
   - `ACK_HIGH_PRIO 0`、`BUFFER_SIZE 32`（MB，全网统一）、链路时延 500 ns（包含交换机转发时延）；
   - `get_nic_rate()` 取第一条链路（NVLink 2880G）：T-HPN 上 400G 上行端口的 PFC 动态阈值因此没有按设计调整（待处理问题，S2 中修）。
   每项写明取值和来源（论文、厂商推荐值），记录在新的 `docs/s2-network.md`。
2. **微基准**（用 FIX-014 注入流）：单流线速、两流公平收敛、N 打 1 Incast（队列增长和 PFC 触发与理论计算一致）、置换流量的 ECMP 冲突与 balls-into-bins 模型一致、各 CC 的典型行为（HPCC 队列接近零、DCQCN 收敛等）、多 SEED。
3. 评估 release 编译的提速。切换后模拟器指纹改变，之前的批次不能再追加运行。

### S3 负载（下一步）

- 训练（G2）：装 CPU 版 `torch`，用 AICB 生成 TR-D（稠密）、TR-M（MoE）的 128 GPU 负载并在 ns-3 上跑通，包括 All-to-All 和 PP。
- 流级驱动（G1）：按请求轨迹生成 Incast、PD 分离推理（KV Cache + Decode All-to-All）的流文件；流文件加类别、优先级字段；按类别统计 TTFT/TPOT。
- 训推混合：部分 GPU 跑训练（G3）、rank 放置（G9）。
- 仿真时长（G7）：只仿真通信窗口、缩短预置计算时间或取稳态窗口。
- 指标汇总脚本：CCT、FCT slowdown、TTFT/TPOT、链路不均衡度，写入 `SimAI-runs/analysis/`。

### S4 其余基线

- RC2：持久 QP / 每连接固定 sport（G4）、静态多 QP（`_QPS_PER_CONNECTION_`）、理想 sport 分配作参考上界（只改发送端）；交换机逐包喷洒（G10）可选，RC2 第一版之后视结果决定（用户 2026-12-04）。
- RC3：FlowAttr 通道和多优先级（G5：pg 来自流属性、网卡按优先级调度）、静态双优先级、ByteScheduler 式、Sincronia 式。
- RC1 的基线就是 S2 校准后的 4 种 CC。

### S5 问题复现

在 `scenario-plan.md` 第 4 节的场景上把全部基线跑完并处理好（5 个 SEED，结果存 `SimAI-runs/`，manifest 记平台版本），作为 RC1–RC3 共用的对照数据，用它复现问题一、二、三，做到一键复现，打 tag `p0-done`。

**基线数据复用的条件**（用户 2026-12-04 认可的逻辑）：基线算法和参数不改，所以同一场景（拓扑、负载、监控设置、SEED 集合都相同）的基线结果只跑一次。RC 阶段只要改动平台共用代码（如 rdma-hw、switch-node），就先用 `determinism.py --compare` 和对应场景的抽样运行确认基线输出逐字节不变；变了就重跑受影响的基线。RC 阶段新增的场景、或换了监控设置，都要补跑基线。含我们自己方法的组合（如 RC2 子流 × RC1 新 CC、RC3 叠加 RC1+RC2）不能预先跑。

**时间提醒**：P0 原计划 2026 年 12 月底结束，按上面的工作量（估计 S2 约 1–2 周，S3、S4 各 3–4 周，S5 约 1–2 周），全部完成大约要到 2027 年 2–3 月。用户的要求是全部基线就绪后再开始 RC1。RC1 实际只依赖 S2、Incast 微基准和 TR-M，必要时可以和导师商量调整顺序。

## 5. 下一步（下次会话从这里开始）

1. **进入 RC1：Pronoia 在独立的推敲环境中进行**（用户 2026-12-17 决定）：`~/research/projects/SimAI-Pronoia/{Pronoia, network-sim}`，进度、阶段 0–9 与规则见 `SimAI-Pronoia/Pronoia/HANDOFF.md`（通过 Remote 新建的会话 cwd 在本仓库，先读 `SimAI-Pronoia/Pronoia/CLAUDE.md` 与其 HANDOFF，用绝对路径工作）。本仓库在定型前对 Pronoia 只读。定型后的并入原则：先把思路与 `research-plan.md` 4.2 节的 RC1 路线（首 RTT 队列增长模型 → 闭环控制器 → 先验起点 → 训/推分参数 → 一致性校验与回退 → 热启动）对齐，写 `docs/rc1-pronoia.md`（设计、实现位置、验证与消融计划），再改代码（新 `CC_MODE`，在 `SimAI/ns-3-alibabacloud/` 的 `rdma-hw` 中，功能分支 `feat/rc1-pronoia`）。对照数据：`1213-p0-s5-incast` 与 `1212-p0-s5-train` 的 `trm-*`（`s5-matrix.md` 第 10 节）；改共用平台代码后用 `determinism.py --compare` 与抽样运行确认基线不变。
2. RC3 开工前查清 ByteScheduler 式在 `p0-s5-inferkv` 上的异常（`s5-matrix.md` 9.5 节）。
3. 上游 PR：18 个已开（2026-12-22），只等维护者审查；用户要做的事见 [docs/upstream-prs.md](docs/upstream-prs.md) 第 1 节（收到评审意见时处理；4–6 周后看 SimCCL #5；上游 issue 是否开）。
4. 写论文时说明：TIMELY/DCQCN 参数未随 400G 缩放（`s2-network.md` 7.6）；HPCC 多跳利用率约 0.90（7.8）；集合通信按发起顺序执行（FIX-022）、按连接按序发送（FIX-025）；训练只仿真最后一个微批的窗口（`s3-workload.md` 7.3、7.4）；HPCC 与严格优先级的优先级反转（`s4-baselines.md` 第 7 节，S5 中在真实负载上出现）；网卡令牌桶限速（FIX-031）；ByteScheduler 式的 credit 与块大小为固定值（原系统自动调）。

## 5.1 S3 的已定事项（用户 2026-11-27）

- **决策原则**：其余事项由 Claude 按推荐决定，标准是实验能正常进行、结果和数据符合实际；不可逆或可能搞坏项目的操作仍要先问。
- **装 CPU 版 `torch`**：装在独立虚拟环境里（不动系统 Python），只用于 AICB 生成负载。AICB 生成通信负载时 `torch` 只用来构建模型结构、推算各层通信量，不做真实计算；`--aiob_enable`（在 GPU 上实测算子时间）需要 H100 这类目标 GPU 和 vllm/DeepGEMM，本机 MX450 不能用，测出来的时间也不代表 H100。计算时间改用可查来源的估算（按 FLOPs、H100 峰值算力和公开的 MFU），在 S3 中定。
- **推理请求长度**：用公开 LLM 推理真实轨迹（Azure LLM inference trace 或 Mooncake trace）的输入/输出长度分布；到达过程按 `scenario-plan.md` 4.2 节（泊松，负载可调）。逻辑：输入长度 → Prefill 生成的 KV Cache 大小 → Prefill→Decode 的 KV 大流；输出长度 → 解码步数 → 每步一次 EP All-to-All 小流；对应指标 TTFT（含 KV 传输）、TPOT（含 All-to-All）。

## 6. 待决定事项

| 事项 | 由谁定 | 说明 |
| --- | --- | --- |
| ~~RC3 的主场景与主指标~~ | 用户请 Claude 设计（2026-12-12） | 已定：(c)，以 MX-shared 为主、KV 加重推理（`--cache-hit 0.563`）为辅，`s5-matrix.md` 第 7 节；导师可再审 |
| ~~网卡限速是否改为令牌桶式~~ | 用户 | 已定并完成（FIX-031，2026-12-11） |
| （已定）G10 | | 2026-12-04：可选，S4 不做，见 S4 一节 |

## 7. 环境备忘

- 本机 15 GB 内存、8 核；仿真和编译都要加内存硬上限（CLAUDE.md 硬规则 4）。
- 输入法（fcitx + 搜狗）崩溃时，在终端运行 `fcitx -r -d` 恢复，不需要重装。
- Claude 的临时目录（`/tmp/claude-1000/...`）重启后会丢；要保留的脚本放进 `SimAI-exp/tests/` 或 `SimAI-exp/tools/`。
- 拓扑生成器：`SimAI/astra-sim-alibabacloud/inputs/topo/gen_Topo_Template.py`，S1 的参数在 `SimAI-exp/topo/s1/gen.sh`。

## 8. 会话日志（新的在上）

- **2026-12-22（上游 PR 批量提交，自主）**：用户要求无人值守提交所有可提交的 PR。新开 15 个（SimAI #320–#327、ns-3 #27–#32），连同此前的 #317–#319、#26 共 18 个，CLA 通过、无冲突。提交前逐个在上游代码上复现并验证；另发现两处未登记的上游缺陷（并发 `exit()`、“发送完成”报错包）和一处退出码问题。全部合在一起做过集成回归（原版多线程 1/5 正常结束或 5 种结果的负载，合并后结果一致）。研究平台源码未改，实验结果不受影响。清单与后续事项见 `docs/upstream-prs.md`；PR 工作目录 `~/research/projects/{simai-pr,simai-pr-b,simai-pr-c,ns3-pr}` 暂留。

- **2026-12-18（章节与场景的主次划分，用户确定）**：三项内容按问题机理划分（发多快 / 走哪条路 / 谁先发），不按场景划分。第 3–5 章每项只做一个主场景（完整对比、消融、敏感性）和一个次场景（证明通用）：RC1 训练 TR-M 与 N 打 1（主）、推理 P→D Incast（次）；RC2 训练 TR-D/TR-M（主）、MX-sep（次）；RC3 MX-shared（主）、KV 加重推理（次）。第 6 章联合评估在训练、推理、训推混合三个场景都做（训推混合为重点），配置为基线组合、单独开启每一项、三者全开、逐一关闭；单独开启的配置兼作各项在其余场景不劣于基线的证明。写入 `scenario-plan.md` 4.4 节、`research-plan.md` 0.2 与 4.2 节、CLAUDE.md。三项是否同时开发、所有仿真共用一个总内存上限（user slice）暂不决定。注意：ns-3 工作树中有另一会话未提交的 FIX-033（`mtp/model/logical-process.*`），本次未动。

- **2026-12-18（S5 Incast 理想时间勘误）**：`s5.py` 的 Incast 理想时间 = 单流独占 FCT + (N − 1) × 载荷 × 8 / 400G，后 N − 1 条流没算包头，理想值偏低 0.9–2.3%（比值下限 1.011）。读源码核对：`fct.txt` 第 8 列 = 基线 RTT（`pairRtt`：2 × 单程时延 + 每跳一个 4096 B 包串行化）+ 含 52 B/包头的字节 × 8 / 瓶颈带宽，**不含 INT**（HPCC 42 B、TIMELY 8 B）；线上每包 4148 / 4156 / 4190 B（DCQCN / TIMELY / HPCC，接收端口字节计数核对一致）。新理想 = 基线 RTT − 一个包串行化 + N × 每流线上字节 × 8 / 400G，是严格下界（最接近的 TIMELY 4 MiB N = 4/8 只多 4–5 ns）。重算 180 个 summary（只有比值变、新增 `ideal_ns` 等），`s5_reproduce.sh` 重新生成 `p0-done`：问题一表改为“完成时间 ms（理想 ms）”，图纵轴改为实际 ms、理想画虚线；PDF 去掉 CreationDate，重新生成逐字节相同。文档：`s5-matrix.md` 9.1 勘误与 HPCC 一句改写、`research-plan.md` 指标口径、`s2-network.md` C1 TIMELY 1.0019 的来源、`cc.py` 注释。结论不变；新看到 TIMELY 4 MiB N = 4/8 恰好线速。用户口径（2026-12-18）：完成时间用实际 ms，理想值只放括号里。

- **2026-12-17（FIX-032，来自 Pronoia 推敲）**：Pronoia 阶段 4 插桩发现上游 `common.h` 读入 `GLOBAL_T` 后强制为 1，配 0 静默失效（所有 QP 基线 RTT = maxRtt）。按用户要求在主环境修复（SimAI `8d4d801`，登记 FIX-032，样例 `SimAI.conf` 改 1 保持行为）；`determinism.py --compare` 三种基线 1/8 线程逐字节相同，`GLOBAL_T=0` 时 HPCC 变化（键生效）。`simai-fixes.md` 新增"待提交上游的修复"表，以后统一提 PR。

- **2026-12-17（S5 收尾检查）**：会话曾因额度中断；核对后确认理想 sport（30 次）与 `p0-s5-inferkv`（75 次）已跑完并由用户提交（`7b59710`，未推送），S5 共 720 次运行无失败，四张图已按新样式重做（未提交）。补 `s5-matrix.md` 9.2 理想 sport（TR-D 1.02–1.05、TR-M 1.05–1.18 倍单一路径）、9.5 KV 加重、第 10 节结论与验收；发现 ByteScheduler 式在 KV 加重负载下异常（初步：每步小流字节超过固定 credit），记为待查、不用于结论。用户告知 RC1 算法已拟定思路，命名 Pronoia。

- **2026-12-13（S5 主矩阵完成，自主）**：585 次运行无失败。结果：问题一（Incast 队列在头几个 RTT 堆起；TR-M 的 PFC 只在 T-ToR 上出现）、问题二（ECMP 1.6–2.5 倍）、问题三（小流 P99 1.4–2 倍、TPOT ≤ 1.8%；HPCC + 严格优先级的优先级反转在真实负载出现；静态优先级饿住 TIMELY 的 KV，但 TTFT 由 Prefill 排队决定、不敏感，辅场景主指标改为 KV 传输时间）、训推混合（训练 +18–75%，没有两全的基线）。

- **2026-12-12/13（S5 运行，自主）**：用户提交 FIX-031 后启动矩阵。RC3 方案：分析得出纯推理场景 TPOT 受 KV 占空比限制（≤ 2–3%），定 (c)：MX-shared 为主、KV 加重为辅（原型 +2.7%）；加 `--cache-hit`、`p0-s5-inferkv`。发现并处理：运行器每个实验开始时检查仓库干净，改动移到工作树、队列改为等待干净；`make.sh` 在 fresh clone 不会重新生成大文件（已修，验证全部哈希可复现）；`s5.py` 给未结束的运行写了 summary（已修，删掉 71 个）。理想 sport 计划：连接与字节在 SEED、拓扑间逐字节相同，trd/trm 各一份。

- **2026-12-11（FIX-031 与 S5 准备，自主）**：FIX-031 第一版（GCRA + `ChangeRate` 保留令牌）在单 QP Incast 上也改变结果（DCQCN 8 打 1 +6.8%，5 SEED 一致），查明是改了 `ChangeRate` 的语义，撤回；第二版只改 `UpdateNextAvail`：`X = max(X_旧 + 间隔, 实际开始)`。新旧对照手段：保存旧编译目录 + `LD_LIBRARY_PATH` 包装（`SIMAI_SIM`）、`SIMAI_SET=NIC_TOKEN_BUCKET=0`。完整回归与训练矩阵通过；rc2 Q1 SEED 2 变慢 15% 查明为旧模型对拥塞 QP 的隐性退避（CNP +36%），判据上界按 C3 实测改。S5：原型发现问题三在真实设置下 TPOT 影响小（≤ 2%），新增不重叠部署；写计划、负载、实验 spec、运行器 `coflow_file`、分析与一键复现；RC3 基线全规模冒烟通过（静态双优先级几乎消除 TPOT 上升）。

- **2026-12-11**：用户已提交 S4（SimAI `4a767c2`、ns-3 `3b53891`）。用户决定：网卡限速改令牌桶（下次对话、S5 之前）；上游 PR 不再用 `e2e-main`（#313 的 6 条意见都是 Copilot 机器人 10-31 的，且 `.gitmodules` 指向个人 fork，无法合并），改为从上游 `master` 拆独立小 PR。核对上游：SimAI、ns-3 `master` 自分出后无新提交；ns-3 #26（FIX-001/002）仍开着。准备 U1（AS_SEND_LAT 单位）、U2（集合通信 FIFO）、U3（MTP 竞争）的补丁与英文说明，在上游代码副本上验证可独立套用、任意顺序合并。

- **2026-12-10（S4，自主）**：确认 S3 已提交、进入 S4。读代码实测查明 F11 根因（同一连接上多步并发：NcclFlowModel 收到上一步后不查忙标志；包长 4096 后“发送完成”在第一个包就报告），FIX-025 持久连接（T-ToR RS 5.13 → 3.1 倍 = 实际冲突；P0 单一路径 HPCC −18%、DCQCN/TIMELY −1%，原因是修改前每对 GPU 平均约 5 个 QP 并发；多路径上原来逐流换 sport 等于喷洒，`ar_dp_tp1` +51%）。第一轮回归出现两次段错误、一次卡死（不可复现），查出前端一处临界区外往共享 map 插入（FIX-027）和 `boostedTick` 竞争（FIX-026），修后完整回归全过。S4.2 FIX-028、S4.3 放置视图、S4.4 FIX-029（发现 HPCC 优先级反转、网卡限速问题→待用户决定）、S4.5 FIX-030；测试判据写错 3 处（F1、F3 未计机制、P1/P2 HPCC），按机制改；我写的 fw 放行在 QP 完成回调中同步提交导致断言，已改为新事件。训练矩阵在冻结的 FIX-029 二进制上重跑 90/90；`build.sh` 完整编译后最终回归全部通过（`s4-baselines.md` 第 10 节）。

- **2026-12-02/03（S3 完成）**：训练矩阵 18 个运行全部完成、字节相同；多路径窗口偏长，分析出 F11（单个 RS 在 T-ToR 上慢 4.4–5.1 倍，ECMP 只解释 2.9 倍；每条边只忙 1/4 时间、66% 忙碌时间有 2–9 步的流同时在一条边上），按推荐移交 S4 的 G4；T3/T4 判据修订（多路径只记录、内存按 6 GB 上限），按修订判据 90/90。补跑平台 L2–L6 31/31、推理 I1–I4 通过。填 FIX-021–024 的 commit ID。
- **2026-11-30（F10 修复，S3 收尾）**：用户决定按推荐逐流确认 F10 根因再修。埋点否定了“接收匹配单槽覆盖”的推测；stream 启动顺序埋点确认原因 ①（LIFO 使 rank 间执行顺序不一致）→ FIX-022；`tr-m-nccl` 仍卡，查到 NVSwitch 丢包、从不发 PFC → FIX-023（headroom）、FIX-024（ns-3）。每次埋点测完撤回并核对哈希恢复。编译并验证 FIX-021，mixed 8/8；MX-shared 训练慢 5 倍，分析为真实争用。写 `metrics.py` 资源表、S3.7/S3.8 文档、更新 scenario-plan。
- **2026-11-28（S3.4 矩阵，停）**：T-RO51 上 TR-D/TR-M × 3 CC 全部通过；T-ToR 上全部卡住。二分与对比定位为 F10（集合通信流走 ECMP 多路径、乱序完成时卡死；T-RO51 跨 rail 的 `tr-m-nccl` 也卡住），按用户要求停下。
- **2026-11-28（S3.3–S3.8，自主）**：S3.3 计算时间模型（FLOPs 与 NeMo 一致到 0.05%，效率 0.43/0.438）；S3.4 自写训练生成器（TR-D Llama3-70B TP8×DP，TR-M DeepSeek-V3 一个 PP stage、DeepEP 式 All-to-All），HPCC/T-RO51 上每 GPU 网络字节与理论逐字节相同；S3.5 FIX-020（DAG 与屏障，D1–D4 20/20；我写的端口跳过循环第一版无上限导致死循环，已修）；S3.6 Azure 轨迹 + 推理生成器 + 指标，I1–I4 通过，I3 首次失败追查出 HPCC 多跳利用率 0.90 的基线行为；运行器加 `flow_file`（144/144）；S3.7 FIX-021 已改待编译；S3.8 `metrics.py`。
- **2026-11-28（S3.2，FIX-019）**：用户决定 fork SimCCL。修复 F9 时发现第二个原因（TP=1 时前向/输入梯度列无参与维度，只修 SimCCL 后 All-to-All 仍为 0 条流），两处都改；新增 `tests/s3/platform.py` L1（13 个用例、修改前后哈希对比），更正上次记录的 DP_EP 组大小（TP=1、EP=8 时应为 16 GPU，不是 2）。运行器加 SimCCL 仓库检查和更多源码目录的过期检查。观察：TP=1 的 EP 组跨 rail，All-to-All 比线速慢 2–2.6 倍（ECMP），真实 DeepEP 走同 rail + NVLink 转发，S3.4 决定建模方式。
- **2026-11-27（S3 开工，自主）**：写 `docs/s3-workload.md`（S3.1–S3.8、验收标准、调查发现 F1–F9）。S3.1：`~/venvs/aicb-cpu` 装 CPU torch，AICB 能生成但不可直接用（计算时间 1 ns、DP 通信堆在一项且 AllGather 落在 TP 组、DeepSeek 模式崩溃、无 GQA），决定自写训练生成器、AICB 作对照。读代码确认：ns-3 路径不仿真 PP（TR-D 改为 TP8×DP）、训练总占满拓扑（G3）。S3.2 L1 实测发现 **F9**（TP=1 时 EP/DP_EP 组为空，静默出错），按用户要求停下，登记待处理问题，等用户决定修法。
- **2026-11-27（S2 完成）**：S2.7 `tests/s2/stress.py`：R1 4 个 512 GPU 拓扑 × 3 CC × 5 SEED 置换全部完成（内存 < 0.8 GB）、R2 1/8 线程内容相同；R3 S1 221/221；R4 与 `determinism-ref.txt` 相同；运行器 137/137。缓存 3.125 MB/Tbps、链路 1 µs 按推荐定稿；更新 CLAUDE.md 测试命令与平台要点、scenario-plan、research-plan。
- **2026-11-27（S2，自主）**：S2.6 `tests/s2/cc.py` 35/35；`upstream_diff.py` 证明 DCQCN/HPCC/TIMELY 与 HPCC 原版逐函数一致（差异都是已登记的 FIX）。DCQCN 15 打 1 的 PFC 来自 `CLAMP_TARGET_RATE 0` 下的同步快速恢复；TIMELY 在 400G 下一步降到 `MIN_RATE`，来自未缩放的 T_low/MinRtt。首轮 6 项失败是测试判据写错（INT 上界、C4 预估值），已改。
- **2026-11-26（S2，续）**：用户选“累积余数”修串行化时间截断。FIX-018（ns-3）：端口和 QP 记录精确到飞秒的真实时间，事件仍在整纳秒上。第一版让端口和 QP 各自累积余数，两边相位错开，NVLink 单流慢了 2.4%（S1 回归 10 项失败），改为共用真实开始时刻后 S1 回归 221/221 通过。另验证：算术单元测试 40/40，DCQCN 发包间隔误差小于 0.05%，三种 CC 单流线速正常（HPCC 按设计约 95%），确定性 1/8 线程一致。参考哈希存入 `tests/regress/determinism-ref.txt`。S2.5 N2–N4 28/28 通过；首次运行的 3 项失败是测试写错（N2 窗口落进排空阶段、完成时间模型多算 RTT），已改 `tests/s2/net.py`。
- **2026-11-25（S2，续）**：S2.4 公共模块 `tests/simlib.py`；S1 回归在新配置下 28 项 B2 失败，查明是 ns-3 串行化时间截断到整纳秒（400G 快 1.2%，NVLink 快 4.5%），停止自主推进，等用户决定修法。`tests/s2/net.py`（N2–N4）已写好未运行。
- **2026-11-25（S2）**：S2 拆为 S2.1–S2.7（`docs/s2-network.md`）。用户决定：RC1 基线只有 DCQCN、TIMELY、HPCC，用 HPCC 的实现和论文参数，不改不调（CLAUDE.md 规则 7）；包长 4096。核对 HPCC 论文第 5.1 节与 `run.py`：现 `base.conf` 不是 HPCC 参数（如 `INT_MULTI 1` 会使 HPCC 的队列长度在 10.5 MB 处回绕）；正文与 `run.py` 不一致的 maxStage、W_AI 取正文。完成 S2.1–S2.3（FIX-015/016/017、`configs/cc/`、运行器 `conf_files`、链路 1 µs 重新生成拓扑）。

- **2026-11-25（续）**：用户已在本地提交全部改动；推送失败的原因是 `~/.gitconfig` 中失效的 GitHub 代理（1080 端口），已删除，连通性测试通过，推送待用户执行。按用户决定删除修复前的旧数据 `SimAI-runs/P0-00-monitor-check/`。向用户解释了 RC2 的适用范围。用户已推送三层仓库（ns-3 `cf4a87e`，SimAI `cb562c0`，根仓库 `1f59322`），commit ID 已填回 `simai-fixes.md`。**用户决定 RC2 只在“真实且会冲突”的拓扑上做（T-ToR 为主，T-RO25、T-HPN，T-RO51 只用跨 rail 流量），不做适用边界实验**，已写入 `scenario-plan.md` 第 2 节。
- **2026-11-25**：补完 S1 最后一个拓扑（T-ToR_512g 26 项通过，与 11-03 结果一致），S1 完成；运行器测试从临时目录迁入 `SimAI-exp/tests/runner/`（126 项通过）；新增确定性回归 `tests/regress/determinism.py`（5 种 CC 结果与 FIX-013 时一致）；更新 research-plan、scenario-plan 中过时的部分；新增 CLAUDE.md、HANDOFF.md、`/handoff`。
- **2026-11-03**：FIX-013（误码模型）；拓扑与场景调研，写 `scenario-plan.md`（4 类拓扑、S1–S5 路线图、缺口 G1–G10）；S1 拓扑集合、`check_topology.py`、`tests/s1/s1.py`；FIX-014（流注入）；S1 仿真测试跑到 218 项时会话中断。
- **2026-11-02**：查清结果不确定的根因，FIX-009 至 FIX-012（确定性、SEED、内存），运行器改为按日期建目录；512 GPU 改用 TP8+DP 负载。512 GPU 单 Ring 测试耗尽内存导致整机卡死，此后所有仿真加内存硬上限。
- **2026-10-30/31**：三层 git 结构；FIX-001 至 FIX-008；运行器、监控与 `monitor.py`。
