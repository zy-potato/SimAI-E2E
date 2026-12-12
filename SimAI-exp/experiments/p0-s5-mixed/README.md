# p0-s5-mixed

S5 训推混合（`docs/s5-matrix.md` 4.4 节）。

- MX-shared（`shared-*`）：TR-D（2 层）占全部 128 GPU，推理 IN（不重叠，Prefill 0–63、Decode 64–127）的流量从同一批 GPU 发出，共用网卡。
- MX-sep（`sep-*`）：TR-D（2 层）占 GPU 0–63，推理在 64–127（Prefill 64–95、Decode 96–127），分用网卡、共用交换机。
- RC3 基线（`rr`、`prio`、`bs`、`sinc`，同 `p0-s5-infer`）× 三种 CC；参考：`train128`、`train64`（训练单独）、`sep-inferonly`（MX-sep 的推理单独）；MX-shared 的推理单独即 `p0-s5-infer` 的 `mb1-rr`。
- 指标：训练窗口与集合通信时间（总、未掩盖）、TPOT、小流减速比。
- 结论：见 `docs/s5-matrix.md`。
