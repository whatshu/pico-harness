**English** · [简体中文](zh-CN/v2-connector.md)

# PicoHarness v2.0 connector and board form factor

Status: **draft**, 2026-12-08. Target I/O is **3.3 V only**. The board uses a
Pico-style **2×20, 2.54 mm** main header plus expansion headers.

## 1. The Pico-size constraint

A real Raspberry Pi Pico is **21 × 51 mm**. PGL50H-6IFBG484 alone is **23 × 23 mm**,
and the board also needs DDR3 x16, CH32H417QEU6 (QFN128), USB-C, power, and
headers. **A full v2.0 board cannot fit the exact Pico outline.**

Use a **Pico-style header layout on a larger board**:

- 2×20, 2.54 mm main header at one edge;
- 2×10 expansion header;
- 2×5 debug/protocol header;
- board outline ~60 × 80 mm (minimum ~55 × 75 mm);
- 4-layer PCB minimum; 6 layers if DDR3 routing is tight.

This preserves the Pico accessory/mechanical feel without pretending to be a
Pico. It is **not** a full Pico pinout/HAT-compatible board unless the pin map is
explicitly matched; the pinout below is the PicoHarness pinout.

## 2. Header plan

| Header | Type | Pins | Purpose |
| --- | --- | ---: | --- |
| J1 | 2×20, 2.54 mm | 40 | Main I/O, trigger/clock, 3.3 V, GND |
| J2 | 2×10, 2.54 mm | 20 | Future 16 I/O |
| J3 | 2×5, 2.54 mm | 10 | SWD, UART, IRQ, BOOT |

### 2.1 J1: main header (40 pins)

| Function | Pins | Notes |
| --- | ---: | --- |
| `IO[15:0]` | 16 | Direct FPGA pins, 3.3 V, 33 Ω + ESD |
| `TRIG[1:0]` | 2 | Trigger in/out |
| `CLK[1:0]` | 2 | Clock in/out |
| 3.3 V | 2 | Board 3.3 V, fused/current-limited |
| GND | 8 | One per 2-channel group where possible |
| `IRQ`, `BOOT`, spare | 10 | Control/debug/future |

Total: 16 + 2 + 2 + 2 + 8 + 10 = 40.

Do **not** expose 5 V/VSYS as an I/O or power pin. The board is 3.3 V only.

### 2.2 J2: expansion header (20 pins)

| Function | Pins | Notes |
| --- | ---: | --- |
| `IO[31:16]` | 16 | Future 16 channels |
| 3.3 V | 1 | Same rail, fused |
| GND | 3 | Interleaved |

Total: 20. With J1 + J2, the board can grow to 32 channels without a respin; the
FPGA budget for 32 channels is about 132 I/O (37 UHSIF + 46 DDR3 + 36 target +
12 config + 1 IRQ), which still fits PGL50H (304 I/O).

### 2.3 J3: debug/protocol header (10 pins)

| Function | Pins |
| --- | ---: |
| `SWDIO`, `SWCLK` | 2 |
| `UART_TX`, `UART_RX` | 2 |
| `IRQ`, `BOOT` | 2 |
| 3.3 V | 1 |
| GND | 2 |
| Spare | 1 |

## 3. Pin ordering and signal integrity

- Interleave GND between high-speed channel groups on J1/J2.
- Put 33 Ω at the FPGA side; ESD/clamp at the header side.
- Keep J1/J2-to-FPGA traces short and matched within a group.
- Use a ground plane under the headers; avoid split returns.
- For 100 MS/s, do not add 50 Ω termination on shared/loopback inputs.
- Label 3.3 V and GND clearly; keyed/shrouded headers are optional.

## 4. Mechanical outline

```text
        ┌─────────────────────────────────────┐
        │  USB-C   CH32H417   PGL50H   DDR3   │
        │                                     │
        │  power   config                 J3  │
        │                                     │
        │  J1 2×20                  J2 2×10   │
        └─────────────────────────────────────┘
```

- J1 along one long edge for Pico-style access.
- J2 on the opposite/adjacent edge for expansion.
- J3 near the MCU/debug area.
- Mounting holes: 4× M2.5, compatible with common standoffs; not Pico mounting
  hole spacing unless the outline is enlarged to match.

## 5. Compatibility statement

- **Mechanical:** 2.54 mm, 2×20, Pico-style; fits Pico-like carriers/headers.
- **Electrical:** 3.3 V only; not 5 V tolerant.
- **Pinout:** PicoHarness custom map; verify before plugging a Pico HAT.
- **Size:** larger than Pico; cannot be 21×51 mm with PGL50H + DDR3 + MCU.

## 6. Open questions

1. Exact J1 pin order: Pico-like GPIO order or PicoHarness channel order?
2. Keyed/shrouded headers or plain 2.54 mm?
3. 3.3 V current limit per header; target power measurement?
4. J2: 16 I/O only, or mixed trigger/clock/protocol?
5. Board outline: 60×80 mm or 70×100 mm for DDR3 routing?

## 7. Sources

Accessed 2026-12-08.

- Raspberry Pi Pico datasheet (21 × 51 mm): <https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf>
- PGL50H data sheet: <http://www.pangomicro.com/en/uploads/43087615_1711095655.pdf>
- PGL50H package 23×23 mm: <https://www.alinx.com/detail/304.html>
