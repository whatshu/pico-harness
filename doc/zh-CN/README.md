[English](../../README.md) · **简体中文**

# PicoHarness

<p align="center">
  <img src="../image/front.png" alt="PicoHarness 载板正面" width="44%">
  <img src="../image/back.png" alt="PicoHarness 载板背面" width="33%">
</p>

PicoHarness 将 Pico 或 Pico 2 作为 USB 探针，调试 RP2040/RP2350 目标板。
可选载板上，探针称为 **Debug Core**，目标板称为 **Work Core**；载板增加目标
电源开关和 INA237/INA226 测量。自定义接线需匹配固件板级定义。

一条 USB 连接提供四类独立接口：

- **CMSIS-DAP v2**：SWD、OpenOCD/GDB、内存访问和目标烧录。
- **PH Terminal**：protobuf 控制消息、测量和短 UART Console 数据。
- **PH Terminal Bulk**：主机向目标写入原始数据，由 Debug 经 SPI/DMA 转发。
- **Logic Analyzer CDC**：通过 SUMP 客户端进行被动 PIO/DMA 采样。

Rust/egui 桌面端包含总览、Console、SWD、GDB、Logic 和固件页面。Logic 通过 phd RPC
连接专用 SUMP CDC 采集；桌面 SPI/Bulk 文件路径尚未接通，Bulk 写入使用 PH CLI。
USB Bulk 读回未实现。接口约定和当前实现边界统一见
[ARCHITECTURE.md](ARCHITECTURE.md)。

v2.0（USB-C + USB3 MCU + FPGA）目前只是设计方向，不是已实现的板卡。需求、
PHEE 事件引擎、PHP 包格式和 MCU/FPGA 选型信息见
[v2-mainboard.md](v2-mainboard.md)、[phee.md](phee.md)、
[php-package.md](php-package.md) 和
[v2-hardware-options.md](v2-hardware-options.md)。基线为
**CH32H417QEU6 + GW5AT-60**；资源估算显示 PG484A 在 30% 余量下 LUT 38.1%、
BSRAM 70.5%、DSP 2.2%、I/O 57.9%。**PGL50H-6IFBG484** 现在是国产首选候选：
2026-12-07 立创参考价 **¥108.97**，51.4K LUT4、2.4 Mb BSRAM、84 DSP、304 I/O；172 I/O 余量下
LUT 44.4%、BSRAM 62.1%、I/O 56.6%。UG225 只有 113 个用户 I/O，无法承载完整
32 位 UHSIF + 16 路目标设计。目标只有 3.3 V，PCB 确认采用**六层板**；每个外置
I/O 口使用 **2 个 FPGA 引脚**（TX/RX 独立 buffer 同时接同一端口引脚），**TX
enable 由外置 GPIO expander 控制**，输入输出可同时工作进行主动式探测。外部
保护/回环规则见 [v2-io-frontend.md](v2-io-frontend.md)；全部有源 I/O 前端逻辑
留在**正常尺寸主板**上，经 **BTB 连接器**连接到可更换的**无源 IO 小板**，小板
只做连接器/形态转换（一种方案是 Pico2 中层板：下层 GPIO 公接口直通、上层 GPIO
母接口直通、中间 PCB 引出到 PH）。16 口分离 TX/RX BOM 和连接器方案见
[v2-io-driver-selection.md](v2-io-driver-selection.md) 和
[v2-connector.md](v2-connector.md)。

[无线与供电](v2-wifi-power.md)已选 **ESP32-C3**，经 SPI 连接 CH32，配 FPC 天线。
主板管理外接软包电池充放电。无线先验证远程控制、状态查询和 4 路 115200 串口并发，
高速采集继续走 USB3。[首轮 BOM](v2-bom.md)按 100 套估算，并提供可调整单价的脚本。

## 构建与运行

需要 Pico SDK 2.x（`PICO_SDK_PATH`）、ARM GCC、CMake、Ninja 和 Rust。
Work 烧录/调试使用 OpenOCD，Debug 升级使用 picotool。

```sh
export PICO_SDK_PATH=/path/to/pico-sdk
./build.sh build
cargo build --release --manifest-path ph-bridge/Cargo.toml --bins
ph-bridge/target/release/phdcli daemon start
cargo run --manifest-path desktop/Cargo.toml -p ph-app
```

根构建脚本将 RP2040 Debug 固件放入 `RELEASE/artifacts/`。Pico 2 Debug 构建、
连线、Work 示例和 CLI 使用见[入门](getting-started.md)，测试命令及设备要求见
[测试说明](desktop-testing.md)。

桌面端和 host 脚本统一通过 socket IPC 访问 `phd`。daemon 持有 USB 和烧录工具进程，提供本地/远程控制、独立 Console 游标和调试/烧录互斥。参见 [daemon 使用说明](../../ph-bridge/README.md) 和 [Claude/Codex MCP 配置](../../host/mcp/README.md)。

## 文档与源码

| 文档 | 内容 |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 系统结构、引脚、USB/PH 与 Work 协议、固件、库、桌面边界和构建 |
| [getting-started.md](getting-started.md) | 构建、连接、烧录和接口使用 |
| [desktop-testing.md](desktop-testing.md) | 离线、GUI、原生性能和硬件检查 |
| [esp32-bit-pirate-reference.md](esp32-bit-pirate-reference.md) | ESP32 Bit Pirate 参考分析：协议分层与上位机通讯模式 |
| [glasgow-reference.md](glasgow-reference.md) | Glasgow 参考：MCU + FPGA Applet 与打包模式 |
| [v2-mainboard.md](v2-mainboard.md) | v2.0 需求与架构：USB-C、USB3 MCU、FPGA、PHEE、PHP |
| [v2-bom.md](v2-bom.md) | 主板、无源小板、软包和装配成本，含逐项 CSV 和估算脚本 |
| [v2-wifi-power.md](v2-wifi-power.md) | Wi‑Fi 成本与接线、FPC 天线、串口吞吐、软包电池充放电与续航 |
| [phee.md](phee.md) | PHEE 事件引擎模型、程序格式、定时与 MCU 接口 |
| [php-package.md](php-package.md) | PHP 应用包：manifest、生命周期、动态加载与安全 |
| [v2-hardware-options.md](v2-hardware-options.md) | 确认选型（CH32H417QEU6 + GW5AT-60）与 MCU/FPGA 候选对比 |
| [v2-resource-estimate.md](v2-resource-estimate.md) | 已确认 v2.0 基线的 FPGA/MCU 资源估算与可复现模型 |
| [v2-io-frontend.md](v2-io-frontend.md) | 外部隔离接收器/驱动器、电平转换、保护与 FPGA 输出驱动 |
| [v2-io-driver-selection.md](v2-io-driver-selection.md) | 16 口分离 TX/RX 3.3 V IO、GPIO expander TX_EN、保护、测试计划 |
| [v2-connector.md](v2-connector.md) | 正常尺寸六层主板、BTB 接无源 IO 小板、Pico2 中层板选项 |
| [probe-upstream.md](probe-upstream.md) · [probe-logic-analyzer.md](probe-logic-analyzer.md) | 来源与许可说明 |

源码按 `firmware/`（Debug、Work 库与夹具）、`host/`（Python 脚本与 MCP）、
`desktop/`（GUI）、`ph-bridge/`（Rust daemon、CLI、IPC 客户端、硬件层与协议）、`pcb/`（载板）、
`script/` 和 `third_party/` 组织。

## 许可

项目原创代码通常为 MIT。组合 Debug 固件包含
[gusmanb LogicAnalyzer](https://github.com/gusmanb/LogicAnalyzer) 采样派生代码，
按 GPL-3.0-only 分发；桌面端、主机客户端和 Work 库保留各自适用许可。完整声明见
[THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md)。
