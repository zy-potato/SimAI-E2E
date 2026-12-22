# SimAI 修改与缺陷修复记录

> 记录本项目对 SimAI（含 ns-3-alibabacloud、SimCCL、aicb 等子模块）所做的**缺陷修复与平台性修改**，长期维护。
> 算法研究本身（RC1/RC2/RC3 的新机制）不记录在这里，写在各研究章节的设计文档中。
> 配套文档：[git-guide.md](git-guide.md)（提交流程）、[research-plan.md §1.4](research-plan.md)（已知坑）。

## 维护规则

1. **一个问题一个条目**，编号为 `FIX-NNN`，按发现顺序递增，不复用。已修复的条目不删除。
2. 每个条目严格按下面的模板写六部分：标题、出错位置、出错原因、出错后果、修改方案、原代码与修复后的代码。
3. 提交修复时，commit message 末尾注明编号，例如 `fix(infra): correct AS_SEND_LAT unit to ns (FIX-003)`，并把 commit ID 填回条目的元信息行。
4. “出错后果”要区分**实测**与**代码分析推导**；没有实测数据的写明“推导”。
5. 发现但尚未修复的问题，先登记到文末的“待处理问题”，修复时再转为正式条目。
6. 修改上游代码会增加同步上游时的冲突，因此只修**影响正确性或实验结论**的问题；纯编译警告不修。

## 索引

| 编号 | 标题 | 层 | 仓库 / 文件 | 状态 | 提交 | 日期 |
| --- | --- | --- | --- | --- | --- | --- |
| FIX-001 | PFC 恢复（RESUME）时崩溃 | 网络层 | ns-3 / `qbb-net-device.cc` | 已修复 | ns-3 `5acd54a` | 2026-10-27 |
| FIX-002 | HPCC 交换机 INT 写入偏移错误 | 网络层 | ns-3 / `switch-node.cc` | 已修复 | ns-3 `5acd54a` | 2026-10-27 |
| FIX-003 | `AS_SEND_LAT` 时间单位错误（多乘 1000） | 前端 | SimAI / `entry.h` | 已修复 | SimAI `411c4e1` | 2026-10-30 |
| FIX-004 | 监控从未启动，且卡住的实验会被当成成功 | 前端 | SimAI / `common.h`、`entry.h`、`AstraSimNetwork.cc` | 已修复 | SimAI `5b269de` | 2026-10-30 |
| FIX-005 | 监控文件命名错误 | 前端 | SimAI / `common.h` | 已修复 | SimAI `5b269de` | 2026-10-30 |
| FIX-006 | 监控数值错误（速率截断、计数器未初始化） | 网络层 | ns-3 / `rdma-hw.cc`、`switch-node.cc` | 已修复 | ns-3 `c05e7b1` | 2026-10-30 |
| FIX-007 | CNP 计数不准确 | 网络层 | ns-3 / `rdma-hw.cc` | 已修复 | ns-3 `c05e7b1` | 2026-10-30 |
| FIX-008 | 监控文件格式不统一，队列文件冗余且多优先级下会漏记 | 两层 | ns-3、SimAI | 已修复 | ns-3 `c05e7b1`、SimAI `5b269de` | 2026-10-30 |
| FIX-009 | 接收端的处理在发送端的 LP 上执行，结果取决于 LP 的处理顺序 | 前端 | SimAI / `entry.h` | 已修复 | SimAI `cb562c0` | 2026-11-02 |
| FIX-010 | ECN 标记和 PINT 的随机数取决于线程执行顺序 | 两层 | ns-3 / `switch-mmu`、`switch-node`、`rdma-hw`、`pint`；SimAI / `common.h` | 已修复 | ns-3 `cf4a87e`、SimAI `cb562c0` | 2026-11-02 |
| FIX-011 | 增加 `SEED` 配置 | 前端 | SimAI / `common.h`；运行器 | 已修复 | SimAI `cb562c0`；根仓库 `be8f185` | 2026-11-02 |
| FIX-012 | 交换机里只写不读的数组占用大量内存 | 网络层 | ns-3 / `switch-node`、`nvswitch-node` | 已修复 | ns-3 `cf4a87e` | 2026-11-02 |
| FIX-013 | 链路误码模型共用随机序列 | 前端 | SimAI / `common.h` | 已修复 | SimAI `cb562c0` | 2026-11-03 |
| FIX-014 | 新增：按 `FLOW_FILE` 注入点对点流 | 前端 | SimAI / `common.h`、`entry.h`、`AstraSimNetwork.cc` | 已完成 | SimAI `cb562c0` | 2026-11-03 |
| FIX-015 | PFC 动态阈值按 NVLink 速率而不是网卡速率调整 | 前端 | SimAI / `common.h` | 已修复 | SimAI `c10ca9c` | 2026-11-25 |
| FIX-016 | 编译方式由 debug 改为 release（保留断言） | 编译 | SimAI / `build.sh` ×2；根仓库 `test_runner.py` | 已完成 | SimAI `c10ca9c`；根仓库 `a3a48d4` | 2026-11-25 |
| FIX-017 | 新增：交换机缓存按端口总速率折算（`BUFFER_MB_PER_TBPS`） | 前端 | SimAI / `common.h` | 已完成 | SimAI `c10ca9c` | 2026-11-25 |
| FIX-018 | 包的串行化时间和发包间隔向下取整到整纳秒，发送比标称速率快 | 网络层 | ns-3 / `data-rate`、`qbb-net-device`、`rdma-hw`、`rdma-queue-pair.h` | 已修复 | ns-3 `2e4b5d4`（SimAI `c10ca9c` 更新指针） | 2026-11-26 |
| FIX-019 | TP=1 时 EP、DP_EP 通信静默出错（All-to-All 不发流、DP_EP 落在错误的组） | 两层 | SimCCL / `MockNcclGroup.cc`（v2.30）；SimAI / `Workload.cc` | 已修复 | SimCCL `c5a5538`、SimAI `6ec7803` | 2026-11-28 |
| FIX-020 | 新增：注入流按依赖触发（`FLOW_FILE` 的 DAG 格式与屏障）；集合通信流的 sport 回绕时跳过注入流的端口 | 前端 | SimAI / `common.h`、`entry.h` | 已完成 | SimAI `1b733b7` | 2026-11-28 |
| FIX-021 | 新增：训练作业只占拓扑中前 all_gpus 个 GPU（G3） | 前端 | SimAI / `AstraSimNetwork.cc` | 已完成 | SimAI `555378b` | 2026-11-30 |
| FIX-022 | 同一通信组的各 rank 以不同顺序执行集合通信，多路径下相互等待而卡死（F10 之一） | 前端 | SimAI / `AstraSimNetwork.cc` | 已修复 | SimAI `555378b` | 2026-11-30 |
| FIX-023 | PFC headroom 未计入包长，NVLink 端口偏小 | 前端 | SimAI / `common.h` | 已修复 | SimAI `555378b` | 2026-11-30 |
| FIX-024 | NVSwitch 不发 PFC，NVLink incast 时丢包、流卡死（F10 之二） | 网络层 | ns-3 / `nvswitch-node` | 已修复 | ns-3 `312a719`（SimAI `555378b` 更新指针） | 2026-11-30 |
| FIX-025 | 集合通信每步新建 QP、同一连接上的多步并发发送，“发送完成”在第一个包发出时就报告（F11 / G4） | 两层 | ns-3 / `rdma-hw`、`rdma-queue-pair`、`qbb-net-device`；SimAI / `entry.h`、`Sys.cc`、`NcclFlowModel`、`AstraNetworkAPI.hh` | 已修复 | ns-3 `3b53891`、SimAI `4a767c2` | 2026-12-10 |
| FIX-026 | `Sys::boostedTick()` 读 `all_generators` 与其他线程删除已完成的 rank 竞争 | 前端 | SimAI / `Sys.cc`、`Sys.hh` | 已修复 | SimAI `4a767c2` | 2026-12-10 |
| FIX-027 | `SendFlow` 末尾的日志在临界区外对共享 `std::map` 用 `operator[]`（插入），与其他线程的修改竞争 | 前端 | SimAI / `entry.h` | 已修复 | SimAI `4a767c2` | 2026-12-10 |
| FIX-028 | 新增：RC2 基线——每连接多个 QP（`QPS_PER_CONNECTION`、`QP_SPLIT`）、理想 sport 分配（`SPORT_PLAN_FILE`、`CONN_OUTPUT_FILE`） | 两层 | ns-3 / `switch-node`、`rdma-hw`；SimAI / `common.h`、`entry.h`；根仓库运行器 | 已完成 | ns-3 `3b53891`、SimAI `4a767c2`、根仓库 `ab6aa68` | 2026-12-10 |
| FIX-029 | 新增：优先级通道（G5）——网卡与交换机严格优先级（`PRIORITY_SCHED`）、集合通信的 pg（`COLL_PG`） | 两层 | ns-3 / `qbb-net-device`、`broadcom-egress-queue`；SimAI / `common.h`、`entry.h`；`infer_flows.py --pg` | 已完成 | ns-3 `3b53891`、SimAI `4a767c2`、根仓库 `ab6aa68` | 2026-12-10 |
| FIX-030 | 新增：RC3 框架层基线——ByteScheduler 式发送调度（`FW_SCHED 1`）、Sincronia 式 coflow 排序（`FW_SCHED 2`） | 前端 | SimAI / `common.h`、`entry.h`；`infer_flows.py`（`coflows.txt`） | 已完成 | SimAI `4a767c2`、根仓库 `ab6aa68` | 2026-12-10 |
| FIX-031 | 网卡限速不补回被其他 QP 的包耽误的时间：改为令牌桶式（突发一个包），旧方式留作 `NIC_TOKEN_BUCKET 0` | 两层 | ns-3 / `rdma-hw`；SimAI / `common.h` | 已修复 | ns-3 `2d84199`、SimAI `d855c03`、根仓库 `037b9bb` | 2026-12-11 |
| FIX-032 | `GLOBAL_T` 读入后被强制改为 1，配置为 0 时静默失效 | 前端 | SimAI / `common.h`、`inputs/config/SimAI.conf` | 已修复 | SimAI `8d4d801` | 2026-12-17 |
| FIX-033 | MTP：非相邻 LP 之间的事件并发地往对方的信箱 `std::map` 插入新键，map 损坏，线程死循环或段错误 | 网络层 | ns-3 / `mtp/model/logical-process` | 已修复 | ns-3 `52fe1cb`（SimAI `a8ba6ac` 更新指针） | 2026-12-18 |

## 条目模板

````markdown
## FIX-NNN 标题

> 状态：已修复 / 待修复 ｜ 仓库与提交：xxx `commit` ｜ 日期：YYYY-MM-DD ｜ 验证：……

### 1. 标题
一句话说明是什么问题。

### 2. 出错位置
仓库、文件、函数、行号（以修复前版本为准）。

### 3. 出错原因
根因：哪里的假设与实际不符，问题从何而来。

### 4. 出错后果
对仿真运行和实验结论的影响（注明“实测”或“推导”）。

### 5. 修改方案
怎么改、为什么这样改、如何验证、对已有结果的影响。

### 6. 原代码与修复后的代码
```cpp
// 原代码
```
```cpp
// 修复后
```
````

---

## FIX-001 PFC 恢复（RESUME）时崩溃

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `5acd54a`（SimAI 指针 `6342308`） ｜ 日期：2026-10-27 ｜ 验证：修复后 PFC 场景可正常运行（开题前期工作中的 Incast 实验）

### 1. 标题

网卡或交换机端口收到 PFC RESUME 时，用 PFC 优先级号去索引 QP 数组，导致空指针或越界访问而崩溃。

### 2. 出错位置

- 仓库：`SimAI/ns-3-alibabacloud`
- 文件：`simulation/src/point-to-point/model/qbb-net-device.cc`
- 函数：`QbbNetDevice::Resume(unsigned qIndex)`（修复前约第 456–466 行）
- 调用方：`QbbNetDevice::Receive()` 收到 PFC 帧（`l3Prot == 0xFE`）时立即调用 `Resume(qIndex)`，或在 PAUSE 计时到期后调用

### 3. 出错原因

`Resume` 的参数 `qIndex` 是 **PFC 优先级号**（0–7，数据流默认用 `pg=3`），但原代码把它当作 **QP 下标**：`m_rdmaEQ->GetQp(qIndex)`，即 `m_qpGrp->m_qps[qIndex]`。这样做有两个问题：

1. **交换机端口**：每个 `QbbNetDevice` 构造时都会创建 `m_rdmaEQ`，但 `m_rdmaEQ->m_qpGrp` 只在 `RdmaHw::Setup()` 里为主机和 NVSwitch 的网卡赋值。交换机端口的 `m_qpGrp` 是空指针，调用 `GetQp` 时解引用空指针。
2. **主机网卡**：`m_qps[3]` 在当前 QP 数少于 4 时越界（未定义行为）；即使没有越界，取到的也只是任意一个 QP，与被恢复的优先级毫无关系。

原代码这样写的意图是判断“该设备是否是开启 NVLS 的 NVSwitch”，需要走 `SwitchAsHostSend()`。但这个判断用错了索引，也没有先区分节点类型。

### 4. 出错后果

- **推导**：只要发生一次 PFC 的 PAUSE→RESUME，交换机端口（交换机之间的级联 PFC）或主机网卡（QP 数少于 4 时）就会崩溃（segfault）或产生未定义行为。
- 而 PFC 恰恰是研究内容一（Incast 下的 PFC 暂停）和问题一验证的核心现象，所以在修复前，**所有会触发 PFC 的实验都无法完成**。
- 不触发 PFC 的轻载实验不受影响，因此这个问题在官方小规模示例中不会暴露。

### 5. 修改方案

- 不再用 `qIndex` 取 QP。只有节点类型为 NVSwitch（`GetNodeType() == 2`）、并且 `m_rdmaEQ` 与 `m_qpGrp` 都非空时，才遍历该设备的全部 QP；若其中存在 `nvls_enable == 1` 的 QP，则走 `SwitchAsHostSend()`。
- 其他情况（主机、普通交换机）统一调用 `DequeueAndTransmit()` 恢复普通发送。
- 对已有结果的影响：修复前触发 PFC 的实验会直接崩溃，不存在可用的旧结果，因此不需要重跑。

### 6. 原代码与修复后的代码

```cpp
// 原代码（qbb-net-device.cc, QbbNetDevice::Resume）
Ptr<RdmaQueuePair> lastQp = m_rdmaEQ->GetQp(qIndex);
if(lastQp->nvls_enable == 1 && m_node->GetNodeType() == 2) SwitchAsHostSend(); 
else DequeueAndTransmit();
```

```cpp
// 修复后
// qIndex 是 PFC 优先级号，不是 QP 下标。只有存在 NVLS QP 的 NVSwitch
// 需要走 SwitchAsHostSend；主机和普通交换机一律恢复普通发送流程。
if (m_node->GetNodeType() == 2 && m_rdmaEQ != nullptr &&
	m_rdmaEQ->m_qpGrp != nullptr) {
	for (uint32_t i = 0; i < m_rdmaEQ->GetFlowCount(); i++) {
		Ptr<RdmaQueuePair> qp = m_rdmaEQ->GetQp(i);
		if (qp != nullptr && qp->nvls_enable == 1) {
			SwitchAsHostSend();
			return;
		}
	}
}
DequeueAndTransmit();
```

---

## FIX-002 HPCC 交换机 INT 写入偏移错误

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `5acd54a`（SimAI 指针 `6342308`） ｜ 日期：2026-10-27 ｜ 验证：修复后 HPCC（`CC_MODE 3`）可正常运行并作为基线

### 1. 标题

交换机为 HPCC 写入 INT 逐跳信息时，按旧的 4 字节 seq 计算偏移，写错了位置，覆盖了报文的序列号和优先级字段，接收端读到的 INT 也始终为空。

### 2. 出错位置

- 仓库：`SimAI/ns-3-alibabacloud`
- 文件：`simulation/src/point-to-point/model/switch-node.cc`
- 函数：`SwitchNode::SwitchNotifyDequeue()`，出队时插入 INT 的分支（修复前第 225 行）
- 相关定义：`applications/model/simple-seq-ts-header.cc`（数据报文 UDP 载荷的格式）、`network/utils/custom-header.cc`（接收端解析）、`network/utils/int-header.{h,cc}`

### 3. 出错原因

交换机直接把报文缓冲区强制转换成 `IntHeader*`，偏移量是写死的：

`PPP(14) + IPv4(20) + UDP(8) + 6`

其中 `6` 来自旧版 SeqTs 头：4 字节 seq 加 2 字节 PG。但在当前代码里，数据报文的 UDP 载荷由 `SimpleSeqTsHeader` 序列化，其中 **seq 是 `uint64_t`**（`WriteHtonU64`），PG 是 `uint16_t`，INT 前面的前缀实际是 **8 + 2 = 10 字节**。接收端 `CustomHeader` 也按 `ReadNtohU64(seq) → ReadNtohU16(pg) → INT` 的顺序解析。seq 被扩成 64 位后，交换机这处硬编码的偏移没有同步更新（推测来源于 HPCC 原始仿真代码中 32 位 seq 的写法）。

### 4. 出错后果

（推导：按字节偏移分析得出。修复前的运行现象没有留存记录，可补充。）

以 UDP 载荷起点为 0，交换机写入的位置比正确位置提前了 4 字节：

| 字节 | 实际字段 | 交换机误认为的字段 |
| --- | --- | --- |
| 0–5 | seq 高 6 字节 | — |
| **6–7** | **seq 低 2 字节** | hop[0] 前 2 字节 |
| **8–9** | **PG** | hop[0] 中间 2 字节 |
| 10–51 | INT（hop[0..4] + nhop） | hop[0] 后半部分 … nhop（位于实际 hop[4] 内部） |

1. **INT 反馈丢失**：接收端在正确偏移（第 50–51 字节）读取 `nhop`，交换机从未写过这里，所以 `nhop` 始终为 0。HPCC 拿不到任何逐跳负载信息，速率计算失效，基线相当于没有拥塞控制。
2. **序列号被篡改**：每经过一跳交换机，seq 的低 16 位都会被时间戳等数据覆盖。接收端的序号检查会判定为乱序或重复，触发 NACK 和 go-back-N 重传，流可能长时间无法完成。
3. **PG 被篡改**：接收端按 PG 查找接收 QP，PG 被改后会建立错误的接收 QP，ACK 也会携带错误的 PG。发送端按 PG 查找发送 QP 时找不到，这个 ACK 就被丢弃，流可能卡住。
4. HPCC-PINT（`CC_MODE 10`）使用同一个错误指针，同样受影响。DCQCN、TIMELY、DCTCP 模式不写 INT，不受影响。
5. 对研究的影响：HPCC 是研究内容一的对比基线，修复前的 HPCC 结果不可用。

### 5. 修改方案

- 不再写死偏移，改为根据序列化后的长度计算：前缀长度 = `SimpleSeqTsHeader::GetHeaderSize() - IntHeader::GetStaticSize()`（即 seq 和 PG 的长度）。这样 seq 或 PG 的类型以后再变，偏移也会自动跟着变。
- IPv4（20 字节）和 UDP（8 字节）报头长度改用具名常量，替代魔数。
- 在 `switch-node.cc` 中引入 `ns3/simple-seq-ts-header.h`。
- 对已有结果的影响：修复前所有 `CC_MODE 3` 和 `CC_MODE 10` 的结果作废，需要重跑。

### 6. 原代码与修复后的代码

```cpp
// 原代码（switch-node.cc, SwitchNotifyDequeue）
IntHeader *ih = (IntHeader*)&buf[PppHeader::GetStaticSize() + 20 + 8 + 6]; // ppp, ip, udp, SeqTs, INT
```

```cpp
// 修复后（另在文件头部加入 #include "ns3/simple-seq-ts-header.h"）
// 数据包的 UDP 载荷由 SimpleSeqTsHeader 构造：先写 seq 和 PG，再写 INT 头。
// 用序列化长度之差计算 seq/PG 前缀，避免把 C++ 对象 sizeof 或固定偏移当成线上格式。
const uint32_t kIpv4HeaderBytes = 20;
const uint32_t kUdpHeaderBytes = 8;
const uint32_t kSeqTsPrefixBytes =
	SimpleSeqTsHeader::GetHeaderSize() - IntHeader::GetStaticSize();
IntHeader *ih = reinterpret_cast<IntHeader*>(
	&buf[PppHeader::GetStaticSize() + kIpv4HeaderBytes +
		 kUdpHeaderBytes + kSeqTsPrefixBytes]);
```

---

## FIX-003 `AS_SEND_LAT` 时间单位错误（多乘 1000）

> 状态：已修复 ｜ 仓库与提交：SimAI-Sender `411c4e1`（合并 `2dc60df`，根仓库指针 `bbfbc9c`） ｜ 日期：2026-10-30 ｜ 验证：实测，见第 5 部分

### 1. 标题

每条流的发送延迟 `send_lat` 被多乘了 1000：查表值和 `AS_SEND_LAT` 按 ns 设计，实际却按 µs 生效。不设置环境变量时，每条流会被额外延迟 7–25 ms。

### 2. 出错位置

- 仓库：`SimAI`
- 文件：`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/entry.h`
- 函数：`SendFlow()`（修复前第 168–178 行和第 195 行）

### 3. 出错原因

- 最初版本（`1854d89`）中，`AS_SEND_LAT` 按 **µs** 设计：`send_lat *= 1000` 把 µs 换算为 ns，再交给 `Time()`。ns-3 的时间精度是 ns（`time.cc` 中 `SetResolution(Time::NS)`），所以当时的换算是对的。
- SimAI 1.7（`632e146`）新增了按（算法、协议、链路）查表的延迟，表值已经是 **ns**（例如 Ring+LL+NVLINK = 7200），文档也改为“单位 ns”。但 `send_lat *= 1000` 没有删除，只加了一句错误的注释 `// ns → ps (ns3 Time unit)`，即误以为 ns-3 的时间单位是 ps。
- 此外，`Time(int)` 按全局时间精度解释传入的整数，单位不明确，不容易看出这里有错。

### 4. 出错后果

（实测：16 卡 Spectrum-X，microAllReduce，每次迭代有 28 个串行的 Ring 步。）

- 不设置 `AS_SEND_LAT` 时，每条流平均额外延迟约 13.85 ms，迭代时间为 **389,322 µs**；修正后为 1,910 µs，失真约 200 倍。
- 所有设置了 `AS_SEND_LAT=N` 的运行，实际延迟都是 N µs，而不是文档写的 N ns。上游自己的 A/B 数据也能印证：`AS_SEND_LAT=6000` 比 `=6` 多出的 167.8 ms，正好等于 28 × 6 ms。
- 对研究的影响：发送延迟掩盖了网络层效应，CCT 和迭代时间都会被严重高估。修正前的结果不能与修正后的结果直接比较。

### 5. 修改方案

- 删除多余的 `send_lat *= 1000`。查表值和 `AS_SEND_LAT` 统一按 **ns** 计算，与上游文档保持一致。
- 启动应用时改用 `NanoSeconds(send_lat)`，显式写明单位，不再依赖全局时间精度。
- `AS_SEND_LAT` 只在第一次使用时解析并缓存（原来每条流都调用一次 `getenv`）。负数或非整数直接报错退出。第一次使用时打印实际生效的来源和数值，便于写入实验 manifest。
- 上游文档没有修改（避免同步上游时冲突）。旧脚本和教程中按 µs 写的 `AS_SEND_LAT=N` 需改为 `N×1000`，例如 vidur 中的 `AS_SEND_LAT=6`。
- 验证结果：

| 用例 | 结果 |
| --- | --- |
| 新 `AS_SEND_LAT=3000` | 1606.549 µs，与修正前的 `=3` 完全一致 |
| 不设置（查表） | 1,910 µs（修正前 389,322 µs） |
| `AS_SEND_LAT=0` | 1,522.5 µs |
| `AS_SEND_LAT=-5` | 报错退出（退出码 255） |

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h, SendFlow）
  // AS_SEND_LAT env var overrides everything (highest priority, for A/B experiments)
  const char* send_lat_env = std::getenv("AS_SEND_LAT");
  if (send_lat_env) {
    try {
      send_lat = std::stoi(send_lat_env);
    } catch (const std::invalid_argument& e) {
      NcclLog->writeLog(NcclLogLevel::ERROR,"send_lat set error");
      exit(-1);
    }
  }
  send_lat *= 1000; // ns → ps (ns3 Time unit)
  ...
    appCon.Start(Time(send_lat));
```

```cpp
// 修复后
  // AS_SEND_LAT env var overrides everything (highest priority, for A/B experiments).
  // Unit: ns, same as the tables above. Parsed once; -1 means "not set, use table".
  static const int send_lat_override = [NcclLog] {
    const char* send_lat_env = std::getenv("AS_SEND_LAT");
    if (!send_lat_env) {
      std::cout << "send_lat: per-(algorithm, protocol, link) table, unit ns" << std::endl;
      return -1;
    }
    int v = -1;
    try {
      v = std::stoi(send_lat_env);
    } catch (const std::exception& e) {
      v = -1;
    }
    if (v < 0) {
      NcclLog->writeLog(NcclLogLevel::ERROR,"send_lat set error");
      std::cerr << "AS_SEND_LAT must be a non-negative integer in ns, got: " << send_lat_env << std::endl;
      exit(-1);
    }
    std::cout << "send_lat: AS_SEND_LAT override = " << v << " ns" << std::endl;
    return v;
  }();
  if (send_lat_override >= 0) {
    send_lat = send_lat_override;
  }
  ...
    appCon.Start(NanoSeconds(send_lat));
```

---

## FIX-004 监控从未启动，且卡住的实验会被当成成功

> 状态：已修复 ｜ 仓库与提交：SimAI `5b269de` ｜ 日期：2026-10-30 ｜ 验证：30 个场景逐点对比真值全部通过，见文末“FIX-004 至 FIX-008 的验证”

### 1. 标题

`schedule_monitor()` 没有任何调用点，队列、带宽、速率、CNP 监控都不产生数据；同时，工作负载卡住时进程仍返回 0，看起来像成功。

### 2. 出错位置

- 仓库：`SimAI`
- 文件：`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`（`schedule_monitor()`、`monitor_*()`）、`entry.h`（`main1()`）、`AstraSimNetwork.cc`（`main()`）

### 3. 出错原因

- 上游定义了监控函数，但 `main1()` 没有调用。
- 监控函数每次都无条件重新调度自己；`MON_END` 被读入却没有使用。
- 正常结束的唯一路径是 `Sys` 析构 → `sim_finish()` → `exit(0)`。如果事件队列先耗尽，`Simulator::Run()` 返回后 `main()` 同样 `return 0`。

### 4. 出错后果

- **实测**：没有 qlen、bw、rate、cnp 文件，拥塞控制基线无法分析。
- **实测**：工作负载卡住时，不开监控的进程返回 0，FCT 只有一部分（`stuck_nomon`：`rc=0`，无 `sim_finish`）。
- **实测**：只补一行调用的话，工作负载卡住时仿真会一直空转（45 秒后被超时杀掉）。
- **实测**：上游默认的 10 ms 采样间隔在约 2 ms 的仿真中，队列和带宽文件只有表头。
- **实测（因此暴露的上游限制）**：`AS_NVLS_ENABLE=1` 配跨服务器的 16 GPU 组时，一条流都不发；旧版本返回 0，现在返回 2。

### 5. 修改方案

- 新增 `ENABLE_MONITOR`（默认 0，保持上游默认行为），开启时在 `main1()` 中调用 `schedule_monitor()`。
- `MON_END` 生效：下一次采样超过它就不再调度。卡住的实验因此能让事件队列耗尽并退出。
- `Run()` 返回意味着工作负载没有完成：打印错误并返回 2。
- 结束时写 `meta.csv`，记录结束状态、采样窗口和最后采样时刻，分析时据此确定时间范围。
- 所有输出文件打开失败时立即报错退出（原来靠 `assert` 或根本不检查，往空指针写会崩溃）。
- 带宽首次采样只记录基线，否则 `MON_START > 0` 时第一行会把此前所有字节算进一个区间。

**对已有结果的影响**：不开监控时，确定性负载的 FCT 和端到端结果与修改前逐字节相同。开监控见文末说明。

**使用注意**：`MON_END` 必须设成有限值；运行器还有墙钟超时兜底。

### 6. 原代码与修复后的代码

```cpp
// 原代码：entry.h main1()
SetupNetwork(qp_finish,send_finish);

// 原代码：common.h，以 qlen 为例
Simulator::Schedule(MicroSeconds(qlen_mon_interval), &monitor_qlen, qlen_output, n);

// 原代码：AstraSimNetwork.cc main()
Simulator::Run();
Simulator::Stop(Seconds(2000000000));
Simulator::Destroy();
// ...
return 0;
```

```cpp
// 修复后：entry.h main1()
SetupNetwork(qp_finish,send_finish);
if (enable_monitor)
  schedule_monitor();

// 修复后：common.h，以 qlen 为例
fflush(qlen_output);
qlen_last_tick = Simulator::Now().GetTimeStep();
if(monitor_should_continue(qlen_mon_interval))
  Simulator::Schedule(MicroSeconds(qlen_mon_interval), &monitor_qlen, qlen_output, n);

// 修复后：AstraSimNetwork.cc main()
Simulator::Run();
// A finished workload leaves through sim_finish(); reaching this line means the
// event queue drained while some collectives were still waiting.
finish_monitor("incomplete");
std::cerr << "simulation stopped before the workload finished" << std::endl;
Simulator::Stop(Seconds(2000000000));
Simulator::Destroy();
// ...
return 2;
```

---

## FIX-005 监控文件命名错误

> 状态：已修复 ｜ 仓库与提交：SimAI `5b269de` ｜ 日期：2026-10-30 ｜ 验证：同 FIX-004

### 1. 标题

监控文件名由 conf 文件名拼接而来，得到无扩展名的错乱名字，conf 文件名较短时直接崩溃。

### 2. 出错位置

- 仓库：`SimAI`
- 文件：`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`
- 函数：`get_output_file_name()` 及其在 `ReadConf()` 中的 4 处调用

### 3. 出错原因

函数去掉输出路径末尾 4 个字符，再拼上 conf 文件名跳过前 6 个字符的部分。这是给 `config_xxx.txt` 这种命名设计的，与 SimAI 的 conf 命名不符。

### 4. 出错后果

实测：

| conf 文件名 | 结果 |
| --- | --- |
| `SimAI.conf` | `llama_hpn7_qlenconf` |
| `run1.conf` | `llama_hpn7_qlenonf` |
| `a.cf` | 启动时 `std::out_of_range` 崩溃 |

### 5. 修改方案

删除该函数，conf 里写什么路径就用什么路径，与 `FCT_OUTPUT_FILE` 等配置项一致。文件名的统一由运行器保证，见 `SimAI-runs/README.md`。

### 6. 原代码与修复后的代码

```cpp
// 原代码
string get_output_file_name(string config_file, string output_file){
	auto idx = config_file.find_last_of('/');
	string ans = output_file.substr(0, output_file.length()-4) + config_file.substr(idx+7);
	return ans;
}
// ReadConf()
conf >> qlen_mon_file;
qlen_mon_file = get_output_file_name(network_conf, qlen_mon_file);
```

```cpp
// 修复后：删除 get_output_file_name()
// ReadConf()
conf >> qlen_mon_file;
```

---

## FIX-006 监控数值错误（速率截断、计数器未初始化）

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `c05e7b1` ｜ 日期：2026-10-30 ｜ 验证：同 FIX-004

### 1. 标题

速率和流大小被按 32 位打印，数值错误且无法还原；`SwitchNode` 的监控基线未初始化。

### 2. 出错位置

- 仓库：`ns-3-alibabacloud`
- 文件：`simulation/src/point-to-point/model/rdma-hw.cc`（`PrintQPRate()`）、`switch-node.cc`（构造函数）

### 3. 出错原因

- `m_rate.GetBitRate()` 和 `m_size` 是 64 位，格式串用的是 `%u`。
- `SwitchNode` 构造函数没有初始化 `last_txBytes`、`last_port_qlen`（`NVSwitchNode` 初始化了）。

### 4. 出错后果

- **实测**：400 Gbps 显示为 `568041472`，2880 Gbps 显示为 `2371911680`，DCQCN 降速后的中间值同样错误。高位已丢失，事后无法还原。
- **推导**：基线未初始化属于未定义行为，内存非零时第一次带宽采样会算错。本次测试中未观察到。

### 5. 修改方案

格式串改为 `%lu`；构造函数初始化所有监控基线。

### 6. 原代码与修复后的代码

```cpp
// 原代码
fprintf(rate_output, "%lu, %u, %u, %u, %u, %u, %u\n", Simulator::Now().GetTimeStep(), qp->m_src, qp->m_dest, qp->sport, qp->dport, qp->m_size, qp->m_rate.GetBitRate());

for (uint32_t i = 0; i < pCnt; i++)
	m_txBytes[i] = 0;
```

```cpp
// 修复后
fprintf(rate_output, "%lu,%u,%u,%u,%u,%lu,%lu\n", Simulator::Now().GetTimeStep(), qp->m_src, qp->m_dest, qp->sport, qp->dport, qp->m_size, qp->m_rate.GetBitRate());

for (uint32_t i = 0; i < pCnt; i++){
	m_txBytes[i] = 0;
	last_txBytes[i] = 0;
	for (uint32_t j = 0; j < qCnt; j++)
		last_qlen[i][j] = 0;
}
```

---

## FIX-007 CNP 计数不准确

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `c05e7b1` ｜ 日期：2026-10-30 ｜ 验证：所有场景中每个 QP 的 `cnp_total` 严格为 1、2、…、N，且与 QP 结束时的计数一致

### 1. 标题

定时采样会漏掉 QP 结束前收到的 CNP；搭载在完成 ACK 上的 CNP 还会让计数从 1 重新开始。

### 2. 出错位置

- 仓库：`ns-3-alibabacloud`
- 文件：`simulation/src/point-to-point/model/rdma-hw.cc`（`ReceiveAck()`、`DeleteQueuePair()`、`PrintQPCnpNumber()`）、`rdma-hw.h`、`rdma-queue-pair.h`

### 3. 出错原因

- CNP 总数只在采样时刻写出，QP 在下一次采样前结束，这部分就丢了。
- `ReceiveAck()` 先调用 `QpComplete()`，其中 `DeleteQueuePair()` 删除了 `qp_cnp[key]`；紧接着处理 CNP 时 `qp_cnp[key]++` 又把它新建成 1。

### 4. 出错后果

- **实测**：一次 DCQCN 运行中真实 CNP 为 390，采样记录为 388。
- **实测**：另一次运行有 7 个 CNP 落在完成 ACK 上，3 个 QP 出现 `1, 1` 这样的重复序列。

### 5. 修改方案

- 计数放到 QP 对象上（`m_cnp_count`），处理过程中 QP 对象始终有效。
- `cnp.csv` 改为事件日志：每收到一个 CNP 写一行，时间戳精确到 ns，因此不受 `QP_MON_INTERVAL`、`MON_START`、`MON_END` 影响，覆盖全程。
- 删除不再使用的 `qp_cnp`、`last_qp_cnp`、`PrintQPCnpNumber()`。

### 6. 原代码与修复后的代码

```cpp
// 原代码
if (cnp){
	uint64_t key = GetQpKey(qp->dip.Get(), qp->sport, qp->m_pg);
	qp_cnp[key]++; // update for the number of cnp this qp has received
```

```cpp
// 修复后
if (cnp){
	// counted on the qp: the ack that completes a qp can carry a CNP, and the qp has left m_qpMap by then
	qp->m_cnp_count++;
	if(m_cnp_output != nullptr){
		// one row per CNP: a sampled counter would lose the CNPs received just before a qp finishes
		fprintf(m_cnp_output, "%lu,%u,%u,%u,%u,%lu,%u\n", Simulator::Now().GetTimeStep(), qp->m_src, qp->m_dest, qp->sport, qp->dport, qp->m_size, qp->m_cnp_count);
		fflush(m_cnp_output);
	}
```

---

## FIX-008 监控文件格式不统一，队列文件冗余且多优先级下会漏记

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `c05e7b1`、SimAI `5b269de` ｜ 日期：2026-10-30 ｜ 验证：同 FIX-004

### 1. 标题

字段名和分隔符不统一、没有单位；`qlen` 每次写满 8 个队列；端口号无法对应到链路；多优先级下队列变化可能漏记。

### 2. 出错位置

- 仓库：`ns-3-alibabacloud`：`switch-node.{cc,h}`、`nvswitch-node.{cc,h}`（`PrintSwitchQlen()`、`PrintSwitchBw()`）、`rdma-hw.cc`（`PrintHostBW()`）
- 仓库：`SimAI`：`common.h`（`schedule_monitor()`、`get_pfc()`）

### 3. 出错原因

- 判断“有变化”用的是端口总量，一个队列加一个包、另一个减一个相同大小的包时，总量不变，这一刻不会记录。
- 端口总量一变就写满 8 个队列，约 88% 的行是无变化的 0。
- `port` 只是设备序号，文件中没有它对应哪条链路的信息。

### 4. 出错后果

- **实测**：16 GPU、单优先级时 8 行里只有 1 行有效。
- **推导**：多优先级下存在漏记的可能（内容三会遇到）。
- **实测**：不看拓扑文件的链路顺序就分不清端口是 NVLink、网卡还是交换机上联。

### 5. 修改方案

- `qlen`：每个队列只在**自身的值变化时**写一行（包括变成 0 的那一行）。一个队列在任意采样时刻的值 = 该时刻及之前的最后一行，没有行则为 0。
- 统一为无空格 CSV，列名带单位；PFC 归入监控目录并加表头；新增 `ports.csv`（节点、端口、对端、对端端口、速率、时延、类型）。
- 去掉逐行 `fflush`，改为每次采样后 `fflush` 一次，进程被杀时文件仍以完整的行结尾。

### 6. 原代码与修复后的代码

```cpp
// 原代码
if(port_len == last_port_qlen[i]){
	continue;
}
for(uint32_t j=0; j < qCnt; ++j){
	fprintf(qlen_output, "%lu, %u, %u, %u, %u, %lu\n", Simulator::Now().GetTimeStep(), m_id, i, j, m_mmu->egress_bytes[i][j], port_len);
	fflush(qlen_output);
}
last_port_qlen[i] = port_len;
```

```cpp
// 修复后
for(uint32_t j=0; j < qCnt; ++j){
	if(m_mmu->egress_bytes[i][j] == last_qlen[i][j]){
		continue;
	}
	fprintf(qlen_output, "%lu,%u,%u,%u,%lu,%lu\n", Simulator::Now().GetTimeStep(), m_id, i, j, m_mmu->egress_bytes[i][j], port_len);
	last_qlen[i][j] = m_mmu->egress_bytes[i][j];
}
```

---

## FIX-004 至 FIX-008 的验证

**方法**：在独立的副本里增加测试埋点，让**同一次仿真**同时写出新格式文件和“真值”（每个采样时刻、每个端口、每个队列都不省略）。这样对比不受运行波动影响。埋点和测试开关没有进入项目代码。

**场景（30 个全部通过）**：DCQCN、HPCC、TIMELY、DCTCP、HPCC-PINT；1/2/8 线程；触发 PFC；两个数据优先级（含叠加 PFC）；采样窗口；1/2/3/5/7/10/100 µs 间隔；工作负载卡住；NVLS、PXN；Spectrum-X、Rail-Optimized、DCN+、AlibabaHPN 和混合速率拓扑（最大 64 GPU）。

| 检查项 | 结果 |
| --- | --- |
| 从 `qlen.csv` 还原的每个采样点 = 真值（每个场景最多 275 万点） | 全部一致 |
| `port_bytes` = 同一时刻各队列之和 | 全部一致 |
| `monitor.py` 算的峰值、均值、繁忙时长、排队次数、超阈值时长、P50、P99 = 真值暴力计算 | 全部一致 |
| `bw.csv` 每个区间 = 真实字节增量；没有行的区间增量确实为 0 | 全部一致 |
| `rate.csv` 还原的每个采样点 = 真值；速率不超过链路速率 | 全部一致 |
| `cnp.csv` 每个 QP 严格为 1…N，且与结束时的计数一致 | 全部一致 |
| `ports.csv` = 拓扑文件的每条链路（双向、速率、时延、互为对端） | 全部一致 |

另外已确认：

- **时间准确**：各 LP 的时间窗不越过下一个监控事件（`logical-process.cc` 中的 `grantedTime`），在时刻 T 读到的正好是 T 及之前所有事件处理后的状态。
- **最终二进制**：项目编译的二进制（不含埋点）对同一 HPCC 配置写出的 `qlen.csv`、`bw.csv`、`ports.csv` 与验证版逐字节相同；不开监控时，确定性负载的 FCT 和端到端结果与修改前的旧版本哈希相同。
- **规模**：128 GPU 跑完 206.9 秒，监控文件 18 MB。

**队列峰值的采样误差**：新格式相对采样序列没有损失，但采样本身可能错过两次采样之间的峰值。队列最快按链路速率下降，所以误差不超过“链路速率 × 采样间隔 + 2 个包”（所有场景均满足）。400G、1 µs 时上界约 68 KB，实测最大约 2.2 万字节；100 µs 时实测差 74–90 万字节，所以研究队列峰值时要用 1 µs。

### 监控对仿真轨迹的影响（必须知道）

监控事件会改变 MTP 每一轮的长度，进而改变同一纳秒内事件的先后顺序（跨 LP 事件的 `m_uid` 在每轮结束时分配），所以**单次运行的结果和不开监控时不同**。实验结果：

| 实验 | 结果 |
| --- | --- |
| 只调度空事件、什么都不读 | HPCC 结果与开监控完全相同（结束时间 2,430,680 ns），说明读取数据没有影响，影响来自定时事件 |
| 开关监控配对 20 组（`AS_SEND_LAT` 取 3000–3019） | 结束时间差：DCQCN −0.39%（t=−0.50），HPCC −0.27%（t=−0.56）；P99 FCT 差：+0.54%（t=0.52），−0.94%（t=−1.13）。**没有检测到系统性偏差** |
| 不开监控，`AS_SEND_LAT` 只改 1 ns | HPCC 结束时间在 2.32–2.45 ms 之间，变化幅度与开关监控相当 |

由此得到三条实验规则：

1. **一组对照实验的监控设置必须相同**，不要拿开监控的结果和不开监控的结果比。
2. **不能用单次运行比较算法**。同一配置单次结果的波动可能很大（DCQCN 72 次：结束时间 2.12–2.68 ms，极差约 26%；变慢主要来自个别流）。要比较多次运行的分布。
3. **简单重复不等于独立样本**：开监控后 HPCC 重复 10 次结果完全相同。真正的 `SEED` 实现前，得不到独立样本。（2026-11-02 更新：FIX-009 至 FIX-011 之后，同一配置、同一 SEED 结果完全确定；不同 SEED 才是不同样本。规则 1 仍然成立：监控事件改变每轮的长度，开关监控得到的是不同的轨迹。）

### 实验目录规则变更（不是 SimAI 修改，没有 FIX 编号）

只改了运行器 `SimAI-exp/tools/run_experiment.py`、读取工具 `monitor.py` 的报错和文档；SimAI 和 ns-3 没有改动，不需要重新编译。规则见 `SimAI-runs/README.md`。

- **目录**：`<exp-id>/<case>_s<seed>[_<tag>]` 改为 `<YYYYMM>/<MMDD>-<exp-id>[-<tag>]/<case>/s<N>`；实验 `P0-00-monitor-check` 改名为 `p0-monitor-check`。
- **重复次数**：`seeds` 改为 `repeats`。旧写法 `seeds: 5` 和 `--seeds 5` 只跑 1 次并命名为 `s5`，与字面意思不符；现在 `repeats: 5` 跑 5 次，spec 里写旧键名会报错。
- **新增检查**：往已有日期目录写入时，必须与已有运行可比；实验 id、case 名和 tag 的格式也会检查（防止 `../` 写到目录外）。

**验证**：

| 项目 | 方法 | 结果 |
| --- | --- | --- |
| 目录逻辑 | 假仿真器加可控时钟，119 项：拒绝覆盖、补跑、`--date`（跨月、跨年、非法日期）、跨午夜、`--tag`、`--force`、可比性检查、非法名字、超时、崩溃、Ctrl-C、并发 | 全部通过；凡是拒绝的情况，目录树哈希都不变 |
| 真实流程 | 真实仿真器走一遍首次运行、拒绝、补跑、增加重复、`--date`、`--tag`、`--force` | 符合预期；`--force` 后旧数据哈希不变 |
| 路径不影响结果 | 同一二进制，旧运行器和旧路径 vs 新运行器和新路径，5 种 CC 各 6 次，DCQCN 再各 30 次 | HPCC 两边完全相同；其余均值差不超过 ±1.1%（\|t\|≤1.06），无差异 |

---

## FIX-009 接收端的处理在发送端的 LP 上执行，结果取决于 LP 的处理顺序

> 状态：已修复 ｜ 仓库与提交：SimAI `cb562c0`（ns-3 指针 `cf4a87e`） ｜ 日期：2026-11-02 ｜ 验证：见“FIX-009 至 FIX-012 的验证”

### 1. 标题

QP 完成回调在**发送端**的逻辑进程（LP）上执行，却直接修改**接收端**的网卡状态并驱动接收端的 astra-sim。同一轮里几个 LP 碰到同一个接收端时，结果取决于 LP 的处理顺序，而这个顺序由墙钟耗时决定，所以同一命令每次运行结果都可能不同，单线程也一样。

### 2. 出错位置

- 仓库：`SimAI`
- 文件：`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/entry.h`
- 函数：`qp_finish()`（修复前第 353–399 行），其中第 375 行 `DeleteRxQp`、第 398 行 `notify_receiver_receive_data`
- 触发方：`ns-3-alibabacloud/.../rdma-hw.cc` 的 `RdmaHw::QpComplete()`，在发送端收到最后一个 ACK 时调用
- 放大因素：`ns-3-alibabacloud/simulation/src/mtp/model/mtp-interface.cc` 默认 `PartitionSchedulingMethod = ByExecutionTime`（第 66、330 行），每隔几轮按上一轮的实测耗时给 LP 排序

### 3. 出错原因

MTP 把节点分到多个 LP，每轮先让各 LP 处理时间窗内的事件（多线程时并行），再在轮末统一投递跨 LP 的消息。投递前按（发送时刻、来源 LP、编号）排序，所以**只要每个事件只改自己 LP 的状态、跨 LP 的影响都走 `ScheduleWithContext`**，结果就与 LP 的处理顺序和线程数无关。

`qp_finish` 违反了这一点。它在发送端的 LP 上执行，却做了两件属于接收端的事：

1. 删除接收端网卡的 RxQp（`DeleteRxQp`）；
2. 调用 `notify_receiver_receive_data`，进入接收端 astra-sim 的回调。接收端随后的 `sim_send`/`SendFlow`、`sim_schedule` 都落在发送端的 LP 上，用的是发送端 LP 的当前时刻；与接收端 `sim_recv` 登记的 `expeRecvHash`/`recvHash` 的匹配先后，也取决于两个 LP 谁先被处理。

同一轮里多个发送端 LP 先后碰到同一个接收端时，谁先谁后由 LP 的处理顺序决定。默认排序方式按墙钟耗时排序，所以**单线程下结果也不确定**；多线程下还会形成数据竞争，接收端自己的 LP 可能正在读写同一个 RxQp 表。

### 4. 出错后果

- **实测**：生成器拓扑（16 GPU，72 台交换机，没有任何 ECN 标记），单线程 DCQCN 重复 4 次得到 3 种结果（结束时间 1,650,393–1,687,782 ns）；只把 LP 顺序固定（`NS_GLOBAL_VALUE=PartitionSchedulingMethod=None`），8 次运行的 `fct.txt` 和 `qlen.csv` 逐字节相同。8 线程时结束时间相同，但同一对节点之间同时开始的两条流 sport 互换。
- **推导**：此前记录的单次波动（DCQCN 72 次 2.12–2.68 ms）有一部分来自这里。这些旧结果是“某一种 LP 顺序下”的合法仿真，不是错误数值，修复后各 CC 的结果都落在旧的波动范围内，没有发现系统性偏差；但旧结果无法复现，不能与新结果混在一组里比较。

### 5. 修改方案

- 拆成两部分：发送端的记账（写 FCT、`sender_src_port_map`、`received_chunksize`、`is_receive_finished` 计数）仍在发送端的 LP 上做；接收端的部分（删除 RxQp、通知接收端 astra-sim）放进新函数 `receiver_qp_finish`，用 `Simulator::ScheduleWithContext(did, 0, ...)` 交给接收端自己的 LP，在**同一仿真时刻**执行。
- 跨 LP 的消息在轮末按确定的顺序投递，所以结果与 LP 顺序、线程数无关。
- 语义不变：通知时刻仍是发送端收到最后一个 ACK 的时刻，只是与同一纳秒内其他事件的先后可能改变。
- 对已有结果的影响：单次运行的轨迹会变；发送的流完全相同（见验证）。修复前后的结果不要放在同一批次里比较（运行器会因为模拟器指纹不同而拒绝）。
- 遗留说明：`fct.txt`、`cnp.csv`、`pfc.csv` 是各 LP 在事件发生时直接写的，**行的先后**仍随 LP 顺序变化，内容相同。比较时先排序；`monitor.py` 读 `cnp.csv` 时本来就会排序。

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h, qp_finish，节选）
Ptr<Node> dstNode = n.Get(did);
Ptr<RdmaDriver> rdma = dstNode->GetObject<RdmaDriver>();
rdma->m_rdma->DeleteRxQp(q->sip.Get(), q->m_pg, q->sport);   // 发送端 LP 改接收端网卡
...
if(!is_receive_finished(sid,did,flowTag)) {
  cs.ExitSection();
  return;
}
notify_size = received_chunksize[...];
received_chunksize.erase(...);
cs.ExitSection();
}
notify_receiver_receive_data(sid, did, notify_size, flowTag); // 发送端 LP 驱动接收端 astra-sim
```

```cpp
// 修复后
void receiver_qp_finish(uint32_t sid, uint32_t did, uint16_t pg, uint16_t sport,
                        uint64_t notify_size, AstraSim::ncclFlowTag flowTag) {
  Ptr<RdmaDriver> rdma = n.Get(did)->GetObject<RdmaDriver>();
  rdma->m_rdma->DeleteRxQp(serverAddress[sid].Get(), pg, sport);
  if (notify_size > 0) {
    notify_receiver_receive_data(sid, did, notify_size, flowTag);
  }
}
// qp_finish 中：
if(is_receive_finished(sid,did,flowTag)) {
  notify_size = received_chunksize[...];
  received_chunksize.erase(...);
}
cs.ExitSection();
}
Simulator::ScheduleWithContext(did, Time(0), &receiver_qp_finish, sid, did, q->m_pg, q->sport,
                               notify_size, flowTag);
```

---

## FIX-010 ECN 标记和 PINT 的随机数取决于线程执行顺序

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `cf4a87e`、SimAI `cb562c0` ｜ 日期：2026-11-02 ｜ 验证：见“FIX-009 至 FIX-012 的验证”

### 1. 标题

ECN 标记每次判断都新建一个随机数对象，PINT 用全局 `rand()`。两者的取值都依赖全进程共享的状态，所以随线程和 LP 的执行顺序变化，也无法用种子控制。

### 2. 出错位置

- 仓库：`SimAI/ns-3-alibabacloud`，目录 `simulation/src/point-to-point/model/`
- `switch-mmu.cc` `SwitchMmu::ShouldSendCN()` 第 106 行：`UniformVariable(0, 1).GetValue()`
- `pint.cc` `Pint::encode_u()` 第 36 行、`switch-node.cc` `SwitchNode::log2apprx()` 第 338 行、`rdma-hw.cc` `RdmaHw::HandleAckHpPint()` 第 1243 行：`rand()`

### 3. 出错原因

- 旧接口 `UniformVariable` 每次构造都通过 `RngSeedManager::GetNextStreamIndex()` 领取一个新的流编号，即 `g_nextStreamIndex++`：全进程一个计数器、不是原子操作、所有线程共用（PFC 帧填 IP 标识时也在消耗它）。一次标记判断拿到哪个流，取决于在它之前全进程一共创建过多少个随机数对象。
- `rand()` 是 glibc 的全局状态，所有交换机、网卡、线程共用一个序列。
- 两者都没有可设置的种子入口。

### 4. 出错后果

- **推导**：多线程时 ECN 标记（DCQCN、DCTCP）和 PINT 采样的结果随线程执行顺序变化；即使修了 FIX-009，这一项不修，多线程结果也仍然不确定。
- 标记概率本身没有偏差（每次都是 \[0,1) 均匀分布），影响的是**可复现性**和**可控性**。

### 5. 修改方案

- 每台交换机一个 ECN 随机流（`SwitchMmu::m_ecnRng`），每台交换机、每块网卡各一个 PINT 随机流（`SwitchNode::m_pintRng`、`RdmaHw::m_pintRng`）。流编号在 `common.h` 中统一分配：ECN = 2²⁰ + 节点号，交换机 PINT = 2·2²⁰ + 节点号，网卡 PINT = 3·2²⁰ + 节点号；避开链路误码模型已用的 50 号流；节点数达到 2²⁰ 时报错退出。
- 分布不变：`GetValue(0, 1)` 与原来的 `UniformVariable(0, 1)` 同为 \[0,1) 均匀；`GetInteger(0, 65535)` 与 `rand() % 65536` 同为 0–65535 均匀；`GetInteger(0, mask)` 与 `rand() & mask` 同为 0–mask 均匀（mask = 2ᵏ−1）。`Pint::encode_u` 改为由调用方传入随机数。
- 每个随机流只被所属节点的 LP 使用，所以取值序列只由该节点自己的事件顺序决定。

### 6. 原代码与修复后的代码

```cpp
// 原代码
if (UniformVariable(0, 1).GetValue() < p)                                   // switch-mmu.cc
uint16_t p = (rand() % 65536 < (u_toInt - lower) / (upper - lower) * 65536) ? p_upper : p_lower;  // pint.cc
if ((x0 & mask) > (rand() & mask))                                          // switch-node.cc
if (rand() % 65536 >= pint_smpl_thresh)                                     // rdma-hw.cc
```

```cpp
// 修复后
if (m_ecnRng->GetValue(0, 1) < p)
uint16_t p = (rnd < (u_toInt - lower) / (upper - lower) * 65536) ? p_upper : p_lower;  // rnd 由调用方传入
uint16_t power = Pint::encode_u(newU, m_pintRng->GetInteger(0, 65535));
if ((x0 & mask) > (int)m_pintRng->GetInteger(0, mask))
if (m_pintRng->GetInteger(0, 65535) >= pint_smpl_thresh)
// common.h：建网时分配流编号
sw->m_mmu->SetEcnStream(ECN_STREAM_BASE + sw->GetId());
sw->SetPintStream(PINT_SWITCH_STREAM_BASE + sw->GetId());
rdmaHw->SetPintStream(PINT_NIC_STREAM_BASE + i);
```

---

## FIX-011 增加 `SEED` 配置

> 状态：已修复 ｜ 仓库与提交：SimAI `cb562c0`；运行器在根仓库 `be8f185` ｜ 日期：2026-11-02 ｜ 验证：见“FIX-009 至 FIX-012 的验证”

### 1. 标题

没有随机种子参数，无法做研究计划要求的“多种子重复实验”（扰动 ECMP 种子与 ns-3 随机数，见 research-plan §1.3）。

### 2. 出错位置

- 仓库：`SimAI`，文件 `astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`：`ReadConf()`（修复前第 726 行附近）、`SetConfig()`（第 735 行）
- ECMP 种子：`ns-3-alibabacloud/.../switch-node.cc` 构造函数中 `m_ecmpSeed = m_id`，`SetEcmpSeed` 存在但从未被调用

### 3. 出错原因

上游没有提供种子入口：ns-3 的 run 编号固定为 1，ECMP 哈希种子固定为交换机编号。修完 FIX-009、FIX-010 之后结果完全确定，同一配置重复运行只会得到同一个结果。

### 4. 出错后果

- 修复前：重复运行之间的差异来自 FIX-009/FIX-010 的不确定性，不是受控的随机性，既不能复现，也不能当作独立样本。
- 修复 FIX-009/FIX-010 而不加 SEED：重复运行完全相同，统计口径（≥5 个种子取均值和置信区间）无法执行。

### 5. 修改方案

- 新配置项 `SEED`（正整数，默认 1）：
  - `RngSeedManager::SetRun(SEED)`：ns-3 标准做法，用 run 编号产生相互独立的随机流，影响 ECN 标记、PINT 采样以及其他使用 ns-3 随机数的地方；
  - ECMP 种子 = 交换机编号 XOR ((SEED−1) × 0x9E3779B9)。**SEED = 1 时与修复前完全相同**；同一 SEED 下各交换机的种子仍两两不同（异或同一个常数是一一映射）。
  - `SEED` 小于 1 时报错退出。
- 运行器：`sN` 自动写入 `SEED N`，manifest 记录 `"seed": N`；spec 里写 `SEED` 会被拒绝，以免各次重复用同一个种子。
- **SEED 改变什么**：ECN 标记（DCQCN、DCTCP）、PINT 采样和 ECMP 路径。HPCC、TIMELY 自身没有随机性，只有 ECMP 能让它们的结果随 SEED 变化；在没有 ECMP 选择的拓扑上（例如 P0 的 9 交换机拓扑），HPCC 各个 SEED 的结果相同，这是正确行为。
- 一组对照实验中，各 CC 用同一组 SEED，即成对比较（同一 SEED 下 ECMP 路径相同）。

### 6. 原代码与修复后的代码

```cpp
// 原代码：没有 SEED；ECMP 种子在 SwitchNode 构造函数中固定为 m_id
m_ecmpSeed = m_id;
```

```cpp
// 修复后（common.h）
int64_t seed = 1;
uint32_t ecmp_seed(uint32_t id) {
  return id ^ (uint32_t)((seed - 1) * 0x9E3779B9u);
}
// ReadConf
} else if (key.compare("SEED") == 0) {
  conf >> seed;
}
// SetConfig
if (seed < 1) {
  std::cerr << "SEED must be a positive integer, got: " << seed << std::endl;
  exit(-1);
}
RngSeedManager::SetRun(seed);
// 建网时（普通交换机和 NVSwitch）
sw->SetEcmpSeed(ecmp_seed(sw->GetId()));
```

---

## FIX-012 交换机里只写不读的数组占用大量内存

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `cf4a87e`（SimAI 指针 `cb562c0`） ｜ 日期：2026-11-02 ｜ 验证：见“FIX-009 至 FIX-012 的验证”

### 1. 标题

每台交换机和 NVSwitch 都有一个按 1025 个端口预分配的 `m_bytes[1025][1025][8]`（uint32，33.6 MB），构造时全部清零，但整个项目没有任何地方读它。

### 2. 出错位置

- 仓库：`SimAI/ns-3-alibabacloud`，目录 `simulation/src/point-to-point/model/`
- `switch-node.h` 第 22 行、`nvswitch-node.h` 第 20 行：声明
- `switch-node.cc` 第 55 行（构造函数清零）、第 139 行（`+=`）、第 211 行（`-=`）
- `nvswitch-node.cc` 第 39、107、179 行：同上

### 3. 出错原因

这是 HPCC 原始代码留下的按（入端口，出端口，队列）统计的字节计数，只有加减，没有读取（`grep m_bytes` 全项目只有上述写入）。数组按端口上限 `pCnt = 1025` 静态分配，与实际端口数无关；构造函数逐元素清零，33.6 MB 全部成为常驻内存。

### 4. 出错后果

- **实测**：16 GPU 生成器拓扑有 72 台交换机和 2 台 NVSwitch，74 × 33.6 MB ≈ 2.5 GB，正是此前“16 GPU 基础占用 2.6 GB”的来源；P0 的 9 交换机拓扑也有 11 × 33.6 MB = 370 MB（实测峰值 418 MB）。
- 512 GPU 的生成器拓扑有 72 台交换机和 64 台 NVSwitch，仅这一项就要 4.6 GB。
- 对仿真结果没有影响（没有读取）。

### 5. 修改方案

- 删除声明、构造函数中的清零和两处加减。不读取的计数器删除后行为不变。
- 验证：修复后与修复前（FIX-009 至 FIX-011 已生效的二进制）5 种 CC 的全部输出相同；内存见验证表。

### 6. 原代码与修复后的代码

```cpp
// 原代码（switch-node.h；nvswitch-node.h 相同）
uint32_t m_bytes[pCnt][pCnt][qCnt]; // m_bytes[inDev][outDev][qidx] is the bytes from inDev enqueued for outDev at qidx
// switch-node.cc / nvswitch-node.cc
for (uint32_t i = 0; i < pCnt; i++)
	for (uint32_t j = 0; j < pCnt; j++)
		for (uint32_t k = 0; k < qCnt; k++)
			m_bytes[i][j][k] = 0;
m_bytes[inDev][idx][qIndex] += p->GetSize();
m_bytes[inDev][ifIndex][qIndex] -= p->GetSize();
```

```cpp
// 修复后：以上全部删除，其余代码不变
```

---

## FIX-009 至 FIX-012 的验证

**方法**：分两次编译，便于归因。二进制 A 只含 FIX-009、FIX-010 和 `SEED` 的 run 编号部分；二进制 B 在 A 上加 FIX-012 和 ECMP 种子。所有仿真都加内存硬上限并禁用交换。场景默认是 P0 拓扑（16 GPU，9 台交换机，有拥塞和 ECN 标记）加 P0 负载，打开监控（与 `p0-monitor-check` 相同）。

**比较口径**：`qlen.csv`、`bw.csv`、`rate.csv` 由公共 LP 写入，要求逐字节相同；`fct.txt`、`cnp.csv`、`pfc.csv` 的行序随 LP 顺序变化（见 FIX-009 第 5 节），排序后要求相同。

| 项目 | 方法 | 结果 |
| --- | --- | --- |
| 修复前确认根因 | 旧二进制，生成器拓扑（无 ECN 标记），单线程 | 默认 LP 排序：4 次 3 种结果；固定 LP 顺序：8 次逐字节相同 |
| 确定性（A） | 5 种 CC × 7 次：单线程按耗时排序 2 次、固定顺序 1 次、4 线程 2 次、8 线程 2 次 | 每种 CC 的 7 次**只有一种结果** |
| 确定性（分层负载） | TP8+DP，64 GPU，1/4/8 线程 | 完全相同 |
| 发送的流不变 | 修复前（`P0-00-monitor-check`，该目录已于 2026-11-25 删除）与修复后，比较 (源, 目的, 大小) 多重集合 | 5 种 CC 全部相同：7,680 条流，2.52 GB |
| 结果没有系统偏移 | 修复后 vs 修复前单次结果 | DCQCN 2.171 vs 2.244 ms（修复前 72 次波动 2.12–2.68），HPCC 2.358 vs 2.431，DCTCP 2.096 vs 2.139，PINT 2.448 vs 2.468，TIMELY 7.284 vs 7.161 ms |
| FIX-012 与 ECMP 代码不改变结果 | B 与 A 比较：5 种 CC，不写 SEED（8 线程）和 `SEED 1`（单线程） | 10 组全部与 A 相同 |
| SEED 产生不同样本 | B，P0 拓扑，8 线程 | DCQCN SEED 1–20 得到 20 种结果（结束时间 2.166–2.459 ms）；DCTCP SEED 1–10 得到 10 种（2.062–2.150 ms）；PINT 3 种；HPCC 3 个 SEED 相同（该拓扑没有 ECMP 选择，HPCC 不用 CNP；只有 CNP 计数不同） |
| SEED 可复现 | 同一 SEED 换线程数、分两批运行 | DCQCN SEED 7 单线程 = 8 线程；SEED 2、6 两批完全相同 |
| ECMP 扰动生效 | B，生成器拓扑（72 台交换机，有多路径），HPCC，SEED 1/2/3 | 3 种结果（0 个 CNP，差异只能来自路径）；SEED 2 单线程 = 8 线程 |
| 非法 SEED | `SEED 0` | 报错退出（退出码 255） |
| 运行器 | 原 119 项回归 + 7 项新增：`sN` 写入 `SEED N`、manifest 记录 seed、spec 写 SEED 被拒且不留目录、只改 ns-3 动态库时指纹改变 | 126/126 通过 |

**内存与规模**（B，生成器 Spectrum-X 拓扑 `-g N -bw 400Gbps -gt H100`，DCQCN，8 线程，硬上限 4–6 GB）：

| 负载 | GPU | 流数 | 峰值内存（修复前） | 峰值内存（修复后） | 耗时 |
| --- | --- | --- | --- | --- | --- |
| 单 Ring 组 | 16 | 7,680 | 2.6 GB | 0.20 GB | 14 s |
| 单 Ring 组 | 32 | 31,744 | 2.8 GB | 0.26 GB | 25 s |
| 单 Ring 组 | 64 | 129,024 | 3.1 GB | 0.51 GB | 51 s |
| 单 Ring 组 | 128 | 520,192 | 4.3 GB | 1.46 GB | 191 s |
| TP8 + DP | 64 | 16,128 | — | 0.24 GB | 28 s |
| TP8 + DP | 128 | 36,352 | — | 0.32 GB | 57 s |
| TP8 + DP | 256 | 89,088 | — | 0.51 GB | 117 s |
| TP8 + DP | **512** | 243,712 | — | **1.02 GB** | 257 s |

- 每条流约 2.4 KB。单 Ring 组 512 GPU 约 840 万条流，仍需约 20 GB，本机跑不了。
- TP8+DP 负载：每层机内 8 卡 AllReduce（前向列）加跨机 DP AllReduce（权重梯度列），两层分别 16 MB、64 MB，与 P0 负载的数据量相同。512 GPU 实测总字节 1.5972×10¹¹，与理论值 512 × 80 MiB × (2·7/8 + 2·63/64) 完全一致；512 个 GPU 都有流量。

---

## FIX-013 链路误码模型共用随机序列

> 状态：已修复 ｜ 仓库与提交：SimAI `cb562c0` ｜ 日期：2026-11-03 ｜ 验证：见本条第 5 节

### 1. 标题

链路误码模型的随机序列在设备之间共用：按链路设置误码率时，所有链路的丢包序列完全相同；按全局 `ERROR_RATE_PER_LINK` 设置时，全网所有设备共用一个随机序列，丢包结果取决于 LP 和线程的执行顺序。

### 2. 出错位置

- 仓库：`SimAI`，文件 `astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`，函数 `SetupNetwork()`
- 修复前第 844–849 行：全局 `rem`，`uv->SetStream(50)`
- 修复前第 867–877 行：链路误码率大于 0 时新建 `rem`，同样 `uv->SetStream(50)`；否则把全局 `rem` 交给这条链路
- `qbb.SetDeviceAttribute("ReceiveErrorModel", ...)` 之后的 `qbb.Install(snode, dnode)` 让链路两端的设备拿到同一个对象

### 3. 出错原因

- ns-3 的随机流由（种子，流编号，run 编号）唯一确定。每条链路都用 50 号流，所以每条链路的随机数序列完全相同：第 k 个包是否被丢，在所有链路上的结果都一样。
- 设备属性是按指针设置的：同一条链路的两个方向共用一个模型；误码率为 0 的链路全部共用同一个全局模型。共用的模型被不同节点（不同 LP、不同线程）交替调用，谁先抽取取决于执行顺序，多线程下还是数据竞争。
- 误码率为 0 时模型也会被调用，每个收到的包都抽一次随机数（不会丢包）。

### 4. 出错后果

- **实测**（修复前，P0 拓扑，DCQCN，`ERROR_RATE_PER_LINK`）：1e-5 时，单线程 2 次相同，8 线程 2 次都卡住且彼此不同（完成 3,511 / 3,794 条流）；1e-4 时，单线程和 8 线程 4 次全部卡住，结果各不相同。
- **推导**：按链路设置误码率时，各链路丢包完全相关，不符合独立丢包的假设。
- 误码率为 0 时（本项目目前所有实验）不丢包，结果不受影响。

### 5. 修改方案

- 每个接收设备（每条链路的每个方向）有自己的误码模型和随机流，流编号为 4·2²⁰ + 2 × 链路序号 + 方向，与 FIX-010 的流编号互不重叠，并随 `SEED` 变化。
- 误码率取值规则不变：链路自己的误码率大于 0 时用链路的，否则用 `ERROR_RATE_PER_LINK`。
- 误码率为 0 时不安装模型。不丢包的行为不变，也省掉了每个包一次的随机数抽取。
- 验证：

| 项目 | 结果 |
| --- | --- |
| 误码率 0：5 种 CC 与修复前（二进制 B）比较 | 全部相同 |
| `ERROR_RATE_PER_LINK 1e-5` / `1e-4`：单线程按耗时排序 2 次、固定 LP 顺序 1 次、8 线程 2 次 | 每种误码率只有一种结果（1e-4 时的卡住是下一条待处理问题，卡住的位置也完全确定） |
| 拓扑文件逐链路写 1e-5 vs 全局 `ERROR_RATE_PER_LINK 1e-5` | 7 次完全相同（两种写法的语义一致） |
| 不同 SEED（1e-5） | SEED 1/2/3 结果不同 |
| 丢包率（编译副本中临时埋点，测完撤回，撤回后编译产物与修复版逐字节相同） | 1e-3：80 个设备共收 138,293 包，丢 141 个，期望 138.3（z = +0.23）；1e-5：收 1,278,757 包，丢 14 个，期望 12.8（z = +0.34） |
| 丢包相互独立 | 1e-3 时，有丢包的 49 个设备中首次丢包位置有 48 种（按修复前的写法，各链路的首次丢包位置全部相同）；1e-5 时 14 个设备 14 种 |

### 6. 原代码与修复后的代码

```cpp
// 原代码（common.h, SetupNetwork）
Ptr<RateErrorModel> rem = CreateObject<RateErrorModel>();
Ptr<UniformRandomVariable> uv = CreateObject<UniformRandomVariable>();
rem->SetRandomVariable(uv);
uv->SetStream(50);
rem->SetAttribute("ErrorRate", DoubleValue(error_rate_per_link));
...
if (error_rate > 0) {
  Ptr<RateErrorModel> rem = CreateObject<RateErrorModel>();
  Ptr<UniformRandomVariable> uv = CreateObject<UniformRandomVariable>();
  rem->SetRandomVariable(uv);
  uv->SetStream(50);
  rem->SetAttribute("ErrorRate", DoubleValue(error_rate));
  ...
  qbb.SetDeviceAttribute("ReceiveErrorModel", PointerValue(rem));
} else {
  qbb.SetDeviceAttribute("ReceiveErrorModel", PointerValue(rem));
}
NetDeviceContainer d = qbb.Install(snode, dnode);
```

```cpp
// 修复后
const int64_t ERROR_STREAM_BASE = 4 << 20;
...
NetDeviceContainer d = qbb.Install(snode, dnode);
double rate = error_rate > 0 ? error_rate : error_rate_per_link;
if (rate > 0) {
  for (uint32_t k = 0; k < 2; k++) {
    Ptr<UniformRandomVariable> uv = CreateObject<UniformRandomVariable>();
    uv->SetStream(ERROR_STREAM_BASE + 2 * i + k);
    Ptr<RateErrorModel> rem = CreateObject<RateErrorModel>();
    rem->SetRandomVariable(uv);
    rem->SetAttribute("ErrorRate", DoubleValue(rate));
    rem->SetAttribute("ErrorUnit", StringValue("ERROR_UNIT_PACKET"));
    DynamicCast<QbbNetDevice>(d.Get(k))->SetReceiveErrorModel(rem);
  }
}
```

---

## FIX-014 新增：按 `FLOW_FILE` 注入点对点流

> 状态：已完成 ｜ 仓库与提交：SimAI `cb562c0` ｜ 日期：2026-11-03 ｜ 验证：见本条第 5 节和 [s1-topology.md](s1-topology.md)

### 1. 标题

`FLOW_FILE` 配置项存在，但只读了第一行的流数，文件中的流从未被调度，无法在仿真中注入指定的点对点流。

### 2. 出错位置

- 仓库：`SimAI`，`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/`
- `common.h` `SetupNetwork()`：`flowf >> flow_num` 之后没有读取流，也没有任何地方调度它们（HPCC 原版 ns-3 的 `ScheduleFlowInputs` 在移植到 SimAI 时被去掉了）
- `entry.h` `qp_finish()`、`send_finish()`：每个 QP 结束时都去 `sender_src_port_map` 查集合通信的 flowTag，查不到就 `exit(-1)`
- `AstraSimNetwork.cc` `sim_finish()`：负载一结束就 `exit(0)`

### 3. 出错原因

SimAI 的流量只来自 astra-sim 的集合通信负载。拓扑测试、网络基线验证、Incast 微基准，以及推理、训推混合的流级负载，都需要“在指定时刻从 A 向 B 发 N 字节”的能力，平台没有。

### 4. 出错后果

- 无法单独验证拓扑、路由和 ECMP 的正确性，也无法做单流时延、吞吐的基准测试（S1、S2 都依赖它）。
- 推理与训推混合负载无法在 ns-3 后端生成（AICB 的推理负载只支持 SimAI-Analytical）。

### 5. 修改方案

- `FLOW_FILE` 格式沿用 HPCC：第一行是流数，之后每行 `src dst pg dport size_bytes start_s`。建网后为每条流安装 RdmaClient，到开始时刻发出；sport 从 `portNumber[src][dst]` 分配（与集合通信流同一个计数器，不会重复）。
- 注入流与集合通信流分开处理：结束时照常写 `fct.txt`，在接收端的 LP 上删除 RxQp（与 FIX-009 相同的方式），不进入 astra-sim。
- 结束条件：负载完成且注入流全部完成。负载先完成时，等最后一条注入流完成再结束；如果仍有流卡住，按原逻辑以 `incomplete` 退出。
- 输入检查：源、目的必须是 GPU 且不相同，大小大于 0，pg 为 0–7，开始时间不为负；声明的流数多于实际行数时报错退出。`FLOW_FILE` 不存在或只有 `0` 时行为与修改前完全相同。
- 验证：

| 项目 | 结果 |
| --- | --- |
| 不注入流时（`FLOW_FILE` 为 `0`），P0 拓扑 5 种 CC | 与修改前（FIX-013 的二进制）全部输出相同 |
| `FLOW_FILE` 不存在 | 照常运行，结果与修改前相同 |
| 负载 + 一条 5 ms 才开始的注入流 | 运行持续到 5.026 ms，注入流完成后才结束 |
| 注入流在负载开始前完成 | 正常结束，结果与不注入时相同 |
| 源为交换机编号、声明 3 条只写 2 条 | 分别报错退出（`invalid flow`、`cannot read 3 flows`） |
| 单流时延与吞吐、路径、ECMP 分布、满载、多线程确定性 | 见 [s1-topology.md](s1-topology.md) 第 6 节 |

### 6. 原代码与修复后的代码

```cpp
// 原代码（common.h, SetupNetwork）：只读流数
flowf >> flow_num;
// 原代码（AstraSimNetwork.cc）：负载结束即退出
int sim_finish() {
  ...
  finish_monitor("finished");
  exit(0);
}
```

```cpp
// 修复后（common.h）
flowf >> flow_num;
for (uint32_t i = 0; i < flow_num; i++) {
  InjectedFlow f;
  flowf >> f.src >> f.dst >> f.pg >> f.dport >> f.size >> f.start_s;
  injected_flows.push_back(f);
}
if (flow_num > 0 && !flowf) { /* 报错退出 */ }

// 修复后（entry.h）
void start_injected_flows() {            // main1 中 SetupNetwork 之后调用
  for (const InjectedFlow &f : injected_flows) {
    /* 检查输入 */
    uint16_t port = portNumber[f.src][f.dst]++;
    injected_keys.insert(std::make_tuple((uint32_t)port, f.src, f.dst));
    RdmaClientHelper clientHelper(f.pg, serverAddress[f.src], serverAddress[f.dst], port, f.dport, f.size, ...);
    clientHelper.Install(n.Get(f.src)).Start(Seconds(f.start_s));
  }
  injected_left = injected_flows.size();
}
// qp_finish：注入流只删除接收端 RxQp，最后一条且负载已完成时结束仿真
if (is_injected(q, sid, did)) {
  Simulator::ScheduleWithContext(did, Time(0), &receiver_qp_finish, sid, did, q->m_pg, q->sport,
                                 (uint64_t)0, AstraSim::ncclFlowTag());
  if (--injected_left == 0 && workload_done)
    finish_simulation();
  return;
}
// send_finish：注入流直接返回

// 修复后（AstraSimNetwork.cc）
int sim_finish() {
  workload_done = true;
  if (injected_left == 0)
    finish_simulation();       // 原 sim_finish 的打印、finish_monitor、exit(0)
  return 0;
}
```

---

## FIX-015 PFC 动态阈值按 NVLink 速率而不是网卡速率调整

> 状态：已修复 ｜ 仓库与提交：SimAI `c10ca9c` ｜ 日期：2026-11-25 ｜ 验证：见本条第 5 节

### 1. 标题

`get_nic_rate()` 取第一台主机的第一条链路作为“网卡速率”，而所有拓扑中这条链路都是 NVLink（2880G）。交换机上比网卡快的端口本应获得更大的 PFC 动态阈值，因此从未生效。

### 2. 出错位置

SimAI 前端 `astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h`：`get_nic_rate()`，以及 `SetupNetwork` 中给交换机、NVSwitch 设置 `pfc_a_shift` 的两个循环。

### 3. 出错原因

HPCC 原版的拓扑中主机只有一条链路（网卡），`GetDevice(1)` 就是网卡。SimAI 给每块 GPU 加了一条到 NVSwitch 的 NVLink，拓扑文件里这条链路排在网卡链路前面，于是 `GetDevice(1)` 变成 NVLink。另外函数在没有主机时没有返回值（未定义行为）。

### 4. 出错后果

推导（代码分析，已核对全部 11 个拓扑文件中主机 0 的第一条链路都是 2880G 的 NVLink）：

- 网卡与交换机端口同速的拓扑（T-P0、T-RO51、T-RO25、T-ToR，全 400G）：没有比网卡快的交换机端口，**结果不受影响**。
- T-HPN（网卡 2 × 200G，ASW 上行 400G）：400G 端口的 `pfc_a_shift` 应为 2（阈值为空闲缓存的 1/4），实为 3（1/8），上行端口更早触发 PFC。
- NVSwitch 端口：一直按 2880G 与 2880G 比较，阈值不调整；这恰好是正确的（NVSwitch 的“主机链路”就是 NVLink）。

### 5. 修改方案

- 新函数 `get_host_link_rate(n, peer_type)`：遍历所有主机连到指定类型节点（1：交换机，2：NVSwitch）的链路，返回其速率；不同主机速率不一致时报错退出。
- `nic_rate` 取主机到交换机的链路速率，交换机端口与它比较；新增 `nvlink_rate`（主机到 NVSwitch 的链路速率），NVSwitch 端口与它比较。没有主机连到交换机时报错退出。
- 验证（2026-11-25，release 编译）：

| 项目 | 结果 |
| --- | --- |
| `determinism.py`，P0 拓扑，5 种 CC × 1/8 线程 | 与修改前（FIX-014，debug）的参考哈希全部相同 |
| T-RO51_128g 置换流量、15 打 1 Incast，DCQCN/HPCC × 1/8 线程 | 8 组输出哈希与修改前相同 |
| 临时埋点打印每个交换机端口的 `pfc_a_shift`（T-HPN_128g、T-RO51_128g、T-ToR_128g） | T-HPN：200G 端口 3、400G 端口 2；T-RO51、T-ToR：全部为 3。埋点已删除，从源码重新编译 |
| 拓扑文件路径错误（读到空网络） | 报错 `no host is connected to a switch` 并退出（原代码是未定义行为） |

### 6. 原代码与修复后的代码

```cpp
// 原代码
uint64_t get_nic_rate(NodeContainer &n) {
  for (uint32_t i = 0; i < n.GetN(); i++)
    if (n.Get(i)->GetNodeType() == 0)
      return DynamicCast<QbbNetDevice>(n.Get(i)->GetDevice(1))->GetDataRate().GetBitRate();
}
nic_rate = get_nic_rate(n);
// 交换机与 NVSwitch 两个循环都是
while (rate > nic_rate && sw->m_mmu->pfc_a_shift[j] > 0) { ... }
```

```cpp
// 修复后
uint64_t get_host_link_rate(NodeContainer &n, uint32_t peer_type) {
  uint64_t rate = 0;
  for (/* 每台主机 */)
    for (auto &it : nbr2if[n.Get(i)]) {
      if (it.first->GetNodeType() != peer_type) continue;
      if (rate != 0 && it.second.bw != rate) { /* 报错退出 */ }
      rate = it.second.bw;
    }
  return rate;
}
nic_rate = get_host_link_rate(n, 1);
nvlink_rate = get_host_link_rate(n, 2);
if (nic_rate == 0) { /* 报错退出 */ }
// 交换机循环：while (rate > nic_rate && ...)
// NVSwitch 循环：while (rate > nvlink_rate && ...)
```

---

## FIX-016 编译方式由 debug 改为 release（保留断言）

> 状态：已完成 ｜ 仓库与提交：SimAI `c10ca9c`、根仓库 `a3a48d4` ｜ 日期：2026-11-25 ｜ 验证：见本条第 5 节

### 1. 标题

ns-3 用 debug 方式编译（`-O0`），仿真速度慢，S2 之后的多 SEED、大规模实验耗时过长。

### 2. 出错位置

SimAI `astra-sim-alibabacloud/build/astra_ns3/build.sh`（`./ns3 configure -d debug --enable-mtp`）和 `scripts/build.sh`（`bin/SimAI_simulator` 指向 `ns3.36.1-AstraSimNetwork-debug`）。

### 3. 出错原因

上游 SimAI 在 `356c990` 中把 `optimized`（`-g -O2`，带 `-march=native`）改回 debug，提交说明没有写原因。不是缺陷，是性能问题。

### 4. 出错后果

实测：debug 编译比 release 慢 5–6 倍（第 5 节）。不影响结果正确性。

### 5. 修改方案

- 改为 `./ns3 configure -d release --enable-asserts --enable-mtp`：`-O3`；**保留 `NS_ASSERT`**（配置错误，例如 ECN 阈值表缺少某个速率，仍会报错退出）；不用 `optimized`，避免 `-march=native` 使结果依赖机器。
- release 的程序和库不带后缀（`ns3.36.1-AstraSimNetwork`、`libns3.36.1-*.so`），`scripts/build.sh` 的软链随之修改；运行器回归测试中写死的 `-debug` 库名改为通配。
- 切换后模拟器指纹改变，之前的实验批次不能再追加运行（S2 之前没有需要追加的批次）。
- 验证（同一份源码，FIX-014 版本，debug 与 release 两个二进制并存于同一编译目录）：

| 测试 | debug | release | 结果 |
| --- | --- | --- | --- |
| `determinism.py`，P0 拓扑，5 种 CC × 1/8 线程 | 162.7 s | 26.5 s | 10 次运行的内容哈希与 debug 参考逐一相同 |
| T-RO51_128g 置换流量（128 条 × 32 MiB），DCQCN，1 线程 / 8 线程 | 22.0 s / 6.9 s | 3.7 s / 1.3 s | 输出哈希相同 |
| 同上，HPCC | 24.0 s / 8.5 s | 4.5 s / 2.3 s | 输出哈希相同 |
| T-RO51_128g 15 打 1 Incast（每条 8 MiB），DCQCN / HPCC，1 / 8 线程 | 2.3–2.4 s | 0.5–0.6 s | 输出哈希相同 |
| 峰值内存（T-RO51_128g） | 148 MB | 136 MB | |

### 6. 原代码与修复后的代码

```bash
# 原代码（astra_ns3/build.sh）
./ns3 configure -d debug --enable-mtp
# 原代码（scripts/build.sh）
SOURCE_NS3_BIN_DIR=.../build/scratch/ns3.36.1-AstraSimNetwork-debug
```

```bash
# 修复后
./ns3 configure -d release --enable-asserts --enable-mtp
SOURCE_NS3_BIN_DIR=.../build/scratch/ns3.36.1-AstraSimNetwork
```

---

## FIX-017 新增：交换机缓存按端口总速率折算（`BUFFER_MB_PER_TBPS`）

> 状态：已完成 ｜ 仓库与提交：SimAI `c10ca9c` ｜ 日期：2026-11-25 ｜ 验证：见本条第 5 节

### 1. 标题

`BUFFER_SIZE` 对所有交换机取同一个值，无法表示“端口多、速率高的交换机缓存更大”。

### 2. 出错位置

SimAI 前端 `common.h`：`ReadConf`（`BUFFER_SIZE`）、`SetupNetwork` 中交换机的 `ConfigBufferSize`。

### 3. 出错原因

HPCC 原版拓扑中所有交换机相同，一个全局值够用。本项目的拓扑里交换机端口数从 8 到 128 不等（例如 T-RO51_512g 的 ASW 有 128 个 400G 端口，PSW 只有 8 个），真实网络中缓存大致随交换芯片容量增长。

### 4. 出错后果

建模偏差（不是缺陷）：PFC 动态阈值 = 空闲缓存 × α，全网统一 32 MB 时，大交换机的缓存偏小、小交换机的缓存偏大，PFC 触发时机与真实网络不符。

### 5. 修改方案

- 新增配置项 `BUFFER_MB_PER_TBPS`（默认 0）：大于 0 时，每台交换机的缓存 = 端口速率之和（Tbps）× 该值（MB）；为 0 时仍用 `BUFFER_SIZE`，行为与修改前完全相同。NVSwitch 不变，仍用 `BUFFER_SIZE`。
- 缓存超过 MMU 的 32 位计数范围（约 4 GB）时报错退出。
- 取值（2026-11-27 定稿）：3.125 MB/Tbps，即 NVIDIA Spectrum-4（SN5600，51.2 Tbps）的 160 MB 共享缓存，相当于每个 400G 端口 1.25 MB。见 [s2-network.md](s2-network.md) 第 4.3 节。
- 验证（2026-11-25，临时埋点打印每台交换机的缓存，然后删除埋点）：

| 拓扑 | 不设置 | `BUFFER_MB_PER_TBPS 3.125` |
| --- | --- | --- |
| T-RO51_128g、T-ToR_128g | 全部 32 MB | 32 口 ASW/ToR 40 MB，8 口 PSW 10 MB |
| T-HPN_128g | 全部 32 MB | ASW（16×200G + 8×400G）20 MB，PSW（16×400G）20 MB |
| P0 拓扑 `determinism.py`（不设置） | 与修改前参考哈希全部相同 | — |

### 6. 原代码与修复后的代码

```cpp
// 原代码
sw->m_mmu->ConfigBufferSize(buffer_size * 1024 * 1024);
```

```cpp
// 修复后
uint64_t switch_buffer = (uint64_t)buffer_size * 1024 * 1024;
if (buffer_mb_per_tbps > 0) {
  double tbps = 0;
  for (uint32_t j = 1; j < sw->GetNDevices(); j++)
    tbps += DynamicCast<QbbNetDevice>(sw->GetDevice(j))->GetDataRate().GetBitRate() / 1e12;
  switch_buffer = (uint64_t)(tbps * buffer_mb_per_tbps * 1024 * 1024);
}
if (switch_buffer > UINT32_MAX) { /* 报错退出 */ }
sw->m_mmu->ConfigBufferSize(switch_buffer);
```

---

## FIX-018 包的串行化时间和发包间隔向下取整到整纳秒，发送比标称速率快

> 状态：已修复 ｜ 仓库与提交：ns-3 `2e4b5d4` ｜ 日期：2026-11-26 ｜ 验证：见本条第 5 节

### 1. 标题

ns-3 按整纳秒计时，每个包的串行化时间和网卡按速率发包的间隔都被向下取整，链路和发送端实际都比标称速率快。

### 2. 出错位置

- ns-3 `network/utils/data-rate.cc` `DataRate::CalculateBytesTxTime`：`Seconds (bytes * 8) / m_bps`。
- 调用处：`point-to-point/model/qbb-net-device.cc` `TransmitStart`、`SwitchAsHostTransmitStart`（链路串行化，主机网卡、交换机、NVSwitch 端口都走这里）；`rdma-hw.cc` `UpdateNextAvail`（QP 发包间隔）、`ChangeRate`（改速率时平移下一次可发送的时间）。

### 3. 出错原因

`Time` 内部是整数纳秒，`Time / 速率` 的结果截掉小数部分。一个 4148 字节的包（4096 字节负载加包头）在 400G 上应为 82.96 ns，算成 82 ns；在 NVLink 2880G 上应为 11.52 ns，算成 11 ns。每个包都截断，误差不会抵消。

### 4. 出错后果

- 实测（2026-11-25，S1 回归 B2，包长 4096，单流 64 MiB）：400G 单流有效吞吐 399.5 Gbps（应约 395 Gbps），快 1.2%；NVLink 2978.7 Gbps，超过链路速率；200G 快 0.6%。B2 共 28 项不通过。
- 发包间隔同样截断，拥塞控制设定的速率低于实际发送速率：DCQCN 2 对 1 Incast 中约低 0.3%；速率越高、包越小，偏差越大（64 字节的包在 400G 上快 21.9%）。
- 包长 9000 时只快 0.02%，所以 S1（当时包长 9000）没有发现，包长改为 4096 后才暴露。2026-11-26 之前的所有仿真结果都受影响，偏差大小随包长和速率而定。

### 5. 修改方案

- 用户决定（2026-11-26）：累积不足 1 ns 的部分，使长期速率精确。不改为四舍五入（仍有偏差），也不把 ns-3 时间精度改成皮秒（所有输出的时间单位都要变）。
- `DataRate` 新增 `CalculateBytesTxFs (bytes)`：传输时间，单位飞秒，向下取整，用 128 位整数计算以免溢出。原有的 `CalculateBytesTxTime` 不变，其他调用者不受影响。
- 端口和 QP 记录精确到飞秒的“真实时间”，事件仍排在整纳秒上（真实时间向下取整）：
  - `QbbNetDevice::ExactTxTime`：真实开始时刻 = max（当前时刻，本端口上一个包的真实结束时刻，该包所属 QP 的真实可发时刻）；真实结束时刻 = 开始时刻 + `CalculateBytesTxFs`；返回到“结束时刻向下取整”的整纳秒时长，作为 `txTime`。
  - QP 的发包间隔从同一个真实开始时刻算起（端口把开始时刻写到 `qp->m_txStartFs`）：真实可发时刻 = 开始时刻 + 帧间隔 + 速率下的传输时间。`m_nextAvail` 取它的整纳秒部分，余下的飞秒存进 `m_txRemFs`。
  - `ChangeRate`：按飞秒精确平移真实可发时刻（原来两项各自截断再相减）。结果早于 0 时取 0，与负值等价：所有使用处都把不晚于当前时刻的值当作“现在可发”。
- 为什么端口和 QP 要共用开始时刻：第一版让两者各自累积余数，两边取整的相位会错开。速率相同时每个包要等两者中较大的那个，NVLink 单流因此慢了 2.4%（S1 回归 10 项 B2 不通过，FCT/理想值 1.0238）。改为共用开始时刻后，QP 按线速发送时与端口完全同步。
- 影响：所有仿真结果都会变（时序变化），确定性参考需重新生成。时间仍是整纳秒，输出格式不变。飞秒用 int64 存，能表示的仿真时间上限为 9223 秒。`point-to-point-net-device.cc` 中的同类调用 SimAI 不使用，未改。
- 验证（2026-11-26，release 编译；临时脚本在本次会话的临时目录，不进仓库）：

| 检查 | 结果 |
| --- | --- |
| 算术单元测试（链接新编译的 `libns3-network`，按 `ExactTxTime` 的方式连续排包）：8 种速率（1G–1.6T，含 123456789012 bps 等非整数倍速率）× 5 种包长序列，各 10⁶ 个包 | 40/40 通过：总时间与精确值相差都小于 1 ns，每个包都是精确值向下或向上取整；旧函数在 400G、4148 字节时快 1.157%，2880G 快 4.53% |
| 发包间隔：T-RO51_128g，DCQCN，2 对 1 Incast（各 64 MiB），在 QP 速率不变的区间内比较发送端网卡实测字节数与“速率 × 时间” | 实测 / 设定 = 0.99995、0.99951（若仍逐包截断，应为 1.00318、1.00352） |
| 单流线速：T-RO51_128g，64 MiB，NVLink 和网卡各一条，三种 CC | 有效吞吐 / 理想值：DCQCN 0.9994、0.9970；TIMELY 0.9975、0.9951；HPCC 0.9894、0.9369（HPCC 按设计把利用率控制在 η = 95%） |
| 确定性：P0 拓扑，DCQCN/TIMELY/HPCC，1 线程与 8 线程 | 三种 CC 结果完全相同。结束时间与修复前相比：DCQCN 1955288 → 1970554 ns，TIMELY 1963803 → 1966404 ns，HPCC 2423954 → 2488435 ns（链路不再超速，结束时间变长）。新参考哈希：dcqcn `5f1eaf94ad9ecb6f`、timely `dde6c7d61949d80d`、hpcc `90c825235f280345` |
| S1 回归（定稿配置：包长 4096、链路 1 µs、缓存 3.125 MB/Tbps） | 221/221 通过；B2 的 FCT/理想值：NVLink 0.9999，400G、200G 0.9999（修复前 NVLink、400G 共 28 项不通过） |

### 6. 原代码与修复后的代码

```cpp
// 原代码：qbb-net-device.cc（TransmitStart、SwitchAsHostTransmitStart 各一处）
Time txTime = m_bps.CalculateBytesTxTime(p->GetSize());

// 原代码：rdma-hw.cc
void RdmaHw::UpdateNextAvail(Ptr<RdmaQueuePair> qp, Time interframeGap, uint32_t pkt_size){
	Time sendingTime;
	if (m_rateBound)
		sendingTime = interframeGap + qp->m_rate.CalculateBytesTxTime(pkt_size);
	else
		sendingTime = interframeGap + qp->m_max_rate.CalculateBytesTxTime(pkt_size);
	qp->m_nextAvail = Simulator::Now() + sendingTime;
}
void RdmaHw::ChangeRate(Ptr<RdmaQueuePair> qp, DataRate new_rate){
	Time sendingTime = qp->m_rate.CalculateBytesTxTime(qp->lastPktSize);
	Time new_sendintTime = new_rate.CalculateBytesTxTime(qp->lastPktSize);
	qp->m_nextAvail = qp->m_nextAvail + new_sendintTime - sendingTime;
	...
}
```

```cpp
// 修复后：data-rate.cc（新增）
uint64_t DataRate::CalculateBytesTxFs (uint32_t bytes) const
{
  unsigned __int128 fs = (unsigned __int128) bytes * 8 * 1000000000000000ULL / m_bps;
  NS_ASSERT (fs <= UINT64_MAX);
  return (uint64_t) fs;
}

// 修复后：qbb-net-device.h 新增 m_txFreeFs、m_txStartFs、m_txNotBeforeFs、ExactTxTime；qbb-net-device.cc
Time QbbNetDevice::ExactTxTime(Ptr<Packet> p)
{
	NS_ASSERT(Time::GetResolution() == Time::NS);
	int64_t now = Simulator::Now().GetNanoSeconds() * 1000000;
	m_txStartFs = std::max(now, std::max(m_txFreeFs, m_txNotBeforeFs));
	m_txNotBeforeFs = 0;
	int64_t end = m_txStartFs + (int64_t)m_bps.CalculateBytesTxFs(p->GetSize());
	m_txFreeFs = end + m_tInterframeGap.GetNanoSeconds() * 1000000;
	return NanoSeconds(end / 1000000) - Simulator::Now();
}
// TransmitStart、SwitchAsHostTransmitStart：
Time txTime = ExactTxTime(p); // FIX-018
// DequeueAndTransmit、SwitchAsHostSend 中 QP 的包：
m_txNotBeforeFs = lastQp->m_nextAvail.GetNanoSeconds() * 1000000 + lastQp->m_txRemFs; // FIX-018
TransmitStart(p);   // 或 SwitchAsHostTransmitStart(p)
lastQp->m_txStartFs = m_txStartFs; // FIX-018
m_rdmaPktSent(lastQp, p, m_tInterframeGap);

// 修复后：rdma-queue-pair.h 新增 int64_t m_txStartFs、uint32_t m_txRemFs；rdma-hw.cc
void RdmaHw::UpdateNextAvail(Ptr<RdmaQueuePair> qp, Time interframeGap, uint32_t pkt_size){
	uint64_t gap;
	if (m_rateBound)
		gap = qp->m_rate.CalculateBytesTxFs(pkt_size);
	else
		gap = qp->m_max_rate.CalculateBytesTxFs(pkt_size);
	int64_t end = qp->m_txStartFs + interframeGap.GetNanoSeconds() * 1000000 + (int64_t)gap;
	qp->m_txRemFs = end % 1000000;
	qp->m_nextAvail = NanoSeconds(end / 1000000);
}
void RdmaHw::ChangeRate(Ptr<RdmaQueuePair> qp, DataRate new_rate){
	int64_t end = qp->m_nextAvail.GetNanoSeconds() * 1000000 + qp->m_txRemFs
		+ (int64_t)new_rate.CalculateBytesTxFs(qp->lastPktSize) - (int64_t)qp->m_rate.CalculateBytesTxFs(qp->lastPktSize);
	if (end < 0)
		end = 0;
	qp->m_txRemFs = end % 1000000;
	qp->m_nextAvail = NanoSeconds(end / 1000000);
	...
}
```

---

## FIX-019 TP=1 时 EP、DP_EP 通信静默出错（All-to-All 不发流、DP_EP 落在错误的组）

> 状态：已修复 ｜ 仓库与提交：SimCCL-e2e `c5a5538`、SimAI `6ec7803` ｜ 日期：2026-11-28 ｜ 验证：`SimAI-exp/tests/s3/platform.py l1`（39 项功能检查通过；TP>1 的用例与修改前逐字节相同）、`determinism.py --compare` 相同、`tests/s2/cc.py` 35/35、`net.py` 28/28

### 1. 标题

张量并行 TP=1 时，负载中的 `ALLTOALL_EP` 等 EP 通信一条流都不发，`*_DP_EP` 通信落在一个错误的大组上，而仿真照常显示 `finished`。DeepSeek 式 MoE 训练（TP=1、EP 跨机）的 All-to-All 因此全部丢失。

### 2. 出错位置

两处，缺一处都不对：

- SimCCL（上游子模块 aliyun/SimCCL，现 fork 为 zy-potato/SimCCL-e2e）：`src/mock/v2.30/MockNcclGroup.cc`，`MockNcclGroup::MockNcclGroup()` 的 `// init EP`、`//init EP_DP` 两段（修复前约第 101–175 行）。
- SimAI：`astra-sim-alibabacloud/astra-sim/workload/Workload.cc`，`Workload::initialize_workload()` 中为每层选择参与维度（`selected_involved_dimensions`）之后、`new Layer(...)` 之前；根源在 `Workload::decode_involved_dimensions()` 与 `Sys::break_dimension()`。

### 3. 出错原因

1. **EP、DP_EP 组从 TP 组拼出，TP=1 时没有 TP 组。** 构造函数只在 `_TP_size > 1` 时建立 TP 组；EP 组取 EP 个相邻 TP 组中同一位置的 rank，DP_EP 组取间隔 EP 的 TP 组。TP=1 时 `AllTPGroups` 为空，`AllTPGroups[TP_idx].Ranks.size()` 为 0，EP、DP_EP 组一个也没有建。之后按组类型查组时查不到：EP 通信生成空的流模型；DP_EP 通信落到别的组上（实测为 128 GPU 的组）。
2. **TP=1 时前向、输入梯度两列没有参与维度。** `break_dimension(1)` 返回 −1，`decode_involved_dimensions()` 对 `HYBRID_TRANSFORMER_FWD_IN_BCKWD` 给出“前向、输入梯度：无维度；权重梯度：全部维度”。集合通信只在参与的维度上建 phase，于是放在前向或输入梯度列的 EP 通信一个 phase 都没有，即使组已建好也不发流（只修第 1 处时实测仍为 0 条流）。这两列原本只给 TP 通信用，TP=1 时没有通信是对的；但 MoE 的 All-to-All 也放在这两列（AICB 也是这样生成的）。

两处都没有报错：第 1 处只写调试日志（`SimAI.log` 被禁用，见待处理问题），第 2 处是正常的空操作。

### 4. 出错后果

实测（T-RO51_128g，HPCC，每 GPU 16 MiB）：

| 用例 | 修复前 | 修复后 |
| --- | --- | --- |
| `ALLTOALL_EP`，TP=1、EP=8 / 16 / 64 | 0 条流，`finished` | 896 / 1,920 / 8,064 条流（= 128 × (EP−1)），每个 GPU 发 (EP−1)/EP × 16 MiB，对端恰好是组内其余成员 |
| `ALLGATHER_DP_EP`，TP=1、EP=8（DP_EP 组 16 GPU） | 130,048 条 16 KB 流，对端是 128 GPU 环上的邻居 | 1,920 条，组内环形，每个 GPU 发 15/16 × 16 MiB |
| `REDUCESCATTER_DP_EP`，TP=1、EP=16（DP_EP 组 8 GPU） | 同上，130,048 条 | 896 条，每个 GPU 发 7/8 × 16 MiB |
| 输入梯度列的 `ALLTOALL_EP`，TP=1、EP=16 | （未测，原因 2 同样适用） | 1,920 条，正确 |
| TP>1 的 5 个用例（EP=8/16 的 All-to-All、DP_EP 的 AllGather/ReduceScatter、输入梯度列） | 正确 | 与修复前逐字节相同 |

推导：任何 TP=1、EP>1 的 MoE 负载（DeepSeek-V3 训练、Megatron 的 TP1-EP 配置）在修复前都没有 All-to-All 流量，DP_EP 梯度同步的组和流量也错，迭代时间偏短、网络负载严重偏低。本项目此前没有用过 TP=1 的负载（S1、S2 都是 TP=8 或注入流），已有结果不受影响。

### 5. 修改方案

- SimCCL：TP=1 时把每个 rank 当作一个单独的“TP 组”放进 `AllTPGroups`，只用于拼 EP、DP_EP 组，不登记为真正的组（`AllGroups`、`GroupIndex` 不变）。于是 EP 组是连续的 EP 个 rank，DP_EP 组是间隔 EP 的 rank，与 Megatron 在 TP=1 时的划分一致。TP>1 时不进入新代码。只改编译使用的 v2.30；v2.20 有同样的问题但不编译，未改。
- SimAI：TP=1 时，前向或输入梯度列的通信组是 EP 或 DP_EP 的，这一列改用权重梯度列的参与维度（TP=1 时是唯一的那个维度）。维度只决定是否建 phase，流量仍由 EP / DP_EP 组的流模型决定。TP 组的通信在 TP=1 时仍不发流（组只有一个 rank，本来就没有通信），已验证不卡住。TP>1 不进入新代码。
- 仓库：SimCCL 原为上游子模块，按用户决定（2026-11-28）fork 为 `zy-potato/SimCCL-e2e`，分支 `e2e-main`；SimAI 的 `.gitmodules` 改为指向它。提交顺序变为 ns-3 / SimCCL → SimAI → 根仓库（`docs/git-guide.md`）。
- 验证：修改前用 `tests/s3/platform.py l1 --save` 存 9 个用例的内容哈希，修改后 `--compare`：TP>1 的 4 个相同，TP=1 的 5 个按预期改变且功能检查全部通过；`determinism.py --compare` 三种 CC、1/8 线程与参考相同；`tests/s2/cc.py` 35/35、`net.py` 28/28。修改后的 13 个用例哈希存为 `SimAI-exp/tests/s3/l1-ref.txt`。

### 6. 原代码与修复后的代码

```cpp
// 原代码（SimCCL src/mock/v2.30/MockNcclGroup.cc，构造函数）
    std::map<int,GroupInfo> AllTPGroups;
    for(auto it = AllGroups.begin();it!=AllGroups.end();it++){
      if(it->second.type==TP){
        AllTPGroups[it->second.group_index]=it->second;
      }
    }
    if(_EP_size>1){
```

```cpp
// 修复后
    std::map<int,GroupInfo> AllTPGroups;
    for(auto it = AllGroups.begin();it!=AllGroups.end();it++){
      if(it->second.type==TP){
        AllTPGroups[it->second.group_index]=it->second;
      }
    }
    // FIX-019: with TP = 1 no TP group exists, so the EP and DP_EP groups below came out empty. Each rank then
    // stands for its own TP group (used only to build EP and DP_EP; it is not registered as a group).
    if(_TP_size == 1){
      for(int r = 0; r < _ngpus; r++){
        AllTPGroups[r] = GroupInfo(r, TP, 1, 1, {r}, {});
      }
    }
    if(_EP_size>1){
```

```cpp
// 原代码（SimAI Workload.cc，initialize_workload）
      selected_involved_dimensions = general_involved_dimensions;
    }
    Layer* l = new Layer(
```

```cpp
// 修复后
      selected_involved_dimensions = general_involved_dimensions;
    }
    // FIX-019: with TP = 1 the forward and input-gradient columns involve no dimension, so an EP or DP_EP
    // collective there never ran (no phase, no flow). It takes the data dimensions; its flows still come from
    // the EP / DP_EP group. TP collectives with TP = 1 stay empty, and TP > 1 is unchanged.
    if (model_parallel_npu_group == 1) {
      auto ep_group = [](MockNccl::GroupType g) {
        return g == MockNccl::GroupType::EP || g == MockNccl::GroupType::DP_EP;
      };
      if (ep_group(fp_group_type))
        selected_involved_dimensions["fwd"] = selected_involved_dimensions["wg"];
      if (ep_group(ig_group_type))
        selected_involved_dimensions["ig"] = selected_involved_dimensions["wg"];
    }
    Layer* l = new Layer(
```


---

## FIX-020 新增：注入流按依赖触发（`FLOW_FILE` 的 DAG 格式与屏障）；集合通信流的 sport 回绕时跳过注入流的端口

> 状态：已完成 ｜ 仓库与提交：SimAI `1b733b7` ｜ 日期：2026-11-28 ｜ 验证：`SimAI-exp/tests/s3/dag.py`（见第 5 节）；旧格式结果不变（`determinism.py --compare`、`tests/s3/platform.py l1 --compare`、`tests/s2/cc.py`、`net.py`）

### 1. 标题

FIX-014 的注入流只能在固定时刻开始（开环）。推理负载中，解码的每一层要等所有对端的数据到齐、算完才能发下一批，KV Cache 传完请求才能开始解码；网络变慢时后续流应该推后，开环注入做不到，TPOT、TTFT 会失真。另有一个缺陷：集合通信流与注入流共用每对 GPU 的 16 位 sport 计数器，回绕后可能拿到注入流的端口，被当成注入流处理。

### 2. 出错位置

- 仓库：`SimAI`，`astra-sim-alibabacloud/astra-sim/network_frontend/ns3/`
- `common.h` `SetupNetwork()`：读 `FLOW_FILE`（FIX-014 的格式）
- `entry.h` `start_injected_flows()`、`qp_finish()`、`SendFlow()`（`uint32_t port = portNumber[src][dst]++`，`portNumber` 的值为 16 位）；`is_injected()` 只按 (sport, src, dst) 判断

### 3. 出错原因

1. 功能缺口：FIX-014 只移植了 HPCC 原版“按时刻开始”的流文件，没有流之间的依赖。
2. 端口回绕：同一对 GPU 的流数（注入 + 集合通信）超过 65536 时，`portNumber` 回绕到注入流用过的端口，`qp_finish` 把这条集合通信流当成注入流，astra-sim 收不到完成通知。

### 4. 出错后果

- 功能缺口（推导）：推理负载只能开环注入，KV 传输或 All-to-All 被拥塞拖慢时，后续流仍按原时刻发出，TPOT 被低估、各层的流相互重叠，RC3 的核心指标不可信。
- 端口回绕（实测，S3.2 L5）：0→8 注入 65536 条流后，同一对的 All-to-All 流拿到端口 10000，运行以 `incomplete` 结束；注入 65535 条时正常。不会静默。之前的实验每对 GPU 的流数远小于此，不受影响。

### 5. 修改方案

- `FLOW_FILE` 以 `DAG <n>` 开头时，每行为 `id src dst pg dport size start_s ndeps dep… delay_ns`（`id` 必须等于行号，依赖必须是前面的行）。有依赖的流在 max(`start_s`，最后一个依赖完成 + `delay_ns`) 开始；“完成”指发送端收到最后一个 ACK（与 `fct.txt` 的结束时刻相同）。`size` 为 0 且 `src = dst` 的行是该 GPU 上的**屏障**：不发数据，到开始时刻即算完成，用来表示“收齐输入 → 计算 → 发出”（一个计算等很多流、放行很多流，每条流只需一个依赖）。旧格式（第一行是流数）行为完全不变。
- 所有注入流（含有依赖的）在建网时按文件顺序分配 sport（每对 GPU 从 10000 起，16 位），所以分析脚本能由文件顺序算出每条流的 sport，在 `fct.txt` 中找到它。有依赖的流到时用 `RdmaDriver::AddQueuePair` 直接建 QP（与 `RdmaClient::StartApplication` 相同的参数），不预先安装应用。
- 确定性：依赖的记账只在子流**源 GPU 所在的 LP** 上做——父流完成（或屏障触发）时，用 `ScheduleWithContext(子流的 src, 0, …)` 把完成时刻交给子流的 LP，计数、计算开始时刻和启动都在那里进行。跨 LP 的消息在轮末按确定顺序投递（FIX-009 的原则），所以结果与线程数无关。
- 端口回绕：`SendFlow` 分配 sport 时跳过本对 GPU 注入流占用的端口；65536 个端口全被注入流占用时报错退出（`no free sport`）。注入流的端口在建网时就确定，运行中只读。不注入流时这段代码不执行，结果不变。
- 编写中的一个错误：第一版跳过端口的循环没有上限，端口全被占用时死循环（`dag.py` d4 的第一次运行卡住），已加上限和报错。

验证（2026-11-28）：

| 项目 | 结果 |
| --- | --- |
| 旧格式不变（D1） | `determinism.py --compare` 三种 CC、1/8 线程与参考相同；`tests/s3/platform.py l1 --compare` 13 个用例相同（最终二进制上各跑两次）；`tests/s2/cc.py` 35/35、`net.py` 28/28 |
| 依赖语义（D2，T-RO51_128g，HPCC） | 链、扇入（取最晚的依赖）、扇出、释放时刻（`start_s` 晚于依赖时以它为准）、屏障（扇入后放行两条流、无依赖的定时屏障）：9 条依赖流的开始时刻与 max(`start_s`，最晚依赖完成 + 延迟) **逐纳秒相同**；11 条流都能按文件顺序推出的 sport 在 `fct.txt` 中找到 |
| 确定性（D3） | 3000 条流的随机 DAG（70% 的流有 1–3 个依赖）：1 线程、8 线程、8 线程重跑，内容哈希都是 `aeacb203e8e628c9` |
| 与集合通信同时运行、sport 可由文件顺序推出、回绕时跳过（D4） | 2000 条依赖流 + EP 8 的 All-to-All（896 条）都完成，2000 条注入流的 sport 全部符合预测；0→8 注入 65000 条（剩 536 个空闲端口）+ 600 次 All-to-All：集合通信流回绕后跳过注入流的端口，141,800 条流全部完成（修改前同类情形 `incomplete`）；注入 65536 条（端口全满）时，集合通信流需要端口即报 `no free sport` 退出 |
| 输入错误 | 依赖指向后面（或自己）的行、`id` 不等于行号：都报错退出 |

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h）
void start_injected_flows() {
  for (const InjectedFlow &f : injected_flows) {
    /* 检查输入 */
    uint16_t port = portNumber[f.src][f.dst]++;
    injected_keys.insert(std::make_tuple((uint32_t)port, f.src, f.dst));
    RdmaClientHelper clientHelper(...);
    clientHelper.Install(n.Get(f.src)).Start(Seconds(f.start_s));
  }
  ...
}
// qp_finish：注入流只删除接收端 RxQp
// SendFlow：
  uint32_t port = portNumber[src][dst]++;
```

```cpp
// 修复后（entry.h，节选）
void dag_start(uint32_t i) {        // 子流的 LP 上：直接建 QP
  rdma->AddQueuePair(f.src, f.dst, 0, f.size, f.pg, sip, dip, injected_ports[i], f.dport, win, rtt, noop, noop);
}
void dag_dep_done(uint32_t i, uint64_t done_ns) {   // 子流源 GPU 的 LP 上执行
  dag_ready_ns[i] = std::max(dag_ready_ns[i], done_ns);
  if (--dag_pending[i] > 0) return;
  uint64_t start = std::max(start_s_ns, dag_ready_ns[i] + f.delay_ns);
  Simulator::Schedule(NanoSeconds(start - now), is_barrier(f) ? &dag_barrier_fire : &dag_start, i);
}
void dag_barrier_fire(uint32_t i) {  // 屏障完成：通知各子流的 LP
  for (uint32_t c : dag_children[i])
    Simulator::ScheduleWithContext(injected_flows[c].src, Time(0), &dag_dep_done, c, now);
}
void start_injected_flows() {        // 所有流按文件顺序分配 sport；没有依赖的照旧安装 RdmaClient
  ...
}
// qp_finish：注入流完成后
    uint32_t i = injected_keys.at(std::make_tuple((uint32_t)q->sport, sid, did));
    for (uint32_t c : dag_children[i])
      Simulator::ScheduleWithContext(injected_flows[c].src, Time(0), &dag_dep_done, c, now);
// SendFlow：
  uint32_t port = portNumber[src][dst]++;
  for (uint32_t tries = 0; !injected_keys.empty() && injected_keys.count({(uint16_t)port, src, dst}); tries++) {
    if (tries == 65536) { std::cerr << "no free sport ..."; exit(-1); }
    port = portNumber[src][dst]++;
  }
```


---

## FIX-021 新增：训练作业只占拓扑中前 all_gpus 个 GPU（G3）

> 状态：已完成 ｜ 仓库与提交：SimAI `555378b` ｜ 日期：2026-11-30 ｜ 验证：`tests/s3/platform.py l4`、`tests/s3/mixed.py`（M1–M3）；作业占满拓扑时结果不变（`determinism.py --compare`、`platform.py l1 --compare`）

### 1. 标题

前端按拓扑的 GPU 数建 `Sys` 和通信组，负载文件里的 `all_gpus` 不起作用，训练作业总是占满全部 GPU，训推混合（部分 GPU 训练、其余推理）做不到。

### 2. 出错位置

SimAI `astra-sim-alibabacloud/astra-sim/network_frontend/ns3/AstraSimNetwork.cc` `main()`：对全部 `nodes_num` 个节点建 `Sys`，`physical_dims` 传 `{nodes_num}`、`all_gpus` 传 `{gpu_num}`（拓扑的 GPU 数），`num_gpus = nodes_num - nvswitch_num`。

### 3. 出错原因

上游的前端假定负载总是覆盖整个拓扑（`all_gpus` 只在结束时的解析报告中使用），没有“作业只占部分 GPU”的概念。

### 4. 出错后果

功能缺口，不影响已有结果（已有负载的 `all_gpus` 都等于拓扑的 GPU 数）。实测（修改前，S3.2 L4）：`all_gpus: 64` 的负载放在 128 GPU 拓扑上，128 个 GPU 全部运行，DP 组跨 16 台服务器。

### 5. 修改方案

读负载第一行的 `all_gpus` = K。K 等于拓扑 GPU 数（或缺省）时一切照旧；K 小于拓扑 GPU 数时，必须是每台服务器 GPU 数的整数倍，作业占 GPU 0…K−1（前 K/8 台服务器）及这些服务器的 NVSwitch：只为它们建 `Sys`、`physical_dims` 为 K + K/8、通信组按 K 划分、结束判断只看这 K 个 GPU；其余 GPU 只承载 `FLOW_FILE` 的注入流。K 大于拓扑 GPU 数或不是整台服务器时报错。不连续放置（G9）不做，推到 S4。

### 6. 原代码与修复后的代码

```cpp
// 原代码（AstraSimNetwork.cc, main）
  for (int j = 0; j < nodes_num; j++) {
    networks[j] = new ASTRASimNetwork(j ,0);
    systems[j ] = new AstraSim::Sys(networks[j], ..., {nodes_num}, {1}, ..., {gpu_num}, NVswitchs, gpus_per_server);
    systems[j ]->nvswitch_id = node2nvswitch[j];
    systems[j ]->num_gpus = nodes_num - nvswitch_num;
  }
  for (int i = 0; i < nodes_num; i++) {
    systems[i]->workload->fire();
  }
```

```cpp
// 修复后
  int job_gpus = workload_all_gpus(user_param.workload);   // 负载第一行的 all_gpus
  if (job_gpus <= 0 || job_gpus == gpu_num) job_gpus = gpu_num;
  else if (job_gpus > gpu_num || job_gpus % gpus_per_server != 0) { /* 报错退出 */ }
  bool whole = job_gpus == gpu_num;
  int job_servers = job_gpus / gpus_per_server;
  auto in_job = [&](int j) { return whole || j < job_gpus || (j >= gpu_num && j < gpu_num + job_servers); };
  for (int j = 0; j < nodes_num; j++) {
    if (!in_job(j)) continue;
    networks[j] = new ASTRASimNetwork(j ,0);
    systems[j ] = new AstraSim::Sys(networks[j], ..., {whole ? nodes_num : job_gpus + job_servers}, {1}, ...,
                                    {job_gpus}, NVswitchs, gpus_per_server);
    systems[j ]->nvswitch_id = node2nvswitch[j];
    systems[j ]->num_gpus = job_gpus;
  }
  for (int i = 0; i < nodes_num; i++)
    if (in_job(i)) systems[i]->workload->fire();
```

---

## FIX-022 同一通信组的各 rank 以不同顺序执行集合通信，多路径下相互等待而卡死（F10 之一）

> 状态：已修复 ｜ 仓库与提交：SimAI `555378b` ｜ 日期：2026-11-30 ｜ 验证：见第 5 节

### 1. 标题

astra-sim 默认的集合通信调度是 LIFO：新发起的集合通信会插到同一队列中尚未开始的旧集合通信前面。是否插队取决于各 rank 的本地时序，同一通信组的 rank 可能以不同顺序执行几个集合通信，互相等待对方在另一个集合通信里的数据，永远卡住（状态 `incomplete`）。单一路径下各 rank 步调一致，问题不出现；ECMP 使各 rank 的完成时间错开后出现。

### 2. 出错位置

- SimAI `astra-sim/system/Sys.cc`：构造函数 `inp_scheduling_policy = "LIFO"`；`get_priority()` 在 LIFO 下每个新 stream 的优先级递增；`insert_stream()` 把新 stream 插在优先级更低、尚未初始化的 stream 之前；每个维度一个队列、同时只运行一个 stream（`concurrent_streams = 1`）。
- 触发：负载中多个非阻塞的权重梯度集合通信（及阻塞的输入梯度集合通信）在同一维度的队列中排队。

### 3. 出错原因

逐流（逐 stream）确认（2026-11-30，编译副本中临时埋点：在 `StreamBaseline::init()` 记录 rank、stream 编号、优先级、时刻；测完撤回，二进制与库的哈希恢复）：TR-D 2 层在 T-ToR_128g 上，本地序号 4 的 DP 环中 14 个 rank 按 stream 20 → 22 → 23 启动，另 2 个 rank 按 20 → 19 → 22 启动；stream 19 需要整个环参与，其余 rank 却在等这 2 个 rank 在 22/23 中的数据。T-RO51（同 rail、单一路径）上同一负载的启动顺序也被 LIFO 重排（20、19、22、23、21、17），但 16 个 rank 完全一致，所以能完成。真实 NCCL 要求同一通信器上的集合通信在每个 rank 上按发起顺序执行。

最初的推测（接收端按 `tag_id` 匹配、未认领的到达只存一个 `flowTag`）经埋点否定：在接收匹配的 6 个分支（覆盖、部分到达、拆分、无 tag、登记被丢、数据不足）埋点后，卡住的运行中一次都没有触发。

### 4. 出错后果

实测：TR-D、TR-M 在 T-ToR_128g 上 3 种 CC 全部 `incomplete`（TR-D 每 GPU 只发出约 14% 的字节）；T-RO51 上同 rail 的负载能完成。凡是同一通信组有多个集合通信在途、且流走多条等价路径的实验都可能卡死，RC2 的全部多路径实验在其中。不静默。修复前单一路径下完成的运行，执行顺序是 LIFO 重排后的顺序（各 rank 一致），结果合法但不是 NCCL 的顺序。

### 5. 修改方案

ns-3 前端在建好每个 `Sys` 后把调度策略设为 FIFO：每个 rank 按发起顺序执行，所有 rank 的发起顺序相同（同一负载），于是执行顺序也相同。不改 astra-sim 的默认值（SimAI-Analytical 等其他后端不受影响）。

验证（2026-11-30）：TR-D 2 层在 T-ToR_128g 上完成（130,048 条流，与 T-RO51 相同）；`determinism.py --compare`（P0 拓扑三种 CC）、`platform.py l1 --compare`（13 个用例）与修改前相同；其余见 FIX-024 之后的完整回归（`s3-workload.md` 7.4 节）。

### 6. 原代码与修复后的代码

```cpp
// 原代码（AstraSimNetwork.cc, main）：沿用 Sys 构造函数中的 LIFO
    systems[j ]->num_gpus = ...;
```

```cpp
// 修复后
    systems[j ]->num_gpus = job_gpus;
    systems[j ]->scheduling_policy = AstraSim::SchedulingPolicy::FIFO;
```

---

## FIX-023 PFC headroom 未计入包长，NVLink 端口偏小

> 状态：已修复 ｜ 仓库与提交：SimAI `555378b` ｜ 日期：2026-11-30 ｜ 验证：网络端口的 headroom 不变（S1 全部拓扑的交换机端口由第一项决定）；`determinism.py --compare`、S2 `net.py`、`cc.py` 不变

### 1. 标题

交换机和 NVSwitch 端口的 PFC headroom 按 HPCC 的规则取 3 × 速率 × 链路时延，没有计入包长。NVLink（2880 Gbps、25 ns）上为 27 KB，而暂停触发后最坏还会到达 2 × 速率 × 时延 + 约 2 个最大包（暂停帧可能排在反向链路上正在发送的包之后，发送端要发完手上的包）≈ 26.4 KB，余量不足。

### 2. 出错位置

SimAI `network_frontend/ns3/common.h` `SetupNetwork()`，交换机与 NVSwitch 两处 `uint32_t headroom = rate * delay / 8 / 1000000000 * 3;`。

### 3. 出错原因

HPCC 的仿真中包长 1000 B、链路 1 µs，3 × 速率 × 时延远大于包长；本平台包长 4096 B，NVLink 时延 25 ns，包长项不能忽略（S2 4.2 节 P3 曾提出此点，当时只在网卡/交换机端口上验证了不丢包）。

### 4. 出错后果

推导：NVSwitch 端口一旦触发 PFC（FIX-024 之后才会），27 KB 可能不够而丢包。修改前 NVSwitch 不发 PFC（FIX-024），丢包由那个缺陷主导。

### 5. 修改方案

headroom = max(3 × 速率 × 时延，2 × 速率 × 时延 + 4 × (包长 + 包头))。四个包覆盖上面两个包的最坏情况并留出余量。S1 的全部拓扑中网络端口为 400G/200G、1 µs，第一项更大（150,000 / 75,000 B），不变；NVSwitch 端口由 27,000 B 变为约 34,600 B。

### 6. 原代码与修复后的代码

```cpp
// 原代码（common.h, SetupNetwork，交换机与 NVSwitch 各一处）
        uint32_t headroom = rate * delay / 8 / 1000000000 * 3;
```

```cpp
// 修复后
uint32_t pfc_headroom(uint64_t rate_bps, uint64_t delay_ns) {
  uint64_t packet = packet_payload_size + CustomHeader::GetStaticWholeHeaderSize();
  uint64_t hpcc = rate_bps * delay_ns / 8 / 1000000000 * 3;
  uint64_t inflight = rate_bps * delay_ns / 8 / 1000000000 * 2 + 4 * packet;
  return (uint32_t)std::max(hpcc, inflight);
}
...
        uint32_t headroom = pfc_headroom(rate, delay);
```

---

## FIX-024 NVSwitch 不发 PFC，NVLink incast 时丢包、流卡死（F10 之二）

> 状态：已修复 ｜ 仓库与提交：ns-3-alibabacloud-e2e `312a719`（SimAI `555378b`） ｜ 日期：2026-11-30 ｜ 验证：见第 5 节

### 1. 标题

`NVSwitchNode` 做入口记账和准入检查，但从不发 PFC 暂停/恢复。入口超过 PFC 阈值后，后续包进入 headroom，headroom 满即丢包；平台没有重传，丢了包的流永远卡住。真实的 NVLink 是基于信用的无损链路，不丢包。

### 2. 出错位置

ns-3 `simulation/src/point-to-point/model/nvswitch-node.cc` `SendToDev()`（准入后没有 `CheckAndSendPfc`）、`SwitchNotifyDequeue()`（出队后没有 `CheckAndSendResume`）；`nvswitch-node.h` 没有这两个函数。对照 `switch-node.cc` 的同名函数。

### 3. 出错原因

上游 SimAI 加入 NVSwitch 节点时只复制了交换机的准入逻辑，没有复制 PFC 的发送与恢复。

逐流确认（2026-11-30）：FIX-022 之后，T-RO51 上的 `tr-m-nccl`（TP 1、EP 64，跨 rail）仍卡住。埋点显示各 rank 的执行顺序已经一致，卡在 128 GPU 环上的 AllGather（stream 9）；该 AllGather 的 130,048 条流完成 113,466 条，停顿从约 149.7 ms、服务器 13 附近开始。stdout 中有 1202 条 `Drop: queue:4,3: Headroom full`，全部在节点 141（服务器 13 的 NVSwitch）；丢包时该 NVSwitch 入端口 4 的入口字节 3.47 MB、headroom 33.5 KB 已满，`pfc.csv` 中没有任何暂停记录。只加大 headroom（FIX-023）后，同一时刻、同一位置仍丢 1313 个包，确认是 NVSwitch 没有反压。

### 4. 出错后果

实测：`tr-m-nccl` 在 T-RO51_128g 上卡死。凡是 NVLink 上出现足以越过 NVSwitch PFC 阈值的 incast（TP=1 的大规模 All-to-All、跨 rail 环经过 NVSwitch 汇聚）的负载都会丢包卡死；没有越过阈值的运行（此前全部已完成的运行，`dropped` 均为假）不受影响。不静默（`incomplete`，日志有 `Drop`）。

### 5. 修改方案

给 `NVSwitchNode` 加上与 `SwitchNode` 相同的 `CheckAndSendPfc`（入队准入后）和 `CheckAndSendResume`（出队后），使用 NVSwitch 自己的 MMU（阈值按 NVLink 速率，FIX-015）。GPU 的 NVLink 端口是 `QbbNetDevice`，本来就会响应 PFC。不加 ECN（NVLink 没有 ECN）。

验证（2026-11-30 至 12-02）：`tr-m-nccl` 在 T-RO51_128g 上完成（247.0 ms、585,216 条流、无丢包，NVSwitch 发出 7106 次 PFC；修复前卡死）；训练矩阵 18 个运行全部完成、无丢包；`determinism.py --compare` 三种 CC 与参考相同（P0 拓扑上 NVSwitch 未触发 PFC，结果不变）；`platform.py` L1 13 个用例与参考逐字节相同、L2–L6 31/31；S2 `cc.py` 35/35、`net.py` 28/28；`dag.py` 20/20；`infer.py` I1–I4 通过；`mixed.py` 8/8。

### 6. 原代码与修复后的代码

```cpp
// 原代码（nvswitch-node.cc）
			if (m_mmu->CheckIngressAdmission(...) && m_mmu->CheckEgressAdmission(...)){
				m_mmu->UpdateIngressAdmission(inDev, qIndex, p->GetSize());
				m_mmu->UpdateEgressAdmission(idx, qIndex, p->GetSize());
			}else{
				return; // Drop
			}
		}
		m_devices[idx]->SwitchSend(qIndex, p, ch);
...
void NVSwitchNode::SwitchNotifyDequeue(uint32_t ifIndex, uint32_t qIndex, Ptr<Packet> p){
	...
		m_mmu->RemoveFromIngressAdmission(inDev, qIndex, p->GetSize());
		m_mmu->RemoveFromEgressAdmission(ifIndex, qIndex, p->GetSize());
	}
```

```cpp
// 修复后
			}else{
				return; // Drop
			}
			CheckAndSendPfc(inDev, qIndex);
		}
		m_devices[idx]->SwitchSend(qIndex, p, ch);
...
		m_mmu->RemoveFromEgressAdmission(ifIndex, qIndex, p->GetSize());
		CheckAndSendResume(inDev, qIndex);
	}
...
void NVSwitchNode::CheckAndSendPfc(uint32_t inDev, uint32_t qIndex){
	Ptr<QbbNetDevice> device = DynamicCast<QbbNetDevice>(m_devices[inDev]);
	if (m_mmu->CheckShouldPause(inDev, qIndex)){
		device->SendPfc(qIndex, 0);
		m_mmu->SetPause(inDev, qIndex);
	}
}
void NVSwitchNode::CheckAndSendResume(uint32_t inDev, uint32_t qIndex){ /* 同 SwitchNode */ }
```

## FIX-025 集合通信每步新建 QP、同一连接上的多步并发发送，“发送完成”在第一个包发出时就报告（F11 / G4）

> 状态：已修复 ｜ 仓库与提交：ns-3 `3b53891`、SimAI `4a767c2` ｜ 日期：2026-12-10 ｜ 验证：见第 5 节；设计与测试见 `docs/s4-baselines.md`

### 1. 标题

前端为集合通信的每条流（环的每一步、每个 chunk）新建一个 QP 和新的 sport，同一对 GPU、同一通道上收到几步数据就同时开几个 QP 发出去；“发送完成”在流的第一个数据包发出时就报告。真实 NCCL 每个通道对每个对端只有一个连接（QP 与 sport 固定），消息在连接上按提交顺序发送。

### 2. 出错位置

1. SimAI `astra-sim/network_frontend/ns3/entry.h` `SendFlow()`：每条流 `portNumber[src][dst]++` 取新 sport、装一个新的 `RdmaClient`（新 QP）。
2. SimAI `astra-sim/system/collective/NcclFlowModel.cc` `PacketReceived` 分支：收到上一步后对下一步直接 `insert_packets`，不检查 `pQps->peer_qps`（按连接串行的忙标志只在集合通信开始时用于同一通道的后续 chunk）。
3. ns-3 `qbb-net-device.cc` `TransmitStart()` / `SwitchAsHostTransmitStart()`：对 `60 < 包长 < 9000` 的包调用发送回调；`rdma-hw.cc` `SendPacketComplete()` 对每个这样的包都报告发送完成；前端 `send_finish()` 在一条流第一次收到回调时就通知 astra-sim（`is_sending_finished`）。

### 3. 出错原因

上游的“发送完成”依赖 9000 字节的包长：只有一条流最后那个不满的包小于 9000（流长恰为 9000 的整数倍时永远不报告）。S2 按 RoCE MTU 把 `PACKET_PAYLOAD_SIZE` 改为 4096（`docs/s2-network.md`）后，每个数据包都小于 9000，第一个包发出就报告发送完成，`peer_qps` 的串行也随之失效。加上第 2 点，环上某个 rank 只要先收到了几步，就同时向下一个 rank 开几个 QP，各 QP 在网卡上轮转、平分带宽。单一路径上各 rank 步调一致，几乎不出现；多路径上各边速度不同，就扎堆。

### 4. 出错后果

实测（2026-12-10，DCQCN，单个 DP ReduceScatter 352 MB，16 个 rank，SEED 1）：T-ToR_128g 上同一对 GPU 的相邻两步流有 1118/1792 次时间重叠（后一步最早在前一步开始后 40 ns 开始），窗口 36.98 ms，是 T-RO51_128g（7.21 ms，0 次重叠）的 5.13 倍；ECMP 冲突本身只解释约 3 倍（F11，`docs/s3-workload.md` 7.4 节）。T-ToR 训练矩阵（TR-D 4.05–5.70 倍估算）因此偏慢。另：每步换一个 sport，同一连接的各步走不同路径，“冲突逐轮重复”无法复现，RC2（发送端选 sport）无从谈起。单一路径（T-RO51 同 rail）的结果基本不受影响（见第 5 节）。注入流不受影响。

### 5. 修改方案

- **连接**（SimAI）：`Sys.cc` 把集合通信的通信器（`comm_ps`：TP/DP/EP/DP_EP…）传给 NcclFlowModel，写入新字段 `ncclFlowTag.comm`。前端按（源、目的、通信器、通道、NVLS）建立连接，第一次使用时从 `portNumber` 取 sport（跳过注入流的端口，同 FIX-020），之后不变。每条流在 `send_lat` 之后由 `conn_post` 提交到连接的 QP（`RdmaHw::PostMessage`），不再装 `RdmaClient`。前端按（sport、源、目的）记录已提交、未发送完 / 未确认的消息的 flowTag 队列（替代 `sender_src_port_map`）。
- **按序**（ns-3）：`RdmaQueuePair` 增加消息队列。`PostMessage` 在该 QP 还有未确认数据时把消息追加到它的字节流末尾（sport、CC 状态、序号、接收端 QP 都延续）；否则照旧新建 QP（同一个 sport，从线速开始，与原来每条流的行为相同）。包不跨消息（每条消息单独分段，最后一个包可以不满），与 RDMA 的 WQE 一致。
- **完成**（ns-3 + SimAI）：每条消息最后一个包发出时报告发送完成（`SendPacketComplete` 只看 UDP 数据包，按 `seq + MTU >= 消息末尾` 判定；去掉 9000 字节的条件）；ACK 越过消息末尾时报告该消息完成（`MsgComplete`；最后一条照旧走 `QpComplete`，删除 QP）。`fct.txt` 每条消息一行：大小为消息大小，开始时刻为提交时刻（对追加的消息，含在 QP 上排队的时间）。接收端 QP 只在整个 QP 结束时删除（`receiver_qp_finish` 的 `qp_done`）。
- `SendPacketComplete` 的序号由 32 位改为 64 位。注入流（FLOW_FILE）不经过 `PostMessage`，行为不变。

验证：见 `docs/s4-baselines.md` 第 5 节（`tests/s4/conn.py` K1–K4 等）。

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h SendFlow，节选）
  uint32_t port = portNumber[src][dst]++;
  ...
  sender_src_port_map[make_pair(port, make_pair(src, dst))] = request->flowTag;
  ...
  RdmaClientHelper clientHelper(pg, serverAddress[src], serverAddress[dst], port, dport, real_PacketCount, ...);
  ApplicationContainer appCon = clientHelper.Install(n.Get(src));
  appCon.Start(NanoSeconds(send_lat));

// 原代码（qbb-net-device.cc，两处）
				if(p->GetSize()<9000&&p->GetSize()>60){	//增加判断当前packet是否是ack报文的逻辑。
// 原代码（rdma-hw.cc SendPacketComplete）
	uint32_t seq = ch.udp.seq;
	Ptr<RdmaQueuePair> qp = GetQp(ch.dip, port, qIndex);
	if (qp == NULL) return 0;
	...
	SendComplete(qp);
```

```cpp
// 修复后（entry.h SendFlow，节选）
  std::vector<uint16_t> &c = conn_ports[std::make_tuple(src, dst, request->flowTag.comm, request->flowTag.channel_id,
                                                        (int)request->flowTag.nvls_on)];
  while (c.size() < _QPS_PER_CONNECTION_)
    c.push_back(alloc_port(src, dst));
  ...
  Simulator::ScheduleWithContext(src, NanoSeconds(send_lat), &conn_post, src, dst, real_PacketCount, port, nvls_on,
                                 request->flowTag);
// conn_post: conn_unsent / conn_unacked[(sport, (src, dst))].push_back(tag); rdma->m_rdma->PostMessage(...)

// 修复后（rdma-hw.cc）
void RdmaHw::PostMessage(...){
	Ptr<RdmaQueuePair> qp = GetQp(dip.Get(), sport, pg);
	if (qp == NULL){ AddQueuePair(src, dest, 0, size, pg, sip, dip, sport, dport, win, baseRtt, notifyFinish, ...); return; }
	qp->m_size += size;
	qp->m_msgs.push_back({qp->m_size, size, Simulator::Now(), notifyFinish});
	m_nic[GetNicIdxOfQp(qp)].dev->TriggerTransmit();
}
// SendPacketComplete: if (ch.l3Prot != 0x11) return 0; ... the front unsent message m:
	if (seq < m.end - m.size || seq + m_mtu < m.end) return 0;
	qp->m_msgsSent++; qp->m_cbMsgSize = m.size; qp->m_cbMsgStart = m.start; SendComplete(qp);
// ReceiveAck:
		while (qp->m_msgs.size() > 1 && qp->snd_una >= qp->m_msgs.front().end)
			MsgComplete(qp);
		if (qp->IsFinished()) QpComplete(qp);
// GetNxtPacket:
	uint64_t payload_size = qp->MsgEnd(qp->snd_nxt) - qp->snd_nxt;
// qbb-net-device.cc（两处）
				if(p->GetSize()>60){	// FIX-025: every data packet; RdmaHw::SendPacketComplete picks each message's last one
```

## FIX-026 `Sys::boostedTick()` 读 `all_generators` 与其他线程删除已完成的 rank 竞争

> 状态：已修复 ｜ 仓库与提交：SimAI `4a767c2` ｜ 日期：2026-12-10 ｜ 验证：结果不变（`determinism.py --compare`、`tests/s4/conn.py` K1）

### 1. 标题

`boostedTick()`（astra-sim 取当前时间）先读 `all_generators[0]`，为空时再找第一个非空的 `Sys`，然后解引用它的 `NI`。多线程（MTP）下，另一个 LP 的线程可能正好在删除这个 `Sys`（该 rank 的负载已结束，`Sys::~Sys` 先把 `all_generators[id]` 置空再释放），检查与使用之间没有锁。

### 2. 出错位置

SimAI `astra-sim/system/Sys.cc` `Sys::boostedTick()`；`Sys::~Sys()`（`all_generators[id + npu_offset] = nullptr` 及其后的释放）。

### 3. 出错原因

读代码发现的检查-使用竞争（TOCTOU）。各 rank 的 `NI->sim_get_time()` 在 ns-3 前端都返回 `Simulator::Now()`，与取哪个 `Sys` 无关；只是借 `Sys` 拿一个 `NI`。

### 4. 出错后果

推导：有 rank 已结束、其他 rank 还在运行时，偶发的释放后使用（段错误或读到错误时间）。实测：2026-12-10 `platform.py` L2 的 `ar_tp8` 出现一次段错误（rank 0 已打印结束报告，最后 176 条流的 `fct.txt` 行未写出，`meta.csv` 为空），之后同一负载在新旧二进制上各 12 次、高负载 gdb 下 24 次都没有复现，**不能确认这次段错误就是此竞争所致**；随后发现的 FIX-027（不加锁地往共享 map 插入）能同时解释段错误和卡住，可能性更大。崩溃的运行状态为非 `finished`，运行器和测试会判失败，不会静默。

### 5. 修改方案

`Sys` 构造时（仿真开始前、逐个构造，无并发）把第一个 `NI` 记为 `Sys::clock_NI`（网络对象在 `main` 中创建、从不删除），`boostedTick()` 用它取时间；原逻辑保留为 `clock_NI` 为空时的后备。时间值与原来相同，结果不变（`determinism.py --compare` 三种 CC 与 FIX-025 后的参考相同，K1 5/5 相同）。

### 6. 原代码与修复后的代码

```cpp
// 原代码
Tick Sys::boostedTick() {
  Sys* ts = all_generators[0];
  if (ts == nullptr) { /* 找第一个非空的 */ }
  timespec_t tmp = ts->NI->sim_get_time();
  Tick tick = tmp.time_val / CLOCK_PERIOD;
  return tick + offset;
}
```

```cpp
// 修复后
AstraNetworkAPI* Sys::clock_NI = nullptr;          // Sys.hh: static AstraNetworkAPI* clock_NI;
Sys::Sys(...) { ... this->NI = NI; if (clock_NI == nullptr) clock_NI = NI; ... }
Tick Sys::boostedTick() {
  if (clock_NI != nullptr) {
    Tick tick = clock_NI->sim_get_time().time_val / CLOCK_PERIOD;
    return tick + offset;
  }
  Sys* ts = all_generators[0];  // 原逻辑，作后备
  ...
}
```

## FIX-027 `SendFlow` 末尾的日志在临界区外对共享 `std::map` 用 `operator[]`（插入），与其他线程的修改竞争

> 状态：已修复 ｜ 仓库与提交：SimAI `4a767c2` ｜ 日期：2026-12-10 ｜ 验证：结果不变（`determinism.py --compare`、`tests/s4/conn.py` K1）

### 1. 标题

`SendFlow()` 每发一条流，都在临界区之外执行一条调试日志，其参数 `waiting_to_notify_receiver[(tag_id, src, dst)]` 用 `operator[]` 读一个全局 `std::map`；键不存在时会插入新节点。其他 LP 的线程同时在临界区内对同一个 map 插入、删除。

### 2. 出错位置

SimAI `astra-sim/network_frontend/ns3/entry.h` `SendFlow()` 最后一行（修复前 HEAD 第 348 行）：

`NcclLog->writeLog(NcclLogLevel::DEBUG, "waiting_to_notify_receiver ...", ..., waiting_to_notify_receiver[std::make_pair(request->flowTag.tag_id, std::make_pair(src, dst))]);`

### 3. 出错原因

上游代码。日志级别为 DEBUG、实际不输出，但参数照样求值。键用的是 `tag_id`（不是记账用的 `current_flow_id`），所以多数时候键不存在，每次都插入一个值为 0 的无用节点；这一插入不加锁，与 `qp_finish` / `SendFlow` 在临界区内的插入、删除构成数据竞争。`std::map`（红黑树）被并发修改后可能指针错乱，表现为段错误或在树中死循环。

### 4. 出错后果

推导：多线程时偶发段错误或卡死。实测：2026-12-10 `platform.py` L2 出现 2 次段错误（`ar_tp8`、`ag_tp8`，都在仿真中途或 rank 陆续结束时）和 1 次卡死（`ar_dp_tp1`，20 分钟无输出）；同一配置是确定的，卡死不可能来自仿真逻辑。专门复现（同负载 132 次，含高负载、gdb、SIGSEGV 栈打印）没有再出现，**不能逐次确认就是这里**，但这是前端里唯一一处在临界区外修改共享容器的代码（已逐一检查 `entry.h`、`AstraSimNetwork.cc` 的全局容器访问）。无用节点在逻辑上不影响记账（`is_receive_finished` 只对 `current_flow_id` 的键计数），所以去掉后结果不变。出错的运行都不静默（非 `finished`）。

### 5. 修改方案

日志移进前面的临界区，打印本次递增后的计数（`++waiting_to_notify_receiver[(current_flow_id, src, dst)]` 的返回值），不再读 `tag_id` 的键。验证：`determinism.py --compare` 三种 CC、1/8 线程与参考相同；K1 5/5 相同。

### 6. 原代码与修复后的代码

```cpp
// 原代码
    waiting_to_notify_receiver[std::make_pair(request->flowTag.current_flow_id,std::make_pair(src,dst))]++;
    cs.ExitSection();
  }
  NcclLog->writeLog(NcclLogLevel::DEBUG,"waiting_to_notify_receiver  current_flow_id  %d src  %d dst  %d count  %d",request->flowTag.current_flow_id,src,dst,waiting_to_notify_receiver[std::make_pair(request->flowTag.tag_id,std::make_pair(src,dst))]);
```

```cpp
// 修复后
    int waiting = ++waiting_to_notify_receiver[std::make_pair(request->flowTag.current_flow_id,std::make_pair(src,dst))];
    cs.ExitSection();
    NcclLog->writeLog(NcclLogLevel::DEBUG,"waiting_to_notify_receiver  current_flow_id  %d src  %d dst  %d count  %d",request->flowTag.current_flow_id,src,dst,waiting);
  }
```

## FIX-028 新增：RC2 基线——每连接多个 QP（`QPS_PER_CONNECTION`、`QP_SPLIT`）、理想 sport 分配（`SPORT_PLAN_FILE`、`CONN_OUTPUT_FILE`）

> 状态：已完成 ｜ 仓库与提交：ns-3 `3b53891`、SimAI `4a767c2`、根仓库 `ab6aa68` ｜ 日期：2026-12-10 ｜ 验证：`tests/s4/rc2.py`；默认设置下结果不变（`determinism.py --compare`、K1）

### 1. 标题

在 FIX-025 的持久连接上加 RC2 的两个基线（`docs/s4-baselines.md` 第 6 节）：静态多 QP（QP 扩展）与理想 sport 分配（参考上界）。

### 2. 出错位置

不是错误，是新功能。原来的 `_QPS_PER_CONNECTION_` 是编译期宏（值 1），不能在实验中切换；也没有办法按路径选 sport。

### 3. 出错原因

—

### 4. 出错后果

—（不加则 RC2 只有普通 ECMP 一个基线，没有 QP 扩展和上界可比。）

### 5. 修改方案

- 配置键（`common.h`）：`QPS_PER_CONNECTION`（1–256，默认 1）、`QP_SPLIT`（1：每条消息平分到各 QP，每份至少 1 字节，与原宏的切分相同；0：整条消息轮流放到各 QP）、`SPORT_PLAN_FILE`、`CONN_OUTPUT_FILE`。
- 前端（`entry.h`）：连接改为结构体（各 QP 的 sport 与累计字节、轮转计数）；`write_connections()` 在正常结束时写出每个连接每个 QP 的 `src dst comm channel nvls qp sport bytes`；`plan_sports()` 在仿真开始前读计划文件，按字节从大到小给每个跨服务器的 QP 在 32768 起 256 个空闲 sport 中选一个，使路径上加入后负载最大的链路最小（并列时取路径总负载小、sport 小的）；路径由 `conn_path()` 按网卡选口与各交换机的 ECMP 逐跳推出。计数器分配的 sport 跳过计划用过的 sport。
- ns-3：两个只读查询，计算与转发时相同——`SwitchNode::EcmpEgress(sip, dip, sport, dport)`（同 `GetOutDev` 的 UDP 情形）、`RdmaHw::NicIdxFor(...)`（同 `GetNicIdxOfQp`）。不改变转发。
- 运行器：`CONN_OUTPUT_FILE` 固定为 `raw/monitor/conn.txt`；spec / case 的新键 `sport_plan`（计划文件，链接为 `raw/sport_plan.txt`、哈希记入 manifest，同一批次中变了会拒绝追加；`SPORT_PLAN_FILE` 不能写在 `conf` 里）。

验证：见 `docs/s4-baselines.md` 第 6 节。

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h）
#define _QPS_PER_CONNECTION_  1
  uint64_t PacketCount=((maxPacketCount+_QPS_PER_CONNECTION_-1)/_QPS_PER_CONNECTION_);
  for(int index = 0 ;index<_QPS_PER_CONNECTION_;index++){ ... }
```

```cpp
// 修复后（entry.h，节选）
    Conn &c = conns[key];
    while (c.ports.size() < qps_per_conn) {
      auto it = sport_plan.find(std::tuple_cat(key, std::make_tuple((int)c.ports.size())));
      c.ports.push_back(it != sport_plan.end() ? it->second : alloc_port(src, dst));
      c.bytes.push_back(0);
    }
    if (qp_split) { /* K 份，每份 ceil(size/K)，至少 1 字节 */ }
    else { uint32_t k = c.next++ % qps_per_conn; parts.push_back({c.ports[k], size}); }
// switch-node.cc
int SwitchNode::EcmpEgress(uint32_t sip, uint32_t dip, uint16_t sport, uint16_t dport){
	auto entry = m_rtTable.find(dip);
	if (entry == m_rtTable.end()) return -1;
	... buf.u32[2] = sport | ((uint32_t)dport << 16);
	return nexthops[EcmpHash(buf.u8, 12, m_ecmpSeed) % nexthops.size()];
}
```

## FIX-029 新增：优先级通道（G5）——网卡与交换机严格优先级（`PRIORITY_SCHED`）、集合通信的 pg（`COLL_PG`）

> 状态：已完成 ｜ 仓库与提交：ns-3 `3b53891`、SimAI `4a767c2`、根仓库 `ab6aa68` ｜ 日期：2026-12-10 ｜ 验证：`tests/s4/prio.py` 12/12；默认设置下结果不变（`determinism.py --compare`、K1）

### 1. 标题

RC3 需要多优先级：pg 来自流属性，网卡按优先级调度。原来集合通信的 pg 写死为 3；网卡在所有 QP 之间轮转、不看 pg；交换机数据队列 1–7 也只轮转（待处理问题“数据流的 PG 写死为 3”）。

### 2. 出错位置

SimAI `entry.h`（集合通信 pg = 3）；ns-3 `qbb-net-device.cc` `RdmaEgressQueue::GetNextQindex()`、`broadcom-egress-queue.cc` `BEgressQueue::DoDequeueRR()`。

### 3. 出错原因

上游只做了单一优先级的数据流。

### 4. 出错后果

“静态双优先级”等 RC3 基线做不了；注入流虽能写 pg（FIX-014），但网卡不按 pg 调度，交换机各队列平分。

### 5. 修改方案

- `PRIORITY_SCHED`（默认 0）：为 1 时 `RdmaEgressQueue::s_strictPriority`、`BEgressQueue::s_strictPriority` 置位——网卡在可发送（未暂停、有数据、未受窗口限制、到了可发时刻）的 QP 中选 pg 最小者，按原轮转顺序取第一个；交换机在队列 1–7 中选最小的非空、未暂停队列（队列 0 仍最先）。为 0 时代码路径与原来相同。
- `COLL_PG`（1–7，默认 3）：集合通信流的 pg（`conn_post`、理想 sport 分配的选口）。
- `infer_flows.py --pg kind=pg,...`：推理负载按类别（`kv`、`dispatch`、`combine`）写 pg，默认全为 3（输出与原来相同）。

验证：DCQCN、TIMELY 下严格优先级使高优先级流按独立完成时间完成（网卡、交换机两处，减速比 1.99/2.39/3.06 → 1.00）；`COLL_PG 2` 的集合通信只进队列 2。HPCC 的两个现象见 `docs/s4-baselines.md` 第 7 节（INT 记录端口总队列，优先级反转；网卡限速不补回等待时间）。默认设置：`determinism.py --compare` 相同，K1 5/5 相同。

### 6. 原代码与修复后的代码

```cpp
// 原代码（qbb-net-device.cc GetNextQindex）
			if (!paused[qp->m_pg] && qp->GetBytesLeft() > 0 && !qp->IsWinBound()){
				if (m_qpGrp->Get(idx)->m_nextAvail.GetTimeStep() > Simulator::Now().GetTimeStep()) //not available now
					continue;
				res = idx;
				break;
// 原代码（broadcom-egress-queue.cc DoDequeueRR）
			if (!found)
			{
				for (qIndex = 1; qIndex <= qCnt; qIndex++) { /* round robin */ }
```

```cpp
// 修复后
				if (s_strictPriority){ // FIX-029: keep the first QP (in RR order) of the smallest pg
					if (res < 0 || qp->m_pg < m_qpGrp->Get(res)->m_pg)
						res = idx;
					continue;
				}
				res = idx;
				break;
// broadcom-egress-queue.cc
			if (!found && s_strictPriority) // FIX-029
			{
				for (qIndex = 1; qIndex < qCnt; qIndex++)
					if (!paused[qIndex] && m_queues[qIndex]->GetNPackets() > 0) { found = true; break; }
			}
			else if (!found) { /* round robin，同原来 */ }
```

## FIX-030 新增：RC3 框架层基线——ByteScheduler 式发送调度（`FW_SCHED 1`）、Sincronia 式 coflow 排序（`FW_SCHED 2`）

> 状态：已完成 ｜ 仓库与提交：SimAI `4a767c2`、根仓库 `ab6aa68` ｜ 日期：2026-12-10 ｜ 验证：`tests/s4/fw.py` 11/11；默认设置下结果不变

### 1. 标题

RC3 的两个框架层基线（`docs/s4-baselines.md` 第 9 节）。

### 2. 出错位置

不是错误，是新功能（前端 `entry.h`：注入流的开始、`SendFlow`、`qp_finish`；`common.h` 配置键）。

### 3. 出错原因

—

### 4. 出错后果

—（不加则 RC3 只有网卡轮转与静态双优先级两个基线。）

### 5. 修改方案

- 配置：`FW_SCHED`（0 默认不变；1 ByteScheduler 式；2 Sincronia 式）、`FW_CHUNK_BYTES`、`FW_CREDIT_BYTES`、`COFLOW_FILE`、`FW_TICK_NS`、`SINC_LOG_FILE`。
- `FW_SCHED 1`：每个 GPU 一个门（`FwGate`，状态只在该 GPU 的 LP 上读写）。注入流就绪（`fw_ready`，替代 RdmaClient / `dag_start`）、集合通信消息在 `send_lat` 之后（`fw_coll`，替代 `conn_post`）进门；`fw_release` 按（类别优先级，就绪序号）放行，注入流切块提交到流自己的 QP（`PostMessage`，网络 pg 3），集合通信整条走 `conn_post`（网络 pg 3）；完成时扣回信用，并在新的零延迟事件中继续放行（完成回调在 `QpComplete` 之内，QP 尚未删除）。注入流的块全部确认后才算流完成（DAG 子流、`injected_left`），`fct.txt` 写一行整条流。
- `FW_SCHED 2`：`sinc_tick` 是公共 LP 上的周期事件；就绪的流先进 `sinc_pending`（加锁），每个 tick 按流号排序后激活其 coflow、在有新就绪或有 coflow 结束时用 BSSI 重新排序，并以名次对应的 pg 在源 GPU 的 LP 上整条提交（`sinc_post`）；流完成时从其 coflow 的端口需求中扣除（`sinc_done`）。要求 `PRIORITY_SCHED 1`。
- `infer_flows.py` 另写 `coflows.txt`（流号 → coflow）。

### 6. 原代码与修复后的代码

```cpp
// 原代码（entry.h）
void dag_start(uint32_t i) { ... rdma->AddQueuePair(...); }
    Simulator::ScheduleWithContext(src, NanoSeconds(send_lat), &conn_post, ...);
```

```cpp
// 修复后（节选）
void dag_start(uint32_t i) {
  if (fw_sched) { fw_ready(i); return; }
  ...
}
    Simulator::ScheduleWithContext(src, NanoSeconds(send_lat), fw_sched == 1 ? &fw_coll : &conn_post, ...);
void fw_release(int src) {
  FwGate &g = fw_gates[src];
  while (g.inflight < fw_credit && !g.q.empty()) { /* 最高类别、最早就绪者：整条消息或一块 */ }
}
// qp_finish（集合通信）与 fw_flow_acked（注入流的块）:
    fw_gates[src].inflight -= bytes;
    Simulator::Schedule(Time(0), &fw_release, (int)src);
```

## FIX-031 网卡限速不补回被其他 QP 的包耽误的时间：改为令牌桶式（突发一个包），旧方式留作 `NIC_TOKEN_BUCKET 0`

> 状态：已修复 ｜ 仓库与提交：ns-3 `2d84199`、SimAI `d855c03`、根仓库 `037b9bb` ｜ 日期：2026-12-11 ｜ 验证：见第 5 节末尾

### 1. 标题

网卡给 QP 限速时，下一个包的可发时刻 = 本包**实际**开始时刻 + 间隔（HPCC 原版仿真器的语义）。QP 因网卡在发别的 QP 的包而晚发时，这段等待不补回，QP 实得速率低于 CC 给的速率。真实网卡的限速器是令牌桶，等待期间的令牌会攒下（用户 2026-12-11 决定改为令牌桶式并设为默认）。

### 2. 出错位置

ns-3 `rdma-hw.cc` `RdmaHw::UpdateNextAvail()`；SimAI `common.h`（配置键）。

### 3. 出错原因

HPCC 原版仿真器只按“上一个包实际开始 + 间隔”计时，相当于桶深为 0 的令牌桶：一个包晚发了 d，后面所有包都顺延 d。一个网卡上只有一个限速 QP 时没有影响；多个 QP 共用网卡、其中有 QP 的速率略低于线速（HPCC 稳态约 0.95 线速）时，间隔里的空隙会被其他 QP 的包占用，限速 QP 每次都要等这个包发完。

### 4. 出错后果

实测（`tests/s4/prio.py` P1，HPCC，`PRIORITY_SCHED 1`）：高优先级 QP 的 CC 速率约 393 Gbps 时实得约 293 Gbps，减速比 1.34（独立运行 1.06）。轮转时改变多个 QP 之间的分配；严格优先级下削弱高优先级。DCQCN、TIMELY 无拥塞时以线速发送，不受影响；拥塞时被限速的 QP 同样受影响。这是网卡模型的问题，不是 CC 算法的一部分（规则 7 不涉及）。

### 5. 修改方案

- 令牌桶的桶深为一个包。记 X 为 QP 下一个包的最早开始时刻（原有的 `m_nextAvail` + `m_txRemFs`，精确到飞秒），发一个包（实际开始 s，间隔 g = 包长 / CC 速率）后：
  - 原来（`NIC_TOKEN_BUCKET 0`）：`X = s + g`；
  - 现在（默认 `NIC_TOKEN_BUCKET 1`）：`X = max(X_旧 + g, s)`。包按时发出（s = X_旧）时与原来相同；晚发了 d ≤ g 时，后面的包仍按原节奏（等待全部补回）；晚发超过 g（如 QP 空闲后再发）时最多补回一个间隔，即最多突发一个包。长期速率不变。
- 速率改变（`ChangeRate`）不动：仍按 HPCC 原版的语义（把上一个包的间隔改按新速率计算）。第一版同时把它改成“保留令牌、按新旧速率之比缩放剩余等待”，在每个 ACK 都改速率的 TIMELY/HPCC 上改变了实际发送速率（单 QP 的 Incast：DCQCN 8 打 1 +6.8%、TIMELY 15 打 1 +5.9%，5 个 SEED 一致；TIMELY 2 打 1 的 CC 平均速率相同、实际吞吐 127.4 → 124.2 G），这超出了“补回等待”的范围、改变了基线的反应，已撤回。
- 配置键 `NIC_TOKEN_BUCKET`（默认 1）；0 时代码路径与原来相同，结果逐字节相同。
- `tests/regress/determinism.py` 加 `--set KEY=VALUE`；`tests/simlib.py` 支持环境变量 `SIMAI_SIM`（用另一个二进制跑同一测试，旧版本二进制用设置了 `LD_LIBRARY_PATH` 的包装脚本）。

验证（2026-12-11，`build.sh` 完整编译的二进制）：

| 测试 | 结果 |
| --- | --- |
| `determinism.py --compare`（修改前的参考）`--set NIC_TOKEN_BUCKET=0` | 三种 CC、1/8 线程与参考逐字节相同 |
| 同上，默认（令牌桶） | DCQCN、TIMELY 相同（P0 上以线速发送）；HPCC 结束时刻 2,038,906 → 2,045,776 ns（+0.33%），1/8 线程相同；已存新参考 |
| `platform.py l1 --compare`，`SIMAI_SET=NIC_TOKEN_BUCKET=0` | 48/48，与修改前逐字节相同；默认下 38/48：变的 10 个都是一个网卡上多个 QP 的用例（All-to-All、DP_EP 组），其余检查（字节、流数）全部通过；已存新参考 |
| `conn.py` K1，`SIMAI_SET=NIC_TOKEN_BUCKET=0` | 5/5 与参考相同；默认下 incast15（三种 CC，有 PFC 暂停）与 perm_tor_hpcc（网卡同时发 ACK）变，K2–K4 通过；已存新参考 |
| `prio.py` P1（HPCC，严格优先级） | pg 1 流减速比 1.34 → **1.07**（= HPCC 单流自身的 1.064）：等待补回，问题解决 |
| 单 QP Incast，5 个 SEED，旧/新二进制（T-RO51，2/8/15 打 1） | 7/9 组相同或差 < 0.1%；DCQCN 15 打 1 −0.9%、TIMELY 8 打 1 −0.4%（这两组有 PFC 暂停：发送端被暂停后补回） |
| `rc2.py` Q1（4 QP/连接，DCQCN，T-ToR） | SEED 1/3：1.92 → 1.94、1.91 → 1.96；SEED 2：1.42 → **1.64**。同一放置（最忙上行口 1.28 个连接）下 CNP 5059 → 6888、无 PFC、平均每流吞吐相同（94.3 / 94.0 G）。原因：原模型里被 DCQCN 降速的 QP（正是走拥塞上行口的）还要额外损失等在同网卡其他 QP 之后的时间，相当于对拥塞 QP 多了一层退避；令牌桶下 QP 按 CC 速率发，ECN 标记多、DCQCN 恢复慢，尾部变长。判据上界原为 1.25 × 负载（按旧模型定），改为负载 / 0.66（S2 C3 实测 DCQCN 共用瓶颈出口的利用率 0.66–0.80）；修改后 22/22 |
| S2 `cc.py`、`net.py`、`hpcc_int_sync.py` | 35/35、28/28、3/3（C2/C3 的数值变化 ≤ 几个百分点，单 QP 时来自 PFC 暂停后的补回） |
| `platform.py` L2–L6、`fw.py`、`place.py`、`models_check.py`、`dag.py`、`infer.py`、`mixed.py` | 31/31、11/11、8/8、9/9、20/20、16/16、8/8 |
| `test_runner.py` | 153/153（含新增 `coflow_file` 4 项） |
| 训练矩阵（`train.py run`，18 个运行） | 见 `docs/s5-matrix.md` 第 8 节：单一路径不变；多路径/多 QP 的窗口变化 ≤ 3% |

**第一版（已撤回）的教训**：第一版同时改了 `ChangeRate`（保留令牌），在单 QP、无排队等待的 Incast 上也改变了结果（DCQCN 8 打 1 +6.8%，5 个 SEED 一致），说明改动超出了“补回等待”的范围；用旧/新二进制的多 SEED 对照查出后撤回。

### 6. 原代码与修复后的代码

```cpp
// 原代码（rdma-hw.cc UpdateNextAvail）
	int64_t end = qp->m_txStartFs + interframeGap.GetNanoSeconds() * 1000000 + (int64_t)gap;
	qp->m_txRemFs = end % 1000000;
	qp->m_nextAvail = NanoSeconds(end / 1000000);
```

```cpp
// 修复后
	int64_t step = interframeGap.GetNanoSeconds() * 1000000 + (int64_t)gap;
	int64_t end;
	if (s_tokenBucket){
		int64_t sched = qp->m_nextAvail.GetNanoSeconds() * 1000000 + qp->m_txRemFs;
		end = std::max(sched + step, qp->m_txStartFs);
	}else
		end = qp->m_txStartFs + step;
	qp->m_txRemFs = end % 1000000;
	qp->m_nextAvail = NanoSeconds(end / 1000000);
// rdma-hw.h
	static bool s_tokenBucket;        // rdma-hw.cc: bool RdmaHw::s_tokenBucket = true;
```

```cpp
// SimAI common.h
uint32_t nic_token_bucket = 1;          // 键 NIC_TOKEN_BUCKET，0 或 1
  RdmaHw::s_tokenBucket = nic_token_bucket;  // FIX-031
```

---

## FIX-032 `GLOBAL_T` 读入后被强制改为 1，配置为 0 时静默失效

> 状态：已修复 ｜ 仓库与提交：SimAI `8d4d801`（根仓库指针随本条登记一起提交） ｜ 日期：2026-12-17 ｜ 发现：RC1 Pronoia 推敲（`SimAI-Pronoia/Pronoia/reports/2026-12-17-stage4.md`）｜ 验证：见第 5 节

### 1. 标题

`ReadConf` 读入 `GLOBAL_T` 后立即执行 `global_t = 1`，配置写 0 也不起作用：所有 QP 的基线 RTT 都是全网最大 RTT（`maxRtt`），窗口都是 `maxBdp`。没有任何提示。

### 2. 出错位置

SimAI `astra-sim-alibabacloud/astra-sim/network_frontend/ns3/common.h` `ReadConf()` 的 `GLOBAL_T` 分支（上游导入提交 1854d899 即如此）；`global_t` 在 `entry.h` 的 5 处建 QP 时选择 `maxRtt`/`pairRtt`、`maxBdp`/`pairBdp`。上游样例配置 `inputs/config/SimAI.conf` 写的是 `GLOBAL_T 0`（同样被改写为 1）。

### 3. 出错原因

上游代码在读取后用常量覆盖了配置值（原 HPCC 仿真器 `third.cc` 按配置使用）。`pairRtt` 本身是对的：单条流线速、空网络下实测的 RTT 只比 `pairRtt` 多 6.2 ns（2 跳）、12.4 ns（4 跳），即每跳约 3 ns 的包头与 ACK 串行化，远小于一个包（400G 下 83 ns）（`SimAI-Pronoia/Pronoia/runs/202612/1217-rc1-pronoia-diag-solo`，T-RO51 与 T-ToR）。

### 4. 出错后果

- **本项目基线不受影响**：DCQCN、TIMELY、HPCC 的配置都是 `GLOBAL_T 1`（HPCC `run.py`，`s2-network.md` 第 2 节），修复前后逐字节相同（第 5 节）。
- **需要每对主机基线 RTT 的算法静默出错**（实测）：RC1 Pronoia 的排队时延 = RTT − 基线 RTT，配置 `GLOBAL_T 0` 实际用的是 `maxRtt`（T-RO51/T-ToR 128 GPU 为 8324 ns）。机架内/同 rail 的流（真实基线 4.17 µs）把排队时延少算 4.16 µs，以为队列是空的；跨机架的流看到真实队列。两流打一个接收端时长 RTT 流被持续压低：`K_min` = 0.5 BDP 时份额比 86 : 1（T-ToR，5 SEED），四流 151 : 1。
- 以后任何设 `GLOBAL_T 0` 的实验（含 HPCC 的每对 T）都会得到 `maxRtt` 的结果而不自知。

### 5. 修改方案

- 删去覆盖语句，`GLOBAL_T` 按配置使用（上游默认值仍为 1）。
- 上游样例 `inputs/config/SimAI.conf` 的 `GLOBAL_T 0` 改为 1：它原来实际按 1 运行，改写后用该样例的行为不变（本项目不用这个文件）。
- 是否必须改：本项目的基线不需要（都配 1）；但这是"配置键被静默忽略"的正确性缺陷，RC1 的 Pronoia 依赖每对的基线 RTT（并入主环境时需要），所以修。修复只改变配置为 `GLOBAL_T 0` 的运行。
- 上游 PR：提交时同时说明样例配置的改动（否则用该样例的用户会从 `maxBdp` 窗口变成每对窗口）。

验证（2026-12-17，`build.sh` 完整编译）：

| 测试 | 结果 |
| --- | --- |
| `determinism.py --compare`（`determinism-ref.txt`） | DCQCN、TIMELY、HPCC，1/8 线程，与参考逐字节相同 |
| 同上，`SIMAI_SET=GLOBAL_T=0` | DCQCN、TIMELY 不变（它们的速率律不用 `m_baseRtt`）；HPCC 结束时刻 2,045,776 → 2,047,601 ns（键生效），1/8 线程相同 |
| Pronoia 推敲检出的 `deploy/check.sh --infer`（本修复 + Pronoia 补丁） | 确定性三项 PASS；三种基线的 Incast（ro51-n8 HPCC、tor-n16 DCQCN、tor-n32 TIMELY）与 `p0-s5-incast` 逐项相同；Pronoia：tor-n64（发送端全部跨机架，`pairRtt` = `maxRtt`）不变，ro51-n8-16m 与 mb2-rr 因 `GLOBAL_T 0` 生效而变；同一二进制配 `GLOBAL_T 1` 时与修复前的指纹逐流相同（`SimAI-Pronoia/Pronoia/runs/202612/1217-rc1-pronoia-*-gt1`），即变化只来自本修复 |

### 6. 原代码与修复后的代码

```cpp
// 原代码（common.h ReadConf）
      } else if (key.compare("GLOBAL_T") == 0) {
        conf >> global_t;
        global_t = 1;
```

```cpp
// 修复后
      } else if (key.compare("GLOBAL_T") == 0) {
        conf >> global_t;  // FIX-032: the value is used as configured (upstream overwrote it with 1)
```

```
# inputs/config/SimAI.conf（上游样例）：GLOBAL_T 0 → GLOBAL_T 1（原来实际就是 1）
```

## FIX-033 MTP：非相邻 LP 之间的事件并发地往对方的信箱 `std::map` 插入新键，map 损坏，线程死循环或段错误

> 状态：已修复 ｜ 仓库与提交：ns-3 `52fe1cb`（SimAI `a8ba6ac` 更新指针） ｜ 日期：2026-12-18 ｜ 发现：RC1 Pronoia 推敲（Incast 运行偶发卡住，`SimAI-Pronoia/Pronoia/reports/2026-12-18-t4.md`）｜ 验证：见第 5 节

### 1. 标题

`LogicalProcess::ScheduleWithContext` 向另一个 LP 发事件时执行 `remote->m_mailbox[m_systemId].push_back(...)`。信箱 `m_mailbox` 是 `std::map`，运行前只为有链路相连的邻居建好键；**不相邻**的 LP 第一次发来事件时，`operator[]` 在发送方的线程里往接收方的 map 插入新键。同一轮里两个线程同时这样做（或一个插入、一个查找），map 被并发修改而损坏。

### 2. 出错位置

ns-3 `simulation/src/mtp/model/logical-process.cc` `LogicalProcess::ScheduleWithContext`（跨 LP 分支）与 `ReceiveMessages`；键在 `CalculateLookAhead` 中只为邻居建立。上游 MTP 代码即如此（导入提交 `fac6db9`）。

### 3. 出错原因

非相邻 LP 之间的事件来自前端：每条流完成时 `qp_finish` 在发送端 LP 上执行，再用 `ScheduleWithContext(did, …, receiver_qp_finish, …)` 通知接收端主机（主机与主机之间隔着交换机，不相邻）；FIX-020 的依赖通知（`dag_dep_done`）同理。Incast 中多条流在同一轮完成时，各发送端 LP（分在不同线程）第一次向同一个接收端 LP 发事件，并发插入同一个 `std::map`。插入要旋转红黑树，没有锁就会把树弄坏。

### 4. 出错后果

- **实测**（2026-12-18）：Pronoia m29 + 单向时延的 Incast（流几乎同时结束），2 线程 200 次运行中 1 次卡住：主线程在轮末屏障空转，另一线程停在 `std::_Rb_tree_increment` ← `LogicalProcess::ReceiveMessages`（`prlimit` 打开 core 后 `kill -ABRT` 取得的 core，gdb 栈），即遍历已损坏的 `m_mailbox` 无限循环，两个线程各占 100% CPU，`fct.txt` 只写出 9/15 条、`meta.csv` 为空，直到运行器 1800 s 超时。同一配置重跑（1、2 线程）都正常完成，说明是线程竞争而非仿真逻辑。压力测试（ro51-n15-4m，m29 + 单向时延，4 线程，400 次）：修复前 4 次段错误（rc 139，`fct.txt` 缺 3–4 条流），修复后见第 5 节。
- Pronoia 推敲中此前的 3 次卡住/超时（`1217-rc1-pronoia-fair` ro51-n4-4m-b、`1218-rc1-pronoia-step3-ref2628` ro51-n4-4m-m26 两次）都是 Incast 收尾时的同一症状。
- 推导：本文"待处理问题"中 2026-12-10 的偶发卡住与段错误（`platform.py` L2 的 `ar_dp_tp1`、`ag_tp8`）与此吻合：集合通信的流完成同样跨 LP 通知接收端。
- **不静默**：卡住或崩溃的运行状态不是 `finished`，运行器与测试会判失败；已完成的运行结果正确（竞争只发生在插入键时，不改变事件内容与顺序）。DCQCN、TIMELY、HPCC 的流结束时刻分散，同一轮里首次并发插入的机会小，所以 S5 的 720 次运行没有遇到。

### 5. 修改方案

- 邻居的信箱仍在运行前建好，运行中 **map 结构不再改变**（每个 vector 只由对应的发送 LP 所在线程写入，与原来相同），查找不加锁。
- 非邻居发来的事件放进新的 `m_farMailbox`，在一个全局互斥锁下插入（只有流完成、依赖通知这类事件，很少）。
- `ReceiveMessages`（第 3 阶段，没有线程发送事件）把两个 map 按发送 LP 编号升序合并遍历——两者的键不相交，这正是原来单个 map 的遍历顺序，所以事件编号与结果逐字节不变。

验证（2026-12-18，完整编译）：

| 测试 | 结果 |
| --- | --- |
| `determinism.py --compare`（`determinism-ref.txt`） | DCQCN、TIMELY、HPCC，1/8 线程，与参考逐字节相同 |
| Pronoia 推敲检出（本修复 + `pronoia` 分支）的压力测试，见第 4 节 | ro51-n15-4m（m29 + 单向时延，4 线程，`SimAI-Pronoia` 检出的分支编译）：修复前 400 次中 4 次段错误；修复后 800 次全部完成，且 800 次的 `fct.txt` 排序后全部相同、与运行器 2 线程的结果相同（MD5 `0913954947f4…`）。Pronoia 以旧配置键（`PRONOIA_FAIR 0`、`PRONOIA_OWD 0`）复现修复前的三个指纹（`deploy/expected.txt` 中 tor-n64-4m、ro51-n8-16m-e05、mb2-rr-e05），`check.sh` 的三种基线 Incast 与 `p0-s5-incast` 逐项相同 |

### 6. 原代码与修复后的代码

```cpp
// 原代码（logical-process.cc）
void LogicalProcess::ReceiveMessages () {
  m_pendingEventCount = 0;
  for (auto &item : m_mailbox) {
      auto &queue = item.second;
      std::sort (queue.begin (), queue.end (), std::greater<> ());
      ...
}
void LogicalProcess::ScheduleWithContext (LogicalProcess *remote, ...) {
  ...
  else {
      ev.key.m_uid = EventId::UID::INVALID;
      remote->m_mailbox[m_systemId].push_back (std::make_tuple (m_currentTs, m_systemId, m_uid, ev));
  }
}
```

```cpp
// 修复后
static std::mutex g_farMailboxMutex;  // logical-process.h 另有成员 m_farMailbox（与 m_mailbox 同类型）
void LogicalProcess::ReceiveMessages () {
  m_pendingEventCount = 0;
  auto near = m_mailbox.begin ();
  auto far = m_farMailbox.begin ();
  while (near != m_mailbox.end () || far != m_farMailbox.end ()) {
      bool fromNear = far == m_farMailbox.end () || (near != m_mailbox.end () && near->first < far->first);
      auto &queue = fromNear ? (near++)->second : (far++)->second;
      std::sort (queue.begin (), queue.end (), std::greater<> ());
      ...
}
void LogicalProcess::ScheduleWithContext (LogicalProcess *remote, ...) {
  ...
  else {
      ev.key.m_uid = EventId::UID::INVALID;
      auto item = remote->m_mailbox.find (m_systemId);  // neighbours, keys made before the run
      if (item != remote->m_mailbox.end ())
        item->second.push_back (std::make_tuple (m_currentTs, m_systemId, m_uid, ev));
      else {
          std::lock_guard<std::mutex> lock (g_farMailboxMutex);
          remote->m_farMailbox[m_systemId].push_back (std::make_tuple (m_currentTs, m_systemId, m_uid, ev));
      }
  }
}
```

---

## 待处理问题

已发现、尚未修复的问题。修复时按模板转为正式的 `FIX-NNN` 条目。

| 问题 | 位置 | 影响 | 计划 |
| --- | --- | --- | --- |
| ~~偶发：一次段错误、一次卡住（2026-12-10，`platform.py` L2）~~ | 与 FIX-033 的症状吻合（集合通信的流完成跨 LP 通知接收端） | 已转为 FIX-033（2026-12-18）；若修复后再出现，按 FIX-033 第 4 节的方法（`prlimit --core` + `kill -ABRT` 取 core）取栈 | — |
| 512 GPU 单个 Ring 组仍跑不了 | 负载本身：全部 GPU 一个组做 Ring AllReduce，流数约与 GPU 数的平方成正比，每条流约 2.4 KB | FIX-012 去掉了 2.5 GB 基础占用（16 GPU 由 2.6 GB 降到 0.2 GB）。单 Ring 组 512 GPU 约 840 万条流，仍需约 20 GB；分层并行组（TP=8 机内 + DP 跨机）512 GPU 可以跑，见“FIX-009 至 FIX-012 的验证”。2026-11-02 的单 Ring 512 GPU 测试曾耗尽内存导致整机卡顿，**本机跑大规模仿真必须加内存硬上限并禁用交换** | 512 GPU 实验用分层并行组；确实需要单 Ring 组时到大内存服务器上跑 |
| 丢包后没有超时重传，流会永远卡住 | ns-3 `rdma-hw.cc`：只有收到乱序包时发 NACK 的 go-back-N，没有任何重传定时器 | 实测（FIX-013 之后，P0 拓扑，DCQCN）：`ERROR_RATE_PER_LINK 1e-4` 时运行卡住，只完成 3,742/7,680 条流；1e-5 时 SEED 1、3 跑完，SEED 2 卡住。推导：丢掉一条流的最后一个数据包，或丢掉 ACK/NACK 后，发送端再也收不到触发重传的信号 | 本项目在无损 RoCE（PFC）下实验，误码率一律为 0，不受影响。要做丢包实验，先按网卡的重传超时（RoCE 的 local ACK timeout）加超时重传，并登记为新条目 |
| ~~每条流（每个 chunk / 每步）都新建一个 QP，sport 递增~~（F11） | `entry.h` `SendFlow` | 已转为 FIX-025（2026-12-10） | — |
| ~~数据流的 PG 写死为 3；交换机队列 1–7 只有轮询~~ | | 已转为 FIX-029（2026-12-10） | — |
| NVLS 配跨服务器的 GPU 组时一条流都不发 | SimCCL / 前端 | 实测：`AS_NVLS_ENABLE=1`、16 GPU 组（2 台服务器）；现在返回 2 而不是假成功。8 GPU 组正常 | 用到时再查；实验不要这样配置 |
| `SimAI.log` 写到 `/etc/astra-sim/`，目录不存在时日志被禁用 | `MockNcclLog.h` `LOG_PATH` | 只丢调试日志，不影响结果 | 需要调试日志时再改 |
| ns-3 路径不仿真 PP（2026-11-27，S3 调查） | `Sys.cc` `mock_nccl_grobal_group_init()`、`mock_nccl_comms_init()` 写死 `PP_size = 1`；SimCCL 的 PP 组为空；`pp_comm` 只进结束时的解析报告 | `pp > 1` 的负载没有 PP 流量，且 DP 组按 `all_gpus/TP` 划分（比真实大 PP 倍） | 不修；S3 的生成器只产出 `pp: 1`（`docs/s3-workload.md` 第 2 节） |

## 待提交上游的修复

本项目发现的上游 SimAI 缺陷，在本仓库的 fork 中修复并按上表登记，向上游提 PR（用户 2026-12-17）。**2026-12-22 已全部提交**，清单、依赖与后续事项见 [upstream-prs.md](upstream-prs.md)。

| 编号 | 上游 PR |
| --- | --- |
| FIX-001、002 | ns-3 #26 |
| FIX-003 | SimAI #317 |
| FIX-004（退出码部分） | SimAI #324 |
| FIX-009 | SimAI #323（依赖 ns-3 #27） |
| FIX-010 | ns-3 #32（只含 ECN；PINT 未提） |
| FIX-012 | ns-3 #28 |
| FIX-013 | SimAI #327 |
| FIX-015 | SimAI #321 |
| FIX-018 | ns-3 #30 |
| FIX-019 | SimAI #325（依赖 SimCCL #5） |
| FIX-022 | SimAI #318 |
| FIX-023、024 | SimAI #326、ns-3 #31 |
| FIX-026、027 | SimAI #319 |
| FIX-032 | SimAI #320 |
| FIX-033 | ns-3 #27 |

提交时另外发现、本仓库已覆盖的两处上游缺陷（没有单独的 FIX 编号）：

- 多线程结束时多个线程同时调用 `exit()`，段错误（SimAI #322）。本仓库在加 FIX-014 时于 `entry.h` `finish_simulation()` 加过 `finishing.exchange(true)` 保护，当时未登记。
- “发送完成”对每个小于 9000 B 的包都回调，流大小为 9000 整数倍且 MTU 9000 时永远不报（ns-3 #29）。本仓库 FIX-025 已改为按消息报告。

未提交的及原因见 `upstream-prs.md` 第 4 节。
