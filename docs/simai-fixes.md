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
2. **不能用单次运行比较算法**，单次差异小于约 5% 时可能只是轨迹不同。要比较多次运行的分布。
3. **简单重复不等于独立样本**：开监控后 HPCC 重复 10 次结果完全相同。真正的 `SEED` 实现前，得不到独立样本。

---

## 待处理问题

已发现、尚未修复的问题。修复时按模板转为正式的 `FIX-NNN` 条目。

| 问题 | 位置 | 影响 | 计划 |
| --- | --- | --- | --- |
| 仿真结果不确定，也没有 `SEED`：ECMP 种子固定为交换机 ID，ns-3 随机数未设种子 | `switch-node.cc`、`common.h` | 实测：同一命令多次运行，CC 生效时结果不同；开监控后 HPCC 又完全相同，都得不到可控的独立样本。线索（假设，待证实）：同时发起的流分配 sport 的顺序不固定，跨服务器时会改变 ECMP 路径 | 下一步处理：查清根因后增加 `SEED` |
| 每条流的 sport 递增（`portNumber[src][dst]++`） | `entry.h` `SendFlow` | 建模偏差（不算 bug）：与 NCCL 持久 QP 的行为不符，问题二（ECMP 冲突逐轮重复）无法如实复现 | P0 实现“每连接固定 sport”模式 |
| 数据流的 PG 写死为 3；交换机队列 1–7 只有轮询 | `entry.h` `SendFlow`、`broadcom-egress-queue.cc` | 内容三的网卡侧调度不受影响；“3 级队列”和“静态双优先级”基线做不了 | 随 FlowAttr 通道一起实现 |
| `nic_rate` 取到第一条链路，通常是 NVLink；没有主机时无返回值 | `common.h` `get_nic_rate()` | 推导：只影响端口比网卡快时的 PFC 动态阈值，全 400G 拓扑无影响；NVSwitch 端口阈值也未按预期调整 | 随基线修复 |
| NVLS 配跨服务器的 GPU 组时一条流都不发 | SimCCL / 前端 | 实测：`AS_NVLS_ENABLE=1`、16 GPU 组（2 台服务器）；现在返回 2 而不是假成功。8 GPU 组正常 | 用到时再查；实验不要这样配置 |
| `SimAI.log` 写到 `/etc/astra-sim/`，目录不存在时日志被禁用 | `MockNcclLog.h` `LOG_PATH` | 只丢调试日志，不影响结果 | 需要调试日志时再改 |
| 拓扑解析只认 A100/A800/H100/H800 | `common.h` `SetupNetwork` | 其他 GPU 型号（如 H20）被当作 NONE | 不处理：实验统一使用其中一种型号 |
