[English](../v2-hardware-options.md) · **简体中文**

# PicoHarness v2.0：MCU 与 FPGA 选型信息

状态：**选型已确认**，2026-12-07。**CH32H417QEU6 + GW5AT-60（PG484A）** 是
设计基线。BOM 在台架验证和综合前不冻结。本文记录对比、资源估算和退路。

**确认选型（2026-12-07）：CH32H417 + GW5AT。** 设计基线为
**CH32H417QEU6**（QFN128）和 **GW5AT-60**（**PG484A** 封装）。
[v2-resource-estimate.md](v2-resource-estimate.md) 的资源估算显示，30% 余量下
LUT 38.1%、BSRAM 70.5%、DSP 2.2%、I/O 57.9%。信号级复审（第 3.4 节）把 Artix
UltraScale+ AU7P 和 PolarFire MPF100T 记为退路/升级，不是基线。

**封装限制：** **UG225** 封装只有 **113 个用户 I/O**。完整基线在任何备用余量前
就需要 132 个 FPGA I/O，因此 UG225 无法承载 32 位 UHSIF + DDR3 x16 + 16 个
分离 TX/RX 目标口。UG225 可放 16 位 UHSIF + 8 个分离 TX/RX 目标口（100 I/O，
13 备用）；16 口需要 116，放不下。PCB 确认采用**六层板**；每个目标口使用
2 个 FPGA 引脚（TX/RX 独立 buffer 同时接同一端口引脚），TX enable 走外置 GPIO
expander，支持主动式探测。完整功能板应使用 **PG484A（297 I/O）** 或
PGL50H（304 I/O）；UG225
开发板是 PHEE/DDR3/资源验证载体，不是完整 UHSIF 链路。

下列数字来自厂商声明或社区测量，尚未在 PicoHarness v2.0 板卡上做台架验证。它们
是选型输入，不是保证值。

## 1. 选型门槛

架构已经足够明确，可以定义门槛：

1. **USB3 Gen 1（5 Gbit/s）设备端口**，带 USB 2.0 回退，USB-C 插座。
2. **每方向持续批量吞吐 ≥200 MB/s 基线、≥300 MB/s 冲刺**，并有可信路径到
   400 MB/s。
3. **MCU↔FPGA 回传链路**至少与 USB3 流一样快，延迟有界且带流控。回传和 USB PHY
   一样重要。
4. **MCU 的 CPU/RAM/Flash** 足以运行 USB3 栈、控制协议、PHP 包管理、PHEE 加载、
   板级管理和诊断。
5. **FPGA 容量**足以容纳 PHEE、采集/触发、协议编解码、DDR 控制器、时间戳和
   MCU 链路。
6. **工具链与供应**：目标市场可得、OS/工具链支持、封装/贴装成本、生命周期和
   文档。
7. **安全/恢复**：签名固件/bitstream 路径、回滚、安全输出。
8. **功耗/热**适合带目标供电和测量的台面仪器。

### 1.1 性价比应用场景

规模估算使用一个具体基线，而不是仪器能力的最大值：

- 16 路数字通道 @100 MS/s（1.6 GSa/s 聚合），或 8 路 @200 MS/s，聚合相同。
- 256–512 MiB DDR3 采集；200 MB/s 持续 USB3 流，300 MB/s 作为冲刺。
- PHEE 32–64 条规则、16 个状态、8 个计数器、8 个定时器、16 个输出。
- 16 个目标口（分离 TX/RX，32 个 FPGA 引脚），加触发输入/输出、SWD/UART/SPI/I2C 和目标供电/测量。

不作为基线：16 路 @200 MS/s（3.2 GSa/s）、1 GiB 采集、300+ MB/s 流。这些是
冲刺目标，会直接推高 FPGA/DDR/USB 成本。

### 1.2 FPGA 规模估算

基线的规划估算；必须用综合资源报告替换。

| 模块 | LUT 估算 | BRAM 估算 | DSP | 说明 |
| --- | --- | --- | --- | --- |
| 采集 + 触发，16 路 × 100 MS/s | 2–5K | 32–64 KB | 4–8 | 打包、时间戳、前后触发 |
| PHEE，32–64 条规则 | 6–15K | 16–64 KB | 8–16 | 并行规则；可时分复用降低 LUT |
| DDR3 x16 控制器 | 3–6K | 16–32 KB | 0 | 软核控制器；硬核可省 LUT |
| 协议编解码（SPI/I²C/UART/SWD） | 2–4K | 16–32 KB | 0 | 流式解码器 |
| UHSIF / MCU 链路 | 1–2K | 16–32 KB | 0 | 32 位 125 MHz FIFO/CDC |
| 胶合、时钟、复位、配置 | 1–3K | 8–16 KB | 0 | |
| **小计** | **15–35K** | **104–240 KB** | **12–24** | |
| **+30% 余量** | **20–46K** | **1.0–2.5 Mb** | **16–32** | |

规模结论：

- **35K–45K LUT、1.8–2.5 Mb BRAM、72–120 DSP、150–250 I/O、DDR3、无需
  SerDes** 是性价比区间。
- **GW5AT-60**（59.9K LUT4、2.1 Mb BSRAM、118 DSP、297 I/O、4×12.5 Gbit/s）
  在 LUT 上比估算高一档：约为可能 LUT 需求的 1.3–1.7 倍，且 4 个 SerDes 在
  UHSIF 基线中用不到。详细模型显示 BSRAM/I/O 会让 35K–45K 替代偏紧，因此
  GW5AT-60 是确认匹配；见 [v2-resource-estimate.md](v2-resource-estimate.md)。
- **GW5A-25**（23K LUT4、1.0 Mb BSRAM、28 DSP、无 SerDes）是低成本 Gowin
  选项，但处于 20–46K 区间低端，且只有约 1 Mb BSRAM；只有 PHEE 时分复用、
  采集 FIFO 很小时才可行。
- 150 I/O 器件在算上 DDR3 和目标 I/O 后偏紧；优先 180–300 个可用 I/O。

### 1.3 MCU 性能要求

| 任务 | CPU/存储需求 | 说明 |
| --- | --- | --- |
| USB3 设备栈、描述符、端点、DMA | 100–200 MHz，128–256 KB SRAM | 栈和 DMA 要维持 200 MB/s |
| 控制协议、PHP 管理、PHEE 加载 | 100–200 MHz，128–256 KB SRAM | 独立核或分时 |
| 板级管理、测量、恢复 | 50–100 MHz，32–64 KB | 可与控制核共享 |
| 200 MB/s 流 | DMA + ≥200 MB/s MCU↔FPGA 链路 | CPU 不得逐字节复制 |

规模结论：**200–300 MHz 32 位 CPU、256–512 KB SRAM、512 KB–1 MB Flash、集成
USB3 5 Gbit/s、≥200 MB/s MCU↔FPGA 链路、DMA、硬件 CRC/流控路径** 是舒适的。
MCU 需要为 USB3 栈加协议/包管理留余量，但不需要 1 GHz 应用处理器。

- **CH32H417QEU6**（400 + 160 MHz、896 KB SRAM、960 KB Flash、UHSIF 约
  500 MB/s）约为 CPU 需求的 1.5–2 倍、链路需求的 2 倍，但约 $6，性价比很强；
  还为 PHP、PHEE 和诊断留了余量。
- **CH569**（120 MHz、128 KB SRAM、448 KB Flash、1.2 Gbit/s SerDes/HSPI）
  低于 200 MB/s 加包管理的舒适点；只用于低吞吐变体。
- **FX3**（200 MHz ARM9、512 KB SRAM、GPIF II 约 400 MB/s）满足流需求，但
  CPU/Flash 余量较小，且需要外部固件存储。

### 1.4 性价比甜点

下表仅按 LUT 分档；BSRAM/I/O 会改变匹配度，详细模型已说明。

| 档位 | 例子 | 匹配度 | 相对成本 |
| --- | --- | --- | --- |
| 约 23K LUT | GW5A-25 | 偏紧；无 SerDes；约 1 Mb BSRAM | 最低 |
| **35K–45K LUT** | **ECP5-45、Artix-7 35T、Certus-NX-40、Spartan-7 50** | **基线最佳匹配** | **中等** |
| 约 60K LUT | GW5AT-60、ECP5-85、Artix-7 50T | 安全，高一档；I/O/SerDes 更多 | 较高 |
| 80K+ LUT | AU7P、MPF100T、Ti120 | 高端；仅用于 3.2 GSa/s、10G 链路或可靠性 | 最高 |

对基线，仅看 LUT 时 **35K–45K LUT** 是性价比甜点。但
[v2-resource-estimate.md](v2-resource-estimate.md) 的详细模型显示，GW5AT-60 在
30% 余量下 LUT 38.1%、BSRAM 70.5%、DSP 2.2%、I/O 57.9%。算上 BSRAM 和 I/O，
ECP5-45（BSRAM 77%）、Artix-7 35T（BSRAM 83%、I/O 89%）偏紧，GW5A-25 放不下
默认模型。因此 GW5AT-60 是合理匹配，不是大幅超越；已确认。跨厂商 35K–45K 器件
保留为退路，不是改选理由。

## 2. MCU 候选

| 候选 | CPU / 存储 | USB | MCU↔FPGA 链路 | 封装/备注 | 主要风险 |
| --- | --- | --- | --- | --- | --- |
| **WCH CH32H417** | 双核青稞 RISC-V V5F 400 MHz + V3F 144–160 MHz；896 KB SRAM（128 KB ITCM + 256 KB DTCM + 512 KB 共享）；960 KB CodeFlash；56 KB bootloader | USB 3.2 Gen 1 5 Gbit/s + USB2 HS/FS OTG；Type-C/PD；实测单端点约 447–450 MB/s，双工约 420 MB/s | UHSIF 32 位最高 125 MHz，8/16/32 位，理论约 500 MB/s，实测约 428–440 MB/s | QFN128/88/68/60×6；参考价约 $6；MounRiver Studio / RISC-V GCC；WCH-LinkE；openwch SDK | 生态较年轻；社区报告 UHSIF 存在 line/channel 异常；USB3 驱动/WinUSB；文档和长期供应需验证 |
| **WCH CH569** | RISC-V3A 120 MHz；448 KB CodeFlash + 32 KB DataFlash + 24 KB boot；16 KB + 最高 96 KB RAM | USB3.0 5 Gbit/s + USB2 HS | 1.2 Gbit/s SerDes；128 位 DMA；HSPI | QFN68；低成本 | CPU/RAM/回传可能低于 200 MB/s 基线；适合低成本变体 |
| **Infineon FX3（CYUSB3014）** | ARM926EJ-S 200 MHz；512 KB SRAM；无内部 Flash（固件在 RAM/I²C EEPROM/SPI） | USB3 Gen 1 5 Gbit/s + USB2 | GPIF II 32 位最高 100 MHz，约 400 MB/s | 121-BGA；SDK 成熟；CyUSB3 已签名驱动 | CPU 较老、固件需外部存储、BGA、包管理/协议余量较小 |
| **Infineon FX10** | 双核 Cortex-M4F/M0+；512 KB Flash；128 KB SRAM + 1 MB 数据缓冲 | USB 3.2 Gen 2 10 Gbit/s；USB-C 方向检测/flip-mux | 16 lane LVDS @1.25 Gbit/s；32 位 LVCMOS @160 MHz DDR；2× QSPI | 10×10 BGA；7 个 SCB；加密加速器 | 成本、BGA、10 Gbit/s 可能超出需求；启动更复杂 |
| **Infineon FX20** | 双核 Cortex-M4/M0+；512 KB Flash；128 KB SRAM + 1 MB 缓冲 | USB 3.2 Gen 2×2 20 Gbit/s | 高带宽 LVDS/LVCMOS | BGA | 对 USB3.0 过重；成本/功耗 |
| **STM32MP2（如 STM32MP25）** | Cortex-A35 + Cortex-M33；可跑 Linux | USB3 DWC3 | 通过 FMC/SPI 等外接 FPGA | BGA；Linux BSP | 应用处理器而非裸机 MCU；软件复杂度高得多 |

说明：

- CH32H417 是目前找到的唯一低成本、同时具备集成 5 Gbit/s USB3 PHY、500 MB/s
  并口和 896 KB SRAM 双核 CPU 的候选，最接近“USB3 MCU + FPGA”。但仍需台架
  验证：UHSIF 吞吐/延迟、USB3 驱动、勘误和工具链成熟度。
- FX3 是成熟、文档充分的备选。400 MB/s GPIF II 和已签名驱动降低集成风险，但
  ARM9 和 512 KB SRAM 留给包管理与协议栈的余量较小。
- FX10/FX20 适合后续需要 10/20 Gbit/s 或标准类复合设备的场景；对首块 USB3.0
  板很可能过重。
- USB3 桥接 + 独立 MCU（例如 FT601 + RP2350）技术上可行，但不符合“USB3 MCU”
  方向且多一颗芯片。仅在集成 MCU 无法通过验证时作为备选。

### 2.1 CH32H417 具体型号

| 型号 | 封装 / GPIO | UHSIF | SerDes | Type-C/PD | 适用性 |
| --- | --- | --- | --- | --- | --- |
| **CH32H417QEU6** | QFN128 / 95 | 完整 32 位 125 MHz | 有 | 有 | **首选**；引脚足够 UHSIF、控制、供电/测量和调试 |
| CH32H417MEU6 | QFN88 / 65 | 完整 | 有 | 有 | 引脚预算够时的紧凑备选；单 QSPI、8/16 位 FMC、无 SDIO |
| CH32H417WEU6 | QFN68 / 50 | 不完整 | 无 | 无 | 不适合完整 UHSIF + Type-C 设计 |
| CH32H416RDU6 | QFN60 / 48 | 无 | 无 | 有 | 无 UHSIF；不适用 |
| CH32H415 | QFN60 / 54 | 无 | 无 | 待确认 | 无 USB3；不适用 |

为什么首选 QEU6：

- 32 位 UHSIF 加若干控制/时钟、USB-C/PD、FPGA 配置、供电/测量、目标控制和调试，
  可能占用 60–80 个 GPIO。[无线与充电方案](v2-wifi-power.md)在共享 I²C 时增加
  7 根无线信号和 2 根充电控制/中断信号，合计约 69–89/95。即使未校核复用，
  也已超过 MEU6 的 65 个 GPIO。
- QEU6 具备完整 UHSIF、SerDes、双 QSPI、SDIO 和 FSMC/SDRAM。MEU6 去掉 SDIO 和
  一个 QSPI；WEU6 的 UHSIF 标注为不完整，且没有 SerDes/Type-C，不适合作为首板
  基础。
- QEU6 的 QFN128 比 BGA 更适合首板布线与返修，同时引脚充足。

MEU6 只应在引脚/资源预算确定后作为降本变体。完整架构不要使用 WEU6、H416 或
H415。

其他 WCH 系列也已检查，未入围：CH32V307/CH32F207 等只有 USB2；CH569/CH565 有
USB3，但 CPU、RAM 和回传较低。它们都不如 CH32H417QEU6 匹配首板需求。

### 动态加载影响

PHP 需要带 Bank 切换的 bootloader，或 MPU 隔离的模块 ABI：

- **CH32H417：** WCH 提供 IAP bootloader，社区项目通过 USB HID 更新应用。首板
  按 `full-image` 路径处理；模块加载没有文档。IAP 流程证明现场替换应用可行。
- **FX3：** 固件由上位机加载到 RAM，可存入外部 I²C EEPROM/SPI Flash。这是
  `full-image` 路径，无 MPU；bootloader/恢复设计必须外置。
- **FX10/FX20：** 内部 Flash 和双 CPU；需确认厂商对双 Bank 更新、安全启动和
  MPU 的支持。首板很可能仍是 `full-image`。
- **CH569：** 确认 IAP/bootloader 支持和 RAM 预算；很可能只支持 `full-image`。

结论：首板按 PHP `full-image`（双 Bank 或 bootloader）规划；`module`/`xip` 在
MCU 与 MPU/ABI 设计验证后再加。

## 3. FPGA 候选

| 候选 | 逻辑/存储 | DSP / SerDes | 存储/I/O | 工具链/备注 | 主要风险 |
| --- | --- | --- | --- | --- | --- |
| **Lattice ECP5-85** | 84K LUT；3.7 Mb BRAM | 156 DSP；无 SerDes（LFE5U）；4×3.2 Gbit/s（LFE5UM）；4×5 Gbit/s（LFE5UM5G） | DDR3 800；205 I/O（BG381） | Diamond/Radiant；开源 nextpnr-ecp5/Trellis；LFE5U-85F-6BG381C 约 $24.68 | 40 nm 级较老；-6 最慢；需验证 125 MHz/DDR3 时序 |
| **Gowin GW5AT-60** | 59.9K LUT4；2.1 Mb BSRAM + 468 Kb SSRAM | 118 DSP；4× 12.5 Gbit/s SerDes；PCIe 2.0 | DDR3 最高 1333 Mbit/s | Gowin EDA；22 nm；中国供应 | 工具链/IP 成熟度；文档；高速信号完整性 |
| **Gowin GW5A-25** | 23K LUT4；约 1.0 Mb BSRAM + 118 Kb SSRAM | 28 DSP；无高速 SerDes（Arora V 非 T） | DDR3 最高 1066 Mbit/s | Gowin EDA；22 nm；低成本 | 对 PHEE + 采集 + DDR 可能偏紧；无 SerDes |
| **AMD Artix-7 50T** | 52K 逻辑单元；2.7 Mb RAM | 120 DSP；4× 6.6 Gbit/s GTP | DDR3；150+ I/O | Vivado；28 nm；成熟 | 工艺较老；成本；但支持非常成熟 |
| **AMD Spartan UltraScale+ SU35P** | 36K 系统逻辑单元；16K CLB LUT；1.93 Mb RAM | 48 DSP；收发器数量随型号 | 304 I/O；16 nm | Vivado；新系列 | 较新、验证较少；需确认收发器和存储控制器选项 |
| **Efinix Titanium Ti60** | 62K 逻辑单元；2.6 Mb 嵌入式 RAM | 160 DSP；16 Gbit/s SerDes | LPDDR4/DDR4 级；HSIO 最高 1.5 Gbit/s | Efinity；16 nm；低功耗 | 生态较小；工具链/IP 可得性 |

说明：

- PHEE + 采集 + 32 位 125 MHz MCU 链路不需要很大 FPGA。25K–60K LUT 可能是合适
  区间；DDR 控制器和 I/O 数量可能比原始逻辑更影响选型。
- 若 MCU 链路是 32 位 125 MHz（500 MB/s），FPGA 需要可靠的 125 MHz 并口和足够
  的 BRAM/FIFO 吸收突发。SerDes 不是必需，但对未来更高速链路或外部触发/时钟
  有用。
- ECP5-85 吸引人之处是开源工具链和长期熟悉度；GW5AT-60 提供更多 SerDes 和中国
  供应；Artix-7 50T 是 Vivado 最低风险路径；Ti60 是低功耗备选。决策应跟随资源
  估算和 MCU 选择。

### 3.1 GW5AT 具体型号

| 型号 | LUT4 | BSRAM | DSP | 收发器 | 封装 / I/O | 适用性 |
| --- | --- | --- | --- | --- | --- | --- |
| GW5AT-15 | 15,120 | 630 Kb | 34 | 4× 10 Gbit/s | MG132 8×8 MBGA，53 I/O；CS130F WLCSP | I/O 太少，放不下 32 位 UHSIF + DDR3 + 目标 I/O；不作首选 |
| **GW5AT-60** | 59,904 | 2,124 Kb | 118 | 4× 12.5 Gbit/s | PG484A 23×23 PBGA，297 I/O；CS234 WLCSP，132 I/O | **首选：PG484A**；逻辑、存储、SerDes 和 I/O 平衡 |
| GW5AT-75 | 86,688 | 4,608 Kb | 213 | 8× 12.5 Gbit/s | 更大 PBGA；待确认 | PHEE + 采集超出 GW5AT-60 时的备选 |
| GW5AT-138 | 138,240 | 6,120 Kb | 298 | 8× 12.5 Gbit/s | 更大 PBGA；待确认 | 对首板很可能过重 |
| GW5A-25 | 23,040 | 1,008 Kb | 28 | 无（Arora V 非 T） | QFN/PBGA 选项；待确认 | 成本低，但无 SerDes、余量有限 |
| GW5AST-138 | 138,240 | 6,120 Kb | 298 | 8× 12.5 Gbit/s | PBGA；待确认 | 含硬核 RISC-V AE350，违反“FPGA 内无 CPU”规则且没必要 |

为什么选 GW5AT-60 的 PG484A：

- 59.9K LUT4、2.1 Mb BSRAM 和 118 DSP 对 PHEE、采集、触发、编解码、DDR 控制器
  和 MCU 链路是合理预算；再大则成本和功耗上升。
- PG484A 提供 297 个用户 I/O（143 对 LVDS）和 4 个收发器，足以容纳 32 位 UHSIF、
  DDR3、目标 I/O、触发和调试。CS234 WLCSP 只有 132 I/O，且首板贴装/返修困难。
- GW5AT-15 的 8×8 封装只有 53 I/O；GW5AT-75/138 是资源估算变大后的退路。
  GW5A-25 没有 SerDes，PHEE + 采集可能偏紧。GW5AST-138 带硬核 RISC-V，与
  “FPGA 内无 CPU”规则冲突。

更老的 Gowin GW2A/GW1N 系列缺少 Arora V 的 12.5 Gbit/s SerDes 和 DDR3 余量，
未入围。GW5A-25 是低成本无 SerDes 选项，GW5AST-138 因硬核 CPU 排除。

### 3.2 信号预算

粗略的接口预算说明为什么 I/O 数量重要。这不是引脚分配；地、回流和备用引脚未计。

| 组 | 大致信号 | 大致 FPGA I/O | 电压 | 说明 |
| --- | --- | --- | --- | --- |
| UHSIF 到 MCU | 32 数据 + PCLK + 2 控制 + 2 ready/IRQ | 37 | 1.8 或 3.3 V | 125 MHz；等长并口 |
| DDR3 x16 | 16 DQ + 2 DQS + 2 DM + 14 地址 + 3 bank + 4 命令 + 2 CK + 2 CKE/ODT + 1 复位 | 约 46 | 1.5 V | 阻抗控制；fly-by/端接 |
| 目标 I/O | 16–32 口 ×2（分离 TX/RX）+ 2 触发 + 2 时钟 | 36–68 | 3.3 V | 独立 TX/RX buffer；TX enable 来自外置 GPIO expander |
| FPGA 配置 | QSPI 4–6 + done/init 2 + JTAG 4 | 约 12 | 1.8/3.3 V | MCU 可编程/校验 |
| 供电/测量 | I2C 2 + 告警 2 + 使能 4 | 约 8 | 3.3 V | MCU 侧 |
| 调试/时钟 | SWD 2 + UART 2 + 时钟 2–4 | 约 8 | 3.3 V | 服务访问 |
| **合计** | | **约 130–150** | | 另加地和备用 |

这偏向具有约 150+ 可用 I/O 的器件。150 I/O 的 Artix-7 50T 在算上 DDR3 和目标
I/O 后可以工作但偏紧；GW5AT-60 PG484A（297）、ECP5-85（365）、Spartan US+
SU35P（304）、PolarFire MPF100T（284）和 Ti120（284）余量更大。

### 3.3 UHSIF 信号草图

CH32H417 UHSIF 的代表性信号；布局前需按 WCH EVT UHSIF 时序手册确认准确名称、
极性和时序。

| 组 | 代表信号 | 方向 | 说明 |
| --- | --- | --- | --- |
| 数据 | `D[31:0]` | 双向 | 125 MHz；优先 1.8 V bank，3.3 V 仅在信号完整性验证后使用 |
| 时钟 | `PCLK` | 主 → 从 | 源同步；与数据等长 |
| 控制 | `CS#`、`WR#`、`RD#` | 主 → 从 | 按 WCH 时序满足 setup/hold；放在同一 FPGA bank |
| 状态 | `READY`/`RDNE`、`AE`/`AF` | 从 → 主 | 流控；不要忽略背压 |
| 帧 | `EOP#` | 双向 | 包边界 |
| 中断 | `IRQ` | FPGA → MCU | 事件/doorbell；与数据总线分开 |
| 线选 | `Line0`–`Line3` | 主 | 可选多通道；需验证独立工作 |

布局建议（暂定）：32 位总线和 PCLK 放在同一 FPGA I/O bank，125 MHz 优先 1.8 V，
使用串阻（例如 22–33 Ω）和连续地回流，避免换层，并按 8 ns 周期的一小部分做等长。
这些是布局目标，不是已验证数值。

### 3.4 信号级 FPGA 替代

“更好”不是单一维度。下表比较 MCU 链路、DDR 采集、目标 I/O 和未来余量真正相关的
具体接口。

| FPGA | 逻辑/BRAM | SerDes/收发器 | DDR | I/O 与电压 | 封装 | 信号级适配 |
| --- | --- | --- | --- | --- | --- | --- |
| **Lattice ECP5-5G-85** | 84K LUT；3.7 Mb BRAM；156 DSP | 4× 5 Gbit/s；PCIe Gen2 | DDR3 最高 800 Mbit/s | 365 I/O；3.3/2.5/1.8/1.5/1.2 V | 10×10 mm 级 | 开源工具链；SerDes/DDR 低于 GW5AT-60 |
| **Gowin GW5AT-60** | 59.9K LUT4；2.1 Mb BSRAM；118 DSP | 4× 12.5 Gbit/s；PCIe 2.0 | DDR3（速率待定） | 297 I/O；143 对 LVDS；bank 到 3.3 V | 23×23 mm PG484A | 成本/中国供应基线；I/O 和 SerDes 好 |
| **Gowin GW5AT-60（UG225）** | 59.9K LUT4；2.1 Mb BSRAM；118 DSP | 4× 10.3125 Gbit/s | 常见开发板为 DDR3 x16 | 113 用户 I/O | 13×13 mm UG225 | 仅缩减/开发板；132 原始基线 I/O 放不下（16 位 UHSIF + 8 个分离 TX/RX 口可放） |
| **AMD Artix-7 50T** | 52K 逻辑；2.7 Mb RAM；120 DSP | 4× 6.6 Gbit/s GTP；PCIe Gen2 | DDR3（MIG） | 约 150 I/O；3.3 V HD | 15×15/23×23 mm | 成熟；I/O 对完整预算偏紧 |
| **AMD Artix UltraScale+ AU7P** | 81.9K 系统逻辑；37.4K CLB LUT；3.8 Mb BRAM；216 DSP | 4× GTH，12.5–16.3 Gbit/s；PCIe Gen4 | DDR4 通过 MIG（未见硬核控制器） | 104 HP + 144 HD；HD 到 3.3 V | 9×9 mm 级 | **主要信号升级**；16 nm、SerDes 更好、封装小；成本/BGA |
| **AMD Spartan UltraScale+ SU35P** | 35.7K 系统逻辑；16.3K CLB LUT；1.7 Mb BRAM；48 DSP | 无 | 无硬核存储控制器；DDR3 走软 IP（需验证） | 52 HP + 252 HD；HD 到 3.3 V | 小 BGA | 3.3 V I/O 多、成本低；无 SerDes/硬核 DDR |
| **Microchip PolarFire MPF100T** | 109K LE；7.6 Mb RAM；336 math | 8× 12.7 Gbit/s；PCIe Gen2 | DDR4/DDR3/LPDDR3 | 284 I/O；1.6 Gbit/s I/O | 484 FBGA | Flash 工艺、抗 SEU、静态功耗低；贵/Libero |
| **Efinix Titanium Ti120** | 120K LUT4；9.2 Mb BRAM；448 DSP | 8× 16 Gbit/s | LPDDR4 x32 | 284 I/O；HSIO 1.5 Gbit/s | 16 nm；封装待定 | 存储/SerDes 强；生态较小 |
| **Gowin GW5AT-75** | 86.7K LUT4；4.6 Mb BSRAM；213 DSP | 8× 12.5 Gbit/s | DDR3（速率待定） | 更大 PBGA；更多 I/O | 更大 PBGA | 60K LUT4/2.1 Mb 不够时的退路 |

**信号级结论：**

- 对当前 **32 位 UHSIF + DDR3 + 目标 I/O** 设计，GW5AT-60 PG484A 已经足够宽裕；
  UHSIF 不需要 SerDes。
- **Artix UltraScale+ AU7P** 是“信号更好”的最强候选：16 nm、12.5–16.3 Gbit/s
  GTH、PCIe Gen4、3.8 Mb BRAM、216 DSP、248 I/O，9×9 mm 级封装。如果 SerDes
  质量、未来 10 Gbit/s 链路或 DSP/BRAM 余量重要，它是自然升级。成本更高，需要
  Vivado；DDR4 通过 MIG 而非硬核控制器。**AU10P** 是需要更多收发器、DSP 或
  I/O 时的下一步。
- **PolarFire MPF100T** 是可靠性/安全选择（Flash、抗 SEU、低静态功耗、12.7 Gbit/s、
  7.6 Mb RAM），但贵、用 Libero、484 球封装。
- **Spartan UltraScale+ SU35P** 只有在 3.3 V 目标接口占主导时才有吸引力：252 个
  HD I/O，但无 SerDes、无硬核 DDR 控制器。
- **ECP5-5G-85** 仍是开源工具链选择；**Ti120/GW5AT-75** 是存储/SerDes 增长路径。

未入围：Lattice Certus-NX-40（39K 逻辑、1.5 Mb sysMEM、1.25 Gbit/s SerDes、
DDR3/LPDDR3 1066 x16、192 I/O）余量小于 GW5AT-60；Lattice Avant-E/Avant-X
（25 Gbit/s 级）和 Altera Agilex 5（下一代）更大、更贵，对首板过重；Efinix
Ti60 无 SerDes、无硬核 DDR 控制器。

选型已确认。下一步是在 GW5AT-60 上综合 PHEE + 采集骨架，并与规划模型对比；
AU7P、MPF100T 和 35K–45K 器件保留为退路，只有在基线资源/封装/信号完整性检查
失败时才启用。

### 3.5 国产优先供货表

完整基线含分离 TX/RX 3.3 V 端口（TX enable 走外置 GPIO expander）需要 132 个
FPGA I/O。如果 GW5AT-LV60PG484 难买，优先
看国内实际有货的器件：

| 器件 | 逻辑/BRAM | DSP | SerDes | 用户 I/O | 封装 | 价格/供货 | 判断 |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| **Pango PGL50H-6IFBG484** | 51.4K LUT4 / 2.4 Mb | 84 | 4× 6.375 Gbit/s；PCIe Gen2×4 | **304** | FBG484 23×23 | 约 ¥106–145；ICKey 4.8K+ 库存 | **国产全能首选** |
| **Gowin GW5A-60** | 60K LUT4 / 2.1 Mb | 118 | 无 | 205–226 | UG324A 15×15 | Gowin EDA；询价/库存 | Gowin 小封装首选 |
| **Gowin GW2A-55** | 54.7K LUT4 / 2.5 Mb | 40 | 1.25 Gbit/s 级 | 依封装 | PG484 等 | 低价、较老 55 nm | 预算选项；确认封装 I/O/DDR3 |
| **Anlogic EG4S20** | 19.6K LUT / 1 Mb | 29 | 无 | 193 | BG256 | 约 ¥88 | 完整 64 规则设计太小 |
| **Pango PGL25G** | 27K LUT4 / 1.08 Mb | 40 | 无 | 132 | BG324 | 低价 | LUT/BRAM 都太紧 |
| **Efinix Ti60** | 62K LE / 2.6 Mb | 160 | 无 | 169 | F225 | 开发板约 ¥3794 | I/O 紧、不划算 |
| **Gowin GW5AT-60 UG225** | 59.9K LUT4 / 2.1 Mb | 118 | 4× 10.3125 Gbit/s | 113 | UG225 13×13 | 开发板 | 仅缩减 |

**PGL50H 是最突出的国产选择**：51,360 LUT4、2,412 Kb BSRAM、84 DSP、304 I/O、
4×6.375 Gbit/s HSST、DDR3 800、484 球 23×23 封装，约 ¥106–145，且数千片库存。
132 原始 / 172 含余量占 304 的 43.4% / 56.6%；LUT 44.4%、BRAM 62.1%、
DSP 3.1%，余量舒适。工具链是 Pango Design Suite（PDS）；ALINX/Tronlong 有
P50 核心板/开发板。

**GW5A-60** 是 Gowin 路线：60K LUT4、2.1 Mb BSRAM、118 DSP、205–226 I/O、
15×15 封装、无 SerDes（UHSIF 不需要），Gowin EDA。172 含余量下 I/O 76.1–83.9%、
BSRAM 70.5%，能放下；想要 Gowin 工具链和小封装就选它。

**GW2A-55** 是低价老选项：54.7K LUT4、2.5 Mb BSRAM、只有 40 DSP、55 nm；
需确认 PG484 封装 I/O 和 DDR3 支持。

完整基线放不下：**EG4S20**（19.6K LUT、1 Mb BRAM）和 **PGL25G**（27K LUT、
1.08 Mb）。**Efinix Ti60** 有 169 I/O、无 SerDes，132 原始 I/O 能占 169 的 78.1%，但 30% 含余量 172/169=101.8%，余量
很小，开发板也贵。

国产缺货时的进口/成熟替代：**ECP5-85 LFE5U-85F-6BG381**（205 I/O、无 SerDes、
约 $24.68）、**Artix-7 50T CSG324**（210 I/O）、**Spartan-7 50 CSGA324**
（250 I/O、无 SerDes）。UG225 仍是缩减/开发板选项。

### 3.6 决策指引

| 如果优先考虑…… | 倾向…… | 原因 |
| --- | --- | --- |
| 最低成本/中国供应 | **GW5AT-60 PG484A** | I/O 好、4×12.5 Gbit/s、DDR3、本地供应；确认基线 |
| 最佳 SerDes/未来 10 Gbit/s | **Artix UltraScale+ AU7P** | 16 nm、12.5–16.3 Gbit/s GTH、PCIe Gen4、3.8 Mb BRAM、9×9 mm 级 |
| 开源 FPGA 工具链 | **ECP5-5G-85** | nextpnr/Trellis；84K LUT、3.7 Mb BRAM、4×5 Gbit/s；DDR3 800 Mbit/s |
| 可靠性/安全/低静态功耗 | **PolarFire MPF100T** | Flash 工艺、抗 SEU、8×12.7 Gbit/s、7.6 Mb RAM、DDR4/DDR3 |
| 3.3 V 目标 I/O/低成本 | **Spartan US+ SU35P** | 252 个 3.3 V HD I/O；无 SerDes、无硬核 DDR 控制器 |
| 存储/SerDes 增长 | **Efinix Ti120** 或 **GW5AT-75** | 9.2 Mb BRAM/8×16 Gbit/s，或 86.7K LUT4/8×12.5 Gbit/s |
| 成熟生态/最低风险 | **Artix-7 50T + FX3** | Vivado、成熟 USB3；逻辑/I/O 余量较低 |

此表是决策辅助，不是排名。对当前 UHSIF + DDR3 + 目标 I/O 设计，GW5AT-60 仍是
最低风险的价值选择；AU7P 是信号升级，MPF100T 是可靠性升级。

### 3.7 PGL50H-6IFBG484 详细评估

PGL50H 是 Logos 系列（40 nm），I/O/BRAM 组合很适合这台仪器：

| 项目 | PGL50H-6IFBG484 |
| --- | --- |
| 逻辑 | 42,800 LUT5 = **51,360 LUT4**；64,200 FF |
| 存储 | 544 Kb 分布式 RAM；134 × 18 Kb DRM = **2,412 Kb BSRAM** |
| DSP | 84 APM（18×18） |
| I/O | **304** 最大用户 I/O；4 路 HSST 6.375 Gbit/s |
| PCIe | Gen2 ×4 硬核 |
| 存储控制器 | **无硬核 DDR 控制器**；DDR3 走 Pango 软 IP（ALINX P50 板跑 DDR3 800 Mbps，32 位） |
| 封装 | FBG484，23×23 mm，1.0 mm 间距，工业级 -6 |
| 电源 | VCC 内核 **1.2 V**，VCCAUX 3.3/2.5 V，VCCIO 1.2–3.3 V，VVCCA_LANE/PLL 1.2 V |
| 配置 | QSPI/SPI/JTAG，Pango PDS |
| 价格/库存 | **立创 ¥108.97**（用户确认）；其他渠道约 ¥106–145，数千片库存 |

按 132 原始 / 172 含余量预算：

- LUT **44.4%**、BSRAM **62.1%**、DSP **3.1%**、I/O **56.6%**。
- 304 I/O 足够 16 个分离 TX/RX 口（32 脚）+ 触发/时钟 + 配置；P50 核心板引出
  195 个 3.3 V I/O、113 个电压可调 I/O、12 个 1.5 V I/O。
- 2.4 Mb BSRAM 比 GW5AT-60（2.1 Mb）余量更大；84 DSP 足够。

注意：

- **没有硬核 DDR 控制器。** DDR3 是软 IP，要占 LUT/BRAM 并验证时序；资源估算里
  4K LUT 的软控制器只是占位。
- **40 nm、1.2 V 内核。** 功耗/热高于 22 nm GW5A/GW5AT；23×23 mm、1.0 mm 间距
  BGA 需要认真做 PCB。我们的板确认采用**六层板**，需验证叠层和扇出能收敛时序
  （ALINX P50 核心板是 14 层）。
- **Pango PDS 工具链**，不是 Gowin/Vivado；DDR3/PCIe IP 是厂商专用。
- 无 ADC、无硬核存储控制器；对当前数字设计不是问题。
- 4 路 HSST 是未来余量，并行 UHSIF 用不到。

**建议：** 如果接受 PDS 和 23×23 BGA，PGL50H 现在是**国产首选**：I/O/BRAM 比
GW5AT-60 多，价格/供货比 PG484A 好。GW5A-60 仍是 Gowin/小封装备选；UG225 仅
缩减版。

## 4. 候选组合

| 组合 | MCU 链路 | 优势 | 劣势 |
| --- | --- | --- | --- |
| **A：CH32H417QEU6 + GW5AT-60 PG484A** | UHSIF 32 位 125 MHz，约 500 MB/s | **确认基线**；低成本、中国供应、USB3 + 12.5 Gbit/s SerDes、297 I/O | WCH/Gowin 生态与勘误风险；PG484A 是较大 BGA |
| **B：CH32H417QEU6 + Artix UltraScale+ AU7P** | UHSIF 32 位 125 MHz，约 500 MB/s | **信号升级**；16 nm、12.5–16.3 Gbit/s GTH、PCIe Gen4、3.8 Mb BRAM、216 DSP、9×9 mm 级 | 成本更高；BGA；Vivado；DDR4 走 MIG，未见硬核控制器 |
| **C：CH32H417QEU6 + ECP5-5G-85** | UHSIF 32 位 125 MHz，约 500 MB/s | 开源 FPGA 工具链；84K LUT、3.7 Mb BRAM、4×5 Gbit/s、DDR3 800 Mbit/s | SerDes/DDR 较低；工艺较老；只有 5 Gbit/s |
| **D：CH32H417QEU6 + PolarFire MPF100T** | UHSIF 32 位 125 MHz，约 500 MB/s | Flash 工艺、抗 SEU、低静态功耗；8×12.7 Gbit/s、7.6 Mb RAM、DDR4 | 贵；Libero；484 球 BGA |
| **E：CH32H417QEU6 + Spartan US+ SU35P** | UHSIF 32 位 125 MHz，约 500 MB/s | 3.3 V I/O 多（252 HD）、成本低、16 nm | 无 SerDes；无硬核 DDR 控制器；35.7K 逻辑/1.7 Mb BRAM 可能偏紧 |
| **F：FX3 + Artix-7 50T** | GPIF II 32 位 100 MHz，约 400 MB/s | USB3 与 FPGA 都成熟、已签名驱动、Vivado | 成本较高、BGA、ARM9/SRAM 限制、工艺较老、150 I/O 偏紧 |
| **G：FX10 + Artix-7/ECP5** | 16 lane LVDS 或 32 位 LVCMOS | 10 Gbit/s 未来、标准类选项 | 成本、BGA、复杂度、对首板过重 |
| **H：CH569 + GW5A-25** | SerDes/HSPI，较低吞吐 | 成本最低 | 很可能达不到 200 MB/s 和 PHEE/采集余量 |

**A 是确认基线**（2026-12-07）。**B（AU7P）** 是主要升级候选，**D（PolarFire）**
是可靠性/安全替代；只有基线资源/封装/信号完整性检查失败时才启用。

## 5. 仍需的数据

### MCU

- CH32H417QEU6：与 FPGA 实测的 UHSIF 持续吞吐和延迟，而非仅回环；1 GiB USB3
  批量稳定性；Windows/Linux/macOS 驱动路径；勘误列表；QFN128 热性能；批量
  价格/库存；工具链对位置无关模块或双 Bank 固件的支持。
- CH32H417QEU6 vs MEU6：最终引脚预算对比；确认 QEU6 多出的 30 个 GPIO 是否值得
  更大封装和成本。
- CH569：实际 HSPI/SerDes 吞吐；USB3 + 协议的 CPU 余量；RAM 预算。
- FX3：固件加载策略与 Flash/EEPROM BOM；PHP 的 CPU 余量；与所选 FPGA 的 GPIF II
  时序。
- FX10/FX20：价格、功耗、BGA 贴装、LVDS/LVCMOS 链路长度、FPGA 侧 SDK 示例。

### FPGA

- GW5AT-60 PG484A：PHEE + 采集 + DDR + 编解码 + 32 位 UHSIF 的资源估算；该
  器件/封装的 DDR3 最高速率；125 MHz 并口信号完整性；UHSIF I/O 电压
  （CH32H417 VIO18 1.2–3.3 V）与 GW5AT bank 电压匹配；工具链/IP 成熟度；配置
  时间与 bitstream 大小。
- GW5AT-60 vs GW5AT-75：60K LUT4 / 2.1 Mb BSRAM / 118 DSP 是否足够，还是需要
  75K 器件。
- UG225 封装：113 用户 I/O vs 132 原始基线；16 位 UHSIF + 8 个分离 TX/RX 口
  可放（100 I/O，13 备用）；16 口（116）和完整 32 位/16 口基线（132）放不下。
  确认 UG225
  开发板引出的 GPIO/排针；4 个 GPIO 或 5 对 LVDS 不够接 16/32 位 UHSIF 链路。
- ECP5-85、Artix-7 50T、Ti60：基线验证失败时的替代资源/工具链比较。
- DDR3/LPDDR4 布线与控制器 IP；板层叠和 125/160 MHz 信号完整性。
- Bitstream 认证/加密支持。
- 封装/热，以及目标 I/O、触发和 MCU 链路所需引脚数。

### 系统

- USB3 + MCU + FPGA + DDR 的端到端吞吐，而不只是各模块。
- 触发延迟与时间戳精度。
- USB-C 总线供电 vs 外部供电的功耗预算；目标供电需求。
- EMC/ESD 与 USB-IF 预扫描。

## 6. 来源

访问日期：2026-12-07。

- WCH CH32H417 产品页：
  <https://www.wch.cn/products/ch32h417.html>
- WCH CH32H417 开放 SDK：
  <https://github.com/openwch/ch32h417>
- CH32H417 引脚/型号对比：
  <https://ch32-riscv-ug.github.io/ch32-device-data/pins.html?chip=CH32H417>
- CH32H417 数据手册：
  <https://www.wch.cn/downloads/CH32H417DS0_PDF.html>
- CH32H417 概览与实测吞吐：
  <https://www.cnx-software.com/2026/01/03/wch-ch32h417-dual-core-risc-v-mcu-offers-usb-3-0-500-mb-s-uhsif-and-fast-ethernet-interfaces/>
- WCH CH569 产品页：
  <https://www.wch.cn/products/CH569.html>
- Infineon FX3 产品简介：
  <https://www.infineon.com/dgdl/Infineon-EZ-USB_FX3_USB_3.0_Peripheral_Controller_Product_Overview-ProductBrief-v07_00-EN.pdf>
- Infineon FX10/FX5N 产品页：
  <https://www.infineon.com/products/universal-serial-bus/usb-3-2-peripheral-controllers/ez-usb-fx10-fx5n-usb-10-gbps-peripheral-controller>
- Lattice ECP5 产品页：
  <https://www.latticesemi.com/Products/FPGAandCPLD/ECP5>
- Lattice Certus-NX：
  <https://www.latticesemi.com/Products/FPGAandCPLD/Certus-NX>
- Lattice Avant：
  <https://www.latticesemi.com/Products/FPGAandCPLD/Avant>
- Altera Agilex 5：
  <https://www.altera.com/products/fpga/agilex/agilex-5>
- Gowin Arora V：
  <https://www.gowinsemi.com/en/product/arora-v-fpga/>
- Gowin GW5A-60：
  <https://qscompute.com/products/fpga-boards/gowin-arora-v-gw5a-60/>
- 紫光同创 PGL50H-6IFBG484（立创）：
  <https://www.lcsc.com/product-detail/C48982675.html>
- 紫光同创 PGL50H P50 核心板：
  <https://www.alinx.com/detail/304.html>
- 安路 EG4S20BG256：
  <https://item.ickey.cn/ic/19113-643784616.html>
- Gowin GW5AT 数据手册：
  <https://lv.mouser.com/datasheet/2/1033/DS981_1_0E_GW5AT_series_of_FPGA_Products_Data_Shee-3366980.pdf>
- AMD Artix-7：
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-7.html>
- AMD Artix UltraScale+：
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-ultrascale-plus.html>
- AMD UltraScale 架构产品数据手册（DS890）：
  <https://docs.amd.com/v/u/en-US/ds890-ultrascale-overview>
- AMD Spartan UltraScale+：
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/spartan-ultrascale-plus.html>
- Microchip PolarFire：
  <https://www.microchip.com/en-us/products/fpgas-and-plds/fpgas/polarfire-fpgas>
- Efinix Titanium：
  <https://www.efinixinc.com/products-titanium.html>
- USB-IF USB 3.2：
  <https://www.usb.org/usb-32-0>
