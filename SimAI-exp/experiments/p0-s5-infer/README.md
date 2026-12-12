# p0-s5-infer

S5 问题三（`docs/s5-matrix.md` 4.3 节）：KV Cache 大流与 Decode All-to-All 小流的冲突。

- 负载：IN-128（DeepSeek-V3，Prefill 2 × 32 GPU、Decode 64 GPU，Azure 对话轨迹，load 0.8，2 个解码步），`workloads/generated/s5/in-mb{2,1}*`（`make.sh` 生成，SHA-256 见 `SHA256SUMS`）。
- case：`mb2`（DeepSeek 双微批重叠）/ `mb1`（不重叠，通信在关键路径上）× {`rr` 网卡轮转、`prio` 静态双优先级（分发/合并 pg 1，KV pg 3，`PRIORITY_SCHED 1`）、`bs` ByteScheduler 式（`FW_SCHED 1`，类别同上）、`sinc` Sincronia 式（`FW_SCHED 2`、`PRIORITY_SCHED 1`、`COLL_PG 7`，`coflow_file`）} × 三种 CC；`<mb>-decode`：只有 Decode 的参考。
- 指标：TPOT 均值/P99；分发/合并的 FCT 减速比，按目的 GPU 是否同时在接收 KV 分组；KV 传输时间、TTFT。
- 结论：见 `docs/s5-matrix.md`。
