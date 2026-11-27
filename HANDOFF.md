# HANDOFF：当前状态与下一步

> 最后更新：2026-11-27。新会话先读本文件；规则和命令见 [CLAUDE.md](CLAUDE.md)。
> 维护方式：每次会话结束前更新第 1、2、5、6 节，并在第 8 节最上面加一条日志（可用 `/handoff`）。

## 1. 一句话状态

**S2 完成（2026-11-27）**，平台可以进入 S3 负载。S2 期间的平台修改：FIX-015（T-HPN PFC 阈值）、FIX-016（release 编译，快 5–6 倍、输出不变）、FIX-017（缓存按端口速率折算）、FIX-018（串行化时间精确，ns-3）。定稿配置：包长 4096、缓存 3.125 MB/Tbps、链路 1 µs（`configs/base.conf`、`topo/s1/gen.sh`），三种基线参数在 `configs/cc/`。验证：S1 回归 221/221、网络层 N1–N4 28/28、基线 C1–C4 35/35（三种 CC 与 HPCC 原版逐函数一致）、512 GPU 压力 60 次全部完成、1/8 线程一致、确定性参考 `tests/regress/determinism-ref.txt`、运行器 137/137。**三层仓库的改动都未提交，提交命令见第 5 节**。

## 2. 提交状态

- 已推送：ns-3 `cf4a87e`，SimAI `cb562c0`，根仓库为用户最后推送的版本。
- **ns-3 有未提交改动**（FIX-018）：`simulation/src/network/utils/data-rate.{h,cc}`、`simulation/src/point-to-point/model/qbb-net-device.{h,cc}`、`rdma-hw.cc`、`rdma-queue-pair.h`。
- **SimAI 有未提交改动**（FIX-015、FIX-016、FIX-017）：`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`、`astra-sim-alibabacloud/build/astra_ns3/build.sh`、`scripts/build.sh`。当前二进制（2026-11-26 release 编译，含 FIX-015 至 FIX-018）与 SimAI、ns-3 的源码一致。
- **根仓库有未提交改动**：`configs/base.conf`、`configs/cc/`（新）、`topo/s1/gen.sh` 与重新生成的拓扑、`tools/run_experiment.py`（`conf_files`）、`tools/check_topology.py`、`tests/simlib.py`（新）、`tests/s2/`（新：`net.py`、`cc.py`、`stress.py`、`upstream_diff.py`）、`tests/s1/s1.py`、`tests/regress/determinism.py`、`tests/regress/determinism-ref.txt`（新，FIX-018 后三种基线的参考哈希）、`tests/runner/test_runner.py`、`experiments/p0-monitor-check/spec.yaml`、`SimAI-exp/README.md`、`docs/`（s2-network、simai-fixes、research-plan、scenario-plan）、`CLAUDE.md`、本文件。
- 提交顺序：ns-3 → SimAI → 根仓库，命令见第 5 节。
- git 推送走代理 `http://127.0.0.1:27890`（FlClash，`~/.gitconfig` 的 `http.proxy`）。

## 3. 平台状态（相对课题实验）

| 能力 | 状态 | 依据 |
| --- | --- | --- |
| 基础正确性（PFC、HPCC INT、send_lat 单位） | 可用 | FIX-001 至 FIX-003 |
| 监控（队列、带宽、速率、CNP、PFC） | 可用，已逐点对照真值 | FIX-004 至 FIX-008 |
| 结果可复现、SEED（扰动 ECN、PINT、ECMP） | 可用；同 SEED 任意线程数结果相同 | FIX-009 至 FIX-011；`tests/regress/determinism.py` |
| 内存 | 512 GPU 分层负载 1.0 GB；每条流约 2.4 KB | FIX-012 |
| 误码模型 | 正确，但丢包后会卡住，实验一律不丢包 | FIX-013；待处理问题 |
| 注入任意点对点流 | 可用，可与集合通信负载同时运行 | FIX-014 |
| 拓扑 | **S1 完成**：T-RO51、T-HPN、T-RO25、T-ToR × 128/256/512 | `docs/s1-topology.md` 第 6 节 |
| 运行器与结果目录 | 可用，137 项回归测试；spec 用 `conf_files` 引用 `configs/cc/` | `tests/runner/` |
| RC1 基线 CC（DCQCN、TIMELY、HPCC） | 参数按 HPCC 论文定稿（`configs/cc/`）；实现与 HPCC 原版一致，行为验证通过（S2.6）。注意：TIMELY 在 400G 下利用率低、DCQCN 多打一会同步恢复触发 PFC，是原参数未随速率缩放所致（`s2-network.md` 7.6 节） | S2 |
| 训练负载（AICB：稠密、MoE、All-to-All） | **未就绪**：本机没有 `torch`；All-to-All 在 ns-3 上未验证 | S3 / G2 |
| 推理、Incast、训推混合负载 | **只有底层**：能注入流，没有按请求轨迹生成流的脚本，也没有流类别字段 | S3 / G1 |
| 部分 GPU 运行作业、rank 放置 | 未验证 / 未做 | G3、G9 |
| RC2 基线（固定 sport/持久 QP、静态多 QP、交换机喷洒） | 未做（现在每条流 sport 递增） | S4 / G4、G10 |
| RC3 基线（多优先级、静态双优先级、框架层调度、coflow 排序） | 未做（PG 写死为 3） | S4 / G5 |
| 指标汇总（CCT、TTFT/TPOT、链路不均衡度） | 未做；只有 `monitor.py` 读监控文件 | S3 |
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

- RC2：持久 QP / 每连接固定 sport（G4）、静态多 QP（`_QPS_PER_CONNECTION_`）、交换机逐包喷洒作参考（G10，是否做待定）。
- RC3：FlowAttr 通道和多优先级（G5：pg 来自流属性、网卡按优先级调度）、静态双优先级、ByteScheduler 式、Sincronia 式。
- RC1 的基线就是 S2 校准后的 4 种 CC。

### S5 问题复现

在 `scenario-plan.md` 第 4 节的场景上用基线复现问题一、二、三，做到一键复现，打 tag `p0-done`。

**时间提醒**：P0 原计划 2026 年 12 月底结束，按上面的工作量（估计 S2 约 1–2 周，S3、S4 各 3–4 周，S5 约 1–2 周），全部完成大约要到 2027 年 2–3 月。用户的要求是全部基线就绪后再开始 RC1。RC1 实际只依赖 S2、Incast 微基准和 TR-M，必要时可以和导师商量调整顺序。

## 5. 下一步（下次会话从这里开始）

1. **用户提交 S2 的改动**（命令见本会话末尾的回复，顺序 ns-3 → SimAI → 根仓库），提交后把 commit ID 填回 `docs/simai-fixes.md` 的 FIX-015 至 FIX-018。
2. 开始 S3 负载（第 4 节 S3，`docs/scenario-plan.md` 第 5 节）：本机没有 `torch`，先决定 AICB 负载的生成方式；推理、Incast、训推混合负载只有 FLOW_FILE 底层。
3. 以后改 SimAI 前后用 `determinism.py <输出目录> --compare SimAI-exp/tests/regress/determinism-ref.txt` 确认结果不变（参考只对当前 `base.conf` 和 `configs/cc/` 有效）；改了按包计时的代码再跑 `tests/s2/net.py`、`cc.py`。
4. 写论文时说明：TIMELY 的 T_low/MinRtt 和 DCQCN 的定时器是 HPCC 原文的设置，未随 400G 缩放，TIMELY 在 400G 下利用率低（`s2-network.md` 7.6 节）。

## 6. 待决定事项

| 事项 | 由谁定 | 说明 |
| --- | --- | --- |
| 交换机逐包喷洒（G10）是否做 | 用户 | 作为 RC2 的参考上界，需要网卡乱序接收，工作量不小 |

## 7. 环境备忘

- 本机 15 GB 内存、8 核；仿真和编译都要加内存硬上限（CLAUDE.md 硬规则 4）。
- 输入法（fcitx + 搜狗）崩溃时，在终端运行 `fcitx -r -d` 恢复，不需要重装。
- Claude 的临时目录（`/tmp/claude-1000/...`）重启后会丢；要保留的脚本放进 `SimAI-exp/tests/` 或 `SimAI-exp/tools/`。
- 拓扑生成器：`SimAI/astra-sim-alibabacloud/inputs/topo/gen_Topo_Template.py`，S1 的参数在 `SimAI-exp/topo/s1/gen.sh`。

## 8. 会话日志（新的在上）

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
