# p0-s5-inferkv

S5 的 KV 加重推理场景（`docs/s5-matrix.md` 第 7 节，RC3 的辅场景）。

- 负载：IN-128 不重叠（`--micro-batches 1`），前缀缓存命中 0.563（`--cache-hit`，DeepSeek 公布的磁盘 KV 缓存命中率：Prefill 只算未命中的部分，Decode 仍收完整 KV），`workloads/generated/s5/in-mb1-ch*`。
- case：`ch-{rr,prio,bs,sinc}` × 三种 CC（基线设置同 `p0-s5-infer`），`ch-decode`：只有 Decode 的参考。
- 指标：TPOT、小流 P99（按目的 GPU 是否在接收 KV 分组）、TTFT P99（严格优先级下 KV 是否被饿住）、KV 减速比。
- 结论：见 `docs/s5-matrix.md`。
