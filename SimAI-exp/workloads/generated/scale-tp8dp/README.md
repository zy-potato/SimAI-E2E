# scale-tp8dp：分层并行组的规模负载

用于 64–512 GPU 的实验。单个 Ring 组（所有 GPU 一组）的流数约与 GPU 数的平方成正比，512 GPU 约 840 万条流、需要约 20 GB 内存；这里改为真实训练常用的分层并行组。

| 参数 | 值 |
| --- | --- |
| 格式 | `HYBRID_TRANSFORMER_FWD_IN_BCKWD`，与上游 README 的 Spectrum-X 示例相同 |
| TP | `model_parallel_NPU_group: 8`，机内 8 卡（NVLink） |
| DP | `all_gpus / 8`，每个 rail 一组，跨机 |
| 层 | 2 层，每层前向列为 TP AllReduce、权重梯度列为 DP AllReduce，数据量分别为 16 MiB 和 64 MiB（与 `p0-monitor/allreduce_16g.txt` 相同） |
| 计算时间 | 前向 556000 ns，其余 1 ns |
| 文件 | `tp8dp_<N>g.txt`，N = 64、128、256、512，只有 `all_gpus` 不同 |

实测（2026-11-02，FIX-012 之后，生成器拓扑 `gen_Topo_Template.py -topo Spectrum-X -g N -bw 400Gbps -gt H100`，DCQCN，8 线程）：

| GPU | 流数 | 峰值内存 | 耗时 |
| --- | --- | --- | --- |
| 64 | 16,128 | 0.24 GB | 28 s |
| 128 | 36,352 | 0.32 GB | 57 s |
| 256 | 89,088 | 0.51 GB | 117 s |
| 512 | 243,712 | 1.02 GB | 257 s |

注意：生成器默认参数的 rail-optimized 拓扑中，同 rail 的 DP 流量只经过 ASW、不经过 PSW，不会出现 ECMP 冲突；研究 ECMP 时要换拓扑参数（见 research-plan §1.3）。
