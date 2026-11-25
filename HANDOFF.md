# HANDOFF：当前状态与下一步

> 最后更新：2026-11-25。新会话先读本文件；规则和命令见 [CLAUDE.md](CLAUDE.md)。
> 维护方式：每次会话结束前更新第 1、2、5、6 节，并在第 8 节最上面加一条日志（可用 `/handoff`）。

## 1. 一句话状态

仿真平台的**正确性**部分已经完成：修复 14 项（FIX-001 至 FIX-014）、结果可复现、有 SEED、S1 拓扑定型通过 244 项仿真检查。但 **10 月 31 日以后的全部工作都还没提交**；离开始三项课题实验，还差 S2（网络与 CC 基线）到 S5（问题复现）四个阶段。

## 2. 未提交的改动（最优先）

二进制（2026-11-03 14:59 编译）与源码一致，包含 FIX-001 至 FIX-014。

| 仓库 | 改动 |
| --- | --- |
| `SimAI/ns-3-alibabacloud` | FIX-010（ECN/PINT 每节点随机流）、FIX-012（删除 `m_bytes`）：`switch-mmu`、`switch-node`、`nvswitch-node`、`rdma-hw`、`pint` |
| `SimAI` | FIX-009（接收端处理移到接收端 LP）、FIX-010（分配流编号）、FIX-011（SEED）、FIX-013（误码模型）、FIX-014（`FLOW_FILE` 流注入）：`common.h`、`entry.h`、`AstraSimNetwork.cc`；ns-3 指针 |
| 根仓库 | 运行器（按日期建目录、`sN`→`SEED N`、模拟器指纹含 ns-3 动态库）及其测试 `SimAI-exp/tests/runner/`；确定性回归 `SimAI-exp/tests/regress/`；S1 拓扑 `SimAI-exp/topo/s1/`、`tools/check_topology.py`、`tests/s1/`；负载 `workloads/generated/scale-tp8dp/`；文档（`scenario-plan.md`、`s1-topology.md`、`simai-fixes.md` 等）；`CLAUDE.md`、`HANDOFF.md`、`.claude/commands/handoff.md` |

`SimAI-runs/P0-00-monitor-check/` 是修复前的旧数据，不能用于论文，不提交（见第 6 节）。

提交命令（用户执行，由内向外）：

```bash
cd ~/research/projects/network-sim/SimAI/ns-3-alibabacloud
git add simulation/src/point-to-point/model
git commit -m "fix(ns3): per-node RNG streams for ECN/PINT, drop write-only m_bytes (FIX-010, FIX-012)"
git push e2e e2e-main

cd ..
git add astra-sim-alibabacloud/astra-sim/network_frontend/ns3/{common.h,entry.h,AstraSimNetwork.cc} ns-3-alibabacloud
git commit -m "fix(infra): receiver work on its own LP, SEED, per-device error models, FLOW_FILE injection (FIX-009, FIX-010, FIX-011, FIX-013, FIX-014)"
git push sender e2e-main

cd ..
git add SimAI-exp/tools/run_experiment.py SimAI-exp/tests/runner SimAI-exp/README.md SimAI-exp/experiments \
        SimAI-runs/README.md SimAI-runs/analysis/monitor.py README.md docs/git-guide.md
git commit -m "feat(exp): date-based run dirs, SEED per repeat, simulator fingerprint incl. ns-3 libs"
git add SimAI docs/simai-fixes.md docs/research-plan.md SimAI-exp/tests/regress SimAI-exp/workloads/generated/scale-tp8dp
git commit -m "chore(submodule): bump SimAI (FIX-009..014), add determinism regression"
git add docs/scenario-plan.md docs/s1-topology.md SimAI-exp/topo/s1 SimAI-exp/tools/check_topology.py SimAI-exp/tests/s1
git commit -m "exp(s1): topology set T-RO51/T-HPN/T-RO25/T-ToR with static and simulation checks"
git add CLAUDE.md HANDOFF.md .claude/commands .gitignore
git commit -m "docs: add CLAUDE.md, HANDOFF.md and /handoff command"
git push origin main
```

提交后：把三个仓库的 commit ID 填回 `docs/simai-fixes.md` 索引中 FIX-009 至 FIX-014 的“待提交”。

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
| 运行器与结果目录 | 可用，126 项回归测试 | `tests/runner/` |
| 5 种 CC（DCQCN、DCTCP、TIMELY、HPCC、HPCC-PINT） | **能跑，但参数未审查、行为未校准** | S2 |
| 训练负载（AICB：稠密、MoE、All-to-All） | **未就绪**：本机没有 `torch`；All-to-All 在 ns-3 上未验证 | S3 / G2 |
| 推理、Incast、训推混合负载 | **只有底层**：能注入流，没有按请求轨迹生成流的脚本，也没有流类别字段 | S3 / G1 |
| 部分 GPU 运行作业、rank 放置 | 未验证 / 未做 | G3、G9 |
| RC2 基线（固定 sport/持久 QP、静态多 QP、交换机喷洒） | 未做（现在每条流 sport 递增） | S4 / G4、G10 |
| RC3 基线（多优先级、静态双优先级、框架层调度、coflow 排序） | 未做（PG 写死为 3） | S4 / G5 |
| 指标汇总（CCT、TTFT/TPOT、链路不均衡度） | 未做；只有 `monitor.py` 读监控文件 | S3 |
| 速度 | debug 编译；16 GPU 仿真 2–7 ms 要约 15 s | G7 |

## 4. 开始三项课题实验之前要做的工作

路线和验收标准见 `docs/scenario-plan.md` 第 5 节。按依赖顺序：

### S2 网络与 CC 基线（下一步）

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

### S3 负载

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

1. 确认用户已按第 2 节提交；没有提交时先提醒。
2. 开始 S2：写 `docs/s2-network.md`（仿照 `s1-topology.md`：范围、配置审查表、测试方案与验收标准），先做配置审查，再写微基准测试（放 `SimAI-exp/tests/s2/`）。

## 6. 待决定事项

| 事项 | 由谁定 | 说明 |
| --- | --- | --- |
| RC2 的定位和拓扑等效做法 | 用户与导师 | `scenario-plan.md` 第 2 节：问题二只在跨 SU、跨机架、双 ToR 端口和不连续放置时出现；单 segment 的 rail 网络作为适用边界 |
| 交换机逐包喷洒（G10）是否做 | 用户 | 作为 RC2 的参考上界，需要网卡乱序接收，工作量不小 |
| 何时切换 release 编译 | 用户 | 切换后要开新批次 |
| `SimAI-runs/P0-00-monitor-check/`（修复前数据）是否删除 | 用户 | 不可复现、不能用于论文 |

## 7. 环境备忘

- 本机 15 GB 内存、8 核；仿真和编译都要加内存硬上限（CLAUDE.md 硬规则 4）。
- 输入法（fcitx + 搜狗）崩溃时，在终端运行 `fcitx -r -d` 恢复，不需要重装。
- Claude 的临时目录（`/tmp/claude-1000/...`）重启后会丢；要保留的脚本放进 `SimAI-exp/tests/` 或 `SimAI-exp/tools/`。
- 拓扑生成器：`SimAI/astra-sim-alibabacloud/inputs/topo/gen_Topo_Template.py`，S1 的参数在 `SimAI-exp/topo/s1/gen.sh`。

## 8. 会话日志（新的在上）

- **2026-11-25**：补完 S1 最后一个拓扑（T-ToR_512g 26 项通过，与 11-03 结果一致），S1 完成；运行器测试从临时目录迁入 `SimAI-exp/tests/runner/`（126 项通过）；新增确定性回归 `tests/regress/determinism.py`（5 种 CC 结果与 FIX-013 时一致）；更新 research-plan、scenario-plan 中过时的部分；新增 CLAUDE.md、HANDOFF.md、`/handoff`。
- **2026-11-03**：FIX-013（误码模型）；拓扑与场景调研，写 `scenario-plan.md`（4 类拓扑、S1–S5 路线图、缺口 G1–G10）；S1 拓扑集合、`check_topology.py`、`tests/s1/s1.py`；FIX-014（流注入）；S1 仿真测试跑到 218 项时会话中断。
- **2026-11-02**：查清结果不确定的根因，FIX-009 至 FIX-012（确定性、SEED、内存），运行器改为按日期建目录；512 GPU 改用 TP8+DP 负载。512 GPU 单 Ring 测试耗尽内存导致整机卡死，此后所有仿真加内存硬上限。
- **2026-10-30/31**：三层 git 结构；FIX-001 至 FIX-008；运行器、监控与 `monitor.py`。
