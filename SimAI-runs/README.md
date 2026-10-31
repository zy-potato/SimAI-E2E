# SimAI-runs：实验输出与数据处理

```text
SimAI-runs/
├── analysis/                      指标库、汇总、绘图脚本
│   └── monitor.py                 读取监控文件（下面的规则都已实现）
└── <exp-id>/<run-id>/             run-id = <case>_s<seed>[_<tag>]
    ├── manifest.json              三个仓库的 commit 和 dirty 标志、spec、命令、环境变量、状态、耗时
    ├── run.conf                   仿真实际读取的配置
    ├── raw/                       原始输出，git 忽略
    │   ├── monitor/               所有监控文件都在这里，文件名固定
    │   │   ├── qlen.csv  bw.csv  rate.csv  cnp.csv  pfc.csv  ports.csv  meta.csv
    │   ├── fct.txt  mix.tr  send.txt  stdout.log  flow.txt  trace.txt
    │   └── ncclFlowModel_*.csv
    ├── summary.csv                该次运行的指标汇总（入库）
    └── figures/                   图（入库）
```

例如：`SimAI-runs/P0-00-monitor-check/dcqcn_s1/raw/monitor/qlen.csv`。论文里的每张图都必须能追溯到一个 run-id；working tree 不干净时不跑正式实验。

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

run = "SimAI-runs/P0-00-monitor-check/dcqcn_s1"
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

- 默认：目录已存在就拒绝，整批都不运行，什么都不改。
- `--tag v2`：写新目录，旧目录不动。
- `--force`：旧目录改名为 `<run-id>.old-<时间>`，不删除；确认没用后自己手动删。
- 输入有错（拓扑不存在、配置项冲突等）时，在动任何目录之前就退出。
