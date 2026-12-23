[English](../phee.md) · **简体中文**

# PHEE：PicoHarness Event Engine

状态：**架构草案**，2026-12-07。PHEE 是运行在 PicoHarness v2.0 板卡 FPGA 内的
实时逻辑。它不是 CPU，也没有软核：MCU 承担全部 CPU 工作并配置 PHEE，FPGA
确定性地执行 PHEE。

## 1. 目的

PHEE 让应用对引脚、协议令牌、计数器和时间表达实时行为，而无需把上位机或 MCU
放进判决回路。典型用途：

- 在引脚边沿、模式、脉宽或协议令牌上触发采集；
- 条件发生时驱动输出或脉冲；
- 给事件打时间戳，并记录触发原因；
- 跨引脚和解码协议事件运行小型序列/状态机；
- 条件满足时启动或停止流。

PHEE 刻意比通用 CPU 小。它用通用性换取有界延迟、可复现性和资源可预测性。

## 2. 设计原则

- **MCU 做 CPU，FPGA 做时间。** USB3、协议解析、包管理和上位机交互留在 MCU。
  PHEE 从不等待 MCU 做实时判决。
- **无软核。** 没有 RISC-V/MicroBlaze/Nios，没有取指、缓存或动态调度。PHEE 是
  由程序镜像驱动的固定 RTL 流水线。
- **一切有界。** 规则、状态、计数器、定时器、事件队列和最坏延迟都有界。无动态
  分配、无无界循环。
- **可观测。** 每个动作可携带时间戳和原因码；计数器和事件队列可被 MCU 读取。
- **原子重配置。** 新程序先暂存，在声明的边界提交；不得在输出上产生毛刺或破坏
  活动采集。

## 3. 模型

### 3.1 事件源

| 事件源 | 示例 |
| --- | --- |
| 引脚电平 | `A == 1`、`BUS == 0x5A` |
| 引脚边沿 | 上升、下降、任意边沿、去抖边沿 |
| 计数器 | `count >= N`、`count == N` |
| 定时器 | 到期、超时、周期 tick |
| 协议令牌 | SPI 字节、I²C 地址/ACK、UART 字节、SWD/JTAG 事务标记 |
| 外部触发 | 触发输入引脚、另一台仪器 |
| 软件事件 | MCU 写事件寄存器 |
| 流事件 | 采集开始/结束、FIFO 阈值、溢出 |

事件源产生带时间戳和源 ID 的规范化事件。

### 3.2 规则

一条规则包含：

- 对事件源、计数器、定时器和状态的**匹配条件**；
- 可选的**状态机**，状态数有界；
- **优先级**和可选的**单次/重触发/冷却**策略；
- **动作列表**。

资源允许时规则并行评估；同一周期多条规则命中时按固定优先级处理。规则可读取
当前状态和事件，可转移状态并触发动作。

### 3.3 动作

| 动作 | 效果 |
| --- | --- |
| `TRIGGER` | 采集触发：标记样本索引、时间戳、原因 |
| `OUTPUT` | 把引脚或总线驱动到某值 |
| `PULSE` | 输出可编程宽度的脉冲 |
| `DRIVE` / `RELEASE` | 使能/关闭 TX 通路；`RELEASE` 把端口放回高阻（TX_EN 经 GPIO expander） |
| `TURNAROUND` | 关闭 TX 驱动器、插入保护时间，再监听或使能新方向 |
| `SEND` | 从数据缓冲启动序列化器/码型引擎；非阻塞 |
| `SEND_WAIT` | 类似 `SEND`，但该规则等到缓冲发送完成 |
| `WAIT_IDLE` | 有界等待总线/引脚空闲后再驱动 |
| `TIMESTAMP` | 记录事件时间 |
| `COUNTER_ADD` / `COUNTER_SET` | 更新计数器 |
| `EMIT` | 向 MCU 事件队列推送事件记录 |
| `STREAM_START` / `STREAM_STOP` | 控制采集/生成流 |
| `IRQ` | 触发 MCU 中断 |

动作进入固定动作表；动作不能分配内存或等待上位机。`SEND` 刻意非阻塞：它把
响应排入队列，让序列化器发送，同时其他规则继续评估。`SEND_WAIT` 用于必须等响应
完成才能推进的协议。一个端口在任意时刻只作输入或输出驱动；`TURNAROUND` 带保护
时间切换驱动状态。选定的 v2 硬件中每个外置口有 **分离的 TX 和 RX 通路
（两个 FPGA 引脚）**：TX 驱动由外置 GPIO expander 使能的发射器，RX 经高阻接收器
始终连接，因此 PHEE 可以监视真实节点并支持主动式探测。共享半双工总线监听时必须
关闭 TX_EN；因为 expander 较慢，快速事件换向需要快速 enable 通路（待定）。

## 4. 执行流水线

```mermaid
flowchart LR
    IO[引脚 / 解码器输入] --> SYNC[输入同步 + 边沿检测]
    SYNC --> BUS[事件总线 + 时间戳]
    BUS --> RULES[规则阵列 + 状态机]
    RULES --> ACT[动作交叉开关]
    ACT --> SEQ[动作序列器 / 序列化器]
    SEQ --> OUT[输出 / 触发 / 计数器 / 事件 FIFO]
    SEQ --> TS[时间戳与原因]
```

- **输入级：** 同步异步引脚，按配置去抖，检测边沿，并附加时间戳。
- **事件总线：** 把引脚、计数器、定时器、解码器、软件和流事件合并为固定宽度的
  事件记录。
- **规则阵列：** 评估匹配条件和状态转移。组合规则可在 1–2 个 FPGA 时钟完成；
  有状态规则花费有界时钟数。
- **动作交叉开关：** 按优先级和冲突规则应用动作（例如同一周期两条规则驱动同一
  输出）。
- **动作序列器/序列化器：** 把 `SEND` 动作变成定时比特/字节流，处理方向切换，
  并报告完成或冲突。
- **可观测性：** 计数器、最近事件记录、触发原因和溢出标志可通过 MCU 接口读取。

## 5. 程序格式

PHEE 程序是带版本、固定头部和四个段的二进制。

```text
Header
  magic "PHEE"        4 bytes
  isa_version         u16
  header_size         u16
  rule_count          u16
  state_count         u16
  counter_count       u16
  timer_count         u16
  output_count        u16
  event_source_count  u16
  program_size        u32
  crc32c              u32
Constants
  比较值、掩码、延迟、脉冲宽度
Event source table
  源类型、引脚/令牌 ID、边沿/极性、去抖
Rule table
  条件字节码偏移、状态 ID、优先级、标志、动作偏移
Action table
  动作操作码、目标、值/常量、下一状态
```

### 5.1 条件字节码

小型栈/寄存器机足够。建议操作码：

- `AND`、`OR`、`NOT`、`XOR`
- `LEVEL(src)`、`EDGE(src, rising/falling/any)`
- `EQ`、`NE`、`LT`、`LE`、`GT`、`GE`
- `COUNTER(id)`、`TIMER(id)`、`TOKEN(id)`、`STATE(id)`
- `CONST(value)`
- `ALWAYS`

编译器为每条规则生成直线表达式；无循环、跳转或函数调用。校验器拒绝超过表达式
深度或资源预算的程序。

### 5.2 动作编码

每个动作是固定记录：操作码、目标、32 位值/常量索引和标志。动作表有界；编译器
报告单周期最多可触发的动作数。

### 5.3 提交与回读

- MCU 通过寄存器/FIFO 窗口把程序镜像写入暂存缓冲。
- `COMMIT` 寄存器在帧或触发边界交换暂存/活动缓冲。
- MCU 可回读计数器、状态、触发原因和最近 N 个事件。
- 镜像上的 `CRC32C` 在提交前捕获传输错误。

## 6. 资源模型（草案）

| 资源 | 首板草案目标 |
| --- | --- |
| 规则 | 64 |
| 状态 | 16 |
| 计数器 | 8（32 位） |
| 定时器 | 8（32 位，10 ns tick 或采样时钟 tick） |
| 输出 | 16 |
| 事件源 | 32 |
| 事件 FIFO | 256 条记录 |
| 条件深度 | 每规则 16 个操作 |
| 每规则动作 | 8 |

这些数字在 FPGA 资源估算出来前是占位。首块目标器件是 **GW5AT-60（PG484A）**，
拥有 59.9K LUT4、2.1 Mb BSRAM 和 118 DSP；PHEE 预算会在冻结前对照该器件核算。
MCU 使用 PHEE 头部和 `GetCapabilities` 中的资源报告，在加载前拒绝超限程序。

PHEE 估算包含小型序列化器/动作缓冲。完整 64 字节响应缓冲大约增加 1K LUT 和
4 KiB BRAM；这在 30% 资源余量内，但应在综合中测量。

## 7. 定时模型

- PHEE 运行在声明的 FPGA 时钟上（例如 100 或 200 MHz）。时间戳计数器为 64 位
  单调计数。
- 组合规则固定流水延迟 1–2 个时钟；有状态规则有文档化的 2–4 个时钟上界。精确
  数字属于 FPGA 实现，必须测量而非假设。
- 事件时间戳在源处捕获，而不是 MCU 读取事件时。
- 触发延迟从引脚/解码器事件测量到触发标记。首板目标 ≤100 ns，实际值发布在
  能力中。
- 任何规则不得依赖 MCU、上位机或变长操作。

## 8. MCU 接口

PHEE 向 MCU 暴露小型寄存器/邮箱接口：

| 寄存器 | 方向 | 用途 |
| --- | --- | --- |
| `CONTROL` | MCU → PHEE | 使能、复位、提交、武装 |
| `STATUS` | PHEE → MCU | 运行、错误、溢出、程序 ID |
| `PROGRAM_WINDOW` | MCU → PHEE | 暂存程序字节 |
| `COMMIT` | MCU → PHEE | 交换暂存/活动程序 |
| `COUNTER[i]` | 双向 | 读/清/设计数器 |
| `STATE` | PHEE → MCU | 每规则/组的当前状态 |
| `EVENT_FIFO` | PHEE → MCU | 带时间戳的事件记录 |
| `TX_BUFFER` | MCU → PHEE | `SEND` 的响应/码型字节 |
| `TX_STATUS` | PHEE → MCU | busy/done/collision/underrun |
| `TRIGGER_INFO` | PHEE → MCU | 样本索引、时间戳、原因 |
| `IRQ` | PHEE → MCU | 事件/触发/溢出中断 |

MCU 排空事件 FIFO；PHEE 从不阻塞等待它。FIFO 满时，PHEE 置溢出标志并计数丢弃
事件，而不是停顿实时路径。

## 9. 工具

- 上位机 DSL 或表格式编译为 PHEE 二进制。最小 DSL 可能如下：

  ```text
  rule spi_cs_fall when edge(CS, falling) and LEVEL(SCK) == 0
      trigger(capture, pre=1024, post=4096)
      emit("spi_cs_fall")
  ```

- 编译器执行类型/资源检查并输出资源报告。
- 仿真器对记录事件运行同一程序，产生与硬件一致的轨迹；PHP 一致性测试使用它。
- 反汇编器和寄存器映射文档使二进制可审计。
- PHEE 源码和编译后二进制都存入 PHP 包；设备加载的是二进制。

## 10. 示例

### 10.1 SPI 片选触发

```text
rule cs_fall when edge(CS, falling)
    trigger(capture, pre=1024, post=4096)
    timestamp()
```

### 10.2 UART 模式

```text
rule at_sync when token(UART, "AT") and token_next(UART, "\r")
    emit("at_command")
    trigger(capture, pre=0, post=256)
```

### 10.3 脉宽

```text
rule long_low when LEVEL(IRQ) == 0 and timer(low_timer) > 50us
    emit("irq_stuck_low")
    pulse(LED, 10ms)
```

### 10.4 状态机

```text
state WAIT_A:
  when edge(A, rising) -> state WAIT_B, start(timer_b, 10us)
state WAIT_B:
  when LEVEL(B) == 1 and timer_b < 10us -> state FIRE
  when timer_b >= 10us -> state WAIT_A
state FIRE:
  trigger(capture, pre=512, post=512)
  state WAIT_A
```

### 10.5 同引脚请求/响应

硬件说明：示例保留逻辑上的同端口语义；选定的 v2 硬件中 TX/RX 使用不同 FPGA
引脚，且 RX 通路始终连接。`release(DATA)` 经 GPIO expander 关闭 TX buffer
（TX_EN），使端口回到高阻。

```text
rule reply when token(UART, 0xAA)
    wait_idle(DATA, timeout=10us)
    turnaround(DATA, guard=2 bit_times)
    send(UART, "OK\r\n", baud=115200)
    release(DATA)
```

同一引脚既监听请求，也驱动响应。`TURNAROUND` 关闭驱动器、等待保护时间，再使能
新方向；`RELEASE` 把引脚放回高阻，以便接收下一个请求。如果目标在响应期间也驱动
该引脚，冲突检测器会中止并发出事件。

这些示例是说明性的；最终语法和操作码待定。

## 11. 安全

- 复位、断电、看门狗或目标电压无效时，输出默认为高阻/非激活。
- PHEE 在驱动输出前检查目标电压联锁；实际电压/电流限制由 MCU 拥有，并可禁用
  PHEE。
- 重配置在声明边界原子完成；无输出毛刺、无触发损坏。
- 程序有界并带 CRC 校验；加载失败保留上一个程序运行。
- 即使 PHEE 卡死，MCU 也可以随时复位 PHEE 并强制输出安全。
- 共享总线方向切换使用保护时间；冲突检测器（经常连接的 RX 通路回读、限流或开漏
  线与）在目标也驱动时中止响应。

## 12. 待定问题

1. 最终程序编码：字节码、表驱动，还是混合。
2. 首块 FPGA 的规则/状态/计数器/定时器精确容量。
3. 解码令牌由 PHEE 生成，还是由独立解码器块生成。
4. 多个动作目标同一输出时的优先级/冲突规则。
5. 时间戳宽度和 tick 源（1 ns 还是采样时钟）。
6. 片上保留多少事件历史，多少流式送给 MCU。
7. DSL 表面，以及是否支持图形化规则编辑器。
8. 共享端口仲裁：保护时间、冲突检测、I²C/1-Wire 的开漏支持，以及 TX_EN 时序
   （GPIO expander 还是快速 FPGA enable）。
9. 目标协议（UART/SPI/I²C）的事件到输出延迟预算。
10. 规则引擎的形式验证/覆盖率目标。

## 13. 来源

- [PicoHarness v2.0 主板](v2-mainboard.md)
- [PHP 包格式](php-package.md)
- [Glasgow 参考](glasgow-reference.md)
- 用户指示，2026-12-07；本地存档于 `doc/agent/raw/`（未跟踪）。
