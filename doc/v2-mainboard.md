**English** · [简体中文](zh-CN/v2-mainboard.md)

# PicoHarness v2.0 mainboard: requirements and architecture direction

**Draft requirements and architecture**, started 2026-12-07, revised 2026-12-31.
The schematic, bill of materials and wire protocol are still open. Items marked
**Proposed** need review. Items marked **Open** need a decision before layout
or protocol freeze.

## 1. Decision log

| Date | Decision | Source |
| --- | --- | --- |
| 2026-12-07 | Use ESP32 Bit Pirate as a protocol/host-link reference | User direction |
| 2026-12-07 | v2.0 requirements: USB 3.0, FPGA real-time codec/trigger, simple logic on FPGA | User direction |
| 2026-12-07 | Use Glasgow as an MCU + FPGA application-packaging reference | User direction |
| 2026-12-07 | Choose a USB-C interface | User direction |
| 2026-12-07 | Architecture is USB3 MCU + FPGA; MCU handles USB3 and all CPU work; FPGA has no soft core | User direction |
| 2026-12-07 | The FPGA real-time logic is the event engine, named **PHEE** (PicoHarness Event Engine) | User direction |
| 2026-12-07 | Package an application as **PHP** (PicoHarness Package), bundling MCU code, FPGA bitstream, protocol support, and related artifacts | User direction |
| 2026-12-07 | Initially: collect MCU/FPGA options; part numbers and hardware targets not selected | User direction |
| 2026-12-07 | First selection: CH32H417 + GW5AT; recommended variants CH32H417QEU6 (QFN128) and GW5AT-60 (PG484A) | User direction and variant analysis |
| 2026-12-07 | Signal-level review opened: GW5AT-60 remains baseline; Artix UltraScale+ AU7P is the main upgrade candidate, PolarFire MPF100T the reliability alternative | User direction and comparison |
| 2026-12-07 | Confirmed CH32H417QEU6 + GW5AT-60 (PG484A); resource estimate: 38.1% LUT, 70.5% BSRAM, 2.2% DSP, 50.8% I/O with 30% margin (I/O later revised to 57.9% after the 2026-12-23 split-TX/RX change) | User confirmation and resource model |
| 2026-12-07 | Package: PG484A for the full 116-I/O baseline; UG225 has 113 I/O and is reduced-dev-board only | Package I/O check |
| 2026-12-07 | Domestic availability review: PGL50H-6IFBG484 (304 I/O) and GW5A-60 (205–226 I/O) are practical if PG484A is unavailable | User direction |
| 2026-12-07 | PGL50H-6IFBG484 found at LCSC for ¥108.97; evaluated as primary domestic candidate (51.4K LUT4, 2.4 Mb BSRAM, 84 DSP, 304 I/O) | User check and review |
| 2026-12-08 | I/O target fixed at **3.3 V only**; direct FPGA pins with internal OE, no level translator; Pico-style 2×20 header + expansion headers (superseded 2026-12-23 by split TX/RX + modular passive BTB IO daughterboard) | User direction |
| 2026-12-23 | I/O architecture revised: **6-layer PCB**; each external I/O port uses **2 FPGA pins** (separate TX/RX), with a transmitter and receiver both connected to the same port pin; **TX enable from an external GPIO expander** to save FPGA pins; simultaneous input/output enables **active probing** | User direction |
| 2026-12-23 | Modular I/O packaging: **all active I/O front-end logic stays on the mainboard** (TX/RX buffers, series R, protection, GPIO expander, continuous sampling while driving); the mainboard uses a **normal size** (no Pico outline limit) and brings the protected port nodes out through a **BTB connector** to interchangeable **passive IO daughterboards** that only adapt connector/form factor. One daughterboard option uses a **Pico2 middle-board** layout: bottom GPIO male, top GPIO female pass-through, middle PCB routes all pins to PH | User direction |
| 2026-12-31 | Select **ESP32-C3** on CH32 with an FPC antenna for remote control, status and multiple serial ports. Allow future simple I/O on C3. Manage the external pouch pack on board | User confirmation, see [wireless and power](v2-wifi-power.md) |
| 2026-12-31 | Set adjustable idle, sleep, wireless serial and full capture power targets. Establish a [preliminary BOM](v2-bom.md) | User direction, costs estimated |

The original messages are archived in the local, untracked `doc/agent/raw/`
directory. The reference analyses are in
[esp32-bit-pirate-reference.md](esp32-bit-pirate-reference.md) and
[glasgow-reference.md](glasgow-reference.md). The current v1 implementation is in
[ARCHITECTURE.md](ARCHITECTURE.md).

## 2. Goals and non-goals

Goals:

- Replace the RP2040 Full-Speed USB path and MCU-timed sampling with a USB 3.x
  MCU and an FPGA real-time pipeline.
- Keep the debug-probe and target-power/measurement functions that make
  PicoHarness useful, while adding high-rate capture, generation, and
  protocol-aware triggering.
- Put all probe CPU work on the CH32: USB3 device stack, control protocol, PHP package
  manager, PHEE loader, board management, diagnostics, and recovery.
- Put only deterministic real-time work on the FPGA: PHEE, capture, trigger,
  protocol codec, DDR, timestamping, and the MCU link. **No soft core.**
- Make applications distributable as signed PHP packages.
- Make the host link a stable binary contract: capability discovery, version
  negotiation, separate control/streaming/event planes, and explicit limits.

Non-goals:

- A general-purpose FPGA development board.
- A high-speed oscilloscope or analog signal analyzer. The v2.0 front end is
  digital; analog capability is out of scope unless separately specified.
- Freezing the PHP format, PHEE ISA, or wire protocol in this document.
- Supporting every protocol in the reference projects. The protocol list should
  be driven by PicoHarness use cases and FPGA resource budget.
- A Linux application processor on the first board. The architecture is MCU +
  FPGA, not SoC + Linux.

## 3. Why v1 cannot meet the requirement

| Dimension | v1 baseline (RP2040) | v2.0 direction | Consequence |
| --- | --- | --- | --- |
| USB | Full Speed, 12 Mbit/s, 64-byte max packets | USB 3.2 Gen 1, 5 Gbit/s, USB-C | New PHY/MCU, descriptors, drivers, SI, and test plan |
| Control | 512-byte protobuf frames on CDC | Large binary control frames on bulk | New framing, flow control, and error model |
| Bulk data | 1–4096 bytes, PC → device only; readback not implemented | Bidirectional, sustained streaming | New DMA path and host API |
| Capture | PIO/DMA, 160 KiB buffer, capture completes before readout | FPGA capture into DDR, trigger, stream while capturing | New memory system and backpressure |
| Rate | 50 MS/s validated; 15.625 MHz input reliable | FPGA-timed, much higher aggregate rate | New clocking, I/O, and signal-integrity work |
| Trigger | SUMP stage-0 edge, fixed 5 s timeout | Multi-stage, pattern/width/counter/timer, PHEE | New trigger/event engine |
| Decode | Host-side after capture | Real-time on FPGA, timestamped events | New decoder datapath |
| Logic | None | PHEE event/action engine on FPGA | New program format and tooling |
| Packaging | One firmware image, no app package | PHP with MCU image/module, bitstream, PHEE, host support | New package format, loader, signing, rollback |
| Host | `phd` JSON-RPC plus SUMP CDC | Same daemon surface, new streaming and package APIs | Preserve existing clients where possible |

The v1 numbers come from [ARCHITECTURE.md](ARCHITECTURE.md) and the
[logic bandwidth validation](logic-bandwidth-validation.md).

## 4. Architecture

### 4.1 Block diagram

```mermaid
flowchart LR
    Host[PC host] -->|USB-C USB 3.2 Gen 1| MCU[USB3 MCU]
    Host <-->|On demand| Radio[ESP32-C3 + FPC antenna]
    Radio <-->|SPI + handshake| MCU
    Pack[External pouch pack] <--> PM[Charger / system power path]
    USB[USB-C VBUS] --> PM
    PM <-->|I²C + status and enable| MCU
    MCU <-->|parallel FIFO / LVDS + control| FPGA[FPGA]
    FPGA <--> DDR[DDR3 / LPDDR4 capture memory]
    FPGA <--> IO[Mainboard TX/RX front end + protection]
    IO <--> BTB[BTB connector]
    BTB <--> IOB[Passive IO daughterboard / form-factor adapter]
    MCU --> Power[Target power switch + INA237/INA226]
    MCU --> CFG[FPGA configuration flash]
    CFG <--> FPGA
    MCU --> Recovery[Recovery / debug port]
    FPGA --> PHEE[PHEE event engine]
    FPGA --> Capture[Capture / trigger / protocol codec]
    Clock[Clock and oscillators] --> MCU
    Clock --> FPGA
    Clock --> DDR
```

**Confirmed selection (2026-12-07): CH32H417QEU6 + GW5AT-60 (PG484A).** This is
the design baseline; the BOM is not frozen until bench validation.

| Role | Confirmed selection | Why | Still to validate |
| --- | --- | --- | --- |
| MCU | **CH32H417QEU6** (QFN128, 95 GPIO) | Full 32-bit UHSIF, SerDes, dual QSPI, SDIO, FSMC/SDRAM; enough pins for UHSIF, control, power/measurement, and debug | UHSIF sustained rate/latency, USB3 driver, IAP, errata, thermal |
| FPGA | **GW5AT-60** (PG484A for full I/O; UG225 113 I/O is reduced/dev-board only) | 59.9K LUT4, 2.1 Mb BSRAM, 118 DSP, 4×12.5 Gbit/s SerDes, 297 I/O, DDR3 (rate TBD) | PHEE/capture resource fit, DDR3 rate, 125 MHz SI, toolchain/IP maturity |
| MCU alternative | CH32H417MEU6 (QFN88, 65 GPIO) | Smaller option for reduced builds | Below the Wi-Fi and battery pin estimate, single QSPI, no SDIO |
| FPGA alternative | GW5AT-75 | More logic/BRAM/transceivers if 60K LUT4 is insufficient | Cost, package, power |

The QEU6 is preferred over the MEU6 for the first board because a 32-bit UHSIF
plus USB-C/PD, FPGA configuration, power/measurement, target control, and debug
can consume 60–80 GPIO. With Wi-Fi and battery management the estimate rises
to 69–89 of 95 GPIO on the QEU6. The WEU6, H416, and H415 variants
drop or degrade UHSIF/USB3/SerDes/Type-C and are not suitable. GW5AT-60 in
PG484A is preferred over GW5AT-15 (too few I/O), GW5AT-75/138 (overkill unless
resources grow), GW5A-25 (no SerDes), and GW5AST-138 (hard RISC-V core, which
conflicts with the no-CPU-in-FPGA rule).

A signal-level review on 2026-12-07 confirmed the selection. **Artix
UltraScale+ AU7P** remains the upgrade candidate (16 nm, 12.5–16.3 Gbit/s GTH,
PCIe Gen4, 3.8 Mb BRAM, 216 DSP, 248 I/O, 9×9 mm class), and **PolarFire
MPF100T** remains the reliability/security alternative (flash-based, SEU-immune,
8×12.7 Gbit/s, 7.6 Mb RAM, DDR4/DDR3). They are fallbacks, not the baseline.
The GW5AT-60 resource estimate (38.1% LUT, 70.5% BSRAM, 2.2% DSP, 57.9% I/O with
30% margin) supports the confirmed choice; BSRAM is the resource to watch. See
[v2-resource-estimate.md](v2-resource-estimate.md) and
[v2-hardware-options.md](v2-hardware-options.md) §3.4.

**Package check:** UG225 has 113 user I/O; the full baseline now needs 132 FPGA
I/O before spare margin (37 UHSIF + 46 DDR3 + 36 split-TX/RX target + 12 config
+ 1 IRQ). Even 16-bit UHSIF + 16 split-TX/RX ports is 116 I/O (102.7%), so it
does not fit; only 16-bit UHSIF + 8 split-TX/RX ports (100 I/O, 13 spare) fits.
The full board uses **PG484A (297 I/O)** or the domestic PGL50H (304 I/O). The
common UG225 dev
boards expose only 4 GPIO (DK_START) or a 5-pair LVDS header (DK_VIDEO), so they
validate PHEE/DDR3/resource work but not the full UHSIF link.

**I/O front end:** the target is **3.3 V only**. Each external I/O port uses
**two FPGA pins**: one drives a dedicated transmitter (TX) and one receives from
a dedicated receiver (RX); both are connected to the same external port pin.
This allows input and output to operate simultaneously for **active probing** —
the FPGA can drive a pattern and continuously sample the actual node without
turnaround dead time. TX enable comes from an **external GPIO expander** (not an
FPGA pin) to save high-speed FPGA pins; RX stays always enabled and high-Z.
External protection is 33 Ω + `BAT54S` + `TPD4E1U06`; no level translator is
needed. **All active I/O front-end circuitry stays on the mainboard**; the
protected port nodes are routed through a **BTB connector** to passive IO
daughterboards that only change connector/form factor (one option is a Pico2
middle-board: bottom GPIO male, top GPIO female, middle PCB routes pins to PH).
The mainboard is confirmed **6-layer** and can use a **normal size** (no Pico
outline constraint). I²C/1-Wire still need open-drain drivers, not push-pull.
Per-channel isolation is not recommended for 100 MS/s capture because 100–150
Mbps isolators are too slow. See [v2-io-frontend.md](v2-io-frontend.md) and
[v2-io-driver-selection.md](v2-io-driver-selection.md).

**Availability (domestic first):** Pango `PGL50H-6IFBG484` (51K LUT4, 2.4 Mb
BSRAM, 84 DSP, 304 I/O, 4×6.375 Gbit/s, ~¥106–145, stock) is the all-round
domestic choice. Gowin GW5A-60 (60K LUT4, 2.1 Mb BSRAM, 118 DSP, 205–226 I/O,
15×15, no SerDes) is the Gowin choice; GW2A-55 is the budget older option.
Imported fallbacks: ECP5-85 `LFE5U-85F-6BG381C` (205 I/O, no SerDes, ~$24.68),
Artix-7 50T CSG324 (210 I/O), Spartan-7 50 CSGA324 (250 I/O). UG225 remains the
reduced/dev-board option.

**Proposed** partitioning:

- **USB3 MCU** owns the USB-C/USB3 device interface, descriptors, endpoints, DMA,
  control protocol, streaming framing, PHP package manager, PHEE loader, board
  power/measurement, FPGA configuration, thermal monitoring, and recovery.
- **FPGA** owns PHEE, capture, trigger, protocol codec, pattern generation, DDR,
  timestamping, and the target I/O datapath. It has no CPU or soft core.
- **MCU↔FPGA link** carries control, samples, generated vectors, and events. It
  must sustain the USB3 stream rate with bounded latency and flow control.
- **One USB-C cable** carries normal control and data. A separate recovery path
  (USB2 service port, button, or debug header) is for brick recovery only.
- **Wi-Fi** uses ESP32-C3 on a dedicated CH32 SPI link. Start with networking
  only. CH32 arbitrates writes across USB and Wi-Fi. FPGA handles UART timing.
  C3 may later handle simple I/O such as LEDs or buttons. Safety interlocks
  remain independent of the radio.
- **Target I/O** goes through protected TX drivers and RX receivers; the FPGA
  never sees an unprotected DUT pin. TX enable is controlled by the external
  GPIO expander; there is no level shifter in the 3.3 V baseline. The active
  front end is on the mainboard; the BTB-connected IO daughterboard is passive
  connector/form-factor adaptation only.

### 4.2 Responsibility split

| Function | MCU | FPGA |
| --- | --- | --- |
| USB3 device stack, descriptors, endpoints | Owns | — |
| Host control protocol | Owns | — |
| Streaming framing and flow control | Owns host side | Produces/consumes samples |
| PHP package manager, signature/hash checks | Owns | — |
| PHEE program loading and validation | Owns | Executes |
| Capture, trigger, protocol codec | Configures | Owns real-time execution |
| DDR capture memory | — | Owns controller |
| Timestamp counter | Reads | Owns |
| Target power/measurement | Owns | — |
| FPGA configuration/recovery | Owns | — |
| CMSIS-DAP / SWD / JTAG | Owns protocol stack; physical layer TBD | Optional timing assist |
| Soft core / CPU in FPGA | — | **Forbidden** |

Probe tasks that need a CPU run on the CH32. The FPGA may expose registers,
FIFOs and deterministic state machines. It never fetches instructions.

### 4.3 USB-C and power

**Proposed**:

- 24-pin USB-C receptacle, USB 3.2 Gen 1 (TX/RX SuperSpeed pairs), USB 2.0 D+/D-
  fallback, CC1/CC2, VBUS/GND, shield.
- Use the MCU's integrated Type-C/PD where available (for example CH32H417 or
  FX10). If the MCU does not integrate the SuperSpeed orientation mux, add an
  external mux (for example a CH9441P-class part). Add an external CC/PD
  controller only if the MCU has neither.
- ESD protection on CC, D+/D-, and SuperSpeed pairs; common-mode choke; AC
  coupling on TX pairs; 90 Ω differential impedance; length matching.
- Start with a 5 V USB-C sink and preserve battery-free single-cable use.
  Budget input power across system, target and charging. Evaluate a 1S pouch
  pack and power-path charger for untethered startup. See [Wi-Fi and battery](v2-wifi-power.md)
  for the power tree, discharge protection and verification.
- The board must survive a USB-C cable flip, a USB2-only host, and a power loss
  without driving the target or FPGA pins into an unsafe state.

### 4.4 MCU↔FPGA backhaul

The backhaul is a first-class design item, not glue logic. Candidate links:

| MCU family | Link | Nominal rate | Notes |
| --- | --- | --- | --- |
| CH32H417 | UHSIF 32-bit, up to 125 MHz | ~500 MB/s theoretical; ~428–440 MB/s measured | 8/16/32-bit; master/slave and clocking need validation |
| FX3 | GPIF II 32-bit, up to 100 MHz | ~400 MB/s | Mature; FPGA-side FIFO; firmware controls |
| FX10 | 16-lane LVDS @1.25 Gbit/s or 32-bit LVCMOS @160 MHz DDR | ≥1 GB/s class | More FPGA I/O and SI work; likely overkill for USB3.0 |
| CH569 | SerDes/HSPI | Lower | Check against the 200 MB/s baseline |

**Proposed** backhaul protocol:

- A small register/mailbox path for control (capability, PHEE load, stream
  config, status).
- A DMA/FIFO path for samples and generated vectors, with credits and
  backpressure.
- A separate event path or event records with timestamps.
- CRC32C and sequence numbers on framed transfers; a doorbell/interrupt from FPGA
  to MCU.
- The MCU must not copy samples byte-by-byte through the CPU; use DMA or a
  peripheral FIFO.
- UHSIF I/O voltage and the FPGA bank voltage must be chosen together.
  CH32H417's VIO18 can be 1.2–3.3 V; match the GW5AT bank standard and validate
  the chosen voltage and signal integrity.

See [v2-hardware-options.md](v2-hardware-options.md) §3.2–3.4 for the signal
budget, UHSIF signal sketch, and signal-level FPGA alternatives.

### 4.5 PHEE and PHP

- **PHEE** is the FPGA event engine. Its model, program format, resource model,
  timing, and MCU interface are in [phee.md](phee.md). It has no soft core and no
  instruction fetch.
- **PHP** is the application package. Its layout, manifest, lifecycle, dynamic
  loading modes, versioning, and security are in
  [php-package.md](php-package.md).
- A PHP package carries the MCU app image/module, FPGA bitstream, PHEE program,
  host protocol/client, tests, and documentation. The MCU validates and loads it;
  the host runs the matching client.

## 5. Requirements

Priorities: **M** = must have for the first v2.0 prototype; **S** = should have;
**C** = could have after the first board.

The confirmed verification target is the **CH32H417QEU6 + GW5AT-60 (PG484A)**
pair. The requirements below are kept part-independent so an alternative MCU or
FPGA can be substituted after bench validation.

The **cost-effective baseline** is 1.6 GSa/s aggregate (16 channels at
100 MS/s), 200 MB/s sustained USB3 streaming, and 256–512 MiB capture. The
**stretch** is 3.2 GSa/s, 300 MB/s, and 1 GiB. Avoid selecting parts far above
the baseline; the FPGA/MCU sizing estimate is in
[v2-hardware-options.md](v2-hardware-options.md) §1.1–1.4.

### 5.1 USB3 and USB-C

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-U01 | M | USB-C receptacle with USB 3.2 Gen 1 (5 Gbit/s) device port and USB 2.0 fallback | Enumerate at SuperSpeed and High Speed; cable flip test |
| R-U02 | M | CC/PD and orientation handling; no unsafe VBUS/CC state | Cable flip, host/charger, and hot-plug tests |
| R-U03 | M | Sustained bulk throughput ≥200 MB/s baseline, ≥300 MB/s stretch | 1 GiB loopback or PRBS; measure baseline and stretch |
| R-U04 | M | Control round-trip ≤1 ms typical and ≤5 ms p99 on a local host | Timestamped request/response sweep |
| R-U05 | M | Independent control, stream-in, stream-out, and event channels with independent flow control | Concurrent capture, generation, and status polling |
| R-U06 | M | Driver story for Linux, macOS, and Windows; no unsigned kernel driver | Documented install and signed/class-compliant path |
| R-U07 | S | USB 2.0 service port or recoverable boot mode for firmware recovery | Recovery test with corrupt FPGA image |
| R-U08 | M | Normal operation through one USB-C cable | Full capture/control/generation over one cable |

The 200 MB/s figure is the cost-effective baseline; 300 MB/s is the stretch. A
5 Gbit/s link leaves about 500 MB/s after 8b/10b encoding, before protocol
overhead. See [USB-IF USB 3.2](https://www.usb.org/usb-32-0).

### 5.2 MCU, CPU work, and backhaul

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-M01 | M | MCU owns the USB3 device stack, descriptors, endpoints, and DMA | Protocol conformance and hot-plug tests |
| R-M02 | M | The main MCU runs the control protocol, PHP manager, PHEE loader, board management and diagnostics | Code review and conformance tests |
| R-M03 | M | MCU↔FPGA backhaul ≥ USB3 stream rate, with credits/backpressure and bounded latency | End-to-end throughput and latency sweep |
| R-M04 | M | MCU has enough RAM/flash/CPU for the USB3 stack, package manager, and protocol | Worst-case memory/CPU budget with margin |
| R-M05 | M | MCU configures the FPGA, loads PHEE, and verifies a health register | Load, corrupt bitstream, and rollback tests |
| R-M06 | M | MCU owns target power/measurement, voltage/current limits, and safe-state control | Fault injection and power-cut tests |
| R-M07 | S | Secure boot/signed update/rollback, or an external secure element | Tamper and rollback tests |
| R-M08 | M | Recovery/debug access independent of the application package | Brick-recovery test |
| R-M09 | M | No soft core or instruction fetch in the FPGA | Netlist review; no CPU IP in the FPGA build |

### 5.3 FPGA capture, codec, and trigger

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-F01 | M | Digital capture is timed and buffered in the FPGA | Capture with host paused; timestamps and sample counts remain consistent |
| R-F02 | M | First target ≥1.6 GSa/s aggregate; stretch target ≥3.2 GSa/s | Per-channel rate sweep and aggregate throughput test |
| R-F03 | M | Capture memory ≥256 MiB baseline, ≥512 MiB preferred, 1 GiB stretch; pre/post-trigger circular and segmented modes | Long capture, wrap, segment, and trigger-position tests |
| R-F04 | M | Multi-stage trigger: edge, level, pattern, pulse width, counter, timer, and sequence | Trigger conformance suite with a pattern generator |
| R-F05 | M | Trigger decision and timestamp are generated in the FPGA; trigger latency ≤100 ns and timestamp resolution ≤10 ns | Scope/LA measurement from pin event to trigger marker |
| R-F06 | M | Real-time protocol decode for the supported set (at least SPI, I²C, UART, and SWD/JTAG) with timestamped events | Compare decoded events with known traffic |
| R-F07 | M | Real-time generation/playback: pattern generator and protocol master with deterministic timing | Loopback generation to capture; jitter measurement |
| R-F08 | S | On-FPGA decimation, filtering, or compression so acquisition rate can exceed the USB3 stream rate | Capture at full rate while streaming a reduced record |
| R-F09 | M | 64-bit monotonic timestamp counter shared by capture, trigger, decode, PHEE, and events | Cross-check timestamps across streams |

The split between **acquisition throughput** (FPGA-side) and **host streaming
throughput** (USB3-side) is deliberate. A 16-channel, 200 MS/s raw stream is
3.2 Gbit/s before overhead, which approaches the practical payload ceiling of a
5 Gbit/s link after 8b/10b and protocol costs. The FPGA must be able to capture
faster than it streams, using deep memory, triggering, decimation, or compression.

### 5.4 PHEE

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-P01 | M | Event sources: pin level/edge, counters, timers, trigger input, decoder tokens | Unit tests per source |
| R-P02 | M | Conditions: boolean combinations, thresholds, time windows, and a bounded state machine | Conformance programs with expected traces |
| R-P03 | M | Actions: assert trigger, drive output, turnaround/release, send a buffered response, capture marker, timestamp, increment counter, emit event, start/stop stream | Action trace matches host simulation |
| R-P04 | M | Deterministic bounded latency; no host/MCU round-trip and no dynamic allocation in the hot path | Worst-case latency measurement over all rules |
| R-P05 | M | Configure without resynthesis: load a versioned rule/microcode image over the MCU link | Load, run, reload, and rollback tests |
| R-P06 | M | Atomic reconfiguration at a frame/trigger boundary; no glitch on outputs | Reconfigure during streaming; check output and stream continuity |
| R-P07 | S | Resource discovery and report: rules, states, counters, timers, outputs | Host/MCU reads capacity and rejects an oversized program |
| R-P08 | S | Host compiler, validator, and simulator for the PHEE program | Same program yields the same trace in simulation and hardware |
| R-P09 | M | Safe defaults: outputs Hi-Z/inactive, target-voltage interlock, watchdog | Power-cut, unplug, and watchdog tests |
| R-P10 | M | Event-triggered `SEND`: a rule can queue a buffered response/pattern without blocking other rules; completion and collision are events | Request/response loopback on a shared pin |
| R-P11 | M | Port direction/active probing: split TX/RX paths, TX_EN via external GPIO expander, collision detection; open-drain support for I²C/1-Wire | No bus contention on UART/I²C/1-Wire tests; simultaneous drive/monitor test |
| R-P12 | S | Documented event-to-output latency; ≤2 bit times for ≤1 Mbps UART, dedicated serializer for faster buses | Scope/LA measurement per protocol |

The PHEE draft capacity is 64 rules, 16 states, 8 counters, 8 timers, and 16
outputs. These are placeholders until the FPGA resource budget is available. See
[phee.md](phee.md).

### 5.5 PHP packaging

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-K01 | M | PHP bundles MCU app, FPGA bitstream, PHEE program, host schema/client, tests, and docs | Package inspection and install test |
| R-K02 | M | Manifest declares format, package, MCU API, FPGA ID, PHEE ISA, protocol, and resources | Schema validation and negative tests |
| R-K03 | M | Signature, hashes, and anti-rollback protect package artifacts | Tamper, truncation, and downgrade tests |
| R-K04 | M | Two-phase load/commit with rollback; failed load leaves the previous package running | Fault injection at each stage |
| R-K05 | M | MCU dynamic loading mode is declared (`full-image`, `module`, `xip`, or `vm`) | Load/switch test per mode |
| R-K06 | M | FPGA bitstream ID and content-addressed cache avoid redundant loads | ID match/mismatch and cache test |
| R-K07 | S | Third-party packages with a stable ABI/compatibility policy | External sample package |
| R-K08 | S | Host-side package manager/store, offline install, and listing | Install/list/info/run tests |

See [php-package.md](php-package.md).

### 5.6 Board and electrical

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-B01 | M | USB-C connector, ESD, common-mode choke, AC coupling, 90 Ω differential pairs, length matching | Eye diagram and USB-IF pre-scan |
| R-B02 | M | Power tree from USB-C or external supply; sequencing; decoupling; current limits | Bring-up, load, and fault tests |
| R-B03 | M | Target power switching and INA237/INA226-class measurement | Accuracy and fault tests |
| R-B04 | M | Target I/O is 3.3 V only; each port has mainboard protected TX/RX paths for simultaneous input/output (active probing); TX enable defaults off via GPIO expander; BTB carries protected port nodes to passive IO daughterboards | Per-port drive/monitor tests, contention, fault injection, BTB SI test |
| R-B05 | M | Low-jitter clocking for the MCU, FPGA, FPGA link, DDR, and sample clock | Jitter and frequency-accuracy measurements |
| R-B06 | M | FPGA configuration flash, JTAG, board ID/EEPROM, serial number, and recovery path | Program, brick-recovery, and identity tests |
| R-B07 | S | Trigger input/output connectors with controlled impedance and protection | External trigger latency and level tests |
| R-B08 | M | Thermal design and a documented power budget | Thermal soak at sustained throughput |
| R-B09 | S | Manage external pouch pack charging and discharge, temperature, source limits and hardware output inhibition on undervoltage | Battery-free, battery-only, hot plug, current-limit, thermal fault and brownout tests |
| R-B10 | S | Switchable ESP32-C3 connected to CH32 with external FPC antenna and independent USB operation | Module absent, power loss, simultaneous radio TX and USB3 |

**Adjustable whole-board power targets** are sleep < 100 mW, idle < 1 W,
Wi-Fi + serial synchronization < 3 W and full capture < 5 W. Measure input
power under the [specified workloads](v2-wifi-power.md#5-whole-board-power-targets).
Raise or lower targets based on results from multiple boards and record the
rationale. Measurements are pending.

### 5.7 Host, protocol, and compatibility

| ID | Priority | Requirement | Verification |
| --- | --- | --- | --- |
| R-S01 | M | Binary control protocol with magic, version, length, sequence, CRC32C, and typed errors | Fuzz, truncation, resync, and version-skew tests |
| R-S02 | M | Capability discovery covering streams, formats, rates, memory, trigger, PHEE, PHP, clocks, and MCU/FPGA versions | Host adapts to a reduced-capability build |
| R-S03 | M | Separate streaming records with timestamp, format, sequence, flags, and trigger marker | Stream parser conformance tests |
| R-S04 | M | Keep the `phd` JSON-RPC surface; add streaming, PHEE, and PHP APIs without breaking v1 clients | Existing desktop/CLI tests plus new streaming tests |
| R-S05 | S | v1 `picoharness.v1` gateway so existing PH clients can talk to a v2.0 board | v1 CLI/desktop smoke test through the gateway |
| R-S06 | M | CLI and desktop are clients of the binary protocol; core tests do not parse terminal text | Protocol-level integration tests |
| R-S07 | S | CMSIS-DAP and SUMP compatibility modes | OpenOCD/GDB and PulseView/sigrok smoke tests |
| R-S08 | M | Built-in test modes: loopback, PRBS, capture/generate counters, PHEE self-test | Factory and bring-up self-test report |
| R-S09 | S | Authenticated wireless control, selected status subscriptions and independent serial ports with shared USB/Wi-Fi write arbitration | Start with four 115200 full-duplex ports, measure latency, loss counts, disconnects and competing writes |

## 6. Protocol direction

### 6.1 Planes and boundaries

```mermaid
flowchart TB
    subgraph HostSide[Host]
        H[phd / CLI / desktop]
    end
    subgraph MCUSide[USB3 MCU]
        C[Control]
        S[Streaming]
        E[Events]
        P[PHP / PHEE loader]
    end
    subgraph FPGASide[FPGA]
        F1[PHEE]
        F2[Capture / codec]
        F3[DDR]
    end
    H -->|USB3 bulk / control| C
    H -->|USB3 bulk| S
    H -->|USB3 events| E
    H <-->|Wi-Fi via module| W[Authenticated session]
    W <-->|Control| C
    W <-->|Serial ports| S
    W <-->|Selected status| E
    C <-->|register/mailbox| F1
    S <-->|DMA/FIFO + credits| F2
    E <-->|event records| F1
    P -->|bitstream / PHEE program| F1
    F2 <--> F3
```

- **Host↔MCU** shares control, stream and event frames across transports.
  USB3 provides all channels. The [wireless backend](v2-wifi-power.md)
  advertises its own limits for negotiated control, status and serial traffic.
- **MCU↔FPGA:** internal backhaul; control mailbox, DMA/FIFO streams, event
  records. It is versioned but not a public host API.

### 6.2 Control-plane frame (draft)

| Field | Width | Notes |
| --- | --- | --- |
| Magic | 4 bytes | `P H 2 \0` |
| Version major | 1 byte | Start at 2 |
| Frame type | 1 byte | Request, response, event, error |
| Flags | 2 bytes | Reserved; must be zero unless defined |
| Sequence | 4 bytes | Nonzero request; response echoes; event uses 0 |
| Payload length | 4 bytes | Protobuf or fixed-layout payload, bounded |
| Payload | N bytes | `picoharness.v2` message |
| CRC32C | 4 bytes | Trailer over header and payload |

Rules:

- Maximum control payload: 1 MiB for the first implementation; advertise the
  actual value in capabilities.
- Unknown message types return a typed `UNSUPPORTED` error; they do not close the
  link.
- Every request has a deadline and a typed error (`BAD_FRAME`, `BAD_ARG`,
  `BUSY`, `UNSUPPORTED`, `NOT_READY`, `CRC`, `TIMEOUT`, `INTERNAL`).
- The response carries the echoed sequence, the error enum, a human message, and
  a retryable flag.

### 6.3 Streaming frame (draft)

| Field | Width | Notes |
| --- | --- | --- |
| Magic | 4 bytes | `P H S 2` |
| Version | 1 byte | Start at 2 |
| Stream ID | 1 byte | Capture, generator, event, or PHEE trace |
| Flags | 2 bytes | SOF, EOF, trigger, overflow, gap, error |
| Header length | 2 bytes | Allows future extension |
| Sample format | 2 bytes | Packed width, channel count, encoding |
| Payload length | 4 bytes | Bounded by capabilities |
| Sequence | 8 bytes | Per-stream monotonic |
| Timestamp | 8 bytes | Device tick at the first sample/event |
| Trigger index | 4 bytes | Sample/event offset, or sentinel |
| Payload | N bytes | Packed samples or events |
| CRC32C | 4 bytes | Trailer over header and payload |

Rules:

- One USB transfer may contain several frames; the host must not assume one
  frame per transfer.
- The sample format describes bits per sample, channel count, channel map, and
  packing. Do not infer format from the stream ID.
- Timestamps use a 64-bit device tick counter. The tick frequency is declared in
  capabilities (for example 100 MHz or 1 GHz) and synchronized by a control
  request.
- Backpressure is credit-based. The host grants buffer credits; the device stops
  at the credit limit and reports a gap/overflow event rather than silently
  dropping data.
- A frame is never split across a CRC boundary; large captures use multiple
  frames with `SOF`/`EOF` and a monotonically increasing sequence.

### 6.4 Capability discovery

`GetCapabilities` should return at least:

- Protocol major/minor range, MCU firmware API level, FPGA bitstream ID, board
  revision, and serial.
- Transport channels, max control payload, max stream frame, and queue depths.
- Per-transport operations, UART counts and rates, power source and battery
  management features. Report live power and fault readings as status events.
- Stream IDs, directions, sample formats, channel counts, and aggregate limits.
- Capture memory size, segment count, and pre/post-trigger capability.
- Trigger resources: stages, patterns, counters, timers, and external trigger.
- PHEE resources: rules, states, counters, timers, outputs, program format, and
  current program ID.
- PHP state: current package, format version, MCU app mode, and free slots.
- Clock sources, tick frequency, and timestamp width.
- Supported personas (CMSIS-DAP, SUMP, `serprog`) and whether they require a
  reboot.

### 6.5 Compatibility

- Keep `picoharness.v1` as a gateway or a separate compatibility mode. Do not
  silently change v1 message semantics.
- SUMP should remain available, ideally on a dedicated CDC or a virtual channel,
  so PulseView/sigrok continue to work.
- CMSIS-DAP v2 should be exposed as a vendor interface or tunneled; OpenOCD/GDB
  compatibility is a test gate.
- The text CLI remains available for humans and recovery, but it is a client of
  the binary protocol, not a parallel implementation.

## 7. Host software

- `phd` remains the device-access daemon and JSON-RPC entry point. Add a v2
  transport backend, streaming APIs, PHEE APIs, and a PHP package manager.
- Generate Rust and Python clients from `picoharness.v2`; do not hand-write
  parsers.
- Add a streaming API with shared-memory ring buffers for local clients and TCP
  for remote clients. The API must expose backpressure, gaps, and timestamps.
- Make the CLI a thin client. Add desktop pages for capture/trigger, PHEE
  editing, PHP install/launch, and stream health.
- Keep the v1 compatibility gateway in the daemon, not in every client.

## 8. Verification plan

| Milestone | Deliverable | Exit criteria |
| --- | --- | --- |
| M0 | Requirements, PHEE draft, PHP draft | This document and the linked drafts reviewed; open questions closed or explicitly deferred |
| M1 | USB3 MCU + FPGA link loopback | Enumerates at SuperSpeed; ≥200 MB/s baseline loopback, ≥300 MB/s stretch; backhaul error counters clean |
| M2 | Control protocol + capabilities + v1 gateway | Discovery, version skew, CRC/resync, and v1 smoke tests pass |
| M3 | Capture + trigger + DDR | Rate sweep, pre/post trigger, timestamp, overflow, and long-capture tests pass |
| M4 | PHEE + real-time decode | PHEE simulation/hardware match; decoder conformance passes |
| M5 | PHP package + host + board validation | Install/load/rollback, CMSIS-DAP/SUMP, thermal, EMC pre-scan |

Every milestone should produce a reproducible script and a recorded result under
the local `record/` directory; published docs should link only to stable evidence.

## 9. Open questions

1. Bench-validate CH32H417QEU6's UHSIF throughput/latency, USB3 driver, and IAP;
   consider MEU6 only if QEU6 is unavailable or overpriced and a reduced
   design passes pin review.
2. Synthesize the PHEE + capture skeleton on GW5AT-60 PG484A; move to GW5AT-75
   only if LUT/BSRAM/timing fails. AU7P/MPF100T remain stretch/reliability
   options, not the baseline.
3. MCU↔FPGA link: UHSIF master/slave roles, clocking, and control path.
4. First-board aggregate sample rate and channel count.
5. Capture depth: 512 MiB or 1 GiB; DDR3 or LPDDR4.
6. Target I/O voltage is fixed at 3.3 V; revisit 5 V/1.2 V only for a future
   revision.
7. CMSIS-DAP/SWD physical layer: MCU GPIO or FPGA timing assist.
8. Measure USB-C load and charge budgets to size the pack, cooling and PD policy.
9. PHP dynamic loading mode on the first board: `full-image` or `module`.
10. PHP signature/key model and anti-rollback storage.
11. PHEE capacity and final ISA; decoder token generation.
12. Whether to support partial FPGA reconfiguration later.
13. Form factor (normal mainboard size), enclosure, 6-layer stackup definition,
    BTB placement, and IO daughterboard mechanical outline/stack height.
14. Package: PG484A for the full baseline; UG225 only for a reduced design or
    dev-board validation. Confirm UG225 dev-board headers and the UHSIF adapter
    needed for link testing.
15. Front end details: TX/RX buffer and GPIO-expander part selection; TX_EN
    timing (GPIO expander vs fast FPGA control for PHEE); whether trigger/clock
    are also split into TX/RX; BTB pinout/grounding and signal integrity; IO
    daughterboard Pico2 middle-board/PH pin mapping; isolation boundary.
16. Isolation boundary: which of trigger, RS-485, CAN, or high-speed capture
    needs galvanic isolation.
17. Domestic FPGA final choice: Pango PGL50H-6IFBG484 (304 I/O, ¥108.97 at LCSC on 2026-12-07)
    vs Gowin GW5A-60 (205–226 I/O) vs GW2A-55; UG225 only reduced. PGL50H is the
    primary candidate; GW5AT-60 PG484 remains the baseline until the final BOM.
18. Connector: mainboard→IO daughterboard BTB connector (part, pin count,
    ground/return allocation, stack height); IO daughterboard options including
    the Pico2 middle-board (bottom GPIO male, top GPIO female, middle PCB routes
    all pins to PH); debug header placement on the mainboard; exact pinout TBD.
19. ESP32-C3 module package and firmware maintenance, FPC placement, CH32 pin mux
    and DMA, UART concurrency, goodput and disconnect policy. See
    [Wi-Fi and pouch battery](v2-wifi-power.md).

## 10. Sources

Accessed 2026-12-07.

- User direction, 2026-12-07; local archive under `doc/agent/raw/` (untracked).
- [ESP32 Bit Pirate reference](esp32-bit-pirate-reference.md)
- [Glasgow reference](glasgow-reference.md)
- [PHP package format](php-package.md)
- [PHEE event engine](phee.md)
- [MCU and FPGA options](v2-hardware-options.md)
- [Resource estimate](v2-resource-estimate.md)
- [External I/O front end](v2-io-frontend.md)
- [I/O driver selection](v2-io-driver-selection.md)
- [Connector and form factor](v2-connector.md)
- [PicoHarness v1 architecture](ARCHITECTURE.md)
- [Logic bandwidth validation](logic-bandwidth-validation.md)
- [USB-IF USB 3.2](https://www.usb.org/usb-32-0)
