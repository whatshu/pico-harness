[English](../v2-io-frontend.md) · **简体中文**

# PicoHarness v2.0 外部 I/O 前端

状态：**架构草案**，2026-12-07；**选定拓扑于 2026-12-23 修订**。选定设计见
[v2-io-driver-selection.md](v2-io-driver-selection.md)：**六层板**、**每个外置
I/O 口使用 2 个 FPGA 引脚**（TX/RX 分开）、发射器和接收器同时接到同一端口引脚、
**TX enable 来自外置 GPIO expander**。**全部有源前端电路留在主板**（正常尺寸，
不受 Pico 外形限制）；受保护端口节点经 **BTB 连接器**引出到可更换的**无源 IO
小板**，小板只做连接器/形态转换（包括可选 Pico2 中层板：下层 GPIO 公接口直通、
上层 GPIO 母接口直通、中间 PCB 引出到 PH）。本文记录前端架构、备选方案、保护
规则和协议约束。

## 1. 目标

- 16 路高速外置端口 @100 MS/s（1.6 GSa/s 聚合）。
- 每口支持输入/监听、输出/驱动，以及输入+输出同时工作（**主动式探测**），监听
  无换向死区。
- 选定目标 I/O 电压**只有 3.3 V**；1.2–5 V 是未来选项，不是基线。
- 每口：一个 FPGA 引脚做 TX 输出，第二个 FPGA 引脚做 RX 输入；TX buffer enable
  来自外置 GPIO expander；带串联端接、限流、ESD 和过压保护。
- 可选的低速控制/触发/协议端口电气隔离。
- 不要把“每通道隔离”作为 100 MS/s 采集的默认方案：又慢又贵。

## 2. 架构选项

| 选项 | 拓扑 | 速度 | 隔离 | 用途 |
| --- | --- | --- | --- | --- |
| **A. 受保护非隔离（选定）** | 连接器 → 钳位/ESD → TX buffer / RX buffer → FPGA（2 个 FPGA 引脚/口） | 500 Mbps 级 | 无（共地） | **16 路高速端口 @3.3 V 选定方案** |
| **B. 低速隔离** | 数字隔离器 + 隔离 DC-DC + 驱动/接收 | 100–150 Mbps | 2.5–5 kVrms | 控制、触发、慢速协议、RS-485/CAN |
| **C. 高速隔离组** | 隔离 LVDS/光纤，或整组隔离电源/地 | 每 lane 600 Mbps+ | 组级 | 只有强制全隔离时才用 |
| **D. 功率驱动隔离** | 隔离栅极驱动器 / MOSFET | kHz–MHz | 5.7 kVrms | 继电器、高压负载、高边驱动 |

### 2.1 为什么不对每个 100 MS/s 通道做隔离

100 MS/s 方波的边沿速率是 200 Mbps。常见数字隔离器为 100 Mbps（ISO7741）或
150 Mbps（Si8641）；对干净的 100 MS/s 通道来说处于边际或不够。每通道隔离还会
增加传播延迟、偏斜、功耗和成本。高速采集组使用非隔离受保护前端，只隔离低速/
控制边界。

如果必须全隔离，要么把采集速率降到 ≤25–50 MS/s 并接受 100–150 Mbps 隔离器，
要么用隔离 LVDS/光纤做高速组。

## 3. 选定的端口前端

### 3.1 每口拓扑（16 路数据口）

```text
主板（有源前端）                                    |  BTB  |  IO 小板（无源）
FPGA TX 引脚 ──► TX buffer ── 33 Ω ──┐              |       |
  TX_EN（GPIO expander）──► OE      │              |       |
                                     ├─ 受保护端口节点 ──► [BTB] ──► 连接器 / PAD
FPGA RX 引脚 ◄── RX buffer ◄─────────┘              |       |
   （常使能，持续采样）                             |       |
   BAT54S 钳位到 3.3 V/GND；TPD4E1U06 ESD/TVS       |       |
```

- **TX 路径：** FPGA 输出引脚 → 三态发射器（`SN74LVC1G125`/`1G126` 级）→ 33 Ω
  串阻 → 主板上的受保护端口节点。
- **RX 路径：** 受保护端口节点 → 高阻接收器/buffer（`SN74LVC1G34`/`1G125`，OE
  常使能）→ FPGA 输入引脚。
- 两路**同时**接到同一个受保护端口节点。
- 该节点经 **BTB 连接器**到无源 IO 小板；小板只把它引到外部连接器/形态，**不放
  有源逻辑**。buffer、串阻、钳位/ESD 和 GPIO expander 都留在主板。
- 与参考拓扑一致（`O`/`OE` → TX → Rs → PAD，PAD → RX → `I`，RX 常连接；**输出时
  持续采样**）；其中 `TX_EN` 按决定来自外置 GPIO expander，若由 FPGA 直接控制
  `OE` 会多占 16 个 FPGA 引脚。
- TX buffer enable（`TX_EN`）来自外置 GPIO expander（I²C/SPI，通常由 MCU
  控制）；RX 常使能。FPGA 没有每口 `OE`/`DIR` 引脚。
- `TX_EN=0` → 端口仅输入、高阻。`TX_EN=1` → TX 驱动 3.3 V，同时 RX 持续采样
  真实节点（主动式探测）。
- 安全默认：expander POR 为输入/高阻，上/下拉电阻在配置前保持每个 TX buffer
  关闭。
- 只有 3.3 V；不用电平转换器；不容忍 5 V。
- 开漏协议（I²C/1-Wire）需要开漏驱动器（`SN74LVC1G07` 级），不能走推挽 TX。

### 3.2 未来 5 V / 1.2 V 选项

如果后续版本需要 5 V 或 1.2 V 目标，可增加每口双电源转换器
（`SN74LVC1T45`/`SN74AXC1T45`）或 8 位 `SN74LVC8T245` 组。默认不装 1T45：
3.3 V 目标下它只增加 16 片芯片、控制引脚和传播延迟，没有收益。

### 3.3 隔离控制/触发边界（可选）

- 4 通道数字隔离器（`ISO7741`，100 Mbps，5 kVrms；或 `Si8641`，150 Mbps，
  5 kVrms）用于触发输入/输出、复位和慢速控制。
- 隔离 DC-DC（`B0505S-1W` 级）给目标侧供电。
- RS-485：`ADM2587E`（2.5 kV，集成隔离 DC-DC，500 kbps）。
- CAN：如果需要，使用隔离 CAN 收发器（例如 ISO1042）。

## 4. 引脚预算

选定拓扑：16 个数据口 × 2 个 FPGA 引脚 = **32 个数据引脚**，加 4 个触发/时钟
引脚 = **36 个目标引脚**。TX_EN 走 GPIO expander，不消耗 FPGA I/O。BTB 拆分
不改变 FPGA 引脚数；BTB 承载每外置口一根受保护合并节点（不是分开的 TX/RX）+
3.3 V/GND/控制。

| 前端 | 数据/FPGA 引脚 | 方向控制 | FPGA 引脚 | 同时输入/输出 |
| --- | ---: | --- | ---: | --- |
| **分离 TX/RX，3.3 V，GPIO expander TX_EN（选定）** | 16 TX + 16 RX | expander 提供 TX_EN | 32 | **是** |
| 单引脚直连 3.3 V，内部 OE（早期基线） | 16 | FPGA `OE` | 16 | 否（半双工） |
| 每脚 `74LVC1T45`，1.2–5 V（未来） | 16 | 16 `DIR` + 2 `OE` | 34 | 否 |
| 每字节 `74LVC8T245` | 16 | 2 `DIR` + 2 `OE` | 20 | 否（按字节） |

触发/时钟在本计数中另加 4 引脚。完整基线：

```text
37（UHSIF）+ 46（DDR3）+ 36（分离 TX/RX 目标）+ 12（配置）+ 1（IRQ）= 132
```

加 30% 余量：**172 个 FPGA I/O** —— PGL50H 304 I/O（原始 43.4% / 余量 56.6%），
GW5AT-60 PG484A 297 I/O（原始 44.4% / 余量 57.9%）。触发/时钟也拆 TX/RX 对时，
目标 40 引脚，基线 136 原始 / 177 含余量。

### 4.1 分离 TX/RX 路径与主动式探测

- TX 和 RX 永久接在端口节点上。无论 TX_EN 状态，RX 都监视节点，所以 FPGA 可以
  同一时刻驱动并读取同一端口（**主动式探测**）。
- 不需要改引脚方向，也不需要接收端换向保护时间。RX 回读显示真实节点电平，包含
  TX 自己的驱动和任何外部贡献。
- TX enable 较慢（I²C/SPI expander：µs–ms 延迟和抖动），适合配置时/测试序列级
  使能和主动式探测；不适合周期精确的 PHEE 事件换向。如果协议需要快速事件驱动
  TX enable，应为这些通道预留专用 FPGA 引脚或快速锁存器/SPI expander/CPLD。
- 共享半双工推挽总线在监听时关闭 TX_EN；I²C/1-Wire 用开漏。TX 开启时 RX 回读
  可检测争用或短路；33 Ω 限制电流。
- RX 输入始终高阻，不能依赖 FPGA ESD 二极管。

### 4.2 事件驱动共用引脚

分离 TX/RX 后，监听和驱动使用不同 FPGA 引脚；共享总线上仍用 TX_EN 区分驱动与
高阻：

```text
GPIO expander → TX buffer OE ──► TX 路径 ──┐
PHEE 动作序列器 → FPGA TX 数据 ────────────┤── 33 Ω/保护 → 连接器
FPGA RX 数据 ◄── RX buffer ◄───────────────┘   （RX 始终连接）
```

使用 TX_EN 时的半双工序列：

```text
LISTEN（TX_EN=0，RX 监听）→ 匹配 → WAIT_IDLE → 使能 TX_EN
  → SEND（RX 仍在监视）→ 关闭 TX_EN → LISTEN
```

| 总线 | 电气 | 驱动/接收 | 方向控制 |
| --- | --- | --- | --- |
| UART 半双工 | 推挽，空闲高 | TX/RX buffer | expander 的 TX_EN；注意保护时间/协议时序 |
| I²C / 1-Wire | 开漏，上拉 | `74LVC1G07`、`PCA9306`、`ISO1540` | 输出只拉低；绝不能用推挽 |
| SPI 三线 | 推挽，三态 | TX/RX buffer | TX_EN；CS/时钟独立 |
| RS-485 / CAN | 差分 | 专用收发器（`THVD1550`、`ADM2587E`） | `DE`/`RE`，不是 TX buffer |
| 自定义并行 | 推挽 | TX/RX buffer | 每口 TX_EN；RX 仍监视 |

时间预算：

| 阶段 | 典型值 |
| --- | --- |
| 事件检测 + PHEE 判决 | 1–6 个 FPGA 时钟 |
| TX buffer 开关（GPIO expander） | µs–ms（I²C/SPI），非周期精确 |
| TX buffer 传播 + 保护 | 几 ns 到几十 ns |
| 保护时间 | 1–2 bit 时间（依协议）；外部目标释放时间 |
| 线缆/目标建立 | 连接器和目标数据手册 |

主动式探测时 TX_EN 可以保持开启，由 RX 持续监视；时序由 FPGA TX 数据和 RX 采集
决定，不由 expander 决定。对 µs 级换向的共享半双工协议，expander 够用；更快的
协议用专用 PHY 或快速 enable 通路。

冲突处理：

- 使能 TX 前先读 RX 检查总线空闲；目标还在驱动就中止。
- TX 开启期间 RX 可以继续监视真实节点；期望 TX 与 RX 回读不一致说明争用或
  短路。经 expander 关闭 TX_EN、发冲突事件、回到 LISTEN。
- 用 33 Ω 串阻/限流；I²C/1-Wire 用开漏，冲突是线与而不是短路。
- 不要故意对抗强外部推挽驱动。

### 4.3 回环 / 共用节点

RX 永久接在 TX 节点上，所以**自带自回环**：使能 TX_EN、驱动码型、经 RX 采集，
不需要跳线。外部台面测试时，把端口节点用跳线接到另一个输入仍只在以下条件安全：

```text
TX ──33 Ω──+── 连接器 / DUT
            │
         [跳线]
            │
RX ◄────────+
```

| 条件 | 安全？ | 说明 |
| --- | --- | --- |
| RX 输入高阻，同电源轨 | 是 | RX 始终高阻；输出驱动节点 |
| 输出电压 > 3.3 V 电源轨 | 否 | ESD/钳位导通；不要超过 3.3 V |
| 目标也推挽驱动 | 否 | 争用；用半双工（关 TX_EN）或开漏 |
| 两端都是开漏 | 是 | 线与；上拉决定高电平 |
| RX 有上/下拉 | 是 | 有偏置电流，但不是短路 |
| 对地 50 Ω 端接 | 通常不行 | 检查驱动电流和摆幅；3.3 V 节点不建议 |
| 100 MS/s 长跳线 | 有风险 | 电容/反射；尽量短 |

100 MS/s 下，TX/RX buffer、ESD、钳位和连接器电容会加重节点负载；公共节点要短，
TX buffer 侧串 33 Ω，并用示波器看边沿。即使 TX_EN=0，也不要把 5 V 送入 3.3 V
节点：钳位二极管会导通。

## 5. UG225 影响

分离 TX/RX + 16 位 UHSIF + 16 个目标口：

```text
21（UHSIF）+ 46（DDR3）+ 36（分离 TX/RX 目标）+ 12（配置）+ 1（IRQ）= 116
```

116/113 = 102.7%，**UG225 放不下**。完整 32 位 UHSIF + 16 口：

```text
37 + 46 + 36 + 12 + 1 = 132
```

132/113 = 116.8%，放不下。即使 16 位 UHSIF + 8 个分离 TX/RX 口：

```text
21 + 46 + 20 + 12 + 1 = 100
```

100/113 = 88.5%，剩 13 个，放得下。因此 UG225 只用于缩减设计/开发板；完整基线
需要 PGL50H（304 I/O）、PG484A（297 I/O）或同级器件。

## 6. 器件候选

16 口选定前端是 **分离 TX/RX 3.3 V 直连** + 33 Ω + `TPD4E1U06`/`BAT54S` 保护，
TX_EN 由外置 GPIO expander 提供。BOM 和测试计划见
[v2-io-driver-selection.md](v2-io-driver-selection.md)。

| 器件 | 功能 | 关键参数 | 说明 |
| --- | --- | --- | --- |
| `SN74LVC1G125` / `SN74LVC1G126` | 单路三态 buffer/驱动器 | 3.3 V，32 mA 级，100+ Mbps | 每口 TX buffer（OE 低/高有效） |
| `SN74LVC1G34` / `SN74LVC1G125` | 单路 buffer/接收器 | 3.3 V，高阻输入 | 每口 RX buffer |
| `PCAL6416A` / `PCA9555` | 16 位 I²C GPIO expander | 16 路 TX_EN 输出 | 节省 FPGA 高速引脚；需要上电安全默认 |
| `SN74LVC8T245` | 8 位双电源收发器 | 1.2–5.5 V，500 Mbps，32 mA，DIR/OE | 未来 5 V/1.2 V 或按字节备选 |
| `SN74AXC8T245` | 8 位双电源收发器 | 0.9–3.6 V，500 Mbps | 低压变体 |
| `SN74LVC1G07` | 单路开漏缓冲 | 1.65–5.5 V，32 mA | I²C/1-Wire 低边驱动 |
| `PCA9306` | I²C/SMBus 电平转换 | 1.8–5 V，开漏 | I²C 电压转换 |
| `ISO1540` | 隔离 I²C | 2.5 kVrms，1 Mbps | 隔离 I²C 端口 |
| `THVD1550` | RS-485 收发器 | 50 Mbps，3.3/5 V | 非隔离 RS-485；隔离用 `ADM2587E` |
| `ISO7741` | 4 通道数字隔离器 | 100 Mbps，5 kVrms，10.7 ns | 低速控制/触发 |
| `Si8641` | 4 通道数字隔离器 | 150 Mbps，5 kVrms | 更快的低速边界 |
| `ADuM1401` | 4 通道数字隔离器 | 100 Mbps，2.5 kVrms | 替代 |
| `ADN4651` | 隔离 LVDS | 600 Mbps | 高速隔离链路，不是每通道逻辑 |
| `ISO5451` | 隔离栅极驱动器 | 2.5 A 源/5 A 灌，5.7 kVrms，76 ns | 高压/负载输出 |
| `ADM2587E` | 隔离 RS-485 | 2.5 kV，集成 DC-DC，500 kbps | 协议端口 |
| `TPD4E1U06` / `TPD8E003` | ESD 保护 | 4/8 通道 | 连接器侧 |
| `BAT54S` | 肖特基钳位 | 双串联 | 输入钳位到电源轨 |

### 6.1 首板 BOM 建议

| 模块 | 器件 | 数量 | 用途 |
| --- | --- | ---: | --- |
| 16 路分离 TX/RX，3.3 V（选定） | TX buffer + RX buffer + 保护 | 16 + 16 | 每口同时输入/输出，主动式探测 |
| TX enable | GPIO expander `PCAL6416A`/`PCA9555` | 1–2 | 16 路 TX_EN；不占 FPGA 引脚 |
| 主板↔IO 小板 | 高速 BTB 连接器对 + 无源小板 | 1 对 + 1+ | 承载受保护端口节点；小板只做形态/连接器转换 |
| 未来 5 V/1.2 V | `SN74LVC1T45` / `SN74AXC1T45` | 16 | 不装 |
| 输入保护 | `TPD4E1U06` + `BAT54S` | 4 + 16 | ESD/TVS 与电源轨钳位 |
| 输出串阻 | 33 Ω + TX_EN 上/下拉 | 16 + 16 | 源端端接与安全默认 |
| 可选隔离触发 | `ISO7741` + `B0505S-1W` | 1 + 1 | 4 通道隔离边界 |
| I²C（需要时） | `PCA9306` 或 `ISO1540` | 1 | 开漏转换/隔离 |
| RS-485（需要时） | `THVD1550` 或 `ADM2587E` | 1 | 差分协议端口 |

选定：16 个数据口 × 2 个 FPGA 引脚 = 32 数据引脚 + 4 触发/时钟 = 36 目标引脚。
GPIO expander 负责 TX_EN，不增加 FPGA 引脚。

## 7. 保护与电压规则

- 每个 TX buffer 输出放串阻（提案 33 Ω；按速度 22–100 Ω）；钳位到本地电源轨；
  主板 BTB 之前放 TVS/ESD；短地回流。
- 不要依赖 FPGA ESD 二极管承受外部应力。
- TX_EN 默认关闭（高阻）；输出限流并关注短路；RX 回读检测争用。
- 目标电压联锁：MCU/FPGA 不得驱动未上电目标。
- 基线只有 3.3 V；5 V 输入需要未来转换器/钳位，绝不能把 5 V 直接送进 3.3 V
  FPGA/buffer 电源轨。
- 确认六层主板：I/O 和 BTB 下方连续地平面，DDR3/UHSIF 受控阻抗，TX/RX/保护
  路径短，TX_EN 走线远离高速线。
- BTB 信号完整性：高速 BTB、地/屏蔽针和短 stub；100 MS/s 节点会看到 BTB + 小板
  电容，需用示波器验证边沿/眼图。无源 IO 小板层数待定。
- 隔离边界：保证爬电/电气间隙，使用隔离 DC-DC，隔离地只在连接器处与目标地相连。

## 8. FPGA 供货替代

如果 GW5AT-LV60PG484 难买，完整基线（**132 个 FPGA I/O**，分离 TX/RX）可以放在：

| 器件 | 逻辑/BRAM | I/O | 封装 | 说明 |
| --- | --- | ---: | --- | --- |
| **Pango PGL50H-6IFBG484** | 51.4K LUT4 / 2.4 Mb | **304** | 23×23 FBG484 | 4×6.375 Gbit/s、DDR3 800、约 ¥106–145、有库存；PDS；国产全能首选 |
| **Gowin GW5A-60** | 60K LUT4 / 2.1 Mb | 205–226 | UG324A/UG324S/PG324C | 同 60K 级，无 SerDes（UHSIF 不需要），可能更便宜/更好买；需确认 DDR3 和库存 |
| **Gowin GW5AT-75** | 86.7K LUT4 / 4.6 Mb | 待确认 | UG484 | 更多逻辑/8 SerDes；更大 19×19 封装 |
| **Lattice ECP5-85** | 84K LUT / 3.7 Mb | 205（BG381） | 17×17 BG381 | `LFE5U-85F-6BG381C`：无 SerDes、-6 最慢、单颗约 $24.68、有库存；-6 下需验证 125 MHz UHSIF 和 DDR3 800 |
| **AMD Artix-7 50T** | 52K 逻辑 / 2.7 Mb | 210（CSG324） | 15×15 CSG324 | Vivado；4×6.6 Gbps GTP；DDR3；成熟 |
| **AMD Spartan-7 50** | 52K 逻辑 / 2.7 Mb | 250（CSGA324） | 15×15 CSGA324 | Vivado；无 SerDes；低成本 |
| **Gowin GW2A-55** | 54.7K LUT4 / 2.5 Mb | 依封装 | PG484 等 | 55 nm，40 DSP；需确认封装 I/O 和 DDR3 |

UG225 仍是 113 I/O 的缩减选项（只能放 16 位 UHSIF + 8 个分离 TX/RX 口）。
EG4S20（19.6K LUT/1 Mb）和 PGL25G（27K LUT/1.08 Mb）太小；Certus-NX-40 贵且
交期长；Efinix Ti60 的 100 球封装只有 61 I/O，不能替代完整基线。

## 9. 待定问题

1. 高速输入是否强制电气隔离，还是共地+保护即可？
2. TX_EN 时序：GPIO expander（I²C/SPI）对主动式探测和慢速协议够不够，还是
   PHEE 需要对部分通道做快速事件驱动 TX enable？
3. 触发/时钟端口：保持 4 个单引脚，还是每路也拆 TX/RX？
4. TX/RX buffer 器件和封装；I²C/1-Wire 的开漏变体。
5. GPIO expander 型号/数量/地址/中断和上电安全默认。
6. 主动式探测下的争用保护和串阻取值。
7. 连接器类型/引脚、端接、六层板叠层、BTB 型号/堆叠高度，以及无源 IO 小板
   （Pico2 中层板/PH）定义。
8. 隔离边界：哪些端口（触发、RS-485、CAN）需要？
9. 最终 FPGA 型号/封装：PGL50H-6IFBG484 vs GW5A-60 vs PG484A/UG225；
   ECP5/Artix-7 是退路。
10. TX buffer `OE` 是否有时需要直接接 FPGA 引脚而不是 GPIO expander（会增加
    16 个引脚 → 148 原始 / 192 含余量）。

## 10. 来源

访问日期：2026-12-07；2026-12-23 修订。

- TI ISO7741：<https://www.ti.com/product/ISO7741>
- Silicon Labs Si8641：<https://www.silabs.com/documents/public/data-sheets/si864x-datasheet.pdf>
- TI SN74LVC1G125：<https://www.ti.com/product/SN74LVC1G125>
- TI SN74LVC1G34：<https://www.ti.com/product/SN74LVC1G34>
- TI SN74LVC8T245：<https://www.ti.com/product/SN74LVC8T245>
- TI SN74LVC1G07：<https://www.ti.com/product/SN74LVC1G07>
- TI PCA9555：<https://www.ti.com/product/PCA9555>
- TI PCA9306：<https://www.ti.com/product/PCA9306>
- TI ISO1540：<https://www.ti.com/product/ISO1540>
- TI THVD1550：<https://www.ti.com/product/THVD1550>
- TI ISO5451：<https://www.ti.com/product/ISO5451>
- Analog Devices ADM2587E：<https://www.analog.com/en/products/adm2587e.html>
- 紫光同创 PGL50H-6IFBG484：<https://www.lcsc.com/product-detail/C48982675.html>
- ALINX P50 核心板：<https://www.alinx.com/detail/304.html>
- Gowin GW5A-60：<https://www.gowinsemi.com/en/product/arora-v-fpga/>
- Lattice ECP5：<https://www.latticesemi.com/Products/FPGAandCPLD/ECP5>
- AMD Artix-7：<https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-7.html>
- AMD Spartan-7：<https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/spartan-7.html>
