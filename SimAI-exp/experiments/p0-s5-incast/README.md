# p0-s5-incast

S5 问题一（`docs/s5-matrix.md` 4.1 节）：同步启动的 N 打 1 Incast。

- 假设：同时开始的 N 条流在接收端 ToR 出口堆起队列，反馈至少滞后 1 个 RTT，DCQCN/TIMELY 的队列峰值与 PFC 暂停随 N 增长；HPCC 队列小但利用率约 0.95。
- 自变量：拓扑（T-RO51 同 rail，N = 4、8、15；T-ToR 跨机架，N = 16、32、64）、每个发送端 4/16 MiB、CC。
- 负载：`workloads/generated/s5/incast-*`（`incast_flows.py`），集合通信负载为空。
- 指标：完成时间 / 理想值、出口队列峰值与首 RTT 内的增长、PFC 暂停帧数、出口利用率。
- 结论：见 `docs/s5-matrix.md`。
