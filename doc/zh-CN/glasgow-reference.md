[English](../glasgow-reference.md) · **简体中文**

# Glasgow Interface Explorer：MCU + FPGA 打包参考

本文记录 [Glasgow Interface Explorer](https://github.com/GlasgowEmbedded/glasgow)
中值得 PicoHarness v2.0 的 USB3 MCU + FPGA 架构和应用包格式（PHP）借鉴的部分。
它是设计参考；不复制 Glasgow 源码。

## 快照

- 仓库：<https://github.com/GlasgowEmbedded/glasgow>
- 检查的提交：
  [`fe84050f`](https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f284b1bd931e3e5045cd9e4c86ce825e2)
  （2026-12-04）。
- 许可证：仓库含 0BSD 和 Apache-2.0 文件；本文只研究架构。
- Glasgow 是 USB 2.0 设备（FX2LP，约 300 Mbit/s），配 iCE40 或 ECP5 FPGA。
  USB 代数不是重点；重点是 **MCU/FPGA 分工、Applet 生命周期和产物版本管理**。

## 架构

```mermaid
flowchart LR
    Host["上位机：glasgow CLI / Python"] -->|USB 2.0| MCU[FX2LP MCU 固件]
    MCU -->|板级管理、bitstream 加载、I2C 寄存器| FPGA[FPGA Applet gateware]
    MCU <-->|USB 端点 / 管道| FPGA
    FPGA <--> IO["目标 I/O：电压、上下拉、引脚"]
```

项目自己的固件文档写道：

- FX2LP CPU 负责板级管理：加载 FPGA bitstream、配置端口 I/O 标准、检测端口电压
  和电流、配置上下拉，以及其他安全关键工作。
- FPGA 只负责数据处理。
- FX2 固件是栈的组成部分；它有版本，API level 不匹配时由上位机重新加载。参见
  [firmware.rst](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/docs/manual/src/develop/firmware.rst)。

这正是 PicoHarness v2.0 想要的分工：**MCU 负责 USB、CPU 工作、板级管理和包加载；
FPGA 负责确定性实时数据通路和 PHEE 事件引擎；FPGA 内没有软核。**

## Applet 生命周期

Glasgow Applet 是继承 `GlasgowAppletV2` 的 Python 类，分三个阶段：

1. `build(args)` 构造 FPGA gateware（Amaranth HDL），并通过 `HardwareAssembly`
   声明寄存器、管道、端口、电压和上下拉。
2. `setup(args)` 在 bitstream 加载后运行，配置运行参数（例如 UART 波特率）。
3. `run(args)` 实现上位机侧操作，通过寄存器和管道与 gateware 通信。

CLI 构建或复用 bitstream，下载到 FPGA，打开 Applet 管道，配置端口，然后调用
`setup()` 和 `run()`。参见
[`applet/__init__.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/__init__.py)
和 [`cli.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/cli.py)。

有用的性质：

- **构建期与运行期分离。** Gateware 在上位机侧展开和综合；运行期只加载和配置。
- **Assembly 是契约。** Applet 代码声明寄存器、流、管道、电压和上下拉；基础设施
  围绕它们生成 I2C 寄存器文件、FX2 交叉开关、管道复位和告警。
- **Applet 是入口点。** Applet 元数据通过 Python 包 entry point 注册，CLI 可发现。
- **测试使用仿真和录制的硬件夹具。** 同一份 Applet 描述驱动 `SimulationAssembly`
  和 `HardwareAssembly`，配合 `applet_v2_simulation_test` 与
  `applet_v2_hardware_test`。

## 输出与双向 I/O

Glasgow 没有固定的“输出引脚”抽象。每个引脚是 Amaranth 的 `io.PortLike`，由
applet gateware 在 buffer 处决定方向：

| 方向 | Buffer | 信号 |
| --- | --- | --- |
| 仅输出 | `io.Buffer("o", port)` | `o` |
| 仅输入 | `io.Buffer("i", port)` | `i` |
| 双向 | `io.Buffer("io", port)` | `o`、`oe`、`i` |

GPIO applet 展示了通用模式：每脚一个三态 buffer，`o` 是要驱动的数据，`oe` 是
输出使能，`i` 是同步后的引脚输入。

```python
buffer = io.Buffer("io", bit)
m.d.comb += buffer.o.eq(bit_o)
m.d.comb += buffer.oe.eq(bit_oe)
m.submodules += FFSynchronizer(buffer.i, bit_i)
```

上位机可以在运行时逐脚改方向：

```python
await gpio.output(index, value)   # 设置 o，然后 oe = 1
await gpio.input(index)           # oe = 0
await gpio.set(index, value)      # 仅当已经是输出
await gpio.get(index)             # 读 i
```

`GPIOInterface` 把 `o`、`oe`、`i` 暴露成寄存器；方向不由 MCU 拥有，而由 applet
gateware 拥有。参见
[`applet/control/gpio`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/control/gpio/__init__.py)。

### 开漏输出

I²C 用同一个 buffer 做开漏驱动：始终驱动 `0`，切换 `oe`；释放 `oe` 后由外部
上拉产生高电平。

```python
sda_t = io.Buffer("io", pads.sda)
m.d.comb += sda_t.o.eq(0)
m.d.comb += sda_t.oe.eq(~sda_o)
m.submodules += FFSynchronizer(sda_t.i, sda_i, init=1)
```

这是 1-Wire、I²C 和任何线与总线应复制的模式。参见
[`gateware/i2c.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/gateware/i2c.py)。

### 电气控制在上位机/MCU 侧

Gateware 只看逻辑电平；电气环境由上位机通过 MCU 配置：

- `GlasgowSupply` / `use_supply()` 选择端口 VIO；`set_port_voltage()` 应用。
  `mirror_voltage()` 跟随目标 sense 输入。
- `set_pin_pull()` / `use_pulls()` 控制外部上下拉电阻；上下拉是物理器件，不是
  FPGA 弱上下拉。反相在逻辑侧处理。
- `set_trip_current()`、电压告警和电流测量保护目标和仪器。
- `GlasgowPin.invert` 在 I/O buffer 处反相，applet 始终看到逻辑极性；gateware
  不能再次反相，否则会抵消。
- 保护（串阻、ESD、电平转换）在板级；FPGA I/O bank 只看到合法 VIO 域。

### 对 PHEE 的意义

PicoHarness 应采用同样的分工：

- FPGA 引脚是三态 `io.Buffer`；`oe` 由 PHEE 动作序列器控制，不是静态 pinmux。
- 输出数据来自动作/序列化器（`SEND`），`RELEASE` 清 `oe`。
- 开漏协议用 `o=0`、`oe=~logical_value`，并读 `i`。
- MCU 拥有 VIO、上下拉、限流和保护；FPGA 拥有逻辑方向和数据。
- 同一个引脚可以做输入、输出或半双工双向；不需要“输入引脚/输出引脚”两套
  抽象。

## 产物版本与加载

Glasgow 的产物管理直接适用于 PHP：

- **Bitstream ID。** `GlasgowBuildPlan` 把设计摘要和工具链标识哈希成 8 字节
  bitstream ID。上位机读取正在运行的 bitstream ID，已匹配就跳过下载；bitstream
  按 ID 缓存。参见
  [`build_plan.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/build_plan.py)
  和 [`device.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/device.py)。
- **固件 API level。** FX2 固件在 `bcdDevice` 高字节报告 API level。上位机只在
  不匹配时重载固件，避免每次调用都重新枚举。构建好的固件以
  `firmware-fx2.ihex` 检入 Python 包。
- **持久配置。** FX2 EEPROM 保存版本、序列号、固件和 bitstream 大小/ID；上位机
  也可以只加载到 RAM，不改写存储副本。
- **健康检查。** FPGA 配置后，上位机读取 magic 寄存器，确认 bitstream 基础设施
  存活，而不仅是 FPGA 报告“done”。

## PHP 应借鉴的部分

| Glasgow 模式 | PHP 用法 |
| --- | --- |
| MCU 负责 USB、板级管理和 FPGA 配置 | 同样分工；MCU 还负责 PHP 校验和 PHEE 程序加载 |
| FPGA 只做数据处理 | FPGA 负责 PHEE、采集、触发、编解码、DDR；无软核 |
| Applet `build` / `setup` / `run` | PHP 生命周期：校验、加载、配置、运行 |
| Bitstream ID 与缓存 | manifest 中的 `fpga_bitstream_id`；跳过重复加载 |
| 固件 API level | `mcu_api_level`；上位机和 MCU 拒绝不兼容镜像 |
| 寄存器 + 管道抽象 | 稳定的 MCU↔FPGA 寄存器/邮箱和 DMA 通道 |
| 仿真 + 硬件夹具 | PHEE 仿真器和 PHP 一致性测试 |
| 可复现的检入产物 | CI 构建的签名、按哈希寻址的 PHP 产物 |

## 需要改变的部分

- **USB 2.0 → USB 3.2 Gen 1。** FX2LP 无法承载 PicoHarness v2.0 的目标吞吐。
  使用带高带宽并口/LVDS 的 USB3 MCU 连接 FPGA。
- **固定固件 → 应用专属 MCU 镜像/模块。** Glasgow 所有 Applet 共用一份固件。
  PHP 需要打包 MCU 侧应用代码，形式可以是完整固件镜像或可加载模块。
- **上位机现场构建 → 预构建 + 可复现。** Glasgow 常在运行时综合 gateware。
  PHP 应发布预构建 bitstream 和 PHEE 程序，附可选源码/构建配方，用户无需
  FPGA 工具链。
- **包边界。** Glasgow Applet 是主包内的类，文档明确说尚无稳定 Applet API。
  PHP 应定义稳定的 manifest、ABI、协议版本和第三方打包规则。
- **安全。** Glasgow 是开发工具；PHP 是可分发应用容器，需要签名、哈希、
  防回滚和恢复。
- **数据量。** Glasgow 管道是小型 USB2 端点。PHP 需要大帧流、信用流控和 PHEE
  事件记录。

## 来源

访问日期：2026-12-07。

- Glasgow 仓库：
  <https://github.com/GlasgowEmbedded/glasgow>
- 检查的提交：
  <https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f284b1bd931e3e5045cd9e4c86ce825e2>
- 固件管理：
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/docs/manual/src/develop/firmware.rst>
- Applet 基类：
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/__init__.py>
- 硬件 assembly：
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/assembly.py>
