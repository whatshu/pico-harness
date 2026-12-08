**English** · [简体中文](zh-CN/glasgow-reference.md)

# Glasgow Interface Explorer as an MCU + FPGA packaging reference

This document records the parts of [Glasgow Interface Explorer](https://github.com/GlasgowEmbedded/glasgow)
worth borrowing for PicoHarness v2.0's USB3 MCU + FPGA architecture and its
application package format (PHP). It is a design reference; no Glasgow source is
copied.

## Snapshot

- Repository: <https://github.com/GlasgowEmbedded/glasgow>
- Inspected commit:
  [`fe84050f`](https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f284b1bd931e3e5045cd9e4c86ce825e2)
  (2026-12-04).
- License: 0BSD and Apache-2.0 files are present in the repository; this document
  only studies the architecture.
- Glasgow is a USB 2.0 device (FX2LP, about 300 Mbit/s) with an iCE40 or ECP5
  FPGA. The USB generation is not the lesson; the **MCU/FPGA split, applet
  lifecycle, and artifact versioning** are.

## Architecture

```mermaid
flowchart LR
    Host["Host: glasgow CLI / Python"] -->|USB 2.0| MCU[FX2LP MCU firmware]
    MCU -->|board management, bitstream load, I2C registers| FPGA[FPGA applet gateware]
    MCU <-->|USB endpoints / pipes| FPGA
    FPGA <--> IO["Target I/O: voltage, pulls, pins"]
```

From the project's own firmware documentation:

- The FX2LP CPU performs board management: loading the FPGA bitstream,
  configuring port I/O standards, sensing port voltage and current, configuring
  pull resistors, and other safety-critical work.
- The FPGA solely concerns itself with data processing.
- The FX2 firmware is an integral part of the stack; it is versioned and reloaded
  by the host when the API level does not match. See
  [firmware.rst](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/docs/manual/src/develop/firmware.rst).

This is the same responsibility split PicoHarness v2.0 wants: **MCU owns USB,
CPU work, board management, and package loading; FPGA owns deterministic
real-time datapath and the PHEE event engine; no soft core in the FPGA.**

## Applet lifecycle

A Glasgow applet is a Python class derived from `GlasgowAppletV2` with three
phases:

1. `build(args)` constructs the FPGA gateware (Amaranth HDL) and declares
   registers, pipes, ports, voltages, and pulls through `HardwareAssembly`.
2. `setup(args)` runs after the bitstream is loaded and configures runtime
   parameters (for example, UART baud).
3. `run(args)` implements the host-side operation and talks to the gateware
   through registers and pipes.

The CLI builds or reuses a bitstream, downloads it to the FPGA, opens the applet's
pipes, configures ports, then calls `setup()` and `run()`. See
[`applet/__init__.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/__init__.py)
and [`cli.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/cli.py).

Useful properties:

- **Build-time and runtime are separate.** Gateware is elaborated and synthesized
  on the host; runtime only loads and configures it.
- **The assembly is the contract.** Applet code declares registers, streams,
  pipes, voltages, and pulls; the infrastructure generates the I2C register file,
  FX2 crossbar, pipe resets, and alerts around them.
- **Applets are entry points.** Applet metadata is registered through Python
  package entry points, so the CLI can discover them.
- **Tests use simulation and recorded hardware fixtures.** The same applet
  description drives `SimulationAssembly` and `HardwareAssembly`, with
  `applet_v2_simulation_test` and `applet_v2_hardware_test`.

## Output and bidirectional I/O

Glasgow has no fixed "output pin" abstraction. Every pin is an Amaranth
`io.PortLike`, and the applet gateware chooses the direction at the buffer:

| Direction | Buffer | Signals |
| --- | --- | --- |
| Output only | `io.Buffer("o", port)` | `o` |
| Input only | `io.Buffer("i", port)` | `i` |
| Bidirectional | `io.Buffer("io", port)` | `o`, `oe`, `i` |

The GPIO applet shows the general pattern: one tri-state buffer per pin, `o` is
the data to drive, `oe` is the output enable, and `i` is the synchronized pin
input.

```python
buffer = io.Buffer("io", bit)
m.d.comb += buffer.o.eq(bit_o)
m.d.comb += buffer.oe.eq(bit_oe)
m.submodules += FFSynchronizer(buffer.i, bit_i)
```

The host can change direction per pin at runtime through registers:

```python
await gpio.output(index, value)   # set o, then oe = 1
await gpio.input(index)           # oe = 0
await gpio.set(index, value)      # only if already an output
await gpio.get(index)             # reads i
```

`o`, `oe`, and `i` are exposed as registers by `GPIOInterface`; the MCU does not
own the direction. The applet gateware owns it. See
[`applet/control/gpio`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/control/gpio/__init__.py).

### Open-drain outputs

I²C uses the same buffer as an open-drain driver: it always drives `0` and
toggles `oe`. Releasing `oe` lets the external pull-up produce a high.

```python
sda_t = io.Buffer("io", pads.sda)
m.d.comb += sda_t.o.eq(0)
m.d.comb += sda_t.oe.eq(~sda_o)
m.submodules += FFSynchronizer(sda_t.i, sda_i, init=1)
```

This is the pattern to copy for 1-Wire, I²C, and any wired-AND bus. See
[`gateware/i2c.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/gateware/i2c.py).

### Electrical controls live on the host/MCU side

The gateware sees logical levels; the electrical environment is configured by
the host through the MCU:

- `GlasgowSupply` / `use_supply()` selects the port VIO; `set_port_voltage()`
  applies it. `mirror_voltage()` follows a target's sense input.
- `set_pin_pull()` / `use_pulls()` controls external pull resistors; pulls are
  physical parts, not FPGA weak pulls. Inversion is applied logically.
- `set_trip_current()`, voltage alerts, and current measurement protect the
  target and the instrument.
- `GlasgowPin.invert` inverts at the I/O buffer, so the applet always sees the
  logical polarity; it must not invert the port again in gateware.
- Protection (series resistors, ESD, level shifting) is board-level; the FPGA
  I/O bank only sees a valid VIO domain.

### What this means for PHEE

PicoHarness should use the same split:

- The FPGA pin is a tri-state `io.Buffer`; `oe` is controlled by the PHEE action
  sequencer, not by a static pinmux.
- Output data comes from the action/serializer (`SEND`), and `RELEASE` clears
  `oe`.
- Open-drain protocols use `o=0`, `oe=~logical_value`, and read `i`.
- The MCU owns VIO, pulls, current limit, and protection; the FPGA owns logical
  direction and data.
- A single pin can be input, output, or half-duplex bidirectional; there is no
  need for separate "input pin" and "output pin" abstractions.

## Artifact versioning and loading

Glasgow's artifact management is directly relevant to PHP:

- **Bitstream ID.** `GlasgowBuildPlan` hashes the design digest and toolchain
  identifier into an 8-byte bitstream ID. The host reads the running bitstream ID
  and skips the download when it already matches. Bitstreams are cached by ID.
  See [`build_plan.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/build_plan.py)
  and [`device.py`](https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/device.py).
- **Firmware API level.** The FX2 firmware reports an API level in the high byte
  of `bcdDevice`. The host reloads firmware only on mismatch, avoiding a
  re-enumeration on every invocation. The built firmware is checked into the
  Python package as `firmware-fx2.ihex`.
- **Persistent configuration.** The FX2 EEPROM stores revision, serial number,
  firmware, and bitstream size/ID; the host can also load firmware and bitstream
  into RAM without touching the stored copy.
- **Health check.** After FPGA configuration the host reads a magic register to
  verify the bitstream's infrastructure is alive, not just that the FPGA reports
  "done".

## What to borrow for PHP

| Glasgow pattern | PHP use |
| --- | --- |
| MCU owns USB, board management, and FPGA configuration | Same split; MCU also owns PHP validation and PHEE program loading |
| FPGA owns data processing only | FPGA owns PHEE, capture, trigger, codec, DDR; no soft core |
| Applet `build` / `setup` / `run` lifecycle | PHP lifecycle: validate, load, configure, run |
| Bitstream ID and cache | `fpga_bitstream_id` in the manifest; skip redundant loads |
| Firmware API level | `mcu_api_level`; host and MCU refuse incompatible images |
| Registers + pipes abstraction | Stable MCU↔FPGA register/mailbox and DMA channels |
| Simulation + hardware fixtures | PHEE simulator and PHP conformance tests |
| Reproducible checked-in artifacts | Signed, hash-addressed PHP artifacts built in CI |

## What to change

- **USB 2.0 → USB 3.2 Gen 1.** Glasgow's FX2LP cannot carry PicoHarness v2.0's
  target throughput. Use a USB3 MCU with a high-bandwidth parallel/LVDS link to
  the FPGA.
- **Fixed firmware → app-specific MCU image/module.** Glasgow keeps one firmware
  for all applets. PHP needs to package MCU-side application code, either as a
  full firmware image or as a loadable module.
- **Build-on-host → prebuilt + reproducible.** Glasgow often synthesizes gateware
  at run time. PHP should ship prebuilt bitstreams and PHEE programs, with an
  optional source/build recipe, so users do not need an FPGA toolchain.
- **Package boundary.** Glasgow applets are classes inside the main package and
  its documentation says there is no stable applet API. PHP should define a
  stable manifest, ABI, protocol version, and third-party packaging rules.
- **Security.** Glasgow is a development tool; PHP is a distributable application
  container. It needs signatures, hashes, anti-rollback, and recovery.
- **Data volume.** Glasgow's pipes are small USB2 endpoints. PHP needs large
  framed streams, credit-based flow control, and PHEE event records.

## Sources

Accessed 2026-12-07.

- Glasgow repository:
  <https://github.com/GlasgowEmbedded/glasgow>
- Inspected commit:
  <https://github.com/GlasgowEmbedded/glasgow/tree/fe84050f284b1bd931e3e5045cd9e4c86ce825e2>
- Firmware management:
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/docs/manual/src/develop/firmware.rst>
- Applet base:
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/applet/__init__.py>
- Hardware assembly:
  <https://github.com/GlasgowEmbedded/glasgow/blob/fe84050f284b1bd931e3e5045cd9e4c86ce825e2/software/glasgow/hardware/assembly.py>
