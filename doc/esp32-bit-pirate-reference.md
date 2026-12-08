**English** · [简体中文](zh-CN/esp32-bit-pirate-reference.md)

# ESP32 Bit Pirate as a protocol and host-link reference

This document records why [ESP32 Bit Pirate](https://github.com/geo-tp/ESP32-Bit-Pirate)
is a reference for the PicoHarness v2.0 protocol and host link, which patterns are
worth carrying forward, and which ones should not be copied. It is a design
reference, not a code dependency or a feature-parity target.

## Snapshot and scope

- Repository: <https://github.com/geo-tp/ESP32-Bit-Pirate>
- Active branch: `pioarduino`; inspected commit
  [`2c612f0f`](https://github.com/geo-tp/ESP32-Bit-Pirate/tree/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552)
  (committed 2026-12-01). The `main` branch is the deprecated legacy Arduino-core
  line and says so in its README.
- License: MIT. No source is copied into PicoHarness; this is an architecture and
  protocol study.
- Inspected on 2026-12-07. The project is actively developed, so file paths and
  behaviour may move after this snapshot.

The project is an ESP32-S3 firmware that turns a dev board into a multi-protocol
hardware tool: I2C, SPI, UART, 1-Wire, JTAG/SWD, CAN, RF, IR, USB, and more. It
offers an interactive CLI over USB serial, a browser CLI over Wi-Fi WebSocket, a
standalone Cardputer UI, and a set of one-shot USB adapter modes that emulate
existing desktop tools.

## Firmware layering

The main loop is deliberately simple: select the board and terminal transport,
build a dependency graph, then dispatch commands forever.

```mermaid
flowchart TB
    subgraph HostSide[Host]
        Terminal[Serial terminal]
        Browser[Web CLI]
        Script[Python / pyserial]
        Tool[Standard EDA and radio tools]
    end

    subgraph FirmwareSide[Firmware]
        TV[TerminalView / TerminalInput]
        AD[ActionDispatcher]
        CT[Mode controllers]
        SV[Protocol services]
        HW[GPIO / SPI / I2C / radio]
        BM[BootModeConfigurator]
        OA[One-shot USB adapters]
    end

    Terminal -->|USB CDC text| TV
    Browser -->|WebSocket text| TV
    Script -->|line-oriented text| TV
    TV --> AD --> CT --> SV --> HW
    CT -->|formatted text| TV
    Tool -->|SUMP / serprog / BBIO / BPIO2 / BPRF| OA
    BM --> OA
```

- `main.cpp` chooses a board, then a terminal type: serial, Wi-Fi WebSocket, or
  Cardputer standalone. It constructs `DependencyProvider` and `ActionDispatcher`.
- `ActionDispatcher` expands aliases, recognises instruction blocks, pipelines,
  repeats, and ordinary commands, then routes the command to the controller for
  the current mode. Controllers parse verbs and call services; services touch
  hardware. See
  [`ActionDispatcher.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Dispatchers/ActionDispatcher.cpp).
- `BootModeConfigurator` runs before the normal CLI. It consumes a one-shot NVS
  boot mode and enters an exclusive adapter loop; a reset returns to the CLI. See
  [`BootModeConfigurator.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Configurators/BootModeConfigurator.cpp)
  and [`UsbAdapterShell.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Shells/UsbAdapterShell.cpp).

This is a clean separation for a single-threaded firmware: terminal transport,
command routing, protocol logic, and hardware access do not leak into each other.
The same command model is reused by serial, WebSocket, and standalone input.

## Host communication surfaces

| Surface | Wire format | Intended host | Strength | Main limit |
| --- | --- | --- | --- | --- |
| Serial CLI | ASCII commands, prompts, and ANSI text over USB CDC | Human terminal, `pyserial` | Zero-install, explorable, debuggable | No framing, request IDs, or machine-readable errors |
| Web CLI | WebSocket **text** frames carrying terminal characters | Browser | Works over Wi-Fi, phone/tablet friendly | The WebSocket is a character pipe, not a binary API |
| Python CLI client | Line commands over `pyserial` | Scripts | Reuses the CLI immediately | Sleeps, echo stripping, prompt heuristics |
| BPIO2 | FlatBuffers request/response, COBS framed, `0x00` delimited | Software and browser tools | Typed, versioned, capability discovery | Request/response only; 32 KiB payload limits |
| Adapter personas | SUMP, serprog, Bus Pirate BBIO, IR Toy, BPRF | Existing desktop tools | Reuses mature host software | Reboot into one exclusive mode; no concurrency |
| HTTP / LittleFS | HTTP GET/POST and JSON file listings | Browser | File import/export | Not a general control or streaming API |

### The text CLI is a protocol by convention

The command grammar is `root subcommand args`, with aliases, `||` pipelines,
`repeat`, and Bus Pirate-style instruction blocks such as `[0xA0 r:1]`. Macros are
declared but not implemented. The parser is intentionally forgiving and
human-oriented. See
[`TerminalCommandTransformer.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Transformers/TerminalCommandTransformer.cpp)
and the [instruction syntax](https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Instructions).

The Python client shows the cost of automating that surface. To reach a known
state it sends `n` and `1`, writes ten newlines, sleeps, skips echoed lines, and
strips a trailing prompt; reads stop after a silence timeout rather than at a
declared length. See
[`bit_pirate.py`](https://github.com/geo-tp/Bit-Pirate-Python/blob/main/src/bitpirate/bit_pirate.py).
This is workable for a hobby CLI, but it is not a stable host contract.

### BPIO2: the machine-facing control protocol

BPIO2 is the Bus Pirate project's binary protocol. The schema is
[`bpio.fbs`](https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/main/bpio.fbs).
ESP32 Bit Pirate implements a compatible subset for GPIO, SPI, and I2C. See
[`Bpio2Adapter.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Adapters/Bpio2Adapter.cpp)
and [`Bpio2.h`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Models/Bpio2.h).

Wire format: FlatBuffers packet, COBS encoded, terminated by `0x00`. There is no
CRC inside BPIO2; integrity is left to USB.

```text
RequestPacket {
  version_major: uint8
  minimum_version_minor: uint16
  contents: StatusRequest | ConfigurationRequest | DataRequest
}

ResponsePacket {
  error: string
  contents: StatusResponse | ConfigurationResponse | DataResponse
}
```

Important properties:

- **Version negotiation is explicit.** A request states the major version and the
  minimum minor version it needs. A response reports hardware, firmware, and
  FlatBuffers versions.
- **Capabilities are discoverable.** `StatusResponse` reports available modes,
  current mode, pin labels, bit order, maximum packet/write/read sizes, PSU state,
  ADC values, IO direction/values, disk usage, and LED count.
- **Limits are part of the protocol.** The ESP32 subset caps SPI reads and writes
  at 32 KiB (I2C at 128 bytes) and exposes the cap in status; the host does not
  have to guess.
- **Configuration and data are separate request types.** `ConfigurationRequest`
  selects a mode and its parameters; `DataRequest` carries start/stop conditions,
  a write buffer, and a read count.
- **Errors are strings**, not typed codes. The envelope has an `error` string and
  no retryable/severity classification.

The ESP32 implementation covers only HiZ, SPI, and I2C, with eight logical IO
pins. It is enough to prove the protocol shape, but it is a control protocol, not
a streaming protocol: the ESP32 subset has no asynchronous events, timestamps,
triggers, capture records, or bulk sample streams.

### Adapter personas: borrowing the host ecosystem

The firmware can reboot into a dedicated USB mode so that an existing desktop tool
sees a familiar device:

| Persona | Host software | Transport |
| --- | --- | --- |
| SUMP / Open Bench Logic Sniffer | PulseView, `sigrok-cli` | CDC, 8 channels, polled sampling |
| `serprog` | `flashrom` | CDC, SPI flash programmer |
| Bus Pirate binary SPI | `avrdude -c buspirate` | CDC |
| Bus Pirate BBIO / JTAG / SWD | OpenOCD `interface/buspirate.cfg` | CDC |
| USB IR Toy | LIRC `irtoy` driver | CDC |
| BPIO2 | BPIO2 clients | CDC, FlatBuffers + COBS |
| `BPRF1` / `BPRF` | ESP SDR web tool | ASCII control plus binary IQ frames |

The flow is: configure pins in the CLI, save a one-shot NVS mode, reboot, let the
host tool own the port, reset to return. This avoids maintaining a second firmware
image or a complex composite device, and it buys immediate compatibility with
mature tools. The price is a reboot, exclusive ownership, and host-side mode
discovery.

`BPRF` is the project's only streaming binary format. It uses a 44-byte header
with magic, version, type, flags (including sample format), capture counter,
sample rate, sample count, capture time, payload length, center frequency,
bandwidth, and I/Q calibration codes, followed by raw or packed samples. This is a
useful precedent for a self-describing stream header, even though the transport is
still CDC. See
[`SdrCdcAdapter.cpp`](https://github.com/geo-tp/ESP32-Bit-Pirate/blob/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552/src/Adapters/SdrCdcAdapter.cpp).

## Patterns worth carrying into v2.0

| Pattern | Evidence | Why it matters |
| --- | --- | --- |
| Discover capabilities before use | BPIO2 `StatusResponse` | The host can adapt to firmware, mode, pin map, and buffer limits instead of hard-coding them |
| Negotiate versions in-band | `version_major` + `minimum_version_minor` | Old hosts fail predictably; new hosts can require features |
| Use a typed schema, not text, for machine control | `bpio.fbs` | Generated encoders/decoders remove parsing drift and make tests possible |
| State limits in the protocol | `mode_max_packet_size`, `mode_max_write`, `mode_max_read` | Prevents buffer overruns and mysterious truncation |
| Keep human CLI and machine API separate | CLI vs BPIO2 | Humans get exploration; automation gets determinism |
| Offer standard personas | SUMP, serprog, BBIO | Instantly reuses mature host software and test suites |
| Put metadata in stream headers | `BPRF` header | Sample rate, format, and timebase travel with the data |
| Abstract the terminal transport | `ITerminalView` / `IInput` | Serial, WebSocket, and standalone share one command layer |

## Patterns to redesign, not copy

- **Text-first automation.** Sleeps, echo skipping, prompt stripping, and silence
  timeouts are not a contract. v2.0 should make the binary control path primary
  and treat the CLI as one client of it.
- **Control and data in one request.** BPIO2's `DataRequest` is fine for register
  transactions, but it cannot carry a continuous sample stream. Control,
  streaming, and asynchronous events need separate planes.
- **A 32 KiB ceiling.** This is reasonable for a command/response protocol on a
  microcontroller, but far below what a USB 3.0 + FPGA board should sustain.
- **Reboot per persona.** Useful for bring-up and ecosystem compatibility, but it
  prevents concurrent debug, capture, and control. Prefer alternate interfaces or
  a mode switch that does not re-enumerate when the host stack allows it.
- **Character-pipe WebSocket.** A browser transport should be able to carry binary
  frames, not one terminal character per message.
- **Hand-written FlatBuffers.** The adapter contains a manual FlatBuffers reader
  and writer. Generated code on both ends is safer and cheaper to maintain.
- **String-only errors.** v2.0 needs a stable error enum, a human message, a
  retryable flag, and the failing stream/sequence.
- **No end-to-end integrity for large payloads.** USB link CRC protects the wire,
  but a protocol CRC still catches driver, DMA, and buffering bugs.

## Consequences for the v2.0 design

1. Define a binary control protocol first; make the CLI and desktop clients use
   it. Do not let the text CLI become the de facto API.
2. Split the protocol into control, streaming, and event planes with independent
   flow control and error reporting.
3. Make capability discovery, version negotiation, and explicit resource limits
   mandatory from the first firmware release.
4. Generate schema code for firmware and host; keep the schema in the repository
   and version it with the firmware.
5. Keep standard personas (CMSIS-DAP, SUMP, `serprog`) as compatibility modes, but
   implement them on top of the same transport and, where possible, without a
   reboot.
6. Put timestamps, trigger position, sample format, and overflow flags in every
   stream record or frame header.
7. Keep the text CLI for humans, but never require it for automation or tests.
8. Treat every queue and packet as bounded, and report the bound through the
   protocol.

The concrete v2.0 requirements and proposed architecture are in
[v2-mainboard.md](v2-mainboard.md). The MCU + FPGA packaging reference is in
[glasgow-reference.md](glasgow-reference.md); the PHEE event engine and PHP
package drafts are in [phee.md](phee.md) and [php-package.md](php-package.md).

## Sources

Accessed 2026-12-07.

- ESP32 Bit Pirate repository and README:
  <https://github.com/geo-tp/ESP32-Bit-Pirate>
- Inspected commit:
  <https://github.com/geo-tp/ESP32-Bit-Pirate/tree/2c612f0f08e2e6e3173eeafeed9ff4f4f06ea552>
- BPIO2 schema:
  <https://github.com/DangerousPrototypes/BusPirate5-firmware/blob/main/bpio.fbs>
- Adapter documentation:
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Adapters>
- Python host package:
  <https://github.com/geo-tp/Bit-Pirate-Python>
- Instruction syntax:
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/99-Instructions>
- Terminal modes:
  <https://github.com/geo-tp/ESP32-Bit-Pirate/wiki/00-Terminal>
- Local inspection: `/tmp/esp32-bp` (blobless clone of `pioarduino`),
  `/tmp/bp-wiki`, `/tmp/bit-pirate-python`.
