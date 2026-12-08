**English** · [简体中文](zh-CN/v2-io-driver-selection.md)

# PicoHarness v2.0 I/O driver selection

Status: **selected**, 2026-12-08. Target FPGA: PGL50H-6IFBG484 (304 I/O,
VCCIO 3.3 V). Target I/O is **3.3 V only**; no 5 V, no 1.2 V.

Decision: **direct FPGA pin per channel**, internal `OE` selects input/output,
external 33 Ω + clamp + ESD. No level translator, no external `DIR`.

## 1. Requirements

- 16 high-speed channels, 100 MS/s.
- 3.3 V CMOS target only.
- Each pin software-configurable as input or output; no simultaneous bidirectional.
- Hardware must not hardwire direction.
- Pico-style 2.54 mm header, plus expansion headers.
- Low cost, small BOM, domestic availability.

## 2. Selected topology

```text
FPGA pin ── 33 Ω ──+── connector
                   │
                 BAT54S clamp to 3.3 V/GND
                   │
                 TPD4E1U06 ESD
```

- The FPGA pin is a tri-state buffer: `o` data, `oe` direction, `i` readback.
- Input: `oe=0`, pin high-Z; external target drives it.
- Output: `oe=1`, pin drives 3.3 V CMOS.
- Safe: `oe=0` at reset; external pull-down on the header side is optional.
- No `DIR`/`OE` translator pins; no 1T45, no 8T245.

## 3. BOM (16 channels)

| Ref | Part | Package | Qty | LCSC price (indicative) | Purpose |
| --- | --- | --- | ---: | --- | --- |
| U1–U4 | `TPD4E1U06DCKR` | SOT-363 | 4 | ¥0.49–0.76 | 4-channel ESD/TVS |
| D1–D16 | `BAT54S` | SOT-23 | 16 | ~¥0.10 | Clamp to 3.3 V/GND |
| R1–R16 | 33 Ω 1% | 0402 | 16 | ~¥0.01 | Source series |
| C1–C4 | 100 nF | 0402 | 4 | ~¥0.01 | Local decoupling |
| J1 | 2×20, 2.54 mm | THT | 1 | ~¥1 | Pico-style main header |
| J2 | 2×10, 2.54 mm | THT | 1 | ~¥0.6 | Future expansion |
| J3 | 2×5, 2.54 mm | THT | 1 | ~¥0.4 | SWD/UART/IRQ |

Indicative total: **¥5–8** for 16 channels, excluding PCB.

## 4. Pin budget

| Signal | Count | Notes |
| --- | ---: | --- |
| Data `IO[15:0]` | 16 | Direct FPGA pins |
| Trigger/clock | 4 | 2 trigger + 2 clock |
| **Total** | **20** | No external DIR/OE |

Full baseline:

```text
37 (UHSIF) + 46 (DDR3) + 20 (target/trigger/clock) + 12 (config) + 1 (IRQ) = 116
```

PGL50H 304 I/O: 38.2% raw, 49.7% with 30% margin. LUT 44.4%, BSRAM 62.1%,
DSP 3.1%. Fits comfortably.

## 5. Direction control

| State | FPGA `oe` | Pin | Target |
| --- | ---: | --- | --- |
| Input | 0 | High-Z, `i` readable | Drives the pin |
| Output | 1 | Drives `o` | Receives |
| Safe | 0 | High-Z | Must not drive |

Rules:

- Change `o` before setting `oe=1`; clear `oe` before reading an external driver.
- Never enable `oe` while the target drives push-pull.
- Direction turnaround guard: 1–2 target bit times for UART; for 100 MS/s,
  minimize the number of direction changes.
- The FPGA input path is always readable when `oe=0`.

## 6. Protection and layout

- 33 Ω series at the FPGA pin, close to the FPGA; ESD/clamp at the connector.
- `BAT54S` clamps to 3.3 V and GND; `TPD4E1U06` for IEC ESD.
- 3.3 V only: do not connect 5 V. The FPGA pin is not 5 V tolerant.
- No 50 Ω termination on shared/loopback inputs; 3.3 V/50 Ω needs 66 mA, more
  than a typical FPGA pin.
- Keep the header-to-FPGA trace short; ground pins between channel groups.
- Set PGL50H IOB drive to 8–12 mA (verify in PDS); 33 Ω limits ringing.
- `oe` default 0; add a weak external pull-down on the header side only if the
  target may float.

## 7. Connector plan

The board cannot be 21×51 mm Pico size: PGL50H alone is 23×23 mm, plus DDR3,
CH32H417, USB-C, and power. Use a **Pico-style 2×20 header layout on a larger
board**:

- J1: 2×20, 2.54 mm, Pico-style; 16 I/O + 4 trigger/clock + 3.3 V + GND + spare.
- J2: 2×10 expansion; 16 additional I/O + 3.3 V + GND for future 32 channels.
- J3: 2×5 debug/protocol; SWD, UART, IRQ, BOOT.
- 3.3 V only; do not expose 5 V/VSYS as I/O.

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

Do not fit the 1T45 by default: with a 3.3 V target it adds 16 chips, 18 control
pins, and ~4 ns propagation delay for no benefit.

## 9. Cost comparison

| Scheme | Translators | Control pins | 16-ch cost | Per-pin direction |
| --- | ---: | ---: | ---: | --- |
| **Direct FPGA, 3.3 V** | **0** | **0 (internal OE)** | **~¥5–8** | **Yes** |
| 16× `SN74LVC1T45` | 16 | 18 | ~¥11–16 | Yes (only for 5 V/1.2 V) |
| 2× `SN74LVC8T245` | 2 | 4 | ~¥3–5 | No (per byte) |

## 10. Test plan on the dev board

No custom validation board yet. Use the PGL50H dev board (ALINX P50 or
equivalent) plus a breakout:

1. Configure 16 FPGA pins as input, read external 3.3 V levels.
2. Configure as output, drive 0/1, measure 3.3 V swing and edge.
3. 100 MS/s loopback: output pattern → short wire → input; check eye/jitter.
4. Direction turnaround: measure `oe` to valid input/output.
5. Clamp/ESD: inject 5 V through 33 Ω, verify clamp current and no latch.
6. Thermal: 16 channels at 100 MS/s.

## 11. Open questions

1. J1 pin allocation: full Pico-style mapping or a documented custom map?
2. J2 expansion: 16 more I/O or mixed protocol/trigger?
3. Header type: 2.54 mm THT, 2.54 mm SMD, or IDC?
4. Do we need a 3.3 V current limit / target power measurement on J1?
5. Final FPGA: PGL50H vs GW5A-60 vs PG484A.

## 12. Sources

Accessed 2026-12-08.

- TI TPD4E1U06: <https://www.ti.com/product/TPD4E1U06>
- TI SN74LVC1T45: <https://www.ti.com/product/SN74LVC1T45>
- TI SN74AXC1T45: <https://www.ti.com/product/SN74AXC1T45>
- TI SN74LVC1G07: <https://www.ti.com/product/SN74LVC1G07>
- TI SN74LVC1G125: <https://www.ti.com/product/SN74LVC1G125>
- LCSC TPD4E1U06 (C194628): <https://item.szlcsc.com/194628.html>
- PGL50H data sheet: <http://www.pangomicro.com/en/uploads/43087615_1711095655.pdf>
- Raspberry Pi Pico datasheet (mechanical): <https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf>
