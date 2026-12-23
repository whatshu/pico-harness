[English](../v2-io-driver-selection.md) · **简体中文**

# PicoHarness v2.0 I/O 驱动器选型

状态：**已选定**，2026-12-08；**2026-12-23 修订**。目标 FPGA：
PGL50H-6IFBG484（304 I/O，VCCIO 3.3 V）。目标 I/O **只有 3.3 V**；不做 5 V，
不做 1.2 V。

决定：**每个外置 I/O 口使用两个 FPGA 引脚** —— 一个输出（TX）、一个输入
（RX）。每口使用独立的发射器和接收器，同时连接到同一个外置端口引脚，因此输入
和输出可以**同时工作**，用于主动式探测。TX 的 enable 由**外置 GPIO expander**
控制，不占用 FPGA 引脚。不用电平转换器，也不占用 FPGA 方向引脚。PCB 确认采用
**六层板**（2026-12-23）。**全部有源前端电路留在主板**（正常尺寸，不受 Pico
外形限制）；受保护端口节点经 **BTB 连接器**引出到可更换的**无源 IO 小板**，
小板只做连接器/形态转换（其中一种方案是 Pico2 中层板：下层 GPIO 公接口直通、
上层 GPIO 母接口直通、中间 PCB 引出到 PH）。

## 1. 需求

- 16 路高速外置端口，100 MS/s。
- 每口支持输入/监听、输出/驱动，或两者同时（主动式探测），无换向死区。
- 目标只有 3.3 V CMOS。
- 每个端口 2 个 FPGA 引脚：TX 输出、RX 输入。TX enable 由外置 GPIO expander
  提供，节省高速 FPGA 引脚。
- 硬件不能把输入/输出焊死；软件控制 TX enable。
- 正常尺寸主板，通过 BTB 连接可更换的无源 IO 小板（可选 Pico2 中层板：下层
  GPIO 公接口直通、上层 GPIO 母接口直通、中间 PCB 引出到 PH）。
- 六层板；低成本、小 BOM、国内好买。
- 安全默认：上电、复位或看门狗时 TX 关闭，端口高阻。

## 2. 选定拓扑

```text
主板（有源前端）                                    |  BTB  |  IO 小板（无源）
FPGA TX 引脚 ──► TX buffer ── 33 Ω ──┐              |       |
  TX_EN（GPIO expander）──► OE      │              |       |
                                     ├─ 受保护端口节点 ──► [BTB] ──► 连接器 / PAD
FPGA RX 引脚 ◄── RX buffer ◄─────────┘              |       |
   （常使能，持续采样）                             |       |
   BAT54S 钳位到 3.3 V/GND；TPD4E1U06 ESD/TVS       |       |
```

- **TX 路径：** FPGA 输出引脚 → 三态发射器 → 33 Ω → 主板上的受保护端口节点。
  发射器 enable（`TX_EN`）来自外置 GPIO expander；关闭时输出高阻。
- **RX 路径：** 受保护端口节点 → 接收器/buffer（高阻输入，常使能）→ FPGA 输入
  引脚。无论 TX 开还是关，接收器都持续采样真实端口节点。
- **两路同时接在主板上的同一个端口节点。** 输入和输出可以同时运行：FPGA 驱动
  码型时还能立即回读真实线电平（**输出时持续采样**），这是主动式探测的基础。
  这与参考拓扑一致（`O`/`OE` → TX → Rs → PAD，PAD → RX → `I`，RX 常连接）；
  其中 `TX_EN` 按前述决定来自外置 GPIO expander。
- **BTB 边界：** 受保护端口节点（不是分开的 TX/RX）经 BTB 到无源 IO 小板。
  钳位/ESD、33 Ω 串阻、TX/RX buffer 和 GPIO expander 都留在主板。
- 不用电平转换器；只有 3.3 V。
- FPGA 上没有每口 `OE`/`DIR` 引脚。GPIO expander（通常挂在 MCU 的 I²C/SPI 总线
  上）驱动所有 `TX_EN`，不消耗 FPGA 引脚。
- 上电/复位时 GPIO expander 默认为输入/高阻；每个 `TX_EN` 加拉到关闭态的上拉/
  下拉电阻，配置前端口保持安全高阻。

## 3. BOM（16 路数据口，提案）

| 位号 | 器件 | 封装 | 数量 | 用途 |
| --- | --- | --- | ---: | --- |
| U_TX | `SN74LVC1G125`（或 `1G126`） | SOT-23-5 / SC-70 | 16 | 每口三态发射器；3.3 V，32 mA 级 |
| U_RX | `SN74LVC1G34` 或 `SN74LVC1G125`（OE 常使能） | SOT-23-5 / SC-70 | 16 | 高阻接收器/buffer；3.3 V，100 Mbps 级 |
| U_EXP | `PCAL6416A` / `PCA9555` 16 位 I²C expander，或两片 8 位 | TSSOP/QFN | 1–2 | 16 路数据口的 TX_EN；触发/时钟也要切换时增加位数或第二片 |
| U_ESD | `TPD4E1U06DCKR` | SOT-363 | 4 | 连接器侧 4 通道 ESD/TVS |
| D | `BAT54S` | SOT-23 | 16 | 端口节点钳位到 3.3 V/GND |
| R_TX | 33 Ω 1% | 0402 | 16 | TX 源端串阻 / 争用限流 |
| R_EN | 拉到关闭态的上/下拉 | 0402 | 16 | POR/复位时保持 TX buffer 关闭 |
| C | 100 nF | 0402 | 8–16 | buffer/expander 本地去耦 |
| J_BTB | 高速 BTB 连接器对 | 贴片 | 1 对 | 主板 → 无源 IO 小板 |
| D_IO | 无源 IO 小板 PCB + 外部连接器 | — | 1+ | 只做形态/连接器转换（如 Pico2 中层板）；不放有源逻辑 |
| J3 | 2×5，2.54 mm | 直插 | 1 | 主板调试/协议排针 |

所有有源器件都在主板上；IO 小板无源（BTB、走线和所选连接器/形态）。因为增加
了 32 片 buffer 和 GPIO expander，BOM 比早期单引脚直连方案大；准确成本取决于
器件/封装和数量。若布局偏好，可用四路 buffer（例如 TX 用 `74LVC125A`）减少
贴片数量，电气上仍保持每口一个发射器 + 一个接收器。

开漏协议（I²C、1-Wire）仍需开漏驱动器（如 `SN74LVC1G07`，见 §8），不要用推挽
TX buffer。

## 4. 引脚预算

| 信号 | 数量 | 说明 |
| --- | ---: | --- |
| 数据口 TX | 16 | FPGA 输出脚 → TX buffer |
| 数据口 RX | 16 | RX buffer → FPGA 输入脚 |
| 触发/时钟 | 4 | 2 触发 + 2 时钟，本计数仍按单引脚 |
| **目标合计** | **36** | 32 数据 + 4 触发/时钟 |
| TX_EN | 0 个 FPGA 引脚 | 16 路接外置 GPIO expander |

完整基线：

```text
37（UHSIF）+ 46（DDR3）+ 36（分离 TX/RX 目标）+ 12（配置）+ 1（IRQ）= 132
```

加 30% 余量：**172 个 FPGA I/O**。

- PGL50H-6IFBG484（304 I/O）：原始 43.4%，加 30% 余量 **56.6%**。
- GW5AT-60 PG484A（297 I/O）：原始 44.4%，加 30% 余量 **57.9%**。

如果触发/时钟也拆成 TX/RX 对，目标变成 40 引脚，基线 136 原始 / 177 含余量
（PGL50H 58.2%，PG484A 59.6%）。

32 个外置数据口（64 个 FPGA 数据脚 + 4 触发/时钟 = 68 目标引脚）时，32 通道
预算为 164 原始 / 213 含余量（PGL50H 70.1%，PG484A 71.7%）；外置口可通过更多
引脚的 BTB 或第二个 BTB/IO 小板引出。

GPIO expander 需要 16 路 TX_EN 输出（触发/时钟也放到 expander 则 20 路），再加
MCU 的 I²C/SPI 总线；这些都不占 FPGA I/O。Expander 的上电状态和上/下拉电阻必须
保证所有 TX buffer 默认关闭。

## 5. 方向、同时输入输出与主动式探测

| 模式 | TX_EN | TX buffer | RX 路径 | 用途 |
| --- | ---: | --- | --- | --- |
| 输入/监听 | 0 | 高阻 | 观察端口 | 采集、逻辑分析、空闲总线监听 |
| 输出/驱动 | 1 | 驱动 3.3 V | 同时观察端口 | 码型发生、触发输出、回环 |
| 主动探测 | 1（限时可关） | 驱动并监视 | 观察真实节点 | 驱动+检测、上/下拉、开路/短路、负载、争用检测 |
| 安全 | 0 | 高阻 | 观察 | 复位、上电、看门狗、故障 |

规则：

- TX 和 RX 永久并接在端口节点上。监听没有换向死区，FPGA 可以在同一周期驱动
  并采集同一端口（**主动式探测**）。
- `TX_EN=0` 时端口仅输入，RX 仍监视。
- `TX_EN=1` 时接收器看到真实节点电压，包括 TX 自己的电平和外部目标的贡献。
  期望 TX 值与 RX 回读不一致时，说明争用、短路或负载过重。
- 不要故意对抗强外部推挽驱动。33 Ω 串阻限制争用电流；用 RX 回读检测并及时关闭
  `TX_EN`。目标可能驱动总线的场景（I²C/1-Wire 或共享线与）要用开漏驱动器，不要
  用推挽。
- `TX_EN` 由外置 GPIO expander（I²C/SPI）控制。其命令延迟和抖动在微秒到毫秒
  级，适合配置时/测试序列级使能，以及 TX 打开、RX 同时监视的主动式探测；**不
  适合纳秒级、周期精确的 PHEE 事件换向**。如果某协议需要快速事件驱动 TX enable，
  应为这些通道预留专用 FPGA 引脚或使用快速锁存器/SPI expander/CPLD；这是待定项。
- TX 数据时序仍在 FPGA 输出引脚；只有 buffer enable 交给 expander。
- 开漏协议（I²C/1-Wire）不能走推挽 TX 路径；RX 仍接总线，按需使用
  `SN74LVC1G07`/`PCA9306`/`ISO1540`。
- 接收器输入保持高阻，并要防外部过压；不要依赖 FPGA ESD 二极管。

## 6. 保护与布局

- 33 Ω 串阻放在 TX buffer 输出侧（靠近 buffer）；ESD/钳位和 TX/RX 公共节点
  都在主板 BTB 之前。节点、钳位、ESD 和 BTB 引脚之间的走线要短。
- `BAT54S` 把端口节点钳位到 3.3 V 和 GND；`TPD4E1U06` 提供 IEC ESD/TVS。100 MS/s
  要选低电容保护。
- 只有 3.3 V：不要接 5 V。FPGA 引脚和 buffer 都不容忍 5 V。
- 共享/回环输入不要对地做 50 Ω 端接；3.3 V/50 Ω 需要 66 mA，会加重主动节点
  负载。只用于短且受控阻抗的链路。
- 确认 **六层主板**：I/O 和 BTB 下方要有连续地平面，DDR3/UHSIF 做受控阻抗，
  TX_EN/expander 走线远离 100 MS/s TX/RX 线。BTB 通道组之间穿插 GND；无源 IO
  小板层数待定。
- **BTB 信号完整性：** 选择高速 BTB，地/屏蔽针足够、stub 短；100 MS/s 节点会
  看到 BTB + 小板走线/连接器电容，需用示波器验证边沿/眼图。若边际，缩短路径或
  把最终连接器靠近主板 buffer。
- 按所选器件设置 TX buffer 驱动能力；保留 33 Ω 串阻抑制振铃/限制争用；用示波器
  确认边沿/眼图。
- TX_EN 必须默认关闭：GPIO expander 上电为输入/高阻，加上拉到所选 buffer OE
  非激活态的上/下拉电阻。
- 只有目标可能浮空时，才在排针侧加可选弱下拉。

## 7. 连接器方案

即使每个端口内部用了两个 FPGA 引脚，外置端口数量不变：

- **主板：** 正常尺寸（不受 Pico 外形限制），**六层板**；放 CH32H417、FPGA、
  DDR3、USB-C、电源、完整有源 I/O 前端、调试排针 J3（SWD/UART/IRQ/BOOT）和
  BTB 连接器。
- **BTB：** 每外置口一根受保护合并端口节点（`IO[15:0]` + 触发/时钟）、3.3 V、
  GND/回流，以及可选板 ID/控制。TX/RX buffer、33 Ω、钳位/ESD 和 GPIO expander
  留在主板。
- **无源 IO 小板：** 只做连接器/形态转换。可选 **Pico2 中层板**结构：下层 GPIO
  公接口直通、上层 GPIO 母接口直通、中间 PCB 将全部引脚引出到 PH；不放有源
  逻辑。其他无源方案可引出排针、BNC/探针或测试夹具。
- 只有 3.3 V；不要把 5 V/VSYS 当 I/O 或电源引出。

具体引脚分配和板尺寸约束见 [v2-connector.md](v2-connector.md)。

## 8. 可选未来扩展

| 功能 | 器件 | 何时用 |
| --- | --- | --- |
| 5 V / 1.2 V 通道 | `SN74LVC1T45` / `SN74AXC1T45` | 只有目标电压变化时才加；默认不装 |
| 更大输出电流 | `SN74LVC1G125` 或 `SN74LVC8T245` | 只有需要缓冲输出组时 |
| 开漏/1-Wire | `SN74LVC1G07` | 协议需要 |
| I²C | `PCA9306` | 协议需要 |
| RS-485 | `THVD1550` | 协议需要 |
| 隔离触发 | `ISO7741` + `B0505S-1W` | 只有需要隔离时 |
| 快速 TX enable | 专用 FPGA 引脚、快速锁存器或 CPLD | 只有 PHEE 需要周期精确 TX_EN 时 |

默认不要装 1T45：3.3 V 目标下它只增加 16 片芯片、18 个控制引脚和约 4 ns
传播延迟，没有收益。

## 9. 拓扑对比

| 方案 | Buffer / 16 口 | 每口 FPGA 引脚 | 同时输入/输出 | TX enable | 说明 |
| --- | ---: | ---: | --- | --- | --- |
| **分离 TX/RX，3.3 V，GPIO expander TX_EN（选定）** | **16 TX + 16 RX** | **2** | **是** | GPIO expander | 主动式探测；无换向死区 |
| 单引脚直连 3.3 V，内部 OE（早期基线） | 0 | 1 | 否（半双工） | FPGA `OE` | BOM 更低，但不能同时驱动和监视 |
| 16× `SN74LVC1T45` | 16 | 1 数据 + DIR | 有限 | FPGA/expander | 仅用于 5 V/1.2 V 目标 |
| 2× `SN74LVC8T245` | 2 | 1 数据 + 组 DIR/OE | 否（按字节） | FPGA | 仅按字节方向 |

选定方案用多出的 16 个 FPGA 引脚、32 个 buffer 和一个 GPIO expander，换来同时
输入/输出和主动式探测；含 30% 余量仍在 FPGA I/O 预算内（132 原始 / 172 含余量）。

## 10. 开发板测试计划

先不画验证板。用 PGL50H 开发板（ALINX P50 或同级）+ 转接排线：

1. TX_EN 安全默认：确认 expander POR/复位后所有 TX buffer 关闭、所有端口高阻。
2. 输入模式：TX_EN=0，外部驱动 3.3 V 电平，经 RX 读出。
3. 输出模式：TX_EN=1，驱动 0/1，测 3.3 V 摆幅和边沿；确认 RX 同时监视驱动
   电平（无需跳线即可自回环）。
4. 主动式探测：边驱动边监视；经电阻注入外部上拉/下拉或冲突驱动；验证回读、
   争用检测和限流。
5. 100 MS/s 工作：输出码型 → RX 采集（无换向）；带 TX/RX buffer 和 ESD 电容
   检查眼图/抖动。
6. TX_EN 时序：测 GPIO expander 开关延迟/抖动；判断 PHEE 事件响应是否需要快速
   FPGA 控制的 enable。
7. 钳位/ESD：经 33 Ω 注入 5 V，测钳位电流、无闩锁。
8. 热：16 口 100 MS/s，TX/RX 全开。
9. BTB + 无源 IO 小板：经 BTB 和所选小板做 100 MS/s 回环；检查边沿/抖动，并
   确认小板上没有有源逻辑。

## 11. 待定问题

1. 触发/时钟：保持 4 个单引脚，还是每路也拆 TX/RX（132 vs 136 FPGA I/O）？
2. TX_EN 控制：默认挂在 MCU 总线上的外置 GPIO expander；确认 PHEE 是否需要
   快速事件驱动 TX enable，若需要涉及多少通道。
3. TX/RX buffer 器件与封装：单路 vs 四路；OE 高有效还是低有效；I²C/1-Wire
   的开漏变体。
4. GPIO expander 型号、数量、I²C 地址、中断使用和上电安全默认。
5. 争用保护：33 Ω 源端串阻和 buffer 限流是提案；需用主动探测和外部驱动测试
   验证。
6. BTB 引脚分配和 IO 小板引脚（含 Pico2 中层板/PH 映射）：Pico 兼容还是文档化
   自定义映射？
7. 排针：2.54 mm 直插、2.54 mm 贴片，还是 IDC？
8. BTB / IO 小板是否需要 3.3 V 限流/目标功耗测量？
9. 最终 FPGA：PGL50H vs GW5A-60 vs PG484A。
10. 六层板叠层定义：阻抗目标、地平面，以及 DDR3/UHSIF/IO 层分配。
11. BTB 连接器型号、引脚数、地/屏蔽分配、堆叠高度和 100 MS/s SI 验证。
12. 无源 IO 小板方案和 Pico2 中层板/PH 引脚映射；确认 `OE` 是否始终来自
    GPIO expander（若由 FPGA 直接控制，每口多 16 个引脚：148 原始 / 192 含余量）。
13. 触发/时钟端口在主板还是小板；是否需要小板 ID/自动识别。

## 12. 来源

访问日期：2026-12-08；2026-12-23 修订。

- TI TPD4E1U06：<https://www.ti.com/product/TPD4E1U06>
- TI SN74LVC1G125：<https://www.ti.com/product/SN74LVC1G125>
- TI SN74LVC1G34：<https://www.ti.com/product/SN74LVC1G34>
- TI SN74LVC1G07：<https://www.ti.com/product/SN74LVC1G07>
- TI SN74LVC1T45：<https://www.ti.com/product/SN74LVC1T45>
- TI SN74AXC1T45：<https://www.ti.com/product/SN74AXC1T45>
- TI PCA9555：<https://www.ti.com/product/PCA9555>
- TI PCA9306：<https://www.ti.com/product/PCA9306>
- 立创 TPD4E1U06（C194628）：<https://item.szlcsc.com/194628.html>
- PGL50H 数据手册：<http://www.pangomicro.com/en/uploads/43087615_1711095655.pdf>
- Raspberry Pi Pico 数据手册（机械尺寸）：<https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf>
