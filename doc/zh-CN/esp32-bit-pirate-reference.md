[English](../esp32-bit-pirate-reference.md) · **简体中文**

# ESP32 Bit Pirate：协议与上位机通讯参考

本文记录为什么把 [ESP32 Bit Pirate](https://github.com/geo-tp/ESP32-Bit-Pirate)
作为 PicoHarness v2.0 协议与上位机通讯的参考，哪些模式值得沿用，哪些不应照搬。
它是设计参考，不是代码依赖，也不是功能对齐目标。

## 快照与范围

- 仓库：<https://github.com/geo-tp/ESP32-Bit-Pirate>
- 活跃分支：`pioarduino`；检查的提交为
  [`2c612f0f`](https://github.com/geo-tp/ESP32-Bit-Pirate/tree/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552)
  （提交于 2026-12-01）。`main` 分支是基于旧 Arduino core 的遗留线，README 已标注
  弃用。
- 许可证：MIT。PicoHarness 不复制其源码；本文是架构与协议研究。
- 检查日期：2026-12-07。项目仍在活跃开发，后续文件路径和行为可能变化。

该项目是运行在 ESP32-S3 上的固件，把开发板变成多协议硬件工具，支持 I2C、SPI、
UART、1-Wire、JTAG/SWD、CAN、射频、红外、USB 等。它提供 USB 串口交互 CLI、
Wi-Fi WebSocket 浏览器 CLI、Cardputer 独立界面，以及一组一次性 USB 适配器模式，
用于模拟已有的桌面工具。

## 固件分层

主循环刻意保持简单：选择板卡与终端传输，构建依赖图，然后持续分发命令。

```mermaid
flowchart TB
    subgraph HostSide[上位机]
        Terminal[串口终端]
        Browser[Web CLI]
        Script[Python / pyserial]
        Tool[标准 EDA 与射频工具]
    end

    subgraph FirmwareSide[固件]
        TV[TerminalView / TerminalInput]
        AD[ActionDispatcher]
        CT[各模式控制器]
        SV[协议服务]
        HW[GPIO / SPI / I2C / 射频]
        BM[BootModeConfigurator]
        OA[一次性 USB 适配器]
    end

    Terminal -->|USB CDC 文本| TV
    Browser -->|WebSocket 文本| TV
    Script -->|按行文本| TV
    TV --> AD --> CT --> SV --> HW
    CT -->|格式化文本| TV
    Tool -->|SUMP / serprog / BBIO / BPIO2 / BPRF| OA
    BM --> OA
```

- `main.cpp` 选择板卡，再选择终端类型：串口、Wi-Fi WebSocket 或 Cardputer 独立
  模式；随后构造 `DependencyProvider` 和 `ActionDispatcher`。
- `ActionDispatcher` 展开别名，识别指令块、管道、重复和普通命令，再把命令路由到
  当前模式的控制器。控制器解析动词并调用服务，服务访问硬件。参见
  [`ActionDispatcher.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Dispatchers/ActionDispatcher.cpp)。
- `BootModeConfigurator` 在正常 CLI 之前运行。它消费 NVS 中的一次性启动模式，
  进入独占的适配器循环；复位后回到 CLI。参见
  [`BootModeConfigurator.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Configurators/BootModeConfigurator.cpp)
  和 [`UsbAdapterShell.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Shells/UsbAdapterShell.cpp)。

对单线程固件而言，这是清晰的分层：终端传输、命令路由、协议逻辑和硬件访问互不
泄漏。串口、WebSocket 和独立输入复用同一套命令模型。

## 上位机通讯界面

| 界面 | 线上格式 | 目标上位机 | 优点 | 主要限制 |
| --- | --- | --- | --- | --- |
| 串口 CLI | USB CDC 上的 ASCII 命令、提示符和 ANSI 文本 | 人类终端、`pyserial` | 免安装、可探索、易调试 | 无帧、无请求 ID、无机器可读错误 |
| Web CLI | 承载终端字符的 WebSocket **文本**帧 | 浏览器 | 可经 Wi-Fi，适合手机/平板 | WebSocket 只是字符管道，不是二进制 API |
| Python CLI 客户端 | 经 `pyserial` 的按行命令 | 脚本 | 立即复用 CLI | 依赖 sleep、去回显和提示符启发式 |
| BPIO2 | FlatBuffers 请求/响应，COBS 成帧，`0x00` 结尾 | 软件与浏览器工具 | 类型化、带版本、可发现能力 | 仅请求/响应；32 KiB 载荷上限 |
| 适配器角色 | SUMP、serprog、Bus Pirate BBIO、IR Toy、BPRF | 既有桌面工具 | 复用成熟上位机软件 | 需重启进入单一独占模式，不能并发 |
| HTTP / LittleFS | HTTP GET/POST 和 JSON 文件列表 | 浏览器 | 文件导入导出 | 不是通用控制或流式 API |

### 文本 CLI 是靠约定形成的协议

命令语法为 `root subcommand args`，支持别名、`||` 管道、`repeat`，以及 Bus
Pirate 风格的指令块（如 `[0xA0 r:1]`）。宏已声明但未实现。解析器刻意宽松，面向
人类。参见
[`TerminalCommandTransformer.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Transformers/TerminalCommandTransformer.cpp)
和[指令语法](https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Instructions)。

Python 客户端暴露了自动化该界面的代价。为了到达已知状态，它先发送 `n` 和 `1`，
写入十个换行，等待，跳过回显行，去掉末尾提示符；读取靠静默超时结束，而不是靠
声明长度。参见
[`bit_pirate.py`](https://github.com/geo-tp/Bit-Pirate-Python/blob/main/src/bitpirate/bit_pirate.py)。
这对爱好者 CLI 可行，但不是稳定的上位机契约。

### BPIO2：面向机器的控制协议

BPIO2 是 Bus Pirate 项目的二进制协议，schema 为
[`bpio.fbs`](https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/main/bpio.fbs)。
ESP32 Bit Pirate 实现了兼容子集，覆盖 GPIO、SPI 和 I2C。参见
[`Bpio2Adapter.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Adapters/Bpio2Adapter.cpp)
和 [`Bpio2.h`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Models/Bpio2.h)。

线上格式：FlatBuffers 包，COBS 编码，以 `0x00` 结尾。BPIO2 内部没有 CRC，
完整性交给 USB。

```text
RequestPacket {
  version_major: uint8
  minimum_version_minor: uint16
  contents: StatusRequest | ConfigurationRequest | DataRequest
}

ResponsePacket {
  error: string
  contents: StatusResponse | ConfigurationResponse | DataResponse
}
```

重要性质：

- **版本协商是显式的。** 请求声明主版本和所需的最低次版本；响应报告硬件、固件和
  FlatBuffers 版本。
- **能力可发现。** `StatusResponse` 报告可用模式、当前模式、引脚标签、位序、
  最大包/写/读尺寸、PSU 状态、ADC 值、IO 方向/电平、磁盘用量和 LED 数量。
- **限制属于协议的一部分。** ESP32 子集把 SPI 读写上限设为 32 KiB（I2C 为
  128 字节），并在状态中暴露该上限；上位机不需要猜。
- **配置和数据是分开的请求类型。** `ConfigurationRequest` 选择模式及其参数；
  `DataRequest` 携带起始/停止条件、写缓冲区和读取字节数。
- **错误是字符串**，不是类型化错误码。信封只有 `error` 字符串，没有可重试标志或
  严重级别。

ESP32 实现只覆盖 HiZ、SPI 和 I2C，共 8 个逻辑 IO。它足以验证协议形态，但它是
控制协议而非流式协议：该 ESP32 子集没有异步事件、时间戳、触发、采集记录或批量
样本流。

### 适配器角色：借用上位机生态

固件可以重启进入专用 USB 模式，让既有桌面工具看到熟悉的设备：

| 角色 | 上位机软件 | 传输 |
| --- | --- | --- |
| SUMP / Open Bench Logic Sniffer | PulseView、`sigrok-cli` | CDC，8 通道，轮询采样 |
| `serprog` | `flashrom` | CDC，SPI Flash 编程器 |
| Bus Pirate binary SPI | `avrdude -c buspirate` | CDC |
| Bus Pirate BBIO / JTAG / SWD | OpenOCD `interface/buspirate.cfg` | CDC |
| USB IR Toy | LIRC `irtoy` 驱动 | CDC |
| BPIO2 | BPIO2 客户端 | CDC，FlatBuffers + COBS |
| `BPRF1` / `BPRF` | ESP SDR Web 工具 | ASCII 控制加二进制 IQ 帧 |

流程是：在 CLI 中配置引脚，保存一次性 NVS 模式，重启，让上位机工具独占端口，
再复位回到 CLI。这样无需维护第二份固件镜像或复杂复合设备，并立即获得成熟工具的
兼容性。代价是重启、独占，以及上位机侧的模式发现。

`BPRF` 是项目中唯一的流式二进制格式。它使用 44 字节头，包含 magic、版本、类型、
标志（含样本格式）、采集计数、采样率、样本数、采集时间、载荷长度、中心频率、
带宽和 I/Q 校准码，后接原始或打包样本。即使传输仍是 CDC，这也是“自描述流头”
的有用先例。参见
[`SdrCdcAdapter.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Adapters/SdrCdcAdapter.cpp)。

## 值得带入 v2.0 的模式

| 模式 | 证据 | 为什么重要 |
| --- | --- | --- |
| 使用前发现能力 | BPIO2 `StatusResponse` | 上位机可适配固件、模式、引脚映射和缓冲上限，而非硬编码 |
| 带内版本协商 | `version_major` + `minimum_version_minor` | 旧上位机可预测地失败；新上位机可要求新特性 |
| 机器控制使用类型化 schema，而非文本 | `bpio.fbs` | 生成的编解码器消除解析漂移，使测试成为可能 |
| 把限制写进协议 | `mode_max_packet_size`、`mode_max_write`、`mode_max_read` | 防止缓冲越界和神秘截断 |
| 人类 CLI 与机器 API 分离 | CLI vs BPIO2 | 人类获得探索性；自动化获得确定性 |
| 提供标准角色 | SUMP、serprog、BBIO | 立即复用成熟上位机软件和测试套件 |
| 在流头中携带元数据 | `BPRF` 头 | 采样率、格式和时基随数据一起传输 |
| 抽象终端传输 | `ITerminalView` / `IInput` | 串口、WebSocket 和独立模式共享命令层 |

## 应重新设计而非照搬的模式

- **文本优先的自动化。** sleep、跳过回显、剥离提示符和静默超时不是契约。v2.0 应
  把二进制控制路径作为主路径，CLI 只是它的一个客户端。
- **控制与数据同在一个请求。** BPIO2 的 `DataRequest` 适合寄存器事务，但无法承载
  连续样本流。控制、流式和异步事件需要独立的面。
- **32 KiB 上限。** 对单片机命令/响应协议合理，但远低于 USB 3.0 + FPGA 板卡应有的
  吞吐。
- **每个角色都重启。** 对启动和生态兼容有用，但阻碍调试、采集和控制并发。上位机
  栈允许时，优先使用备用接口或不重新枚举的模式切换。
- **字符管道 WebSocket。** 浏览器传输应能承载二进制帧，而不是每条消息一个终端
  字符。
- **手写 FlatBuffers。** 适配器包含手写的 FlatBuffers 读写器。两端都使用生成代码
  更安全、更易维护。
- **只有字符串错误。** v2.0 需要稳定错误枚举、人类可读消息、可重试标志，以及失败
  的流/序号。
- **大载荷缺少端到端完整性。** USB 链路 CRC 保护线路，但协议 CRC 仍能捕获驱动、
  DMA 和缓冲错误。

## 对 v2.0 设计的结论

1. 先定义二进制控制协议；让 CLI 和桌面客户端使用它。不要让文本 CLI 变成事实上的
   API。
2. 把协议拆成控制面、流式面和事件面，各自拥有流控和错误报告。
3. 从首个固件版本起，把能力发现、版本协商和显式资源限制设为强制项。
4. 为固件和上位机生成 schema 代码；schema 放入仓库，并与固件一起版本化。
5. 保留标准角色（CMSIS-DAP、SUMP、`serprog`）作为兼容模式，但让它们建立在同一
   传输之上，并尽可能避免重启。
6. 在每条流记录或帧头中放入时间戳、触发位置、样本格式和溢出标志。
7. 保留文本 CLI 供人类使用，但自动化和测试绝不依赖它。
8. 把每个队列和包都视为有界，并通过协议报告边界。

具体的 v2.0 需求与建议架构见 [v2-mainboard.md](v2-mainboard.md)。MCU + FPGA
打包参考见 [glasgow-reference.md](glasgow-reference.md)；PHEE 事件引擎和 PHP
包草案见 [phee.md](phee.md) 与 [php-package.md](php-package.md)。

## 来源

访问日期：2026-12-07。

- ESP32 Bit Pirate 仓库与 README：
  <https://github.com/geo-tp/ESP32-Bit-Pirate>
- 检查的提交：
  <https://github.com/geo-tp/ESP32-Bit-Pirate/tree/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552>
- BPIO2 schema：
  <https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/main/bpio.fbs>
- 适配器文档：
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Adapters>
- Python 上位机包：
  <https://github.com/geo-tp/Bit-Pirate-Python>
- 指令语法：
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Instructions>
- 终端模式：
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/00-Terminal>
- 本地检查：`/tmp/esp32-bp`（`pioarduino` 的 blobless 克隆）、
  `/tmp/bp-wiki`、`/tmp/bit-pirate-python`。
