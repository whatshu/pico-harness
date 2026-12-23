**English** · [简体中文](zh-CN/v2-io-driver-selection.md)

# PicoHarness v2.0 I/O driver selection

Status: **selected**, 2026-12-08; **revised 2026-12-23**. Target FPGA:
PGL50H-6IFBG484 (304 I/O, VCCIO 3.3 V). Target I/O is **3.3 V only**; no 5 V,
no 1.2 V.

Decision: **two FPGA pins per external I/O port** — one output (TX) and one
input (RX). Each port has a separate transmitter and receiver connected to the
same external port pin, so input and output can operate **at the same time** for
active probing. TX enable is controlled by an **external GPIO expander**, not an
FPGA pin. No level translator and no FPGA-side direction pin. The PCB is
**6-layer** (confirmed 2026-12-23). **All active front-end circuitry stays on
the mainboard** (normal size, no Pico outline limit); the protected port nodes go
through a **BTB connector** to interchangeable **passive IO daughterboards** that
only adapt connector/form factor (including a possible Pico2 middle-board with
bottom GPIO male / top GPIO female pass-through and PH breakout).

## 1. Requirements

- 16 high-speed external ports, 100 MS/s.
- Each port supports input/monitor, output/drive, or both simultaneously (active
  probing), with no turnaround dead time.
- 3.3 V CMOS target only.
- Two FPGA pins per port: TX output and RX input. TX enable comes from an
  external GPIO expander to save high-speed FPGA pins.
- Hardware must not hardwire input/output; software controls TX enable.
- Normal-size mainboard with a BTB connector to interchangeable passive IO
  daughterboards (one option: Pico2 middle-board style, bottom GPIO male / top
  GPIO female pass-through, middle PCB routes pins to PH).
- 6-layer PCB; low cost, small BOM, domestic availability.
- Safe default: TX disabled / port Hi-Z at power-up, reset, or watchdog.

## 2. Selected topology

```text
Mainboard (active front end)                        |  BTB  |  IO daughterboard (passive)
FPGA TX pin ──► TX buffer ── 33 Ω ──┐               |       |
  TX_EN (GPIO expander) ──► OE     │               |       |
                                    ├─ protected port node ──► [BTB] ──► connector / PAD
FPGA RX pin ◄── RX buffer ◄─────────┘               |       |
   (always enabled, continuous sampling)            |       |
   BAT54S clamp to 3.3 V/GND; TPD4E1U06 ESD/TVS     |       |
```

- **TX path:** FPGA output pin → tri-state transmitter → 33 Ω → protected port
  node on the mainboard. The transmitter enable (`TX_EN`) comes from an external
  GPIO expander; when disabled, its output is Hi-Z.
- **RX path:** protected port node → receiver/buffer (high-Z input, always
  enabled) → FPGA input pin. The receiver continuously samples the actual port
  node whether TX is on or off.
- **Both connect to the same port node on the mainboard simultaneously.** Input
  and output can run at the same time: the FPGA can drive a pattern and read back
  the real line immediately (**continuous sampling while driving**), which
  enables active probing. This matches the reference topology
  (`O`/`OE` → TX → Rs → PAD, PAD → RX → `I`, RX always connected), with `TX_EN`
  sourced from the external GPIO expander as decided above.
- **BTB boundary:** the protected node (not separate TX/RX) passes through the
  BTB to the passive IO daughterboard. Clamp/ESD, series 33 Ω, TX/RX buffers,
  and the GPIO expander remain on the mainboard.
- No level translator; 3.3 V only.
- No per-port `OE`/`DIR` pin on the FPGA. The GPIO expander (typically on the
  MCU's I²C/SPI bus) drives all `TX_EN` lines and does not consume FPGA pins.
- At power-up/reset the GPIO expander defaults to inputs/high-Z; each `TX_EN`
  has a pull resistor to the disabled state so the port is safe Hi-Z until
  configured.

## 3. BOM (16 data ports, proposed)

| Ref | Part | Package | Qty | Purpose |
| --- | --- | --- | ---: | --- |
| U_TX | `SN74LVC1G125` (or `1G126`) | SOT-23-5 / SC-70 | 16 | Per-port tri-state transmitter; 3.3 V, 32 mA class |
| U_RX | `SN74LVC1G34` or `SN74LVC1G125` (OE tied enabled) | SOT-23-5 / SC-70 | 16 | High-Z receiver/buffer; 3.3 V, 100 Mbps class |
| U_EXP | `PCAL6416A` / `PCA9555` 16-bit I²C expander, or two 8-bit expanders | TSSOP/QFN | 1–2 | TX_EN for 16 data ports; add bits or a second chip if trigger/clock are also switched |
| U_ESD | `TPD4E1U06DCKR` | SOT-363 | 4 | 4-channel ESD/TVS at the connector |
| D | `BAT54S` | SOT-23 | 16 | Clamp port node to 3.3 V/GND |
| R_TX | 33 Ω 1% | 0402 | 16 | TX source series / contention limit |
| R_EN | Pull-up/down to disabled state | 0402 | 16 | Hold TX buffer disabled at POR/reset |
| C | 100 nF | 0402 | 8–16 | Local decoupling for buffers/expander |
| J_BTB | High-speed BTB connector pair | SMD | 1 pair | Mainboard → passive IO daughterboard |
| D_IO | Passive IO daughterboard PCB + external connectors | — | 1+ | Form-factor/connector adapter only (e.g. Pico2 middle-board style); no active logic |
| J3 | 2×5, 2.54 mm | THT | 1 | Debug/protocol header on the mainboard |

All active parts are on the mainboard; the IO daughterboard is passive (BTB,
routing, and the chosen connector/form factor). The BOM is larger than the
earlier single-pin direct design because of the 32 buffers and the GPIO expander;
exact cost depends on part/package choice and quantity. Quad buffer alternatives
(for example `74LVC125A` for TX) can reduce placement count if layout prefers,
while keeping one transmitter and one receiver per port electrically.

Open-drain protocols (I²C, 1-Wire) still need an open-drain driver such as
`SN74LVC1G07` (see §8); do not use a push-pull TX buffer for those buses.

## 4. Pin budget

| Signal | Count | Notes |
| --- | ---: | --- |
| Data port TX | 16 | FPGA output pin → TX buffer |
| Data port RX | 16 | RX buffer → FPGA input pin |
| Trigger/clock | 4 | 2 trigger + 2 clock, still single-pin in this count |
| **Target total** | **36** | 32 data + 4 trigger/clock |
| TX_EN | 0 FPGA pins | 16 lines on the external GPIO expander |

Full baseline:

```text
37 (UHSIF) + 46 (DDR3) + 36 (split TX/RX target) + 12 (config) + 1 (IRQ) = 132
```

With 30% margin: **172 FPGA I/O**.

- PGL50H-6IFBG484 (304 I/O): 43.4% raw, **56.6%** with 30% margin.
- GW5AT-60 PG484A (297 I/O): 44.4% raw, **57.9%** with 30% margin.

If trigger/clock are also split into TX/RX pairs, target becomes 40 pins and the
baseline is 136 raw / 177 with margin (PGL50H 58.2%, PG484A 59.6%).

With 32 external data ports (64 FPGA data pins + 4 trigger/clock = 68 target
pins), the 32-channel budget is 164 raw / 213 with margin (PGL50H 70.1%, PG484A
71.7%); the external ports can be brought out through a larger BTB or a second
BTB/IO daughterboard.

The GPIO expander needs 16 TX_EN outputs for the data ports (20 if trigger/clock
TX enables are also on the expander), plus the MCU I²C/SPI bus; none of those
consume FPGA I/O. The expander's own power-on state and pull resistors must put
every TX buffer into the disabled state.

## 5. Direction, simultaneous I/O, and active probing

| Mode | TX_EN | TX buffer | RX path | Use |
| --- | ---: | --- | --- | --- |
| Input / monitor | 0 | Hi-Z | Observes port | Capture, logic analyzer, idle bus monitor |
| Output / drive | 1 | Drives 3.3 V | Observes port simultaneously | Pattern generator, trigger out, loopback |
| Active probe | 1 (controlled duration) | Drives and monitors | Observes actual node | Drive + sense, pull-up/down, open/short, loading, contention detection |
| Safe | 0 | Hi-Z | Observes | Reset, power-up, watchdog, fault |

Rules:

- TX and RX are both permanently connected to the port node. There is no
  turnaround dead time for monitoring, and the FPGA may drive and capture the
  same port in the same cycle (**active probing**).
- When TX_EN=0, the port is input-only; the RX path still monitors it.
- When TX_EN=1, the receiver sees the actual node voltage, including the TX
  driver's own level and any external target contribution. A mismatch between
  the expected TX value and RX readback indicates contention, a short, or heavy
  loading.
- Never intentionally drive against a strong external push-pull driver. The 33 Ω
  series resistor limits contention current; detect it with RX readback and
  disable TX_EN promptly. For buses that can be driven by the target (I²C/1-Wire
  or shared wired-AND), use an open-drain driver rather than push-pull.
- `TX_EN` is controlled by the external GPIO expander (I²C/SPI). Its command
  latency and jitter are microseconds to milliseconds, suitable for
  configuration-time or per-test-sequence enable and for active probing where TX
  is enabled while RX monitors. It is **not** suitable for nanosecond
  cycle-accurate PHEE event turnaround. If a protocol needs fast event-driven TX
  enable, reserve dedicated FPGA pins or use a fast latch/SPI expander/CPLD for
  those channels; this is an open decision.
- TX data timing remains on the FPGA output pin; only the buffer enable is
  offloaded to the expander.
- Open-drain protocols (I²C/1-Wire) must not use the push-pull TX path; keep the
  RX path connected to the bus and use `SN74LVC1G07`/`PCA9306`/`ISO1540` as
  needed.
- The receiver input stays high-Z and must be protected against external
  overvoltage. Do not rely on FPGA ESD diodes.

## 6. Protection and layout

- 33 Ω series at the TX buffer output (near the buffer); ESD/clamp and the
  TX/RX common node stay on the mainboard before the BTB. Keep the node, clamp,
  ESD, and BTB pin short.
- `BAT54S` clamps the port node to 3.3 V and GND; `TPD4E1U06` provides IEC
  ESD/TVS protection. Choose low-capacitance protection for 100 MS/s.
- 3.3 V only: do not connect 5 V. The FPGA pins and buffers are not 5 V
  tolerant.
- No 50 Ω termination to ground on shared/loopback inputs; 3.3 V/50 Ω needs
  66 mA and loads the active node. Use only short controlled-impedance links.
- Confirmed **6-layer mainboard**: use a continuous ground plane under the I/O
  and BTB, controlled impedance for DDR3/UHSIF, and route TX_EN/expander traces
  away from the 100 MS/s TX/RX lines. Interleave GND between channel groups on
  the BTB; the passive IO board layer count is TBD.
- **BTB signal integrity:** choose a high-speed BTB with adequate ground/shield
  pins and low stub; the 100 MS/s node sees BTB + daughterboard trace/connector
  capacitance, so validate edges/eye with a scope. If marginal, shorten the path
  or move the final connector closer to the mainboard buffer.
- Set TX buffer drive as required by the chosen part; keep series 33 Ω for
  ringing/contention control. Verify eye/edge with a scope.
- TX_EN must default disabled: GPIO expander powers up as input/Hi-Z plus
  pull-up/down resistors to the inactive state of the chosen buffer OE.
- Optional weak pull-down on the header side only if the target may float.

## 7. Connector plan

The external port count does not change, even though each port now uses two FPGA
pins internally:

- **Mainboard:** normal size (no Pico outline limit), **6-layer**; contains
  CH32H417, FPGA, DDR3, USB-C, power, complete active I/O front end, debug header
  J3 (SWD/UART/IRQ/BOOT), and the BTB connector.
- **BTB:** carries one protected merged port node per external port (`IO[15:0]`
  + trigger/clock), 3.3 V, GND/returns, and optional board ID/control. TX/RX
  buffers, 33 Ω, clamp/ESD, and the GPIO expander stay on the mainboard.
- **Passive IO daughterboard:** only connector/form-factor conversion. One option
  is a **Pico2 middle-board** structure: bottom GPIO male pass-through, top GPIO
  female pass-through, middle PCB routes all pins to PH; no active logic. Other
  passive variants can expose headers, BNC/probe connectors, or test fixtures.
- 3.3 V only; do not expose 5 V/VSYS as I/O or power.

See [v2-connector.md](v2-connector.md) for the pin allocation and board-size
constraint.

## 8. Optional future extensions

| Function | Part | When |
| --- | --- | --- |
| 5 V / 1.2 V channel | `SN74LVC1T45` / `SN74AXC1T45` | Only if the target voltage changes; not fitted |
| Higher output current | `SN74LVC1G125` or `SN74LVC8T245` | Only for a buffered output bank |
| Open-drain / 1-Wire | `SN74LVC1G07` | Protocol needs |
| I²C | `PCA9306` | Protocol needs |
| RS-485 | `THVD1550` | Protocol needs |
| Isolated trigger | `ISO7741` + `B0505S-1W` | Only if isolation is required |
| Fast TX enable | Dedicated FPGA pins, fast latch, or CPLD | If PHEE needs cycle-accurate TX_EN |

Do not fit the 1T45 by default: with a 3.3 V target it adds 16 chips, 18 control
pins, and ~4 ns propagation delay for no benefit.

## 9. Topology comparison

| Scheme | Buffers / 16 ports | FPGA pins per port | Simultaneous in/out | TX enable | Notes |
| --- | ---: | ---: | --- | --- | --- |
| **Split TX/RX, 3.3 V, GPIO-expander TX_EN (selected)** | **16 TX + 16 RX** | **2** | **Yes** | GPIO expander | Active probing; no turnaround dead time |
| Single-pin direct 3.3 V, internal OE (earlier baseline) | 0 | 1 | No (half-duplex) | FPGA `OE` | Lower BOM, but cannot drive and monitor at the same time |
| 16× `SN74LVC1T45` | 16 | 1 data + DIR | Limited | FPGA/expander | Only for 5 V/1.2 V targets |
| 2× `SN74LVC8T245` | 2 | 1 data + group DIR/OE | No (per-byte) | FPGA | Per-byte direction only |

The selected design trades 16 extra FPGA pins, 32 buffers, and a GPIO expander
for simultaneous input/output and active probing. It still fits the baseline
FPGA I/O budget with 30% margin (132 raw / 172 margin).

## 10. Test plan on the dev board

No custom validation board yet. Use the PGL50H dev board (ALINX P50 or
equivalent) plus a breakout:

1. TX_EN safe default: verify expander POR/reset leaves all TX buffers disabled
   and all ports Hi-Z.
2. Input mode: TX_EN=0, drive external 3.3 V levels, read them through RX.
3. Output mode: TX_EN=1, drive 0/1, measure 3.3 V swing and edge; verify RX
   monitors the driven level (self-loopback without a jumper).
4. Active probing: drive while monitoring; inject an external pull-up/pull-down
   or a conflicting driver through a resistor; verify readback, contention
   detection, and current limit.
5. 100 MS/s operation: output pattern → RX capture (no turnaround); check
   eye/jitter with the TX/RX buffers and ESD capacitance present.
6. TX_EN timing: measure GPIO-expander enable/disable latency and jitter; decide
   whether any PHEE event response needs a fast FPGA-controlled enable.
7. Clamp/ESD: inject 5 V through 33 Ω, verify clamp current and no latch.
8. Thermal: 16 ports at 100 MS/s with TX and RX active.
9. BTB + passive IO daughterboard: 100 MS/s loopback through the BTB and chosen
   daughterboard; check edge/jitter and verify the daughterboard has no active
   logic.

## 11. Open questions

1. Trigger/clock ports: keep 4 single pins, or also split each into TX/RX (132 vs
   136 FPGA I/O)?
2. TX_EN control: external GPIO expander on the MCU bus is assumed; confirm
   whether PHEE ever needs fast event-driven TX enable, and if so for how many
   channels.
3. TX/RX buffer part and package: single-gate vs quad; active-high vs active-low
   OE; open-drain variant for I²C/1-Wire.
4. GPIO expander part, quantity, I²C address, interrupt use, and power-on-safe
   default.
5. Contention protection: 33 Ω source resistor and buffer current limit are
   proposals; verify with active probing and external-driver tests.
6. BTB pin allocation and IO daughterboard pinout (including Pico2 middle-board
   / PH mapping): Pico-compatible or documented custom map?
7. Header type: 2.54 mm THT, 2.54 mm SMD, or IDC?
8. 3.3 V current limit / target power measurement on the BTB / IO daughterboard?
9. Final FPGA: PGL50H vs GW5A-60 vs PG484A.
10. 6-layer stackup definition: impedance targets, ground planes, and layer
    assignment for DDR3/UHSIF/IO.
11. BTB connector part, pin count, ground/shield allocation, stack height, and
    100 MS/s SI validation.
12. Passive IO daughterboard options and the Pico2 middle-board / PH pin mapping;
    confirm whether `OE` is always from the GPIO expander (direct FPGA `OE`
    would add 16 pins: 148 raw / 192 with margin).
13. Trigger/clock ports on the mainboard vs daughterboard; board ID/auto-detect.

## 12. Sources

Accessed 2026-12-08; revised 2026-12-23.

- TI TPD4E1U06: <https://www.ti.com/product/TPD4E1U06>
- TI SN74LVC1G125: <https://www.ti.com/product/SN74LVC1G125>
- TI SN74LVC1G34: <https://www.ti.com/product/SN74LVC1G34>
- TI SN74LVC1G07: <https://www.ti.com/product/SN74LVC1G07>
- TI SN74LVC1T45: <https://www.ti.com/product/SN74LVC1T45>
- TI SN74AXC1T45: <https://www.ti.com/product/SN74AXC1T45>
- TI PCA9555: <https://www.ti.com/product/PCA9555>
- TI PCA9306: <https://www.ti.com/product/PCA9306>
- LCSC TPD4E1U06 (C194628): <https://item.szlcsc.com/194628.html>
- PGL50H data sheet: <http://www.pangomicro.com/en/uploads/43087615_1711095655.pdf>
- Raspberry Pi Pico datasheet (mechanical): <https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf>
