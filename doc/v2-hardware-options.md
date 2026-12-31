**English** · [简体中文](zh-CN/v2-hardware-options.md)

# PicoHarness v2.0: MCU and FPGA options

Status: **selection confirmed**, 2026-12-07. **CH32H417QEU6 + GW5AT-60
(PG484A)** is the design baseline. The BOM is not frozen until bench validation
and synthesis. This document records the comparison, the resource estimate, and
the fallback options.

**Confirmed selection (2026-12-07): CH32H417 + GW5AT.** The design baseline is
**CH32H417QEU6** (QFN128) and **GW5AT-60** in the **PG484A** package. The resource
estimate in [v2-resource-estimate.md](v2-resource-estimate.md) shows 38.1% LUT,
70.5% BSRAM, 2.2% DSP, and 57.9% I/O with 30% margin. A signal-level review
(Section 3.4) records Artix UltraScale+ AU7P and PolarFire MPF100T as fallback /
upgrade options, not the baseline.

**Package constraint:** the **UG225** package has only **113 user I/O**. The
full baseline needs 132 FPGA I/O before spare margin, so UG225 cannot carry
32-bit UHSIF + DDR3 x16 + 16 split-TX/RX target ports. It can carry 16-bit UHSIF +
8 split-TX/RX target ports at 100 I/O (13 spare); 16 ports need 116 and do not
fit. The board is **6-layer**; each target port uses two FPGA pins (separate TX
and RX buffers on the same port pin) with TX enable from an external GPIO
expander for active probing. The full-featured board should use **PG484A (297
I/O)** or PGL50H (304 I/O); the
UG225 dev board is a validation vehicle for PHEE/DDR3/resource work, not the full
UHSIF link.

Numbers below are vendor claims or community measurements, not bench-validated on
a PicoHarness v2.0 board. Treat them as selection inputs, not guarantees.

## 1. Selection criteria

The architecture is fixed enough to define gates:

1. **USB3 Gen 1 (5 Gbit/s) device port** with USB 2.0 fallback, USB-C receptacle.
2. **Sustained bulk throughput ≥200 MB/s baseline, ≥300 MB/s stretch**, with a
   credible path to 400 MB/s.
3. **MCU↔FPGA backhaul** at least as fast as the USB3 stream, with bounded
   latency and flow control. The backhaul is as important as the USB PHY.
4. **MCU CPU/RAM/flash** for the USB3 stack, control protocol, PHP package
   manager, PHEE loader, board management, and diagnostics.
5. **FPGA capacity** for PHEE, capture/trigger, protocol codec, DDR controller,
   timestamping, and the MCU link.
6. **Toolchain and supply**: available in the target market, supported OS/toolchain,
   package/assembly cost, lifecycle, and documentation.
7. **Security/recovery**: signed firmware/bitstream path, rollback, safe outputs.
8. **Power/thermal** fit for a bench instrument with target supply and measurement.

### 1.1 Cost-effective application scenario

For sizing, use a concrete baseline rather than the maximum possible instrument:

- 16 digital channels at 100 MS/s (1.6 GSa/s aggregate), or 8 channels at
  200 MS/s for the same aggregate rate.
- 256–512 MiB DDR3 capture; 200 MB/s sustained USB3 streaming, with 300 MB/s as
  a stretch target.
- PHEE with 32–64 rules, 16 states, 8 counters, 8 timers, and 16 outputs.
- 16 target ports (split TX/RX, 32 FPGA pins) plus trigger in/out, SWD/UART/SPI/I2C, and target
  power/measurement.

Not the baseline: 16 channels at 200 MS/s (3.2 GSa/s), 1 GiB capture, and
300+ MB/s streaming. Those are stretch goals and directly drive FPGA/DDR/USB
cost.

### 1.2 FPGA sizing estimate

Planning estimates for the baseline; they must be replaced by a synthesis
resource report.

| Block | LUT estimate | BRAM estimate | DSP | Notes |
| --- | --- | --- | --- | --- |
| Capture + trigger, 16 ch × 100 MS/s | 2–5K | 32–64 KB | 4–8 | Packing, timestamp, pre/post trigger |
| PHEE, 32–64 rules | 6–15K | 16–64 KB | 8–16 | Parallel rules; time-multiplex to reduce LUTs |
| DDR3 x16 controller | 3–6K | 16–32 KB | 0 | Soft controller; hard controller would save LUTs |
| Protocol codec (SPI/I²C/UART/SWD) | 2–4K | 16–32 KB | 0 | Streaming decoders |
| UHSIF / MCU link | 1–2K | 16–32 KB | 0 | 32-bit 125 MHz FIFO/CDC |
| Glue, clock, reset, config | 1–3K | 8–16 KB | 0 | |
| **Subtotal** | **15–35K** | **104–240 KB** | **12–24** | |
| **+30% margin** | **20–46K** | **1.0–2.5 Mb** | **16–32** | |

Sizing conclusion:

- **35K–45K LUT, 1.8–2.5 Mb BRAM, 72–120 DSP, 150–250 I/O, DDR3, no SerDes
  required** is the cost-effective class.
- **GW5AT-60** (59.9K LUT4, 2.1 Mb BSRAM, 118 DSP, 297 I/O, 4×12.5 Gbit/s) is
  one tier above the estimate on LUT: about 1.3–1.7× the likely LUT need, with
  four SerDes that the UHSIF baseline does not use. The detailed model shows
  BSRAM/I/O make the 35K–45K alternatives tight, so GW5AT-60 is the confirmed
  fit; see [v2-resource-estimate.md](v2-resource-estimate.md).
- **GW5A-25** (23K LUT4, 1.0 Mb BSRAM, 28 DSP, no SerDes) is the lower-cost
  Gowin option, but it sits at the low end of the 20–46K range and has only
  ~1 Mb BSRAM; it is only viable if PHEE is time-multiplexed and the capture
  FIFO is small.
- 150-I/O devices are tight once DDR3 and target I/O are counted; prefer 180–300
  usable I/O.

### 1.3 MCU sizing estimate

| Task | CPU / memory need | Notes |
| --- | --- | --- |
| USB3 device stack, descriptors, endpoints, DMA | 100–200 MHz, 128–256 KB SRAM | The stack and DMA engine must sustain 200 MB/s |
| Control protocol, PHP manager, PHEE loader | 100–200 MHz, 128–256 KB SRAM | Separate core or time-sliced |
| Board management, measurement, recovery | 50–100 MHz, 32–64 KB | Can share the control core |
| Streaming at 200 MB/s | DMA + ≥200 MB/s MCU↔FPGA link | CPU must not copy per byte |

Sizing conclusion: **200–300 MHz 32-bit CPU, 256–512 KB SRAM, 512 KB–1 MB flash,
integrated USB3 5 Gbit/s, ≥200 MB/s MCU↔FPGA link, DMA, and a hardware CRC/flow
control path** are comfortable. The MCU needs enough headroom for USB3 stack plus
protocol/package management, not a 1 GHz application processor.

- **CH32H417QEU6** (400 + 160 MHz, 896 KB SRAM, 960 KB flash, UHSIF ~500 MB/s)
  is about 1.5–2× the CPU need and ~2× the link need, but at ~$6 it is a strong
  value; it also leaves room for PHP, PHEE, and diagnostics.
- **CH569** (120 MHz, 128 KB SRAM, 448 KB flash, 1.2 Gbit/s SerDes/HSPI) is below
  the comfortable point for 200 MB/s plus a package manager; use only for a
  lower-throughput variant.
- **FX3** (200 MHz ARM9, 512 KB SRAM, GPIF II ~400 MB/s) meets the streaming
  need but has less CPU/flash headroom and needs external firmware storage.

### 1.4 Cost-effective sweet spot

The table groups by LUT only; BSRAM/I/O can move the fit, as the detailed model
shows.

| Class | Examples | Fit | Relative cost |
| --- | --- | --- | --- |
| ~23K LUT | GW5A-25 | Tight; no SerDes; ~1 Mb BSRAM | Lowest |
| **35K–45K LUT** | **ECP5-45, Artix-7 35T, Certus-NX-40, Spartan-7 50** | **Best fit for the baseline** | **Mid** |
| ~60K LUT | GW5AT-60, ECP5-85, Artix-7 50T | Safe, one tier above; more I/O/SerDes | Higher |
| 80K+ LUT | AU7P, MPF100T, Ti120 | Premium; only for 3.2 GSa/s, 10G links, or reliability | Highest |

For the baseline, a **35K–45K LUT** FPGA is the value sweet spot on LUT alone.
The detailed model in [v2-resource-estimate.md](v2-resource-estimate.md) shows
LUT 38.1%, BSRAM 70.5%, DSP 2.2%, and I/O 57.9% with 30% margin on GW5AT-60.
Once BSRAM and I/O are counted, ECP5-45 (77% BSRAM) and Artix-7 35T (83% BSRAM,
89% I/O) are tight, and GW5A-25 cannot fit the default model. GW5AT-60 is
therefore a reasonable fit, not a large over-spec; it is confirmed. Cross-vendor
35K–45K parts remain fallback options, not a cost-driven reason to change.

## 2. MCU candidates

| Candidate | CPU / memory | USB | MCU↔FPGA link | Package / notes | Main risk |
| --- | --- | --- | --- | --- | --- |
| **WCH CH32H417** | Dual QingKe RISC-V V5F 400 MHz + V3F 144–160 MHz; 896 KB SRAM (128 KB ITCM + 256 KB DTCM + 512 KB shared); 960 KB CodeFlash; 56 KB bootloader | USB 3.2 Gen 1 5 Gbit/s + USB2 HS/FS OTG; Type-C/PD; measured ~447–450 MB/s single endpoint, ~420 MB/s duplex | UHSIF 32-bit up to 125 MHz, 8/16/32-bit, ~500 MB/s theoretical, ~428–440 MB/s measured | QFN128/88/68/60×6; ~$6 indicative; MounRiver Studio / RISC-V GCC; WCH-LinkE; openwch SDK | Young ecosystem; community reports of UHSIF line/channel quirks; USB3 driver/WinUSB; documentation and long-term supply need validation |
| **WCH CH569** | RISC-V3A 120 MHz; 448 KB CodeFlash + 32 KB DataFlash + 24 KB boot; 16 KB + up to 96 KB RAM | USB3.0 5 Gbit/s + USB2 HS | 1.2 Gbit/s SerDes; 128-bit DMA; HSPI | QFN68; low cost | CPU/RAM/backhaul likely below the 200 MB/s baseline; good for a lower-cost variant |
| **Infineon FX3 (CYUSB3014)** | ARM926EJ-S 200 MHz; 512 KB SRAM; no internal flash (firmware in RAM/I²C EEPROM/SPI) | USB3 Gen 1 5 Gbit/s + USB2 | GPIF II 32-bit up to 100 MHz, ~400 MB/s | 121-BGA; mature SDK; signed CyUSB3 driver | Older CPU, external firmware storage, BGA, lower headroom for package/protocol work |
| **Infineon FX10** | Dual Cortex-M4F/M0+; 512 KB flash; 128 KB SRAM + 1 MB data buffer | USB 3.2 Gen 2 10 Gbit/s; USB-C orientation/flip-mux | 16-lane LVDS @1.25 Gbit/s; 32-bit LVCMOS @160 MHz DDR; 2× QSPI | 10×10 BGA; 7 SCBs; crypto accelerator | Cost, BGA, 10 Gbit/s may exceed the board's needs; more complex bring-up |
| **Infineon FX20** | Dual Cortex-M4/M0+; 512 KB flash; 128 KB SRAM + 1 MB buffer | USB 3.2 Gen 2×2 20 Gbit/s | High-bandwidth LVDS/LVCMOS | BGA | Overkill for USB3.0; cost/power |
| **STM32MP2 (e.g. STM32MP25)** | Cortex-A35 + Cortex-M33; Linux capable | USB3 DWC3 | External FPGA link via FMC/SPI/etc. | BGA; Linux BSP | Application processor, not a bare-metal MCU; much higher software complexity |

Notes:

- The CH32H417 is the only low-cost candidate found so far that combines an
  integrated 5 Gbit/s USB3 PHY with a 500 MB/s parallel interface and a
  dual-core CPU with 896 KB SRAM. It is the closest match to "USB3 MCU + FPGA".
  It still needs bench validation: UHSIF throughput/latency, USB3 driver support,
  errata, and toolchain maturity.
- The FX3 is the mature, well-documented fallback. Its 400 MB/s GPIF II link and
  signed driver reduce integration risk, but the ARM9 and 512 KB SRAM leave less
  room for a package manager and protocol stack.
- The FX10/FX20 are candidates if the project later wants 10/20 Gbit/s or a
  standard-class composite device; they are likely overkill for the first USB3.0
  board.
- A USB3 bridge plus a separate MCU (for example FT601 + RP2350) is technically
  possible, but it does not satisfy the "USB3 MCU" direction and adds a chip.
  Keep it only as a fallback if no integrated MCU passes validation.

### 2.1 CH32H417 variants

| Variant | Package / GPIO | UHSIF | SerDes | Type-C/PD | Fit |
| --- | --- | --- | --- | --- | --- |
| **CH32H417QEU6** | QFN128 / 95 | Full 32-bit 125 MHz | Yes | Yes | **First choice**; enough pins for UHSIF, control, power/measurement, and debug |
| CH32H417MEU6 | QFN88 / 65 | Full | Yes | Yes | Compact fallback if the pin budget fits; single QSPI, 8/16-bit FMC, no SDIO |
| CH32H417WEU6 | QFN68 / 50 | Incomplete | No | No | Not suitable for a full UHSIF + Type-C design |
| CH32H416RDU6 | QFN60 / 48 | No | No | Yes | No UHSIF; not suitable |
| CH32H415 | QFN60 / 54 | No | No | TBD | No USB3; not suitable |

Why QEU6 first:

- A 32-bit UHSIF plus a few control/clock pins, USB-C/PD, FPGA configuration,
  power/measurement, target control, and debug can consume 60–80 GPIO.
  The [Wi-Fi and charger proposal](v2-wifi-power.md) adds seven radio signals
  and two charger signals with shared I²C, giving 69–89 of 95 on QEU6.
  This exceeds MEU6's 65 GPIO even before checking alternate functions.
- QEU6 has the full UHSIF, SerDes, dual QSPI, SDIO, and FSMC/SDRAM feature set.
  MEU6 drops SDIO and one QSPI; WEU6 reports an incomplete UHSIF and drops
  SerDes/Type-C, so it is not a safe basis for the first board.
- The QEU6 QFN128 is easier to route for a first prototype than a BGA, while
  still exposing enough pins.

Keep the MEU6 as a cost-reduced variant only after the pin/resource budget is
fixed. Do not use WEU6, H416, or H415 for the full architecture.

Other WCH families were checked and are not shortlisted: CH32V307/CH32F207 and
similar parts are USB2-only; CH569/CH565 have USB3 but lower CPU, RAM, and
backhaul. None matches the first-board requirement as well as CH32H417QEU6.

### Dynamic-loading implications

PHP needs either a bootloader with bank swap or an MPU-isolated module ABI:

- **CH32H417:** WCH provides an IAP bootloader and community projects update the
  application over USB HID. Treat this as a `full-image` path for the first
  board; module loading is not documented. The IAP flow is evidence that
  in-field app replacement is practical.
- **FX3:** firmware is loaded into RAM by the host and can be stored in an
  external I2C EEPROM/SPI flash. This is a `full-image` path with no MPU; the
  bootloader/recovery design must be external.
- **FX10/FX20:** internal flash and dual CPU; check vendor support for dual-bank
  update, secure boot, and MPU. Likely `full-image` first.
- **CH569:** check the IAP/bootloader support and RAM budget; likely `full-image`
  only.

Conclusion: plan the first board around PHP `full-image` (dual-bank or
bootloader-based); add `module`/`xip` only after the MCU and MPU/ABI design are
proven.

## 3. FPGA candidates

| Candidate | Logic / memory | DSP / SerDes | Memory / I/O | Toolchain / notes | Main risk |
| --- | --- | --- | --- | --- | --- |
| **Lattice ECP5-85** | 84K LUTs; 3.7 Mb BRAM | 156 DSP; no SerDes (LFE5U); 4×3.2 Gbit/s (LFE5UM); 4×5 Gbit/s (LFE5UM5G) | DDR3 800; 205 I/O (BG381) | Diamond/Radiant; open-source nextpnr-ecp5/Trellis; LFE5U-85F-6BG381C ~$24.68 | Older 40 nm; -6 slowest; verify 125 MHz/DDR3 timing |
| **Gowin GW5AT-60** | 59.9K LUT4; 2.1 Mb BSRAM + 468 Kb SSRAM | 118 DSP; 4× 12.5 Gbit/s SerDes; PCIe 2.0 | DDR3 support (rate TBD); 297 I/O in PG484A | Gowin EDA; 22 nm; China supply | Toolchain/IP maturity; documentation; SI at high speed |
| **Gowin GW5A-25** | 23K LUT4; ~1.0 Mb BSRAM + 118 Kb SSRAM | 28 DSP; no high-speed SerDes (Arora V non-T) | DDR3 up to 1066 Mbit/s | Gowin EDA; 22 nm; low cost | May be tight for PHEE + capture + DDR; no SerDes |
| **AMD Artix-7 50T** | 52K logic cells; 2.7 Mb RAM | 120 DSP; 4× 6.6 Gbit/s GTP | DDR3; 150+ I/O | Vivado; 28 nm; mature | Older process; cost; but very well supported |
| **AMD Spartan UltraScale+ SU35P** | 36K system logic cells; 16K CLB LUTs; 1.93 Mb RAM | 48 DSP; transceiver count depends on variant | 304 I/O; 16 nm | Vivado; new family | New/less proven; check transceiver and memory-controller options |
| **Efinix Titanium Ti60** | 62K logic elements; 2.6 Mb embedded RAM | 160 DSP; 16 Gbit/s SerDes | LPDDR4/DDR4 class; HSIO up to 1.5 Gbit/s | Efinity; 16 nm; low power | Smaller ecosystem; toolchain/IP availability |

Notes:

- PHEE + capture + a 32-bit 125 MHz MCU link does not require a large FPGA. A
  25K–60K LUT device is the likely range; the DDR controller and I/O count may
  drive the choice more than raw logic.
- If the MCU link is 32-bit 125 MHz (500 MB/s), the FPGA needs a reliable
  125 MHz parallel interface and enough BRAM/FIFOs to absorb bursts. SerDes is
  not required, but it is useful for a future higher-speed link or an external
  trigger/clock.
- ECP5-85 is attractive for open-source tooling and long familiarity; GW5AT-60
  offers more SerDes and China supply; Artix-7 50T is the lowest-risk Vivado path;
  Ti60 is a low-power alternative. The decision should follow the resource
  estimate and the MCU choice.

### 3.1 GW5AT variants

| Variant | LUT4 | BSRAM | DSP | Transceivers | Package / I/O | Fit |
| --- | --- | --- | --- | --- | --- | --- |
| GW5AT-15 | 15,120 | 630 Kb | 34 | 4× 10 Gbit/s | MG132 8×8 MBGA, 53 I/O; CS130F WLCSP | I/O too few for 32-bit UHSIF + DDR3 + target; not first choice |
| **GW5AT-60** | 59,904 | 2,124 Kb | 118 | 4× 12.5 Gbit/s | PG484A 23×23 PBGA, 297 I/O; CS234 WLCSP, 132 I/O | **First choice: PG484A**; balanced logic, memory, SerDes, and I/O |
| GW5AT-75 | 86,688 | 4,608 Kb | 213 | 8× 12.5 Gbit/s | Larger PBGA; confirm | Fallback if PHEE + capture exceeds GW5AT-60 |
| GW5AT-138 | 138,240 | 6,120 Kb | 298 | 8× 12.5 Gbit/s | Larger PBGA; confirm | Likely overkill for the first board |
| GW5A-25 | 23,040 | 1,008 Kb | 28 | None (Arora V non-T) | QFN/PBGA options; confirm | Low cost, but no SerDes and limited headroom |
| GW5AST-138 | 138,240 | 6,120 Kb | 298 | 8× 12.5 Gbit/s | PBGA; confirm | Contains a hard RISC-V AE350 core; excluded by the no-CPU-in-FPGA rule and unnecessary |

Why GW5AT-60 in PG484A:

- 59.9K LUT4, 2.1 Mb BSRAM, and 118 DSP are a plausible budget for PHEE, capture,
  trigger, codec, DDR controller, and the MCU link; it is not so large that cost
  and power balloon.
- PG484A exposes 297 user I/O (143 LVDS pairs) and 4 transceivers, which is
  comfortable for a 32-bit UHSIF, DDR3, target I/O, trigger, and debug. The
  CS234 WLCSP has only 132 I/O and is harder to assemble for a prototype.
- GW5AT-15 has only 53 I/O in its 8×8 package; GW5AT-75/138 are the escape path
  if the resource estimate grows. GW5A-25 lacks SerDes and may be tight for
  PHEE + capture. GW5AST-138 brings a hard RISC-V core that conflicts with the
  "no CPU in FPGA" rule.

Older Gowin GW2A/GW1N families lack the 12.5 Gbit/s SerDes and DDR3 headroom of
Arora V; they are not shortlisted. GW5A-25 is the low-cost no-SerDes option, and
GW5AST-138 is excluded by the hard-CPU rule.

### 3.2 Signal budget

A rough interface budget explains why the I/O count matters. This is not a
pinout; grounds, returns, and spare pins are excluded.

| Group | Approximate signals | Approximate FPGA I/O | Voltage | Notes |
| --- | --- | --- | --- | --- |
| UHSIF to MCU | 32 data + PCLK + 2 control + 2 ready/IRQ | 37 | 1.8 or 3.3 V | 125 MHz; length-matched parallel bus |
| DDR3 x16 | 16 DQ + 2 DQS + 2 DM + 14 address + 3 bank + 4 command + 2 CK + 2 CKE/ODT + 1 reset | ~46 | 1.5 V | Impedance-controlled; fly-by/termination |
| Target I/O | 16–32 ports x2 (split TX/RX) + 2 trigger + 2 clock | 36–68 | 3.3 V | Separate TX/RX buffers; TX enable from external GPIO expander |
| FPGA configuration | QSPI 4–6 + done/init 2 + JTAG 4 | ~12 | 1.8/3.3 V | MCU can program/verify |
| Power/measurement | I2C 2 + alerts 2 + enables 4 | ~8 | 3.3 V | MCU-side |
| Debug/clocks | SWD 2 + UART 2 + clocks 2–4 | ~8 | 3.3 V | Service access |
| **Total** | | **~145–180** | | Plus grounds and spares |

This favors devices with roughly 150+ usable I/O. A 150-I/O Artix-7 50T is
workable but tight once DDR3 and target I/O are counted; GW5AT-60 PG484A (297),
ECP5-85 (365), Spartan US+ SU35P (304), PolarFire MPF100T (284), and Ti120 (284)
have more margin.

### 3.3 UHSIF signal sketch

Representative CH32H417 UHSIF signals; confirm exact names, polarity, and timing
against the WCH EVT UHSIF timing manual before layout.

| Group | Representative signals | Direction | Notes |
| --- | --- | --- | --- |
| Data | `D[31:0]` | bidirectional | 125 MHz; 1.8 V bank preferred, 3.3 V only if SI is validated |
| Clock | `PCLK` | master → slave | Source-synchronous; length-match with data |
| Control | `CS#`, `WR#`, `RD#` | master → slave | Setup/hold per WCH timing; keep on one FPGA bank |
| Status | `READY`/`RDNE`, `AE`/`AF` | slave → master | Flow control; do not ignore backpressure |
| Frame | `EOP#` | both | Packet boundary |
| Interrupt | `IRQ` | FPGA → MCU | Event/doorbell; separate from the data bus |
| Line select | `Line0`–`Line3` | master | Optional multi-channel; validate independent operation |

Layout guidance (proposed): keep the 32-bit bus and PCLK on one FPGA I/O bank,
prefer 1.8 V for 125 MHz, use series termination (for example 22–33 Ω) and a
continuous ground return, avoid layer changes, and length-match to a small
fraction of the 8 ns period. These are layout targets, not validated numbers.

### 3.4 Signal-level FPGA alternatives

"Better" is not a single axis. The table compares the concrete interfaces that
matter for the MCU link, DDR capture, target I/O, and future headroom.

| FPGA | Logic / BRAM | SerDes / transceivers | DDR | I/O and voltage | Package | Signal-level fit |
| --- | --- | --- | --- | --- | --- | --- |
| **Lattice ECP5-5G-85** | 84K LUT; 3.7 Mb BRAM; 156 DSP | 4× 5 Gbit/s; PCIe Gen2 | DDR3 up to 800 Mbit/s | 365 I/O; 3.3/2.5/1.8/1.5/1.2 V | 10×10 mm class | Open toolchain; lower SerDes/DDR than GW5AT-60 |
| **Gowin GW5AT-60** | 59.9K LUT4; 2.1 Mb BSRAM; 118 DSP | 4× 12.5 Gbit/s; PCIe 2.0 | DDR3 (rate TBD) | 297 I/O; 143 LVDS pairs; banks to 3.3 V | 23×23 mm PG484A | Cost/China baseline; good I/O and SerDes |
| **Gowin GW5AT-60 (UG225)** | 59.9K LUT4; 2.1 Mb BSRAM; 118 DSP | 4× 10.3125 Gbit/s | DDR3 x16 on common dev boards | 113 user I/O | 13×13 mm UG225 | Reduced/dev-board only; 132 raw baseline I/O does not fit (16-bit UHSIF + 8 split-TX/RX ports fits) |
| **AMD Artix-7 50T** | 52K logic; 2.7 Mb RAM; 120 DSP | 4× 6.6 Gbit/s GTP; PCIe Gen2 | DDR3 (MIG) | ~150 I/O; 3.3 V HD | 15×15/23×23 mm | Mature; I/O tight for the full budget |
| **AMD Artix UltraScale+ AU7P** | 81.9K system logic; 37.4K CLB LUT; 3.8 Mb BRAM; 216 DSP | 4× GTH, 12.5–16.3 Gbit/s; PCIe Gen4 | DDR4 via MIG (no hard controller listed) | 104 HP + 144 HD; HD to 3.3 V | 9×9 mm class | **Main signal-level upgrade**; 16 nm, better SerDes, small package; cost/BGA |
| **AMD Spartan UltraScale+ SU35P** | 35.7K system logic; 16.3K CLB LUT; 1.7 Mb BRAM; 48 DSP | None | No hard memory controller; DDR3 via soft IP (verify) | 52 HP + 252 HD; HD to 3.3 V | Small BGA | High 3.3 V I/O and low cost; no SerDes/hard DDR |
| **Microchip PolarFire MPF100T** | 109K LE; 7.6 Mb RAM; 336 math | 8× 12.7 Gbit/s; PCIe Gen2 | DDR4/DDR3/LPDDR3 | 284 I/O; 1.6 Gbit/s I/O | 484 FBGA | Flash-based, SEU-immune, low static power; expensive/Libero |
| **Efinix Titanium Ti120** | 120K LUT4; 9.2 Mb BRAM; 448 DSP | 8× 16 Gbit/s | LPDDR4 x32 | 284 I/O; HSIO 1.5 Gbit/s | 16 nm; package TBD | Strong memory/SerDes; smaller ecosystem |
| **Gowin GW5AT-75** | 86.7K LUT4; 4.6 Mb BSRAM; 213 DSP | 8× 12.5 Gbit/s | DDR3 (rate TBD) | Larger PBGA; more I/O | Larger PBGA | Escape path if 60K LUT4/2.1 Mb is insufficient |

**Signal-level conclusion:**

- For the **current 32-bit UHSIF + DDR3 + target I/O** design, GW5AT-60 PG484A is
  already comfortable; the UHSIF does not need SerDes.
- **Artix UltraScale+ AU7P** is the strongest "better signals" candidate: 16 nm,
  12.5–16.3 Gbit/s GTH, PCIe Gen4, 3.8 Mb BRAM, 216 DSP, 248 I/O, and a 9×9 mm
  class package. It is the natural upgrade if SerDes quality, future 10 Gbit/s
  links, or DSP/BRAM headroom matter. It costs more and needs Vivado; DDR4 is via
  MIG rather than a hard controller. **AU10P** is the next step if more
  transceivers, DSP, or I/O are needed.
- **PolarFire MPF100T** is the reliability/security choice (flash, SEU-immune,
  low static power, 12.7 Gbit/s, 7.6 Mb RAM) but is expensive, uses Libero, and
  comes in a 484-ball package.
- **Spartan UltraScale+ SU35P** is attractive only if the 3.3 V target interface
  dominates: 252 HD I/O, but no SerDes and no hard DDR controller.
- **ECP5-5G-85** remains the open-toolchain choice; **Ti120/GW5AT-75** are the
  memory/SerDes growth paths.

Not shortlisted: Lattice Certus-NX-40 (39K logic, 1.5 Mb sysMEM, 1.25 Gbit/s
SerDes, DDR3/LPDDR3 1066 x16, 192 I/O) has less headroom than GW5AT-60; Lattice
Avant-E/Avant-X (25 Gbit/s class) and Altera Agilex 5 (next-generation) are
larger, more expensive, and overkill for the first board; Efinix Ti60 has no
SerDes and no hard DDR controller.

The selection is confirmed. The next step is to synthesize the PHEE + capture
skeleton on GW5AT-60 and compare the resource report with the planning model;
AU7P, MPF100T, and the 35K–45K parts remain fallback options if the baseline
fails resource, package, or signal-integrity checks.

### 3.5 Domestic availability shortlist

The full baseline needs 132 FPGA I/O with split TX/RX 3.3 V ports (TX enable on an
external GPIO expander). If
GW5AT-LV60PG484 is hard to source, start with parts that are actually stocked in
China:

| Part | Logic / BRAM | DSP | SerDes | User I/O | Package | Price / availability | Verdict |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| **Pango PGL50H-6IFBG484** | 51.4K LUT4 / 2.4 Mb | 84 | 4× 6.375 Gbit/s; PCIe Gen2×4 | **304** | FBG484 23×23 | ~¥106–145; 4.8K+ stock at ICKey | **Best all-round domestic fit** |
| **Gowin GW5A-60** | 60K LUT4 / 2.1 Mb | 118 | None | 205–226 | UG324A 15×15 | Gowin EDA; quote/stock | Best Gowin/small-package option |
| **Gowin GW2A-55** | 54.7K LUT4 / 2.5 Mb | 40 | 1.25 Gbit/s class | Package-dependent | PG484 etc. | Low cost, older 55 nm | Budget option; verify package I/O/DDR3 |
| **Anlogic EG4S20** | 19.6K LUT / 1 Mb | 29 | None | 193 | BG256 | ~¥88 | Too small for the full 64-rule design |
| **Pango PGL25G** | 27K LUT4 / 1.08 Mb | 40 | None | 132 | BG324 | Low cost | LUT/BRAM too tight |
| **Efinix Ti60** | 62K LE / 2.6 Mb | 160 | None | 169 | F225 | Dev board ~¥3794 | I/O tight; not cost-effective |
| **Gowin GW5AT-60 UG225** | 59.9K LUT4 / 2.1 Mb | 118 | 4× 10.3125 Gbit/s | 113 | UG225 13×13 | Dev board | Reduced only |

**PGL50H** is the standout: 51,360 LUT4, 2,412 Kb BSRAM, 84 DSP, 304 I/O,
4×6.375 Gbit/s HSST, DDR3 800, 484-ball 23×23 package, about ¥106–145, and
thousands in stock. The 132 raw / 172 margin budget is 43.4% / 56.6% I/O,
44.4% LUT, 62.1% BRAM, 3.1% DSP — comfortable. Toolchain is Pango Design Suite
(PDS); ALINX/Tronlong sell P50 core/dev boards.

**GW5A-60** is the Gowin alternative: 60K LUT4, 2.1 Mb BSRAM, 118 DSP, 205–226
I/O, 15×15 package, no SerDes (UHSIF does not need it), Gowin EDA. It fits the
172 margin budget at 76.1–83.9% I/O and 70.5% BSRAM; it is the better choice if you
want the Gowin toolchain and a smaller package.

**GW2A-55** is the low-cost older option: 54.7K LUT4, 2.5 Mb BSRAM, only 40 DSP,
55 nm; verify the PG484 package I/O and DDR3 support.

Too small for the full baseline: **EG4S20** (19.6K LUT, 1 Mb BRAM) and
**PGL25G** (27K LUT, 1.08 Mb). **Efinix Ti60** has 169 I/O and no SerDes; 132 raw
I/O fits but the 172 margin exceeds 169 I/O, and the dev board is expensive.

Imported/mature alternatives, if domestic stock fails: **ECP5-85
LFE5U-85F-6BG381** (205 I/O, no SerDes, ~$24.68), **Artix-7 50T CSG324**
(210 I/O), **Spartan-7 50 CSGA324** (250 I/O, no SerDes). UG225 remains the
reduced/dev-board option.

### 3.6 Decision guidance

| If the priority is... | Lean toward... | Why |
| --- | --- | --- |
| Lowest cost / China supply | **GW5AT-60 PG484A** | Good I/O, 4×12.5 Gbit/s, DDR3, local supply; confirmed baseline |
| Best SerDes / future 10 Gbit/s | **Artix UltraScale+ AU7P** | 16 nm, 12.5–16.3 Gbit/s GTH, PCIe Gen4, 3.8 Mb BRAM, 9×9 mm class |
| Open FPGA toolchain | **ECP5-5G-85** | nextpnr/Trellis; 84K LUT, 3.7 Mb BRAM, 4×5 Gbit/s; DDR3 800 Mbit/s |
| Reliability/security/low static power | **PolarFire MPF100T** | Flash-based, SEU-immune, 8×12.7 Gbit/s, 7.6 Mb RAM, DDR4/DDR3 |
| 3.3 V target I/O / low cost | **Spartan US+ SU35P** | 252 HD I/O at 3.3 V; no SerDes or hard DDR controller |
| Memory/SerDes growth | **Efinix Ti120** or **GW5AT-75** | 9.2 Mb BRAM/8×16 Gbit/s, or 86.7K LUT4/8×12.5 Gbit/s |
| Mature ecosystem / minimal risk | **Artix-7 50T + FX3** | Vivado, mature USB3; lower logic/I/O headroom |

The table is a decision aid, not a ranking. For the current UHSIF + DDR3 +
target-I/O design, GW5AT-60 remains the lowest-risk value choice; AU7P is the
signal upgrade, and MPF100T is the reliability upgrade.

### 3.7 PGL50H-6IFBG484 deep dive

The PGL50H is a Logos-family (40 nm) device with a strong I/O/BRAM mix for this
instrument:

| Item | PGL50H-6IFBG484 |
| --- | --- |
| Logic | 42,800 LUT5 = **51,360 LUT4**; 64,200 FF |
| Memory | 544 Kb distributed RAM; 134 × 18 Kb DRM = **2,412 Kb BSRAM** |
| DSP | 84 APM (18×18) |
| I/O | **304** max user I/O; 4 HSST lanes at 6.375 Gbit/s |
| PCIe | Gen2 ×4 hard core |
| Memory controller | **No hard DDR controller**; DDR3 via Pango soft IP (the ALINX P50 board runs DDR3 at 800 Mbps, 32-bit) |
| Package | FBG484, 23×23 mm, 1.0 mm pitch, industrial -6 |
| Power | VCC core **1.2 V**, VCCAUX 3.3/2.5 V, VCCIO 1.2–3.3 V, VVCCA_LANE/PLL 1.2 V |
| Configuration | QSPI/SPI/JTAG, Pango PDS |
| Price / stock | **¥108.97 at LCSC** (user check); ~¥106–145 elsewhere, thousands in stock |

Resource fit at the 132 raw / 172 margin budget:

- LUT **44.4%**, BSRAM **62.1%**, DSP **3.1%**, I/O **56.6%**.
- 304 I/O leaves room for 16 split-TX/RX ports (32 pins) + trigger/clock +
  configuration; the P50 core board exposes 195 3.3 V I/O, 113 voltage-adjustable
  I/O, and 12 1.5 V I/O.
- 2.4 Mb BSRAM gives more margin than GW5AT-60 (2.1 Mb); 84 DSP is ample.

Caveats:

- **No hard DDR controller.** The DDR3 controller is soft IP; budget LUT/BRAM and
  verify timing. Our 4K LUT soft-controller line is a placeholder for this.
- **40 nm, 1.2 V core.** Power/thermal are higher than 22 nm GW5A/GW5AT; the
  23×23 mm 1.0 mm-pitch BGA needs a serious PCB. Our board is confirmed
  **6-layer**; verify that the stackup and fanout close timing (the ALINX P50
  board uses 14 layers).
- **Pango PDS toolchain**, not Gowin/Vivado; IP for DDR3/PCIe is vendor-specific.
- No ADC and no hard memory controller; not a problem for this digital design.
- 4 HSST lanes are useful future headroom but not required for the parallel UHSIF.

**Recommendation:** PGL50H is now the **primary domestic candidate** if you accept
PDS and the 23×23 BGA. It has more I/O/BRAM than GW5AT-60 and is cheaper/more
available than PG484A. GW5A-60 remains the Gowin/small-package alternative; UG225
is reduced-only.

## 4. Candidate combinations

| Combination | MCU link | Strengths | Weaknesses |
| --- | --- | --- | --- |
| **A: CH32H417QEU6 + GW5AT-60 PG484A** | UHSIF 32-bit 125 MHz, ~500 MB/s | **Confirmed baseline**; low cost, China supply, USB3 + 12.5 Gbit/s SerDes, 297 I/O | WCH/Gowin ecosystem and errata risk; PG484A is a large BGA |
| **B: CH32H417QEU6 + Artix UltraScale+ AU7P** | UHSIF 32-bit 125 MHz, ~500 MB/s | **Signal upgrade**; 16 nm, 12.5–16.3 Gbit/s GTH, PCIe Gen4, 3.8 Mb BRAM, 216 DSP, 9×9 mm class | Higher cost; BGA; Vivado; DDR4 via MIG, no hard controller listed |
| **C: CH32H417QEU6 + ECP5-5G-85** | UHSIF 32-bit 125 MHz, ~500 MB/s | Open FPGA toolchain; 84K LUT, 3.7 Mb BRAM, 4×5 Gbit/s, DDR3 800 Mbit/s | Lower SerDes/DDR; older process; 5 Gbit/s only |
| **D: CH32H417QEU6 + PolarFire MPF100T** | UHSIF 32-bit 125 MHz, ~500 MB/s | Flash-based, SEU-immune, low static power; 8×12.7 Gbit/s, 7.6 Mb RAM, DDR4 | Expensive; Libero; 484-ball BGA |
| **E: CH32H417QEU6 + Spartan US+ SU35P** | UHSIF 32-bit 125 MHz, ~500 MB/s | High 3.3 V I/O (252 HD), low cost, 16 nm | No SerDes; no hard DDR controller; 35.7K logic/1.7 Mb BRAM may be tight |
| **F: FX3 + Artix-7 50T** | GPIF II 32-bit 100 MHz, ~400 MB/s | Mature USB3 and FPGA, signed driver, Vivado | Higher cost, BGA, ARM9/SRAM limits, older process, 150 I/O tight |
| **G: FX10 + Artix-7/ECP5** | LVDS 16-lane or 32-bit LVCMOS | 10 Gbit/s future, standard-class options | Cost, BGA, complexity, overkill for first board |
| **H: CH569 + GW5A-25** | SerDes/HSPI, lower throughput | Lowest cost | Likely misses 200 MB/s and PHEE/capture headroom |

**A is the confirmed baseline** (2026-12-07). **B (AU7P)** is the main upgrade
candidate and **D (PolarFire)** the reliability/security alternative; they are
fallbacks if the baseline fails resource, package, or signal-integrity checks.

## 5. Data still needed

### MCU

- CH32H417QEU6: measured UHSIF sustained throughput and latency with an FPGA,
  not just a loopback; USB3 bulk stability over 1 GiB; Windows/Linux/macOS
  driver path; erratum list; QFN128 thermal; stock/price at volume; toolchain
  support for position-independent modules or dual-bank firmware.
- CH32H417QEU6 vs MEU6: final pin-budget comparison; confirm that QEU6's extra
  30 GPIO are worth the larger package and cost.
- CH569: actual HSPI/SerDes throughput; CPU headroom for USB3 + protocol; RAM
  budget.
- FX3: firmware loading strategy and flash/EEPROM BOM; CPU headroom for PHP;
  GPIF II timing with the chosen FPGA.
- FX10/FX20: price, power, BGA assembly, LVDS/LVCMOS link length, SDK examples
  for FPGA.

### FPGA

- GW5AT-60 PG484A: resource estimate for PHEE + capture + DDR + codec + 32-bit
  UHSIF; DDR3 maximum rate for this device/package; 125 MHz parallel-interface
  SI; UHSIF I/O voltage (CH32H417 VIO18 1.2–3.3 V) versus GW5AT bank voltage;
  toolchain/IP maturity; configuration time and bitstream size.
- GW5AT-60 vs GW5AT-75: whether 60K LUT4 / 2.1 Mb BSRAM / 118 DSP is enough, or
  the 75K device is needed.
- UG225 package: 113 user I/O versus 132 raw baseline; 16-bit UHSIF + 8 split-TX/RX
  ports (100 I/O, 13 spare) fits; 16 ports (116) and the full 32-bit/16-port
  baseline (132) do not.
  Confirm the UG225 dev board's exposed GPIO/headers; 4 GPIO or a 5-pair LVDS
  header is not enough to wire a 16/32-bit UHSIF link.
- ECP5-85, Artix-7 50T, Ti60: alternative resource/toolchain comparison if the
  first choice fails validation.
- DDR3/LPDDR4 routing and controller IP; board stackup and SI at 125/160 MHz.
- Bitstream authentication/encryption support.
- Package/thermal and pin count for the target I/O, trigger, and MCU link.

### System

- End-to-end throughput with USB3 + MCU + FPGA + DDR, not just each block.
- Trigger latency and timestamp accuracy.
- Power budget for USB-C bus power versus external supply; target supply
  requirements.
- EMC/ESD and USB-IF pre-scan.

## 6. Sources

Accessed 2026-12-07.

- WCH CH32H417 product page:
  <https://www.wch.cn/products/ch32h417.html>
- WCH CH32H417 open SDK:
  <https://github.com/openwch/ch32h417>
- CH32H417 pin/variant comparison:
  <https://ch32-riscv-ug.github.io/ch32-device-data/pins.html?chip=CH32H417>
- CH32H417 datasheet:
  <https://www.wch.cn/downloads/CH32H417DS0_PDF.html>
- CH32H417 overview and measured throughput:
  <https://www.cnx-software.com/2026/01/03/wch-ch32h417-dual-core-risc-v-mcu-offers-usb-3-0-500-mb-s-uhsif-and-fast-ethernet-interfaces/>
- WCH CH569 product page:
  <https://www.wch.cn/products/CH569.html>
- Infineon FX3 product brief:
  <https://www.infineon.com/dgdl/Infineon-EZ-USB_FX3_USB_3.0_Peripheral_Controller_Product_Overview-ProductBrief-v07_00-EN.pdf>
- Infineon FX10/FX5N product page:
  <https://www.infineon.com/products/universal-serial-bus/usb-3-2-peripheral-controllers/ez-usb-fx10-fx5n-usb-10-gbps-peripheral-controller>
- Lattice ECP5 product brochure:
  <https://www.latticesemi.com/Products/FPGAandCPLD/ECP5>
- Lattice Certus-NX:
  <https://www.latticesemi.com/Products/FPGAandCPLD/Certus-NX>
- Lattice Avant:
  <https://www.latticesemi.com/Products/FPGAandCPLD/Avant>
- Altera Agilex 5:
  <https://www.altera.com/products/fpga/agilex/agilex-5>
- Gowin Arora V:
  <https://www.gowinsemi.com/en/product/arora-v-fpga/>
- Gowin GW5A-60:
  <https://qscompute.com/products/fpga-boards/gowin-arora-v-gw5a-60/>
- Pango PGL50H-6IFBG484 (LCSC):
  <https://www.lcsc.com/product-detail/C48982675.html>
- Pango PGL50H P50 core board:
  <https://www.alinx.com/detail/304.html>
- Anlogic EG4S20BG256:
  <https://item.ickey.cn/ic/19113-643784616.html>
- Gowin GW5AT datasheet:
  <https://lv.mouser.com/datasheet/2/1033/DS981_1_0E_GW5AT_series_of_FPGA_Products_Data_Shee-3366980.pdf>
- AMD Artix-7:
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-7.html>
- AMD Artix UltraScale+:
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-ultrascale-plus.html>
- AMD UltraScale architecture product data sheet (DS890):
  <https://docs.amd.com/v/u/en-US/ds890-ultrascale-overview>
- AMD Spartan UltraScale+:
  <https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/spartan-ultrascale-plus.html>
- Microchip PolarFire:
  <https://www.microchip.com/en-us/products/fpgas-and-plds/fpgas/polarfire-fpgas>
- Efinix Titanium:
  <https://www.efinixinc.com/products-titanium.html>
- USB-IF USB 3.2:
  <https://www.usb.org/usb-32-0>
