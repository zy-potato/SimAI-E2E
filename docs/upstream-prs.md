# 给上游提交的 PR

> 决定（用户 2026-12-11）：不再用研究分支 `e2e-main` 直接向上游提 PR（aliyun/SimAI #313 关闭或改为草稿），改为从上游 `master` 拉独立分支，每个 PR 只含一个对所有 SimAI 用户都有用的修复，附问题说明与验证。研究专用的功能（注入流、RC2/RC3 基线开关、监控输出格式、放置等）不提交。
> 分工：Claude 准备补丁（`docs/upstream/*.patch`，基于上游 `master`，在上游代码上编译并验证）、PR 标题与说明；用户建分支、提交、推送并在网页上开 PR（CLAUDE.md 规则 3）。

## 0. 进度（2026-12-22 起 Claude 无人值守批量提交，进行中）

用户 2026-12-22 授权 Claude 直接完成所有上游 PR（建分支、推送、开 PR）。PR 分支工作目录：`~/research/projects/simai-pr-b`（SimAI，增量编译试验树）、`simai-pr`（上游原版基线，不要改）、`ns3-pr`（ns-3）。已开：SimAI #320（FIX-032）、#321（FIX-015）、#322（并发 exit）、#323（FIX-009，依赖 ns-3 #27）；ns-3 #27（FIX-033）。下文第 1–4 节是 2026-12-11 的旧计划，完成后整体改写。

## 1. 上游现状（2026-12-11 核对）

- aliyun/SimAI `master` = `a57d765`，自我们分出后没有新提交。#313（`zy-potato:e2e-main` → `master`）开着：标题“e2e main”、无说明，6 条意见全部来自 Copilot 机器人（10-31，针对当时的监控修复），无人工评审。因为源分支就是 `e2e-main`，每次研究推送都会进入该 PR；且 `.gitmodules` 把 ns-3、SimCCL 指向个人 fork，上游无法合并。
- aliyun/ns-3-alibabacloud `master`：我们已提 #26（FIX-001/002，2026-11-11 起开着）。#21（他人）修 `RdmaHw::SendPacketComplete` 缺少 return 的未定义行为，与 N2 有重叠，N2 说明中注明。上游另有未合并的 `SimAI_qpReuse` 分支（2025-05，36 个文件的重构，含 QP 复用），与 N2 方向相同但互不依赖。

## 2. 计划

| 编号 | 仓库 | 内容 | 对应 | 依赖 | 状态 |
| --- | --- | --- | --- | --- | --- |
| U1 | SimAI | `AS_SEND_LAT` 单位错误（多乘 1000，实际单位为 µs） | FIX-003 | — | **补丁与说明已备好**，待用户开 PR |
| U2 | SimAI | 集合通信执行顺序 LIFO → FIFO（多路径下各 rank 顺序不一致而相互等死） | FIX-022 | — | **补丁与说明已备好**，待用户开 PR |
| U3 | SimAI | MTP 竞争：`SendFlow` 日志在临界区外往共享 map 插入；`boostedTick` 读正在删除的 `Sys` | FIX-027、FIX-026 | — | **补丁与说明已备好**，待用户开 PR |
| N2 + U5 | ns-3 + SimAI | “发送完成”在第一个包就报告（包长 < 9000 时）；同一连接上多步并发；改为按消息报告完成、每连接一个持久 QP 按序发送 | FIX-025 | U5 需 N2 合并后更新子模块指针 | 待准备 |
| N1 | ns-3 | NVSwitch 不发 PFC，NVLink incast 丢包卡死 | FIX-024 | — | 待准备 |
| N3 | ns-3 | 串行化时间与发包间隔向下取整到整纳秒，发送比标称速率快 1.2–4.5% | FIX-018 | — | 待准备 |
| U4 + N4 | SimAI + ns-3 | 结果随线程数变化：接收端工作在发送端 LP 上执行；ECN/PINT 共用随机数；加 `SEED` | FIX-009–011 | — | 待准备 |
| S1 + U6 | SimCCL + SimAI | TP=1 时 EP、DP_EP 组为空，All-to-All 静默不发流 | FIX-019 | — | 待准备 |
| N0 | ns-3 | HPCC INT 偏移、PFC 恢复崩溃 | FIX-001/002 | — | **已提**（ns-3 #26） |

顺序：先 U1–U3（只改前端、各自独立、改动小），再 N2+U5（价值最大但跨仓库），其余按需。

## 3. U1–U3 的验证（2026-12-11）

- 补丁：`docs/upstream/U1-send-lat-unit.patch`、`U2-collective-fifo.patch`、`U3-mtp-races.patch`；标题与英文说明：`docs/upstream/PR-texts.md`。
- 在上游 `master`（a57d765，子模块取它记录的版本）的副本上：三个补丁各自能单独套用，三种合并顺序都能依次套用（互不冲突）；三者一起套用后 `scripts/build.sh -c ns3` 编译通过（0 个错误）。
- 上游自带示例（`example/microAllReduce.txt`、`SimAI.conf`、16 卡 Spectrum-X）：原版上游不设 `AS_SEND_LAT` 389,404 µs、`=3000` 85,604 µs；套补丁后 1,991.8 µs、1,688.0 µs，运行正常。U2、U3 的证据取自本项目的 FIX-022、FIX-026/027（当时的代码与上游相同）。

## 4. 用户操作步骤（以 U1 为例，U2、U3 同理）

在仓库外另开一个工作目录做 PR 分支，不动研究用的 `SimAI/` 工作区：

```bash
cd /home/zy/research/projects/network-sim/SimAI
git fetch upstream
git worktree add ~/research/projects/simai-pr -b pr/send-lat-unit upstream/master
cd ~/research/projects/simai-pr
git apply /home/zy/research/projects/network-sim/docs/upstream/U1-send-lat-unit.patch
git commit -am "fix(ns3): AS_SEND_LAT and the send_lat tables take effect in µs instead of ns"
git push sender pr/send-lat-unit
# U2：回到 upstream/master 另起分支
git switch -c pr/collective-fifo upstream/master
git apply /home/zy/research/projects/network-sim/docs/upstream/U2-collective-fifo.patch
git commit -am "fix(ns3): run each rank's collectives in issue order (FIFO), avoiding cross-rank deadlocks"
git push sender pr/collective-fifo
# U3
git switch -c pr/mtp-races upstream/master
git apply /home/zy/research/projects/network-sim/docs/upstream/U3-mtp-races.patch
git commit -am "fix(ns3): two data races under MTP (shared map insert in SendFlow, boostedTick on a deleted Sys)"
git push sender pr/mtp-races
```

然后在 GitHub 上分别开 PR：base `aliyun/SimAI:master`，compare `zy-potato/SimAI-Sender:pr/...`，标题和说明复制 `docs/upstream/PR-texts.md` 的对应一节。全部做完后可删除工作目录：`git -C /home/zy/research/projects/network-sim/SimAI worktree remove ~/research/projects/simai-pr`。

关闭 #313 时可留言：

> Closing this in favor of smaller, self-contained PRs against `master` (one fix each, with measurements): #U1, #U2, #U3 (more to follow, including the ns-3 side). This branch also carries research-only changes and points the submodules to personal forks, so it is not meant to be merged as is.
