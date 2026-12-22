# 上游 PR 总览

> 状态日期：2026-12-22。共 **18 个 PR 开着**（SimAI 11 个、ns-3 7 个），CLA 全部通过，与 `master` 无冲突，等维护者审查。还没有任何一个收到评审意见。
> 规则（用户 2026-12-11）：从上游 `master` 拉独立分支，每个 PR 只含一个对所有 SimAI 用户有用的修复；研究专用功能不提交。
> 2026-12-22 起用户授权 Claude 直接完成建分支、推送和开 PR（开 PR 用的是本机 git 保存的 GitHub 凭据调 API）。

## 1. 你接下来要做的事

| 序号 | 什么时候 | 做什么 |
| --- | --- | --- |
| 1 | 现在 | **不用做任何事。** 每一两周看一次 GitHub 通知即可。上游合并外部 PR 很慢：近一年合并过的几个里，快的 1 天、慢的 5 周，另有二十多个别人的 PR 开着、最早的两年多；最近一次合并是 2026-09-20。 |
| 2 | 收到评审意见时 | 把 PR 链接发给 Claude，说“处理这个 PR 的意见”。 |
| 3 | 维护者开始合并时 | 按下面第 2 节的“依赖”顺序。若维护者问先合哪个，回复：ns-3 [#27](https://github.com/aliyun/ns-3-alibabacloud/pull/27) 先于 SimAI #323；SimAI #322 先于 #323、#324；ns-3 #31 与 SimAI #326 一起；SimAI #325 与 SimCCL #5 一起。 |
| 4 | ns-3 的 PR 合并后 | SimAI `master` 记录的 ns-3 子模块提交需要更新。维护者一般自己做；没做的话让 Claude 开一个更新子模块指针的 PR。 |
| 5 | 4–6 周后 | 看 [SimCCL #5](https://github.com/aliyun/SimCCL/pull/5)（别人提的，SimAI #325 依赖它）。还没动静就让 Claude fork SimCCL，用备用补丁 `docs/upstream/SimCCL-tp1-ep-groups.patch` 另开一个。它的 v2.30 改动里有整段重复的代码，可以先在 #5 留言提醒（草稿见下）。 |
| 6 | 有空时 | 决定第 4 节里前两项要不要在上游开 issue（需要的话让 Claude 开）。 |
| 7 | 全部处理完后 | 清理本地工作目录（第 6 节）。 |

SimCCL #5 的留言草稿（可选）：

> The v2.30 hunk in `MockNcclGroup.cc` seems to be applied twice (`if (_TP_size > 1) {` is nested and the `else if (_TP_size == 1)` block appears two times). It compiles and works, but could be reduced to one block. aliyun/SimAI#325 depends on this fix.

论文开题与实验**不需要**等这些 PR：研究平台（`SimAI/` 的 `sender`、ns-3 的 `e2e` 分支）已经包含对应的修复，本次没有改动研究平台的任何源码，已有实验结果不受影响。

## 2. 全部 PR

### SimAI（aliyun/SimAI）

| PR | 修什么 | 对应 | 依赖 |
| --- | --- | --- | --- |
| [#317](https://github.com/aliyun/SimAI/pull/317) | `AS_SEND_LAT` 与时延表按 µs 生效（应为 ns） | FIX-003 | — |
| [#318](https://github.com/aliyun/SimAI/pull/318) | 集合通信按发起顺序执行（原来后进先出，多路径下相互等死） | FIX-022 | — |
| [#319](https://github.com/aliyun/SimAI/pull/319) | MTP 的两处数据竞争 | FIX-026、027 | — |
| [#320](https://github.com/aliyun/SimAI/pull/320) | `GLOBAL_T` 按配置生效（原来强制为 1） | FIX-032 | — |
| [#321](https://github.com/aliyun/SimAI/pull/321) | PFC 阈值按网卡速率（原来取到 NVLink 速率） | FIX-015 | — |
| [#322](https://github.com/aliyun/SimAI/pull/322) | 多线程结束时多个线程同时 `exit()` 导致段错误 | 本次新发现 | — |
| [#323](https://github.com/aliyun/SimAI/pull/323) | 接收端处理跑在发送端线程上：结果不确定、崩溃 | FIX-009 | #322；ns-3 #27 |
| [#324](https://github.com/aliyun/SimAI/pull/324) | 负载没跑完也返回退出码 0 | FIX-004 的一半 | #322 |
| [#325](https://github.com/aliyun/SimAI/pull/325) | TP=1 时前向、输入梯度列的 EP 通信一条流也不发 | FIX-019 | **SimCCL #5** |
| [#326](https://github.com/aliyun/SimAI/pull/326) | NVLink 端口 PFC headroom 太小 | FIX-023 | 与 ns-3 #31 配套 |
| [#327](https://github.com/aliyun/SimAI/pull/327) | 全网设备共用一个误码随机数对象 | FIX-013 | — |

### ns-3（aliyun/ns-3-alibabacloud）

| PR | 修什么 | 对应 | 依赖 |
| --- | --- | --- | --- |
| [#26](https://github.com/aliyun/ns-3-alibabacloud/pull/26) | HPCC INT 偏移错误、PFC 恢复时崩溃 | FIX-001、002 | — |
| [#27](https://github.com/aliyun/ns-3-alibabacloud/pull/27) | MTP 信箱并发插入：多线程段错误或卡死 | FIX-033 | — |
| [#28](https://github.com/aliyun/ns-3-alibabacloud/pull/28) | 删掉每个交换机里只写不读的 33.6 MB 数组 | FIX-012 | — |
| [#29](https://github.com/aliyun/ns-3-alibabacloud/pull/29) | “发送完成”报在错误的包上；流大小为 9000 整数倍时永远不报 | 本次新发现（FIX-025 中已含） | — |
| [#30](https://github.com/aliyun/ns-3-alibabacloud/pull/30) | 包时间向下取整，链路发得比标称速率快（最高 6.6%） | FIX-018 | — |
| [#31](https://github.com/aliyun/ns-3-alibabacloud/pull/31) | NVSwitch 从不发 PFC，NVLink incast 丢包卡死 | FIX-024 | 与 SimAI #326 配套 |
| [#32](https://github.com/aliyun/ns-3-alibabacloud/pull/32) | ECN 标记随线程调度变化，多线程结果不确定 | FIX-010 | — |

每个 PR 的问题、复现方法和实测数字都写在它自己的说明里。#313（旧的整分支 PR）已关闭。

## 3. 整体验证（18 个 PR 合在一起）

全部分支能依次合并（ns-3 #28 与 #31 原有一处相邻行冲突，已在 #31 追加提交消掉），合并后编译通过。同一批负载，上游原版与合并版本对比（8 线程；原版各跑 5 次，合并版本跑 3–5 次、另加 1 次单线程）：

| 负载 | 上游原版 | 合并后 |
| --- | --- | --- |
| 两层 AllReduce，流大小为 9000 整数倍 | 退出码 0，但只完成 32/64 条流 | 64/64 |
| 64 GPU HPN，TP8×DP8 AllReduce | 5 次只有 1 次正常结束 | 全部正常，结果一致 |
| 64 GPU HPN，TP8×EP8 All-to-All | 5 次 5 种结果 | 1 种 |
| 64 GPU HPN，DP AllReduce | 5 次 5 种结果 | 1 种 |
| 16 GPU DP AllReduce | 3 种结果 | 1 种 |
| 其余 3 组（含上游示例 `microAllReduce`） | 一致 | 一致 |

合并版本中单线程与 8 线程的结果逐行相同。机内 7 打 1 的 NVLink incast（测试代码临时注入）零丢包、全部完成。

## 4. 没有提交的，及原因

| 内容 | 原因 |
| --- | --- |
| 监控从未启动（FIX-004 另一半，以及依赖它的 FIX-005 至 007） | 启用监控会改变默认行为（生成大量输出文件），应先问维护者是否需要。适合开 issue。 |
| 持久连接（FIX-025 的其余部分） | 跨两个仓库的大改动，上游自己有未合并的 `SimAI_qpReuse` 分支。适合开 issue 讨论；其中“发送完成”的错误已单独提交（ns-3 #29）。 |
| 监控文件格式（FIX-008） | 按本项目分析脚本的需要改的。 |
| `SEED`、流注入、部分 GPU、RC2/RC3 基线、优先级、coflow（FIX-011、014、017、020、021、028–030） | 研究专用功能。 |
| release 编译（FIX-016） | 上游有意用 debug。 |
| 网卡令牌桶限速（FIX-031） | 改变了 HPCC 原版语义。 |

issue 草稿（监控）：

> The queue / bandwidth / rate / CNP monitors configured in `SimAI.conf` never produce data: `schedule_monitor()` in `network_frontend/ns3/common.h` has no caller. Is this intentional? If not, I can send a PR.

## 5. 顺带看到、未核实的问题

- `HAS_WIN 0` 时上游原版段错误（未查原因）。
- 配置里 `FLOW_FILE` / `TRACE_FILE` 指向的文件不存在时可能死循环。
- PINT（`CC_MODE 10`）仍用 `rand()`，多线程下不可复现。

## 6. 本地工作目录

| 目录 | 内容 |
| --- | --- |
| `~/research/projects/simai-pr` | 上游原版 SimAI，已编译，做对照用 |
| `~/research/projects/simai-pr-b` | SimAI PR 分支与增量编译试验树 |
| `~/research/projects/simai-pr-c` | 之前排查用的插桩树 |
| `~/research/projects/ns3-pr` | ns-3 PR 分支 |

PR 分支都已推到 GitHub（SimAI 在 `zy-potato/SimAI-Sender`，ns-3 在 `zy-potato/ns-3-alibabacloud`），本地目录可随时删。处理评审意见时还用得上，建议 PR 合并后再删：

```bash
cd /home/zy/research/projects/network-sim/SimAI
for w in simai-pr simai-pr-b simai-pr-c; do git worktree remove --force ~/research/projects/$w; done
git -C ns-3-alibabacloud worktree remove --force ~/research/projects/ns3-pr
```

`docs/upstream/` 下的 U1–U3 补丁和 `PR-texts.md` 是 2026-12-11 的准备材料，内容已在 #317–#319 里。
