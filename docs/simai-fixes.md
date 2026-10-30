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

## 待处理问题

已发现、尚未修复的问题。修复时按模板转为正式的 `FIX-NNN` 条目。

| 问题 | 位置 | 影响 | 计划 |
| --- | --- | --- | --- |
| 监控从未启动：`schedule_monitor()` 没有被调用 | `common.h` / `entry.h` `main1` | 队列长度、带宽、速率、CNP 监控文件不会生成，CC 研究缺少关键数据 | P0 修复 |
| 监控文件命名错误：`get_output_file_name()` 用 `config_file.substr(idx+7)` 截取文件名 | `common.h` | 只有 conf 文件名形如 `SimAI.xxx` 时才正常，否则文件名错乱，甚至抛出越界异常 | 与上一项一起修复 |
| 默认输出路径 `/etc/astra-sim/simulation/` 不存在 | `inputs/config/SimAI.conf` | 输出失败；`SimAI.log` 被禁用 | 实验运行器按每次运行生成 conf（不改上游 conf） |
| 没有随机种子：ECMP 种子固定为交换机 ID，ns-3 RNG 未设种子 | `switch-node.cc`、`common.h` | 仿真完全确定，“多随机种子重复实验”无法进行 | P0 增加 `SEED` 配置 |
| 每条流的 sport 递增（`portNumber[src][dst]++`） | `entry.h` `SendFlow` | 建模偏差（不算 bug）：与 NCCL 持久 QP 的行为不符，问题二（ECMP 冲突逐轮重复）无法如实复现 | P0 实现持久 QP / 固定 sport 基线 |
| 数据流的 PG 写死为 3 | `entry.h` `SendFlow` | 无法区分优先级，研究内容三的前提缺失 | 随 FlowAttr 通道一起实现 |
| `get_nic_rate()` 在没有主机节点时无返回值 | `common.h` | 未定义行为（编译警告 `-Wreturn-type`）；正常拓扑不会触发 | 低优先级 |
| 拓扑解析只认 A100/A800/H100/H800 | `common.h` `SetupNetwork` | 其他 GPU 型号（如 H20）被当作 NONE | 不处理：实验统一使用其中一种型号 |
