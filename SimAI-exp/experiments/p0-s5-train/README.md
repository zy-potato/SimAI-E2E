# p0-s5-train

S5 问题一、二（`docs/s5-matrix.md` 4.1、4.2 节）。

- 负载：TR-D（Llama 3 70B，TP 8 × DP 16，4 层窗口）、TR-M（DeepSeek-V3 MoE，DeepEP 式 All-to-All，2 层窗口），`workloads/generated/s3-train/`。
- case：`<负载>-ro51`（T-RO51，同 rail 单一路径，无 ECMP 冲突的参考）、`<负载>-tor-ecmp`（T-ToR，ECMP）、`<负载>-tor-qp4`（静态多 QP：`QPS_PER_CONNECTION 4`、`QP_SPLIT 1`）、`<负载>-tor-ideal`（理想 sport 分配，计划文件取自 `<负载>-tor-ecmp-dcqcn/s1` 的 `conn.txt`，复制到 `workloads/generated/s5/plans/`；ECMP 跑完后加入）× 三种 CC。
- 问题一：TR-M 的 All-to-All 在 T-RO51/T-ToR 上的队列与 PFC。问题二：T-ToR 对 T-RO51 的倍数、链路不均衡度，多 QP 与理想分配的改善。
- 结论：见 `docs/s5-matrix.md`。
