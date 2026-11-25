# SimAI-E2E

基于发送端控制的 AI 训推场景 RDMA 网络传输优化算法研究（拥塞控制 / 多路径 / 多流调度），仿真平台为 [SimAI](https://github.com/aliyun/SimAI)。

当前状态与下一步：[HANDOFF.md](HANDOFF.md)　|　Claude Code 工作规则：[CLAUDE.md](CLAUDE.md)

研究计划与规范：[docs/research-plan.md](docs/research-plan.md)　|　拓扑、场景与平台路线图：[docs/scenario-plan.md](docs/scenario-plan.md)　|　Git 操作规范：[docs/git-guide.md](docs/git-guide.md)　|　SimAI 修改与缺陷修复记录：[docs/simai-fixes.md](docs/simai-fixes.md)

## 结构

| 路径 | 内容 | 仓库 |
| --- | --- | --- |
| `docs/` | 开题报告、答辩 PPT、研究计划、笔记 | 本仓库 |
| `SimAI/` | 算法与平台代码（只在这里改算法） | 子模块 → zy-potato/SimAI-Sender `e2e-main` |
| `SimAI/ns-3-alibabacloud/` | 网络层（RDMA 网卡、交换机） | 嵌套子模块 → zy-potato/ns-3-alibabacloud-e2e `e2e-main` |
| `SimAI-exp/` | 实验输入：环境、拓扑、负载、配置、实验规格、运行器 | 本仓库 |
| `SimAI-runs/` | 实验输出与数据处理：manifest、汇总、图、分析脚本 | 本仓库（raw 数据不入库） |

## 获取与编译

```bash
git clone --recursive https://github.com/zy-potato/SimAI-E2E.git network-sim
cd network-sim/SimAI
./scripts/build.sh -c ns3        # 会从 ns-3-alibabacloud 复制到 extern/.../ns3-interface 再编译
```

## 运行实验

```bash
python3 SimAI-exp/tools/run_experiment.py p0-monitor-check          # 运行，目录自动创建
python3 SimAI-runs/analysis/monitor.py SimAI-runs/202611/1102-p0-monitor-check/dcqcn/s1   # 查看（路径换成实际日期）
```

结果目录和监控文件格式见 [SimAI-runs/README.md](SimAI-runs/README.md)，实验配置见 [SimAI-exp/README.md](SimAI-exp/README.md)。`AS_SEND_LAT` 的单位是 ns。

## 提交顺序

ns-3 → SimAI → 根仓库，每层先 push 再更新外层的子模块指针（计划 §5.2）。
