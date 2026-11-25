# S1 拓扑集合

全部课题实验只从这里选拓扑。设计依据、测试方法和结果见 [docs/s1-topology.md](../../../docs/s1-topology.md)。

```bash
./gen.sh                                                    # 重新生成（结果逐字节可复现）
python3 ../../tools/check_topology.py T-*                   # 静态检查 A1–A5
python3 ../../tests/s1/s1.py <输出目录> [拓扑...]           # 仿真测试 B1–B7（需要支持 FLOW_FILE 的二进制，FIX-014）
```

所有拓扑：每台服务器 8 张 H100，经 1 台 NVSwitch 互连（2880 Gbps、25 ns）；所有网络链路时延 500 ns；leaf 上下行 1:1。

| 文件 | 对应真实网络 | 结构 | 跨 rail / 跨机架的等价路径 | 用途 |
| --- | --- | --- | --- | --- |
| `T-RO51_128g` `_256g` `_512g` | Spectrum-X / HPN 式 51.2T、rail-optimized、单 segment | 每 rail 1 台 leaf（接全部服务器），400G | 16 / 32 / 64 | RC1、RC3、推理、训推混合的主拓扑；同 rail 流量没有 ECMP，RC2 只用跨 rail 流量（PXN 关闭或 DeepEP 低时延模式） |
| `T-HPN_128g` `_256g` `_512g` | 阿里 HPN 式双 ToR、rail-optimized、单 segment | 每 rail 2 台 leaf，网卡 2×200G 各接一台 | 32 / 64 / 128；同 rail 2 条 | RC2（网卡端口哈希）；验证 RC1/RC3 不依赖单 ToR |
| `T-RO25_512g` | DGX SuperPOD H100 式，每 SU 32 台服务器 | 2 个 SU，每 SU 每 rail 1 台 leaf（下行 32、上行 32），400G | 32；同 rail 跨 SU 32 条 | RC2 主拓扑（512 GPU） |
| `T-ToR_128g` `_256g` `_512g` | Meta AI Zone 式每机架一台 ToR，非 rail-optimized | 每台 ToR 接 2 台服务器的 16 张网卡，上行 16，400G | 16 | RC2 主拓扑（各规模都有 ECMP）；RC1 的跨机架 Incast |

说明：

- T-RO25 只有 512 GPU 版本：256 GPU 正好是一个满载的 SU，与 `T-RO51_256g` 逐字节相同；128 GPU 也是单 SU，只多出用不到的上行。
- 生成参数见 `gen.sh`；不要手改拓扑文件，改动一律改 `gen.sh` 后重新生成并重新检查。
