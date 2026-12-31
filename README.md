**English** · [简体中文](doc/zh-CN/README.md)

# PicoHarness

<p align="center">
  <img src="doc/image/front.png" alt="PicoHarness carrier board — front view" width="44%">
  <img src="doc/image/back.png" alt="PicoHarness carrier board — back view" width="33%">
</p>

PicoHarness turns a Pico or Pico 2 into a USB debug probe for RP2040/RP2350
targets. On the optional carrier, the probe is **Debug Core** and the target
is **Work Core**. The carrier adds target power switching and INA237/INA226
metering; custom wiring requires matching board definitions.

One USB connection exposes four separate functions:

- **CMSIS-DAP v2** for SWD, OpenOCD/GDB, memory access and target programming.
- **PH Terminal** for protobuf control messages, measurements and short UART Console data.
- **PH Terminal Bulk** for raw host-to-target payloads forwarded over SPI/DMA.
- **Logic Analyzer CDC** for passive PIO/DMA captures through a SUMP client.

The Rust/egui desktop provides Overview, Console, SWD, GDB, Logic and Firmware
pages. Logic acquisition uses phd RPC backed by the dedicated SUMP CDC interface.
Its SPI/Bulk file path is not connected; use the PH CLI for Bulk writes.
USB Bulk readback is not implemented. Interface contracts and remaining
implementation limits are documented in [ARCHITECTURE.md](doc/ARCHITECTURE.md).

v2.0 (USB-C + USB3 MCU + FPGA) is a design direction, not an implemented board.
Requirements, the PHEE event engine, the PHP package format, and MCU/FPGA options
are in [v2-mainboard.md](doc/v2-mainboard.md), [phee.md](doc/phee.md),
[php-package.md](doc/php-package.md), and
[v2-hardware-options.md](doc/v2-hardware-options.md). The baseline is
**CH32H417QEU6 + GW5AT-60**; the resource estimate shows 38.1% LUT, 70.5% BSRAM,
2.2% DSP, and 57.9% I/O with 30% margin on PG484A. **PGL50H-6IFBG484** is now the
primary domestic candidate: **¥108.97** at LCSC on 2026-12-07, 51.4K LUT4, 2.4 Mb BSRAM,
84 DSP, 304 I/O, and 44.4% LUT / 62.1% BSRAM / 56.6% I/O at the 172-I/O margin.
UG225 has only 113 user I/O and cannot carry the full 32-bit UHSIF + 16
target-port design. The target is 3.3 V only on a **confirmed 6-layer PCB**;
each external I/O port uses **two FPGA pins** (separate TX/RX buffers on the same
port pin), with **TX enable from an external GPIO expander**, so input and output
can run simultaneously for active probing. All active I/O front-end logic stays
on the **normal-size mainboard**; a **BTB connector** links the protected port
nodes to interchangeable **passive IO daughterboards** that only adapt
connector/form factor (one option is a Pico2 middle-board with bottom GPIO male,
top GPIO female pass-through, and PH breakout).
The external protection/loopback rules are in
[v2-io-frontend.md](doc/v2-io-frontend.md); the selected 16-port split-TX/RX BOM
and BTB/passive IO daughterboard plan are in
[v2-io-driver-selection.md](doc/v2-io-driver-selection.md) and
[v2-connector.md](doc/v2-connector.md).

The [wireless and power design](doc/v2-wifi-power.md) uses **ESP32-C3**
on CH32 SPI with an FPC antenna and onboard pouch battery management.
Initial wireless targets are control, status and four simultaneous 115200 baud
serial ports. High-rate capture stays on USB3. The [preliminary BOM](doc/v2-bom.md)
includes a repricing script for a 100-set build.

## Build and run

Requires Pico SDK 2.x (`PICO_SDK_PATH`), ARM GCC, CMake, Ninja and Rust.
OpenOCD handles Work programming/debugging; picotool handles Debug updates.

```sh
export PICO_SDK_PATH=/path/to/pico-sdk
./build.sh build
cargo build --release --manifest-path ph-bridge/Cargo.toml --bins
ph-bridge/target/release/phdcli daemon start
cargo run --manifest-path desktop/Cargo.toml -p ph-app
```

The root build packages RP2040 Debug firmware in `RELEASE/artifacts/`.
Pico 2 Debug builds, wiring, Work examples and CLI commands are covered in the
[getting started guide](doc/getting-started.md). Test commands and hardware
requirements are in [desktop-testing.md](doc/desktop-testing.md).

The desktop and host scripts use `phd` socket IPC. The daemon owns USB and
programmer processes. It supports local and remote control, independent Console
history and exclusive debug/programming sessions. See the [daemon guide](ph-bridge/README.md)
and [Claude/Codex MCP setup](host/mcp/README.md).

## Documentation and source

| Document | Contents |
| --- | --- |
| [ARCHITECTURE.md](doc/ARCHITECTURE.md) | System structure, pins, USB/PH and Work protocols, firmware, libraries, desktop boundaries and builds |
| [getting-started.md](doc/getting-started.md) | Build, connect, program and use the available interfaces |
| [desktop-testing.md](doc/desktop-testing.md) | Offline, GUI, native performance and hardware checks |
| [esp32-bit-pirate-reference.md](doc/esp32-bit-pirate-reference.md) | Protocol and host-link patterns from ESP32 Bit Pirate, as a v2.0 reference |
| [glasgow-reference.md](doc/glasgow-reference.md) | MCU + FPGA applet/packaging patterns from Glasgow, as a v2.0 reference |
| [v2-mainboard.md](doc/v2-mainboard.md) | v2.0 requirements and architecture: USB-C, USB3 MCU, FPGA, PHEE, PHP |
| [v2-bom.md](doc/v2-bom.md) | Mainboard, passive adapter, battery and assembly costs with itemized CSV and estimator |
| [v2-wifi-power.md](doc/v2-wifi-power.md) | Wi-Fi cost and wiring, FPC antenna, serial throughput, pouch pack power path and runtime |
| [phee.md](doc/phee.md) | PHEE event-engine model, program format, timing, and MCU interface |
| [php-package.md](doc/php-package.md) | PHP application package: manifest, lifecycle, dynamic loading, security |
| [v2-hardware-options.md](doc/v2-hardware-options.md) | Confirmed selection (CH32H417QEU6 + GW5AT-60) and MCU/FPGA candidate comparison |
| [v2-resource-estimate.md](doc/v2-resource-estimate.md) | FPGA/MCU resource estimate for the confirmed v2.0 baseline, with a reproducible model |
| [v2-io-frontend.md](doc/v2-io-frontend.md) | External isolated receivers/drivers, level translation, protection, and FPGA output drive |
| [v2-io-driver-selection.md](doc/v2-io-driver-selection.md) | Selected 16-port split-TX/RX 3.3 V IO, GPIO-expander TX_EN, protection, test plan |
| [v2-connector.md](doc/v2-connector.md) | Normal-size 6-layer mainboard, BTB to passive IO daughterboards, Pico2 middle-board option |
| [probe-upstream.md](doc/probe-upstream.md) · [probe-logic-analyzer.md](doc/probe-logic-analyzer.md) | Source provenance and license attribution |

Source is organized under `firmware/` (Debug, Work library and fixtures),
`ph-bridge/` (Rust daemon, CLI, socket client, hardware modules and schemas),
`host/` (Python scripts and MCP), `desktop/` (GUI), `pcb/` (carrier), `script/` and `third_party/`.

## License

Original project code is generally MIT. The combined Debug firmware includes
[gusmanb's LogicAnalyzer](https://github.com/gusmanb/LogicAnalyzer) sampler and
is distributed under GPL-3.0-only; the desktop, host clients and Work library
retain their applicable licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
