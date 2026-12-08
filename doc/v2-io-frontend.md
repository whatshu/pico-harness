**English** · [简体中文](zh-CN/v2-io-frontend.md)

# PicoHarness v2.0 external I/O front end

Status: **draft architecture**, 2026-12-07. The FPGA must both capture inputs and
drive outputs, so the front end needs protected receivers, drivers, and an
optional isolation boundary. This document proposes the first-board topology and
parts; it is not a schematic.

## 1. Goals

- 16 high-speed digital input channels at 100 MS/s (1.6 GSa/s aggregate).
- At least 8 output channels for pattern generation, triggers, and protocol
  master signals.
- Target I/O voltage 1.2–5 V, with 5 V tolerance or level shifting.
- Direct FPGA drive with series termination, current limit, ESD, and overvoltage
  protection.
- Optional galvanic isolation for low-speed control/trigger/protocol ports.
- Do not make per-channel isolation the default for 100 MS/s capture: it is slow
  and expensive.

## 2. Architecture options

| Option | Topology | Speed | Isolation | Use |
| --- | --- | --- | --- | --- |
| **A. Protected non-isolated** | Connector → clamp/ESD → level translator → FPGA | 500 Mbps class | None (common ground) | **Recommended for 16 high-speed channels** |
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

## 3. Recommended first-board front end

### 3.1 Input channels (16)

```text
BNC/header → 100 Ω series → BAT54S clamp to 0/VIO → TVS/ESD → 74LVC8T245
           (VCCA = target VIO, VCCB = FPGA bank) → FPGA
```

- Two 8-bit `SN74LVC8T245` receivers for 16 channels.
- `VCCA` = target I/O voltage (1.2–5 V); `VCCB` = FPGA bank (1.8/2.5/3.3 V).
- 100 Ω series resistor, Schottky clamp, TVS/ESD (TPD4E1U06/TPD8E003).
- Input threshold follows `VCCA`; 5 V inputs use `VCCA=5 V`.
- Common ground for the high-speed bank; if the target ground differs, use the
  isolated low-speed boundary, not per-channel isolators.

### 3.2 Output channels (8)

```text
FPGA → 74LVC8T245 (VCCA = FPGA bank, VCCB = target VIO) → 33 Ω series
     → ESD/TVS → connector
```

- One 8-bit `SN74LVC8T245` driver, 32 mA class, 500 Mbps.
- `DIR` fixed for output; `OE` controlled by the FPGA for Hi-Z/safe state.
- 33 Ω series resistor at the source; ESD/TVS at the connector.
- Direct FPGA pin: only for 3.3 V, low-current (≤8 mA), short traces; use 33 Ω +
  ESD. For 1.2–5 V, higher current, or long cables, use the translator/driver.
- For higher current or higher voltage, add a MOSFET/load switch or an isolated
  gate driver (`ISO5451`) instead of overdriving the level translator.

### 3.3 Isolated control/trigger boundary (optional)

- 4-channel digital isolator (`ISO7741`, 100 Mbps, 5 kVrms; or `Si8641`,
  150 Mbps, 5 kVrms) for trigger-in/out, reset, and slow control.
- Isolated DC-DC (`B0505S-1W` class) for the target-side rail.
- For RS-485: `ADM2587E` (2.5 kV, integrated isolated DC-DC, 500 kbps).
- For CAN: an isolated CAN transceiver (for example ISO1042) if CAN is required.

## 4. Pin budget

Each channel has one data pin. Direction control depends on the front end:

| Front end | Data pins | Direction control | FPGA pins | Direction granularity |
| --- | ---: | --- | ---: | --- |
| **Direct FPGA, 3.3 V (selected)** | 16 | `OE` inside the FPGA | 16 | Per pin |
| Per-pin `74LVC1T45`, 1.2–5 V (future) | 16 | 16 `DIR` + 2 `OE` | 34 | Per pin |
| Per-byte `74LVC8T245` | 16 | 2 `DIR` + 2 `OE` | 20 | Per 8-bit group |
| Separate 16 input + 8 output | 24 | 2 `OE` | 26 | Fixed banks |

Trigger/clock pins add 4. The selected 3.3 V design is 16 data + 4 trigger/clock
= **20** target pins. Full baseline:
37 (UHSIF) + 46 (DDR3) + 20 (target) + 12 (config) + 1 (IRQ) = **116**.
The optional per-pin `1T45` design adds 18 control pins (134 total); it is only
for future 5 V/1.2 V targets, not the current board.

### 4.1 One pin, software-selected direction

Yes, but **not simultaneously**. At any moment a pin is either input or output;
software changes the direction through the output enable:

- Input: `OE=0`; the pin is high-Z, `i` is readable.
- Output: `OE=1`; `o` drives the pin.
- Direction change: disable `OE`, wait a guard time, then enable the new driver.

| Scheme | Direction granularity | Pins for 16 ch | Speed | Notes |
| --- | --- | ---: | --- | --- |
| Direct FPGA pin, 1.8–3.3 V | Per pin | 16 | 100 MS/s class | No external DIR; FPGA `OE`; 5 V not allowed |
| `74LVC1T45` per pin, 1.2–5 V | Per pin | 16 data + 16 `DIR` + 2 `OE` = 34 | 420 Mbps | Full per-pin flexibility; 16 small chips |
| `74LVC8T245` per byte | Per 8-bit group | 16 data + 2 `DIR` + 2 `OE` = 20 | 500 Mbps | Pin-efficient, but all 8 pins share direction |
| Auto-direction `TXB0108` | Per pin, sensed | 16 data | ~100 Mbps, weak | Not for 100 MS/s or long cables |

Rules:

- Never enable both drivers. The target must tri-state before the FPGA drives;
  add a direction-switch dead time.
- Reading the pin while the output is enabled may return the driven level, not
  the external bus. Disable `OE`, wait for turnaround, then read.
- Put the series resistor and ESD at the connector; keep the direction control
  close to the translator.
- 5 V pins: `74LVC1T45` with `VCCA=5 V`, `VCCB=3.3 V`; do not feed 5 V into a
  3.3 V FPGA bank.
- Recommendation: **direct 3.3 V FPGA pins; per-pin software direction; no
  simultaneous bidirectional; no hardwired input/output.** `1T45` per pin is only
  a future option for 5 V/1.2 V. A per-byte `8T245` is acceptable only if the
  8-pin group can share direction.
- Glasgow uses exactly this model: `io.Buffer("io", pin)` with `o`/`oe`/`i`; its
  I²C driver uses `o=0`, `oe=~sda_o` for open-drain. See
  [glasgow-reference.md](glasgow-reference.md).
- The model budget is 116 pins with direct 3.3 V pins. The optional per-pin `1T45`
  design is 134 pins; a per-byte `8T245` design is 120 pins but does not provide
  per-pin direction. UG225 (113 I/O) can carry 16-bit UHSIF + 16 target (100)
  but not the full 32-bit/16-channel baseline (116).

### 4.2 Event-driven shared pins

A pin is input or output at any time; the same pin is **time-multiplexed**, never
simultaneous bidirectional. PHEE detects an event while `OE=0`, then switches to
output for the response and releases the pin afterwards. The signal chain is:


```text
PHEE action sequencer → FPGA OE (optional external DIR for future 1T45)
                       → 33 Ω/ESD → connector; input path stays connected
```

A half-duplex sequence is:

```text
LISTEN → match → WAIT_IDLE → TURNAROUND(guard) → SEND → RELEASE → LISTEN
```

| Bus | Electrical | Driver/receiver | Direction control |
| --- | --- | --- | --- |
| UART half-duplex | Push-pull, idle high | `74LVC8T245` / `74LVC1T45` | `DIR` + `OE`, 1–2 bit-time guard |
| I²C / 1-Wire | Open-drain, pull-up | `74LVC1G07`, `PCA9306`, `ISO1540` | Output only pulls low; never push-pull |
| SPI 3-wire | Push-pull, tri-state | `74LVC8T245` | `DIR` + `OE`; CS/clock separate |
| RS-485 / CAN | Differential | Dedicated transceiver (`THVD1550`, `ADM2587E`) | `DE`/`RE`, not an 8T245 |
| Custom parallel | Push-pull | `74LVC8T245` | Group by byte; same direction within a byte |

Timing budget:

| Stage | Typical |
| --- | --- |
| Event detect + PHEE decision | 1–6 FPGA clocks |
| Translator `DIR`/`OE` + driver | a few ns to tens of ns |
| Guard time | 1–2 bit times (protocol-dependent) |
| Cable/target setup | connector and target datasheet |

For ≤1 Mbps half-duplex (UART, 1-Wire), this is comfortable. At 10 Mbps the guard
time is 100–200 ns and becomes tight; above ~10 Mbps use a dedicated protocol PHY
or a transceiver with fast `DE`/`RE`, not a generic level translator.

Collision handling:

- Read the pin before enabling the driver; abort if the target still drives.
- Read back during the response where the electrical standard allows it; on a
  mismatch, release `OE`, emit a collision event, and return to LISTEN.
- Use a series resistor/current limit; for I²C/1-Wire use open-drain so a
  collision is a wired-AND, not a short.
- Group direction by byte for `74LVC8T245`; use `74LVC1T45` only where per-pin
  direction is required. Do not mix unrelated signals in one direction group.

### 4.3 Jumper loopback / shared node

Use a jumper only for bench/self-test. Production hardware must not hardwire
input and output together; direction is selected by software `OE`.

A jumper from output to input is safe **only if the input is high-Z and the
voltage stays within the input rail**:

```text
OUT ──33 Ω──+── connector / DUT
            │
         [jumper]
            │
IN  ──100 Ω─+
```

| Condition | Safe? | Note |
| --- | --- | --- |
| Input high-Z (receiver `OE` off or FPGA pin input), same rail | Yes | Output drives the node; input only sees it |
| Input high-Z, output voltage > input rail | No | ESD/clamp diodes conduct; use a level translator |
| Target also drives push-pull | No | Contention; use half-duplex or open-drain |
| Both ends open-drain | Yes | Wired-AND; pull-up defines high |
| Input has pull-up/down | Yes | Bias current, but not a short |
| Input is 50 Ω terminated | Usually | Check output drive/current and swing |
| Long jumper at 100 MS/s | Risky | Capacitance/reflection; keep it short |

For a **self-test loopback**, output→jumper→input is fine: the input is high-Z,
the output drives, and the FPGA can capture its own pattern. For a **target that
also drives**, use a half-duplex sequence (`RELEASE` before listening) or an
open-drain bus; do not leave both push-pull drivers enabled.

At 100 MS/s, the input capacitance plus jumper/ESD capacitance loads the output;
keep the loopback short, use 33 Ω at the driver and 100 Ω at the receiver, and
check the edge with a scope. If the input has a 3.3 V clamp and the output is 5 V,
the clamp will conduct even though the receiver is high-Z — level-shift first.


## 5. UG225 impact

With direct 3.3 V pins and 16-bit UHSIF:

```text
21 (UHSIF) + 46 (DDR3) + 20 (target) + 12 (config) + 1 (IRQ) = 100
```

100 of 113 I/O = 88.5%, 13 spare — fits. 32-bit UHSIF + 16 target is:

```text
37 + 46 + 20 + 12 + 1 = 116
```

116 of 113 = 102.7%, so the full 32-bit/16-channel baseline does not fit. 32-bit
UHSIF + 8 target is 108 (95.6%, 5 spare); 16-bit UHSIF + 8 target is 92 (81.4%,
21 spare).

The optional per-pin `1T45` (18 control pins) makes even 16-bit + 16 target 118
(104.4%), so UG225 cannot use the 5 V/1.2 V translator option for 16 channels.

## 6. Part candidates## 6. Part candidates

The selected 16-channel driver is **direct 3.3 V FPGA pins** with 33 Ω +
`TPD4E1U06`/`BAT54S` protection. `SN74LVC1T45` is a future option only if the
target voltage changes to 5 V/1.2 V. See
[v2-io-driver-selection.md](v2-io-driver-selection.md) for the BOM and test plan.

| Part | Function | Key specs | Notes |
| --- | --- | --- | --- |
| `SN74LVC8T245` | 8-bit dual-supply transceiver | 1.2–5.5 V, 500 Mbps, 32 mA, DIR/OE | Receiver and driver; two per 16 channels |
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
| 16 high-speed channels, 1.8–3.3 V | Direct FPGA pin + protection | 0 translators | Per-pin `OE`, no external DIR |
| 16 high-speed channels, 5 V/1.2 V (future) | `SN74LVC1T45` / `SN74AXC1T45` | 16 | Not fitted; per-pin `DIR` + 2 bank `OE` |
| 8 output driver (separate bank) | `SN74LVC8T245` | 1 | 8-bit driver, 32 mA, `OE` |
| Per-byte alternative | `SN74LVC8T245` | 2 | 16 data + 4 control; group direction only |
| Input protection | `TPD4E1U06` + `BAT54S` | 4 + 16 | ESD/TVS and rail clamp |
| Output series/ESD | 33 Ω + `TPD4E1U06` | 16 + 4 | Source termination and ESD |
| Optional isolated trigger | `ISO7741` + `B0505S-1W` | 1 + 1 | 4-channel isolated boundary |
| I²C (if needed) | `PCA9306` or `ISO1540` | 1 | Open-drain translation/isolation |
| RS-485 (if needed) | `THVD1550` or `ADM2587E` | 1 | Differential protocol port |

Selected: direct 3.3 V FPGA pins, 16 data + 4 trigger/clock = 20 pins. The optional
`1T45` path is only for future 5 V/1.2 V targets. Two `SN74LVC8T245` give 16 data
+ 4 control = 20 pins, but direction is per 8-bit group, not per pin.

## 7. Protection and voltage rules

- Series resistor at every FPGA/translator pin (22–100 Ω depending on speed).
- Clamp to the local rails; do not rely on FPGA ESD diodes for external stress.
- TVS/ESD at the connector; short ground return.
- Output current limit and short-circuit protection; `OE` defaults to Hi-Z.
- Target voltage interlock: the MCU/FPGA must not drive an unpowered target.
- Isolated boundary: keep creepage/clearance, use isolated DC-DC, and tie the
  isolated ground to the target ground only at the connector.
- 5 V inputs: use `VCCA=5 V` translator or a resistor divider/clamp; never feed
  5 V directly into a 3.3 V FPGA bank.

## 8. Availability alternatives for the FPGA

If GW5AT-LV60PG484 is hard to source, the full baseline (116 FPGA I/O with
direct 3.3 V pins) can fit:

| Part | Logic / BRAM | I/O | Package | Notes |
| --- | --- | ---: | --- | --- |
| **Pango PGL50H-6IFBG484** | 51.4K LUT4 / 2.4 Mb | **304** | 23×23 FBG484 | 4× 6.375 Gbit/s, DDR3 800, ~¥106–145, stock; PDS; best all-round domestic |
| **Gowin GW5A-60** | 60K LUT4 / 2.1 Mb | 205–226 | UG324A/UG324S/PG324C | Same 60K class, no SerDes (UHSIF does not need it), likely cheaper/more available; verify DDR3 and stock |
| **Gowin GW5AT-75** | 86.7K LUT4 / 4.6 Mb | Confirm | UG484 | More logic/8 SerDes; larger 19×19 package |
| **Lattice ECP5-85** | 84K LUT / 3.7 Mb | 205 (BG381) | 17×17 BG381 | `LFE5U-85F-6BG381C`: no SerDes, -6 slowest, ~$24.68 single, in stock; `LFE5UM`/`LFE5UM5G` if SerDes is needed; verify 125 MHz UHSIF and DDR3 800 at -6 |
| **AMD Artix-7 50T** | 52K logic / 2.7 Mb | 210 (CSG324) | 15×15 CSG324 | Vivado; 4×6.6 Gbps GTP; DDR3; mature |
| **AMD Spartan-7 50** | 52K logic / 2.7 Mb | 250 (CSGA324) | 15×15 CSGA324 | Vivado; no SerDes; low cost |
| **Gowin GW2A-55** | 54.7K LUT4 / 2.5 Mb | package-dependent | PG484 etc. | 55 nm, 40 DSP; verify package I/O and DDR3 |

UG225 remains the reduced 113-I/O option. EG4S20 (19.6K LUT/1 Mb) and PGL25G
(27K LUT/1.08 Mb) are too small; Certus-NX-40 is expensive with long lead time;
Efinix Ti60 in the 100-ball package exposes only 61 I/O, so it is not a
full-baseline substitute.

## 9. Open questions

1. Is galvanic isolation mandatory for the high-speed inputs, or is common ground
   acceptable with protection?
2. 16 bidirectional channels or 16 input + 8 output? The latter is simpler but
   costs more FPGA pins.
3. Output voltage/current range: logic only, or relays/high-voltage loads?
4. Isolated boundary: which ports (trigger, RS-485, CAN) need it?
5. Connector type and pinout; 50 Ω/termination for high-speed inputs.
6. Front-end bandwidth/ESD target; 100 MS/s input needs low capacitance.
7. Final FPGA choice/package: PGL50H-6IFBG484 vs GW5A-60 vs PG484A/UG225; ECP5/Artix-7 are fallbacks.

## 10. Sources

Accessed 2026-12-07.

- TI ISO7741: <https://www.ti.com/product/ISO7741>
- Silicon Labs Si8641: <https://www.silabs.com/documents/public/data-sheets/si864x-datasheet.pdf>
- TI SN74LVC8T245: <https://www.ti.com/product/SN74LVC8T245>
- TI SN74LVC1G07: <https://www.ti.com/product/SN74LVC1G07>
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
