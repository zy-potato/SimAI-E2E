# plans：RC2 理想 sport 分配的计划文件（FIX-028）

每个文件是一次 ECMP 运行的 `raw/monitor/conn.txt`（集合通信每个连接的每个 QP 及其字节），作为 `p0-s5-train` 中 `<负载>-tor-ideal-<cc>` case 的 `sport_plan`。连接与字节由负载决定：同一负载在 5 个 SEED、T-RO51 与 T-ToR 上的 `conn.txt` 逐字节相同（2026-12-12 核对），所以每个负载一份计划，各 CC、各 SEED 共用；仿真在开始前按本次运行的 ECMP 哈希为每个跨服务器 QP 选 sport（`docs/s4-baselines.md` 第 6 节）。

| 文件 | 来源运行 | 行数 |
| --- | --- | --- |
| `trd.txt` | `SimAI-runs/202612/1212-p0-s5-train/trd-tor-ecmp-dcqcn/s1` | 1152 |
| `trm.txt` | `SimAI-runs/202612/1212-p0-s5-train/trm-ro51-dcqcn/s1`（与 5 个 SEED、`trm-tor-ecmp-dcqcn/s1` 的连接与字节相同，2026-12-13 核对） | 1152 |
