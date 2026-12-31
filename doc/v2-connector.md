**English** · [简体中文](zh-CN/v2-connector.md)

# PicoHarness v2.0 connector and board form factor

Status: **draft**, 2026-12-08; **revised 2026-12-23**. Target I/O is **3.3 V
only**. The **mainboard is 6-layer** (confirmed) and uses a **normal size** — it
is no longer constrained to a Pico outline. All active I/O front-end circuitry
stays on the mainboard. A **BTB (board-to-board) connector** brings the protected
port nodes out to interchangeable **passive IO daughterboards** that only adapt
the connector/form factor.

## 1. Board partitioning

```text
Mainboard (normal size, 6-layer)
  USB-C | CH32H417 | FPGA | DDR3 | power
  I/O front end: per-port TX buffer + RX buffer + Rs + clamp/ESD + GPIO expander
  [BTB connector]
        ⇅
IO daughterboard (passive, interchangeable)
  [BTB] → connector / form-factor conversion only
  option: Pico2 middle-board style:
    bottom = GPIO male pass-through
    top    = GPIO female pass-through
    middle PCB routes all pins to PH
```

- **Mainboard** owns all active logic: USB3 MCU, FPGA, DDR3, power, the complete
  I/O front end (TX buffer, RX buffer, series resistor, clamp/ESD, GPIO expander
  for TX_EN), and the always-connected RX path for continuous sampling while
  driving.
- **IO daughterboard** is passive: BTB connector, PCB routing, and the desired
  external connector/form-factor (for example a Pico2 middle-board pass-through,
  headers, or test connectors). Do **not** put active buffers, level translators,
  or processing logic on the daughterboard.
- The **BTB connector** carries the protected external port nodes (one merged node
  per external port; not separate TX/RX), 3.3 V, GND/returns, and optional board
  ID/control lines. The TX/RX buffers and protection live on the mainboard before
  the BTB, so the daughterboard only routes the protected node to the external
  connector.

Reserve mainboard space for the [Wi-Fi and battery option](v2-wifi-power.md).
Provide coax access to the module, a plastic FPC mounting area away from USB3
and pouch foil, and a keyed three-contact pack connector with strain relief.
Keep BAT, NTC and the radio bus off the BTB. Four full-duplex UARTs without
flow-control lines use eight existing 3.3 V ports.

## 2. Pin budget (unchanged by the BTB split)

The BTB split does not change FPGA pin usage: 16 data ports × 2 FPGA pins = 32
data pins + 4 trigger/clock pins = 36 target pins; baseline **132 raw / 172 with
30% margin** (PGL50H 56.6%, PG484A 57.9%). With 32 external ports the baseline is
164 raw / 213 margin.

TX_EN lines stay on the mainboard GPIO expander (not FPGA pins). The BTB only
carries the merged port nodes and power/ground/ID:

| BTB signal group | 16-port baseline | Notes |
| --- | ---: | --- |
| Protected `IO[15:0]` port nodes | 16 | Each is the shared TX/RX node after Rs/clamp/ESD on the mainboard |
| `TRIG[1:0]`, `CLK[1:0]` | 4 | If kept as single pins; split TX/RX would add more |
| 3.3 V | 2+ | Fused/current-limited, enough return capacity |
| GND / shield | several | Interleaved between channel groups, low-inductance return |
| Board ID / control | optional | Pull straps or ID EEPROM on daughterboard if auto-detection is wanted |
| **Total (approx.)** | **~30–40** | 32-port variant needs ~50+ pins with more GND |

## 3. IO daughterboard options

### 3.1 Passive Pico2 middle-board option

One daughterboard can take a Pico2 middle-board structure:

- bottom side: **GPIO male** interface (pass-through);
- top side: **GPIO female** interface (pass-through);
- middle PCB: routes all pins out to **PH** (PicoHarness mainboard interface),
  with no active logic;
- BTB connects the passive routing to the mainboard's protected IO nodes.

This gives a stackable, Pico2-shaped interface adapter while keeping all sampling
and driver logic on the mainboard. The exact PH pin mapping, mechanical outline,
and whether the headers are electrically Pico2-compatible (versus PicoHarness
custom pinout) are open questions; verify before plugging Pico2 accessories.

### 3.2 Other connector daughterboards

Because only the passive adapter changes, other daughterboards can expose the
same protected port nodes as:

- 2×20 / 2×10 headers or test points;
- BNC/banana/probe-header style connectors;
- custom fixtures or production test adapters.

3.3 V only; do not expose 5 V/VSYS as I/O or power.

## 4. Signal integrity and layout

- **BTB connector:** choose a high-speed board-to-board connector with adequate
  pin count, ground/shield pins, and controlled impedance; keep stub length short.
  The 100 MS/s node sees the BTB + daughterboard trace and connector capacitance —
  validate eye/edges with a scope. If BTB SI is marginal, shorten the path or
  place the final connector closer to the mainboard buffer.
- Each external port node connects to the TX buffer output (through 33 Ω) and the
  RX buffer input on the mainboard; keep the TX/RX common node, clamp, ESD, and
  BTB pin short.
- Interleave GND between channel groups on the BTB and daughterboard; avoid split
  return paths. Mainboard is confirmed **6-layer**; the passive IO board layer
  count is TBD (use enough for controlled impedance/ground).
- Route TX_EN/GPIO-expander traces away from the 100 MS/s TX/RX lines.
- Do not add 50 Ω termination on shared/loopback inputs.
- Label 3.3 V and GND clearly; keyed/shrouded connectors are optional.

## 5. Mechanical outline

```text
Mainboard (normal size, 6-layer)
┌─────────────────────────────────────────────┐
│ USB-C   CH32H417   PGL50H   DDR3            │
│ power   config     I/O front end (active)   │
│ debug header J3                             │
│              [BTB connector]                │
└──────────────────────┬──────────────────────┘
                       │
              IO daughterboard (passive)
              [BTB] → form-factor adapter
              option: Pico2 middle-board
              bottom GPIO male / top GPIO female
              middle PCB routes pins to PH
```

- The mainboard has no Pico outline constraint; use a normal board size driven by
  the FPGA, DDR3, MCU, USB-C, power, BTB, and debug header.
- Mounting holes and enclosure are TBD; align with the chosen BTB stack height and
  daughterboard mechanical outline.

## 6. Compatibility statement

- **Mainboard:** normal size, 6-layer, 3.3 V only; not Pico-size or 5 V tolerant.
- **IO daughterboards:** passive form-factor/connector adapters; interchangeable
  through BTB; no active logic.
- **I/O capability:** active TX buffer + always-connected RX buffer on the
  mainboard; drive and continuously sample the same node (active probing); TX
  enable is a GPIO expander output, not an FPGA pin.
- **Pico2 middle-board option:** mechanical/header style only; full Pico2/HAT
  electrical compatibility requires an explicitly matched pinout.

## 7. Open questions

1. BTB connector: part, pin count, stacked height, ground/shield allocation, and
   high-speed SI validation.
2. IO daughterboard variants: Pico2 middle-board (bottom male / top female / PH
   breakout), header/BNC/test adapters; exact pinout and mechanics.
3. PH interface definition and mapping to the mainboard/BTB.
4. Trigger/clock ports: keep single pins or split TX/RX pairs on the mainboard?
5. Mainboard size/enclosure and debug header placement.
6. 3.3 V current limit and target power measurement on the IO interface.
7. Whether a daughterboard ID/strap/EEPROM is needed for auto-detection.

## 8. Sources

Accessed 2026-12-08; revised 2026-12-23.

- Raspberry Pi Pico datasheet: <https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf>
- PGL50H data sheet: <http://www.pangomicro.com/en/uploads/43087615_1711095655.pdf>
- PGL50H package 23×23 mm: <https://www.alinx.com/detail/304.html>
