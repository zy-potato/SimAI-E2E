# s3-train：训练负载 TR-D、TR-M（S3.4）

由 `SimAI-exp/workloads/generators/train_workload.py` 生成，每个目录有 `workload.txt`（SimAI 负载）和 `manifest.json`（生成参数、每个集合通信的组与每 GPU 网络 / NVLink 字节、计算时间）。建模说明见 `docs/s3-workload.md` 第 7.4 节。重新生成：

```bash
G=SimAI-exp/workloads/generated/s3-train
for n in 128 256 512; do
  python3 SimAI-exp/workloads/generators/train_workload.py tr-d --gpus $n --out $G/tr-d_${n}g
  python3 SimAI-exp/workloads/generators/train_workload.py tr-m --gpus $n --out $G/tr-m_${n}g
done
python3 SimAI-exp/workloads/generators/train_workload.py tr-m --gpus 128 --a2a nccl --out $G/tr-m-nccl_128g
```

| 目录 | 模型与并行 | 窗口 | 每 GPU 网络 / NVLink 字节 | 计算时间 |
| --- | --- | --- | --- | --- |
| `tr-d_{128,256,512}g` | Llama 3 70B，TP 8（机内，SP）× DP 16/32/64，分布式优化器，序列 8192 | 最后一个微批，4 层 | 2.41 / 2.49 / 2.53 GB；3.76 GB | 57.2 ms |
| `tr-m_{128,256,512}g` | DeepSeek-V3 MoE 层，EP 64（8 台服务器）、注意力 DP、专家 DP 2/4/8，序列 4096，DeepEP 式（同 rail RDMA、节点限制 4、每节点去重） | 最后一个微批，2 层 | 2.83 / 3.36 / 3.62 GB；0 | 85.2 ms |
| `tr-m-nccl_128g` | 同上，但 All-to-All 为 NCCL 直接 All-to-All（TP 1、EP 64 个连续 GPU，跨 rail） | 同上 | 4.29 GB；2.77 GB | 85.2 ms |
