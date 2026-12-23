**English** · [简体中文](zh-CN/v2-io-frontend.md)

# PicoHarness v2.0 external I/O front end

Status: **draft architecture**, 2026-12-07; **selected topology revised
2026-12-23**. The selected design is in
[v2-io-driver-selection.md](v2-io-driver-selection.md): **6-layer PCB**, **two
FPGA pins per external I/O port** (separate TX and RX), a transmitter and a
receiver both connected to the same port pin, and **TX enable from an external
GPIO expander**. **All active front-end circuitry stays on the mainboard**
(normal size, no Pico outline limit); the protected port nodes go through a
**BTB connector** to interchangeable **passive IO daughterboards** that only
adapt connector/form factor (including a possible Pico2 middle-board with bottom
GPIO male / top GPIO female pass-through and PH breakout). This document records
the front-end architecture, alternatives, protection rules, and protocol
constraints.

## 1. Goals

- 16 high-speed external ports at 100 MS/s (1.6 GSa/s aggregate).
- Each port supports input/monitor, output/drive, and simultaneous input + output
  (**active probing**), with no turnaround dead time for monitoring.
- Selected target I/O voltage is **3.3 V only**; 1.2–5 V is a future option, not
  the baseline.
- Per port: TX output from one FPGA pin, RX input to a second FPGA pin; TX buffer
  enable from an external GPIO expander; series termination, current limit, ESD,
  and overvoltage protection.
- Optional galvanic isolation for low-speed control/trigger/protocol ports.
- Do not make per-channel isolation the default for 100 MS/s capture: it is slow
  and expensive.

## 2. Architecture options

| Option | Topology | Speed | Isolation | Use |
| --- | --- | --- | --- | --- |
| **A. Protected non-isolated (selected)** | Connector → clamp/ESD → TX buffer / RX buffer → FPGA (2 FPGA pins/port) | 500 Mbps class | None (common ground) | **Selected for 16 high-speed ports at 3.3 V** |
| **B. Isolated low-speed** | Digital isolator + isolated DC-DC + driver/receiver | 100–150 Mbps | 2.5–5 kVrms | Control, trigger, slow protocol, RS-485/CAN |
| **C. Isolated high-speed bank** | Isolated LVDS/fiber, or isolated power/ground for the whole bank | 600 Mbps+ per lane | Bank-level | Only if full isolation is mandatory |
| **D. Isolated power driver** | Isolated gate driver / MOSFET | kHz–MHz | 5.7 kVrms | Relays, high-voltage loads, high-side drive |

### 2.1 Why not isolate every 100 MS/s channel

A 100 MS/s square wave has a 200 Mbps transition rate. Common digital isolators
are rated 100 Mbps (ISO7741) or 150 Mbps (Si8641); they are marginal or
insufficient for a clean 100 MS/s channel. Per-channel isolation also adds
propagation delay, skew, power, and cost. Use non-isolated protected front ends
for the high-speed capture bank, and isolate the low-speed/control boundary.

If full isolation is required, either reduce the capture rate to ≤25–50 MS/s and
accept 100–150 Mbps isolators, or use isolated LVDS/fiber for the high-speed bank.

## 3. Selected port front end

### 3.1 Per-port topology (16 data ports)

```text
Mainboard (active front end)                        |  BTB  |  IO daughterboard (passive)
FPGA TX pin ──► TX buffer ── 33 Ω ──┐               |       |
  TX_EN (GPIO expander) ──► OE     │               |       |
                                    ├─ protected port node ──► [BTB] ──► connector / PAD
FPGA RX pin ◄── RX buffer ◄─────────┘               |       |
   (always enabled, continuous sampling)            |       |
   BAT54S clamp to 3.3 V/GND; TPD4E1U06 ESD/TVS     |       |
```

- **TX path:** FPGA output pin → tri-state transmitter (`SN74LVC1G125`/`1G126`
  class) → 33 Ω series → protected port node on the mainboard.
- **RX path:** protected port node → high-Z receiver/buffer (`SN74LVC1G34`/`1G125`
  with OE fixed enabled) → FPGA input pin.
- Both paths connect to the same protected port node **at the same time**.
- The node goes through the **BTB connector** to the passive IO daughterboard;
  the daughterboard only routes it to the external connector/form factor and
  contains **no active logic**. Buffers, Rs, clamp/ESD, and GPIO expander stay on
  the mainboard.
- This matches the reference topology (`O`/`OE` → TX → Rs → PAD, PAD → RX → `I`,
  RX always connected; **continuous sampling while driving**), with `TX_EN` from
  the external GPIO expander as decided; direct FPGA `OE` would add 16 FPGA pins.
- TX buffer enable (`TX_EN`) comes from an external GPIO expander (I²C/SPI,
  typically controlled by the MCU); RX is always enabled. The FPGA has no
  per-port `OE`/`DIR` pin.
- `TX_EN=0` → port input-only, Hi-Z. `TX_EN=1` → TX drives 3.3 V while RX
  continuously samples the real node (active probing).
- Safe default: expander POR is input/Hi-Z and a pull resistor holds each TX
  buffer disabled until configured.
- 3.3 V only; no level translator; no 5 V tolerance.
- Open-drain protocols (I²C/1-Wire) need an open-drain driver (`SN74LVC1G07`
  class), not the push-pull TX path.

### 3.2 Future 5 V / 1.2 V option

If a later revision needs 5 V or 1.2 V targets, a per-port dual-supply translator
(`SN74LVC1T45`/`SN74AXC1T45`) or an 8-bit `SN74LVC8T245` bank can be added. Do
not fit 1T45 by default: for 3.3 V targets it adds 16 chips, control pins, and
propagation delay for no benefit.

### 3.3 Isolated control/trigger boundary (optional)

- 4-channel digital isolator (`ISO7741`, 100 Mbps, 5 kVrms; or `Si8641`,
  150 Mbps, 5 kVrms) for trigger-in/out, reset, and slow control.
- Isolated DC-DC (`B0505S-1W` class) for the target-side rail.
- For RS-485: `ADM2587E` (2.5 kV, integrated isolated DC-DC, 500 kbps).
- For CAN: an isolated CAN transceiver (for example ISO1042) if CAN is required.

## 4. Pin budget

Selected topology: 16 data ports × 2 FPGA pins = **32 data pins**, plus 4
trigger/clock pins = **36 target pins**. TX_EN lines go to the GPIO expander and
do not consume FPGA I/O. The BTB split does not change FPGA pin count; the BTB
carries one protected merged node per external port (not separate TX/RX), plus
3.3 V/GND/control.

| Front end | Data/FPGA pins | Direction control | FPGA pins | Simultaneous in/out |
| --- | ---: | --- | ---: | --- |
| **Split TX/RX, 3.3 V, GPIO expander TX_EN (selected)** | 16 TX + 16 RX | TX_EN from expander | 32 | **Yes** |
| Single-pin direct 3.3 V, internal OE (earlier baseline) | 16 | FPGA `OE` | 16 | No (half-duplex) |
| Per-pin `74LVC1T45`, 1.2–5 V (future) | 16 | 16 `DIR` + 2 `OE` | 34 | No |
| Per-byte `74LVC8T245` | 16 | 2 `DIR` + 2 `OE` | 20 | No (per byte) |

Trigger/clock add 4 pins in this count. Full baseline:

```text
37 (UHSIF) + 46 (DDR3) + 36 (split TX/RX target) + 12 (config) + 1 (IRQ) = 132
```

With 30% margin: **172 FPGA I/O** — PGL50H 304 I/O (43.4% raw / 56.6% margin),
GW5AT-60 PG484A 297 I/O (44.4% raw / 57.9% margin). If trigger/clock are also
split into TX/RX pairs, target is 40 pins and the baseline is 136 raw / 177
margin.

### 4.1 Separate TX/RX paths and active probing

- TX and RX are permanently connected to the port node. RX monitors the node
  regardless of TX_EN, so the FPGA can drive and read the same port at the same
  time (**active probing**).
- There is no need to reconfigure a pin direction or insert a receiver turnaround
  guard time. RX readback shows the actual node level, including TX's own drive
  and any external contribution.
- TX enable is slow (I²C/SPI expander: µs–ms latency and jitter). It is suitable
  for configuration-time or per-test-sequence enable and active probing; it is
  not cycle-accurate for PHEE event turnaround. If a protocol needs fast
  event-driven TX enable, reserve dedicated FPGA pins or a fast latch/SPI
  expander/CPLD for those channels.
- For shared half-duplex push-pull buses, disable TX_EN while listening; use
  open-drain for I²C/1-Wire. RX readback during TX can detect contention or a
  short; 33 Ω limits current.
- Independent of TX, the RX input is always high-Z and must not rely on FPGA ESD
  diodes.

### 4.2 Event-driven shared pins

With split TX/RX, listening and driving use separate FPGA pins; TX_EN still
separates driven vs Hi-Z states on a shared bus:

```text
GPIO expander → TX buffer OE ──► TX path ──┐
PHEE action sequencer → FPGA TX data ──────┤── 33 Ω/protection → connector
FPGA RX data ◄── RX buffer ◄───────────────┘   (RX always connected)
```

Half-duplex sequence when TX_EN is used:

```text
LISTEN (TX_EN=0, RX monitoring) → match → WAIT_IDLE → enable TX_EN
  → SEND (RX still monitoring) → disable TX_EN → LISTEN
```

| Bus | Electrical | Driver/receiver | Direction control |
| --- | --- | --- | --- |
| UART half-duplex | Push-pull, idle high | TX/RX buffers | TX_EN on expander; guard time/protocol timing |
| I²C / 1-Wire | Open-drain, pull-up | `74LVC1G07`, `PCA9306`, `ISO1540` | Output only pulls low; never push-pull |
| SPI 3-wire | Push-pull, tri-state | TX/RX buffers | TX_EN; CS/clock separate |
| RS-485 / CAN | Differential | Dedicated transceiver (`THVD1550`, `ADM2587E`) | `DE`/`RE`, not the TX buffer |
| Custom parallel | Push-pull | TX/RX buffers | Per-port TX_EN; RX still monitors |

Timing budget:

| Stage | Typical |
| --- | --- |
| Event detect + PHEE decision | 1–6 FPGA clocks |
| TX buffer enable/disable (GPIO expander) | µs–ms (I²C/SPI), not cycle-accurate |
| TX buffer propagation + protection | a few ns to tens of ns |
| Guard time | 1–2 bit times (protocol-dependent); external target release |
| Cable/target setup | connector and target datasheet |

For active probing, TX_EN can stay on while RX monitors; timing is set by FPGA TX
data and RX capture, not by the expander. For shared half-duplex protocols with
µs-level turnaround, the expander is adequate; for faster protocols use a
dedicated PHY or fast enable path.

Collision handling:

- Read RX before enabling TX to check the bus is idle; abort if the target is
  still driving.
- While TX is enabled, RX can continue monitoring the actual node; a mismatch
  between expected TX and RX readback indicates contention or a short. Disable
  TX_EN via the expander, emit a collision event, and return to LISTEN.
- Use the 33 Ω series resistor/current limit; for I²C/1-Wire use open-drain so a
  collision is a wired-AND, not a short.
- Do not intentionally drive against a strong external push-pull driver.

### 4.3 Loopback / shared node

Because RX is permanently connected to the TX node, **self-loopback is inherent**:
enable TX_EN, drive a pattern, and capture it through RX. No jumper is needed.
For external bench tests, a jumper from the port node to another input is still
safe only under these conditions:

```text
TX ──33 Ω──+── connector / DUT
            │
         [jumper]
            │
RX ◄────────+
```

| Condition | Safe? | Note |
| --- | --- | --- |
| RX input high-Z, same rail | Yes | RX always high-Z; output drives the node |
| Output voltage > 3.3 V input rail | No | ESD/clamp conducts; do not exceed 3.3 V |
| Target also drives push-pull | No | Contention; use half-duplex with TX_EN off or open-drain |
| Both ends open-drain | Yes | Wired-AND; pull-up defines high |
| RX has pull-up/down | Yes | Bias current, but not a short |
| 50 Ω termination to ground | Usually no | Check driver current and swing; not recommended on 3.3 V nodes |
| Long jumper at 100 MS/s | Risky | Capacitance/reflection; keep it short |

At 100 MS/s, the TX/RX buffers, ESD, clamp, and connector capacitance load the
node; keep the node short, use 33 Ω at the TX buffer, and check edges with a
scope. Never feed 5 V into the 3.3 V node even when TX_EN=0: clamp diodes will
conduct.

## 5. UG225 impact

With split TX/RX, 16-bit UHSIF + 16 target ports:

```text
21 (UHSIF) + 46 (DDR3) + 36 (split TX/RX target) + 12 (config) + 1 (IRQ) = 116
```

116/113 = 102.7% — **does not fit** UG225. Full 32-bit UHSIF + 16 ports:

```text
37 + 46 + 36 + 12 + 1 = 132
```

132/113 = 116.8% — does not fit. Even 16-bit UHSIF + 8 split TX/RX ports is:

```text
21 + 46 + 20 + 12 + 1 = 100
```

100/113 = 88.5%, 13 spare — fits. So UG225 is only for a reduced design/dev
board; the full baseline requires PGL50H (304 I/O), PG484A (297 I/O), or similar.

## 6. Part candidates

The selected 16-port front end is **split TX/RX direct 3.3 V** with 33 Ω +
`TPD4E1U06`/`BAT54S` protection and an external GPIO expander for TX_EN. See
[v2-io-driver-selection.md](v2-io-driver-selection.md) for the BOM and test plan.

| Part | Function | Key specs | Notes |
| --- | --- | --- | --- |
| `SN74LVC1G125` / `SN74LVC1G126` | Single tri-state buffer/driver | 3.3 V, 32 mA class, ~100+ Mbps | TX buffer per port (active-low / active-high OE) |
| `SN74LVC1G34` / `SN74LVC1G125` | Single buffer/receiver | 3.3 V, high-Z input | RX buffer per port |
| `PCAL6416A` / `PCA9555` | 16-bit I²C GPIO expander | 16 TX_EN outputs | Saves FPGA high-speed pins; POR-safe default needed |
| `SN74LVC8T245` | 8-bit dual-supply transceiver | 1.2–5.5 V, 500 Mbps, 32 mA, DIR/OE | Future 5 V/1.2 V or banked alternative |
| `SN74AXC8T245` | 8-bit dual-supply transceiver | 0.9–3.6 V, 500 Mbps | Lower-voltage variant |
| `SN74LVC1G07` | Single open-drain buffer | 1.65–5.5 V, 32 mA | I²C/1-Wire low-side drive |
| `PCA9306` | I²C/SMBus level translator | 1.8–5 V, open-drain | I²C voltage translation |
| `ISO1540` | Isolated I²C | 2.5 kVrms, 1 Mbps | Isolated I²C port |
| `THVD1550` | RS-485 transceiver | 50 Mbps, 3.3/5 V | Non-isolated RS-485; `ADM2587E` for isolated |
| `ISO7741` | 4-channel digital isolator | 100 Mbps, 5 kVrms, 10.7 ns | Low-speed control/trigger |
| `Si8641` | 4-channel digital isolator | 150 Mbps, 5 kVrms | Faster low-speed boundary |
| `ADuM1401` | 4-channel digital isolator | 100 Mbps, 2.5 kVrms | Alternative |
| `ADN4651` | Isolated LVDS | 600 Mbps | High-speed isolated link, not per-channel logic |
| `ISO5451` | Isolated gate driver | 2.5 A source / 5 A sink, 5.7 kVrms, 76 ns | High-voltage/load output |
| `ADM2587E` | Isolated RS-485 | 2.5 kV, integrated DC-DC, 500 kbps | Protocol port |
| `TPD4E1U06` / `TPD8E003` | ESD protection | 4/8 channel | Connector side |
| `BAT54S` | Schottky clamp | Dual series | Input clamp to rails |

### 6.1 First-board BOM proposal

| Block | Part | Qty | Purpose |
| --- | --- | ---: | --- |
| 16 split TX/RX ports, 3.3 V (selected) | TX buffer + RX buffer + protection | 16 + 16 | Per-port simultaneous input/output, active probing |
| TX enable | GPIO expander `PCAL6416A`/`PCA9555` | 1–2 | 16 TX_EN outputs; no FPGA pins |
| Mainboard↔IO board | High-speed BTB connector pair + passive daughterboard | 1 pair + 1+ | Carries protected port nodes; daughterboard only form-factor/connector conversion |
| Future 5 V/1.2 V | `SN74LVC1T45` / `SN74AXC1T45` | 16 | Not fitted |
| Input protection | `TPD4E1U06` + `BAT54S` | 4 + 16 | ESD/TVS and rail clamp |
| Output series | 33 Ω + TX_EN pulls | 16 + 16 | Source termination and safe default |
| Optional isolated trigger | `ISO7741` + `B0505S-1W` | 1 + 1 | 4-channel isolated boundary |
| I²C (if needed) | `PCA9306` or `ISO1540` | 1 | Open-drain translation/isolation |
| RS-485 (if needed) | `THVD1550` or `ADM2587E` | 1 | Differential protocol port |

Selected: 16 data ports × 2 FPGA pins = 32 data pins + 4 trigger/clock = 36 target
pins. The GPIO expander handles TX_EN; it does not add FPGA pins.

## 7. Protection and voltage rules

- Series resistor at every TX buffer output (33 Ω proposed; 22–100 Ω depending on
  speed); clamp to local rails; TVS/ESD on the mainboard before the BTB; short
  ground return.
- Do not rely on FPGA ESD diodes for external stress.
- TX_EN defaults disabled (Hi-Z); output current limit and short-circuit
  awareness; RX readback for contention detection.
- Target voltage interlock: the MCU/FPGA must not drive an unpowered target.
- 3.3 V only in the baseline; 5 V inputs require a future translator/clamp and
  must never feed 5 V into the 3.3 V FPGA/buffer rail.
- Confirmed 6-layer mainboard: continuous ground plane under I/O and BTB,
  controlled impedance for DDR3/UHSIF, short TX/RX/protection paths, TX_EN traces
  routed away from high-speed lines.
- BTB signal integrity: high-speed BTB with ground/shield pins and low stub; the
  100 MS/s node sees BTB + daughterboard capacitance, so validate edges/eye with
  a scope. Passive IO board layer count is TBD.
- Isolated boundary: keep creepage/clearance, use isolated DC-DC, and tie the
  isolated ground to the target ground only at the connector.

## 8. Availability alternatives for the FPGA

If GW5AT-LV60PG484 is hard to source, the full baseline (**132 FPGA I/O** with
split TX/RX) can fit:

| Part | Logic / BRAM | I/O | Package | Notes |
| --- | --- | ---: | --- | --- |
| **Pango PGL50H-6IFBG484** | 51.4K LUT4 / 2.4 Mb | **304** | 23×23 FBG484 | 4× 6.375 Gbit/s, DDR3 800, ~¥106–145, stock; PDS; best all-round domestic |
| **Gowin GW5A-60** | 60K LUT4 / 2.1 Mb | 205–226 | UG324A/UG324S/PG324C | Same 60K class, no SerDes (UHSIF does not need it), likely cheaper/more available; verify DDR3 and stock |
| **Gowin GW5AT-75** | 86.7K LUT4 / 4.6 Mb | Confirm | UG484 | More logic/8 SerDes; larger 19×19 package |
| **Lattice ECP5-85** | 84K LUT / 3.7 Mb | 205 (BG381) | 17×17 BG381 | `LFE5U-85F-6BG381C`: no SerDes, -6 slowest, ~$24.68 single, in stock; verify 125 MHz UHSIF and DDR3 800 at -6 |
| **AMD Artix-7 50T** | 52K logic / 2.7 Mb | 210 (CSG324) | 15×15 CSG324 | Vivado; 4×6.6 Gbps GTP; DDR3; mature |
| **AMD Spartan-7 50** | 52K logic / 2.7 Mb | 250 (CSGA324) | 15×15 CSGA324 | Vivado; no SerDes; low cost |
| **Gowin GW2A-55** | 54.7K LUT4 / 2.5 Mb | package-dependent | PG484 etc. | 55 nm, 40 DSP; verify package I/O and DDR3 |

UG225 remains the reduced 113-I/O option (only 16-bit UHSIF + 8 split TX/RX
ports fits). EG4S20 (19.6K LUT/1 Mb) and PGL25G (27K LUT/1.08 Mb) are too small;
Certus-NX-40 is expensive with long lead time; Efinix Ti60 in the 100-ball package
exposes only 61 I/O, so it is not a full-baseline substitute.

## 9. Open questions

1. Is galvanic isolation mandatory for the high-speed inputs, or is common ground
   acceptable with protection?
2. TX_EN timing: is the GPIO expander (I²C/SPI) enough for active probing and
   slow protocols, or does PHEE need fast event-driven TX enable on some channels?
3. Trigger/clock ports: keep 4 single pins, or also split each into TX/RX?
4. TX/RX buffer part and package; open-drain variant for I²C/1-Wire.
5. GPIO expander part/qty/address/interrupt and power-on-safe default.
6. Contention protection and series resistor value under active probing.
7. Connector type/pinout, termination, 6-layer stackup, BTB part/stack height,
   and passive IO daughterboard (Pico2 middle-board/PH) definition.
8. Isolation boundary: which ports (trigger, RS-485, CAN) need it?
9. Final FPGA choice/package: PGL50H-6IFBG484 vs GW5A-60 vs PG484A/UG225;
   ECP5/Artix-7 are fallbacks.
10. Whether the TX buffer `OE` ever needs a direct FPGA pin instead of the GPIO
    expander (adds 16 pins → 148 raw / 192 with margin).

## 10. Sources

Accessed 2026-12-07; revised 2026-12-23.

- TI ISO7741: <https://www.ti.com/product/ISO7741>
- Silicon Labs Si8641: <https://www.silabs.com/documents/public/data-sheets/si864x-datasheet.pdf>
- TI SN74LVC1G125: <https://www.ti.com/product/SN74LVC1G125>
- TI SN74LVC1G34: <https://www.ti.com/product/SN74LVC1G34>
- TI SN74LVC8T245: <https://www.ti.com/product/SN74LVC8T245>
- TI SN74LVC1G07: <https://www.ti.com/product/SN74LVC1G07>
- TI PCA9555: <https://www.ti.com/product/PCA9555>
- TI PCA9306: <https://www.ti.com/product/PCA9306>
- TI ISO1540: <https://www.ti.com/product/ISO1540>
- TI THVD1550: <https://www.ti.com/product/THVD1550>
- TI ISO5451: <https://www.ti.com/product/ISO5451>
- Analog Devices ADM2587E: <https://www.analog.com/en/products/adm2587e.html>
- Pango PGL50H-6IFBG484: <https://www.lcsc.com/product-detail/C48982675.html>
- ALINX P50 core board: <https://www.alinx.com/detail/304.html>
- Gowin GW5A-60 datasheet: <https://www.gowinsemi.com/en/product/arora-v-fpga/>
- Lattice ECP5: <https://www.latticesemi.com/Products/FPGAandCPLD/ECP5>
- AMD Artix-7: <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-7.html>
- AMD Spartan-7: <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/spartan-7.html>
