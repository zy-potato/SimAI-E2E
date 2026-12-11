# SimAI-runs：实验输出与数据处理

```text
SimAI-runs/
├── analysis/                      指标库、汇总、绘图脚本
│   └── monitor.py                 读取监控文件（下面的规则都已实现）
└── 202611/                        运行月份
    └── 1102-rc1-cc-baseline/      <月日>-<实验 id>[-<tag>]：一批对照实验
        └── dcqcn/                 case
            └── s1/                第几次重复，只跑一次也有 s1；sN 用 SEED N 运行
                ├── manifest.json  三个仓库的 commit 和 dirty 标志、spec、命令、环境变量、状态、耗时
                ├── run.conf       仿真实际读取的配置
                ├── raw/           原始输出，git 忽略
                │   ├── monitor/   所有监控文件都在这里，文件名固定
                │   │   ├── qlen.csv  bw.csv  rate.csv  cnp.csv  pfc.csv  ports.csv  meta.csv  conn.txt
                │   ├── fct.txt  mix.tr  send.txt  stdout.log  flow.txt  trace.txt
                │   └── ncclFlowModel_*.csv
                ├── summary.csv    该次运行的指标汇总（入库）
                └── figures/       图（入库）
```

例如：`SimAI-runs/202611/1102-rc1-cc-baseline/dcqcn/s1/raw/monitor/qlen.csv`。

这些目录都由运行器创建，不需要手动建。`202611/1102-rc1-cc-baseline/dcqcn/s1` 就是这次运行的 run-id，也记录在 manifest 里，论文里的每张图都必须能追溯到一个 run-id；working tree 不干净时不跑正式实验。

按阶段查找：`ls -d SimAI-runs/*/*-rc1-*`。

改用这个规则之前的结果（`SimAI-runs/P0-00-monitor-check/`，修复前、不可复现）已于 2026-11-25 删除。

## 监控文件

时间单位都是 ns，节点和端口的编号与 `ports.csv` 一致。

| 文件 | 列 | 什么时候写一行 | 如何读 |
| --- | --- | --- | --- |
| `qlen.csv` | `time_ns,node,port,queue,qlen_bytes,port_bytes` | 该队列的值变化时（含变成 0） | 值保持到下一行；还没有行时为 0 |
| `bw.csv` | `time_ns,node,port,bw_gbps` | 该端口在这个区间发送过数据 | 这一行覆盖 `time_ns` 之前的一个区间；没有行的区间为 0 |
| `rate.csv` | `time_ns,src,dst,sport,dport,size_bytes,rate_bps` | 该 QP 的速率变化时 | 值保持到下一行；QP 在 FCT 处结束 |
| `cnp.csv` | `time_ns,src,dst,sport,dport,size_bytes,cnp_total` | 每收到一个 CNP | 事件日志，覆盖全程；按时间排序后使用 |
| `pfc.csv` | `time_ns,node,node_type,port,type` | 每收到一个 PFC 帧 | 事件日志，覆盖全程；`type` 1 暂停、0 恢复；`node_type` 0 主机、1 交换机、2 NVSwitch；按时间排序后使用 |
| `ports.csv` | `node,port,peer,peer_port,rate_bps,delay_ns,kind` | 启动时写一次 | `kind`：`host-switch`、`switch-host`、`switch-switch`、`host-nvswitch`、`nvswitch-host` |
| `conn.txt` | `src dst comm channel nvls qp sport bytes`（空格分隔） | 正常结束时写一次 | 集合通信的每个连接（FIX-025）的每个 QP 及其累计字节（FIX-028）；可作另一次运行的 `sport_plan`。`fct.txt` 中集合通信每行是一条消息，同一 QP 的消息 sport 相同 |
| `meta.csv` | `key,value` | 结束时写一次 | `status`（`finished` / `incomplete`）、`end_ns`、采样窗口、间隔、最后采样时刻。**为空说明进程被杀** |

**分析时必须注意**：

1. 用 `monitor.py` 的 `Window` 取时间范围，不要用第一行和最后一行：没有写行的时段不代表没有数据。
2. 统计“所有端口”时用 `ports.csv` 作分母：从没排过队的端口不会出现在 `qlen.csv` 里。
3. 排除 NVLink：用 `ports.csv` 的 `kind` 过滤。
4. 画时序图用阶梯线（`where="post"`），普通折线会把空闲时段画成斜线。
5. 队列 0（ACK、CNP）不计入交换机的缓存统计，`qlen.csv` 中始终没有它。
6. 研究队列峰值用 1 µs 采样：误差上限是“链路速率 × 采样间隔 + 2 个包”。
7. 带宽用 10 µs 采样：1 µs 时包边界的量化误差很大（400G 链路读出 465 Gbps）。
8. 比较算法要看多次运行的分布，且对照组的监控设置必须相同，见 [simai-fixes.md](../docs/simai-fixes.md)“监控对仿真轨迹的影响”。

```python
import sys
sys.path.insert(0, "SimAI-runs/analysis")
import monitor

run = "SimAI-runs/202611/1102-p0-monitor-check/dcqcn/s1"
win = monitor.Window(run)                   # 未正常结束的运行会报错，不会被误用
ports = monitor.load_ports(run)
for key, steps in monitor.load_qlen(run).items():     # key = (node, port, queue)
    if ports[key[:2]]["kind"] == "switch-switch":
        stats = monitor.queue_stats(steps, win.start, win.end, thresholds=[100_000])
        p99 = monitor.time_percentile(steps, win.start, win.end, 99)
```

## 运行状态

`manifest.json` 的 `status`：

| 值 | 含义 | 数据 |
| --- | --- | --- |
| `finished` | 工作负载完成 | 可用；`notes` 提示监控窗口是否提前结束 |
| `incomplete` | 事件队列耗尽，工作负载没有完成（返回码 2） | 保留，用于排查，不能用于结论 |
| `timeout` / `interrupted` | 被运行器终止 | 保留，已写入的都是完整的行；`meta.csv` 为空 |
| `crashed` | 其他退出码 | 保留，见 `raw/stdout.log` |

## 不会丢数据的规则

日期取命令启动的那一刻，整条命令只取一次，跑过午夜也不会拆到两个目录。

| 情况 | 命令 | 结果 |
| --- | --- | --- |
| 今天第一次跑 | `run_experiment.py <id>` | 自动创建 `<YYYYMM>/<MMDD>-<id>/` |
| 今天再跑一遍已有的 case | 同上 | 拒绝，什么都不改，并提示可用的做法 |
| 今天补跑没跑过的 case | `--only hpcc` | 写进同一个目录 |
| 给已有 case 增加重复 | `--only dcqcn --repeats 6-10` | 写进同一个目录 |
| 第二天补跑 | `--only hpcc --date 1102` | 写回 `1102-<id>/`；该目录不存在时报错 |
| 第二天正常跑 | `run_experiment.py <id>` | 新目录 `1103-<id>/` |
| 想保留旧结果并整批重跑 | `--tag v2` | 新目录 `<MMDD>-<id>-v2/` |
| 确认旧结果有问题 | `--force` | 旧的 `s1` 改名为 `s1.old-<时间>`，不删除；确认没用后自己手动删 |

**一个日期目录就是一批对照实验，必须可比。** 把运行写进已有目录时，运行器会和里面已有的运行核对；下面任何一项不同都拒绝运行，`--force` 也不能绕过，需要用 `--tag` 另起一批：

- 仿真器的指纹：二进制和它加载的全部 ns-3 动态库（`libns3*.so`）的哈希。ns-3 的模型代码都在动态库里，只改 ns-3 时二进制本身可能不变；
- `spec.yaml` 的共用设置（`repeats` 和 `cases` 除外）；
- 同一 case 的设置；
- 拓扑和负载文件的哈希（case 单独指定时只和同一 case 比）；
- 实验 id 和 tag（防止 `rc1-a --tag v2` 与实验 `rc1-a-v2` 撞名）。

输入有错（拓扑不存在、配置项冲突、名字不合法等）时，在动任何目录之前就退出。

**SEED 与可复现性**（FIX-009 至 FIX-011）：`sN` 用 `SEED N` 运行，`SEED` 由运行器写入，spec 里不能写。同一配置、同一 SEED 的结果完全确定，与线程数无关；不同 SEED 改变 ECN 标记、PINT 采样和 ECMP 路径。HPCC、TIMELY 自身没有随机性，在没有 ECMP 选择的拓扑上各个 SEED 结果相同，这是正确行为。`fct.txt`、`cnp.csv`、`pfc.csv` 由各 LP 在事件发生时写入，**行的先后**可能不同，内容相同，比较或读取前先排序。
