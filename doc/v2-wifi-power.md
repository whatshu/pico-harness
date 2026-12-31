**English** · [简体中文](zh-CN/v2-wifi-power.md)

# PicoHarness v2.0 Wi-Fi and external pouch battery

**ESP32-C3 selected on 2026-12-31** for remote control, status checks and
multiple serial ports over a direct connection to CH32. The mainboard manages
charging and discharge of an external pouch pack. Module variant, antenna,
pinout, port count and pack ratings await validation. See the [board BOM](v2-bom.md).

## 1. Network device and antenna

Design the prototype around **ESP32-C3-WROOM-02U-N4 + TX2400-FPC-2509**.
Maintain a small C3 bridge firmware image. The dedicated controller remains
in the table for price comparison. The BOM counts only the C3 option.

| Module | Unit price at 1 / 100 (USD) | With antenna at 1 / 100 (USD) | Trade-off |
| --- | ---: | ---: | --- |
| [ESP32-C3-WROOM-02U-N4, C2926676](https://www.lcsc.com/product-image/C2926676.html) | 3.2830 / 2.2718 | 3.65 / **2.64** | C3 selected. Includes flash and RF connector. CH32 needs an SPI bridge driver |
| [ATWINC1500-MR210UB1976](https://www.digikey.com/en/products/detail/microchip-technology/ATWINC1500-MR210UB1976/15985631) | 8.41 / 7.89 | 8.78 / **8.26** | [Dedicated controller](https://www.microchip.com/en-us/product/ATwinc1500) requiring a host driver port and checks on TLS, sockets and updates |

Prices checked 2026-12-31. Both estimates use the
[Ebyte store](https://ebyteiot.com/products/ebyte-tx2400-fpc-2509-2-4g-5-8g-fpc-antenna-ipx-2dbi-small-size-for-wireless-module-smart-industry-2-4g-fpc-antenna-series)
promotional antenna price of USD 0.37. The listing also indicated out of stock.
Requote before ordering. A proposed **USD 3.50/board** allocation at 100 units
leaves about USD 0.86 for the C3 load switch and local passives. This excludes
system converters, battery management, assembly, shipping, tax, certification
and engineering.

- [TX2400-FPC-2509](https://www.cdebyte.com/products/TX2400-FPC-2509/1) is a
  2.4 GHz, 50 Ω, 2 dBi, 25 × 9 mm FPC with 100 mm coax and IPEX-1 plug.
  A fallback is the [Kinghelm KH-FPC2.4G-1.13IPEX-100](https://www.kinghelm.com.cn/productDetail/12245344)
  ([C709378](https://www.lcsc.com/product-detail/C709378.html)) pending plug
  generation and price checks. Verify mating height and fit against the U.FL /
  MHF I drawing in the [module datasheet §10](https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf).
  Connect the antenna before enabling RF.
- The module's reference antenna gains are 1.57 dBi for FCC and 2.33 dBi for
  other certifications. The 2 dBi FPC exceeds the former. Review antenna type
  changes as well. For FCC markets choose a suitable lower-gain antenna or
  reassess testing.
- Mount the FPC on a plastic enclosure wall opposite USB-C or on a nonmetallic
  support. Keep it clear of the pouch foil, metalwork, DDR, converters, BTB
  stack and probes. Strain-relieve the coax and avoid crossing USB3 pairs.
  Compare throughput, retries and disconnects at two positions in the assembled
  unit with the battery and daughterboard installed. Check
  [USB3 interference at 2.4 GHz](https://www.usb.org/sites/default/files/327216.pdf).

## 2. CH32 wiring and ownership

```mermaid
flowchart LR
    H[Host phd] <-->|USB3| M[CH32H417QEU6]
    H <-->|LAN TLS| W[C3 network module + FPC antenna]
    W <-->|SPI1 + READY + IRQ| M
    M -->|WIFI_PWR_EN| R[Switched 3V3_WIFI]
    R --> W
    M <-->|32-bit UHSIF| F[FPGA / PHEE / UART]
    F <--> T[Mainboard front end / passive BTB board]
    M <-->|I²C + INT| P[Pouch pack management]
    M --> S[Target power and metering]
```

CH32 runs all probe logic, owns sessions, maps serial ports and controls target
power. The first C3 firmware handles Wi-Fi station mode, sockets, TLS and forwarding.
Wi-Fi and battery management consume zero FPGA or BTB pins. Dedicated SPI and
DMA preserve the CH32 serial ports and UHSIF bus. A 1 Mbaud 8N1 link to the
module would offer just 100 kB/s per direction and consume a UART. SPI provides
headroom at modest clocks.

| Signal | CH32H417QEU6 candidate (pin) | Direction | C3-WROOM-02U candidate (pad) |
| --- | --- | --- | --- |
| `WIFI_CS_N` | PA4 (39), GPIO select | → | IO10 (10), pulled up to switched rail |
| `WIFI_SCK` | PA5 (40), AF5 | → | IO6 (5) |
| `WIFI_MOSI` | PA7 (42), AF5 | → | IO7 (6) |
| `WIFI_MISO` | PA6 (41), AF5 | ← | IO3 (15), GPIO matrix avoids strap IO2 |
| `WIFI_READY` | PC4 (43), input | ← | IO4 (3), ready for one transaction |
| `WIFI_IRQ` | PC5 (44), interrupt | ← | IO5 (4), data pending |
| `WIFI_PWR_EN` | PA2 (36), external pull-down | → | Load switch control, separate module EN delay |

- Based on the [WCH datasheet](https://www.wch.cn/downloads/CH32H417DS0_PDF.html),
  [V1.8 §2 pin tables](https://atta.szlcsc.com/upload/public/pdf/source/20260518/A332D0233125C0DE3BEB32D7A2C6A50E.pdf)
  and [module datasheet §§3–4, 9](https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf).
  Use the C3 GPIO matrix for SPI2. IO4–7 occupy conventional JTAG pins.
  Preserve IO2/8/9 straps and UART0, EN and GND programming pads.
  Release EN after power stabilizes, starting with 10 kΩ and 1 µF.
- Reserve **7 CH32 GPIO** for Wi-Fi. Share board I²C and add `CHG_INT_N` and
  `CHG_CE_N` for charging. The [rough total](v2-hardware-options.md) becomes
  69–89 of 95 before optional status lines. Check PA2 against USART2_TX,
  PC4/5 against analog inputs, and recovery, CC, QSPI, EXTI, DMA and supply
  domains. Verify 3.3 V thresholds at both ends separately from UHSIF VIO18.
- With outbound data or IRQ pending, CH32 waits for READY before asserting CS.
  Repeat the handshake per transaction. Reset only the radio on bridge timeout.
  Align DMA buffers and lengths to four bytes. Exclude padding from frame
  length and CRC. See [ESP-IDF SPI slave restrictions](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/peripherals/spi_slave.html).

### Future simple I/O

Consider test pads on IO0/IO1 if the 32 kHz crystal pins are free. Later C3
firmware could handle status LEDs, button debounce or low-rate status inputs.
CH32 assigns supported jobs. Ensure safe defaults when the radio loses power,
resets or disconnects. Avoid keeping that rail on just for indicators. Keep
target TX_EN, battery protection and real-time capture under CH32, hardware
interlock and FPGA control. No extra external ports are assumed.

## 3. Service targets for this hardware

Start with **four simultaneous 115200 baud, 8N1 full-duplex ports**. Assign
four RX/TX pairs from the existing sixteen 3.3 V ports, without RTS/CTS.
Default to listening and only enable an authorized TX. Use independent FPGA
UART engines for bit timing and transfer blocks over UHSIF to CH32. The radio
sees multiplexed frames. Synthesize four UART instances and check FIFOs and
pin conflicts separately. The current model counts protocol types.

| Per direction, decimal kB/s | UART payload required | Use |
| --- | ---: | --- |
| 4 × 115200 | 46.08 | Initial concurrent target, 92.16 total both ways |
| 2 × 230400 or 1 × 460800 | 46.08 | Same bandwidth, verify timing at each rate |
| 4 × 230400 or 1 × 921600 | 92.16 | Exceeds initial allocation, qualify separately |

8N1 consumes 10 bits per byte. Start near 8 MHz single-lane SPI, a raw ceiling
of 1000 kB/s per direction. Target **80 kB/s of application payload in each
direction simultaneously** after overhead. Allocate 75% to serial traffic,
giving 60 kB/s each way, and reserve the rest for control and status. Measure
end to end. If needed, tune batching and SPI clock, then limit aggregate baud
rates per direction to verified capacity.

- Add a device network backend to `phd` using [v2 frames and capabilities](v2-mainboard.md#6-protocol-direction).
  Subscribe only to selected ports and status. Prioritize control, report
  faults immediately and start periodic status at 1 Hz. Keep 200 MB/s capture,
  full readback, updates and recovery on USB3. Omit raw sampling streams over Wi-Fi.
- Use independent queues with round-robin servicing. Tag blocks with port ID,
  first-byte timestamp, sequence, length and loss count. Start with 4 KiB per
  port per direction, 32 KiB total. One queue covers about 356 ms at 115200.
  Credit-limit writes and flag gaps on unthrottled RX overflow. Isolate slow ports.
- Provision the network, pairing and autostart over USB. Battery boot skips USB
  enumeration waits. Keep public AP mode disabled. Propose mutual authentication
  with [ESP-TLS](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/protocols/esp_tls.html)
  on the trusted C3. CH32 checks allowed operations, lengths, sequence and write
  ownership. Allow one writer across transports, returning `BUSY` on conflict.
  On lease expiry discard queued writes, disable that session's TX and turn off
  target power enabled by it. Reauthenticate on reconnect without replaying
  commands. Losing an observer leaves the writer alone.

## 4. Pouch pack charge and discharge management

Evaluate a **protected 1S pouch pack, nominal 3.7 V, 4.20 V charge ceiling**
with an NTC attached to the cell. Derive capacity, discharge rating, charging
current, temperature limits and cutoff from the selected pack and measured
load. Support USB-only startup with sufficient input power. Keep the removable
pack separate from the CH32 backup-domain VBAT pin.

```mermaid
flowchart LR
    U[USB-C 5 V / CC current limit / protection] --> Q[BQ25622 power path]
    B[1S pouch + pack protection] <-->|Polarity protection / fuse / BAT| Q
    B -->|NTC| TS[TS / TS_BIAS]
    TS --> Q
    Q --> V[Variable SYS rail]
    V --> C[3.3 V buck-boost / CH32 and supervisors]
    C --> W[Load switch / 3V3_WIFI]
    V --> F[Sequenced FPGA / DDR supplies]
    V --> T[Target regulator / current limit / INA237]
```

- **Power path.** Evaluate the [TI BQ25622](https://www.ti.com/lit/ds/symlink/bq25620.pdf)
  (shared datasheet with BQ25620, §§5–8) for switching charge, BATFET,
  input limiting, temperature sensing and ADC. The 622 variant provides ILIM
  and TS_BIAS and leaves USB data lines to CH32. System loads take priority.
  Reduce charging as input becomes limited. The battery may discharge to
  supplement USB even while plugged in. On unplug the BATFET supplies SYS.
  Disable OTG and verify no reverse current to VBUS.
- **Startup and charging.** Pull active-low CE high to inhibit charge on reset.
  ILIM and input protection must work before CH32 boots. Limit draw to the
  [USB Type-C §2.3](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf)
  advertisement, configured USB state or contract. Accept only 5 V initially.
  Verify the pack, NTC and source budget, then set and read back input limit,
  charge voltage/current, termination current and safety timer before enabling
  charging. Inhibit charge on temperature faults, open/short NTC or lost settings.
  Verify watchdog defaults and USB cold start with a missing or depleted pack.
- **Connector.** Use a keyed three-pin `J_BAT` (proposed 1 PACK+, 2 NTC,
  3 PACK−). Start with a 10 kΩ 103AT-2 curve for the TS network. Verify
  polarity, NTC curve and continuous harness/contact ratings. Polarity
  protection must permit normal current in both directions. Require independent
  [pack protection](https://www.ti.com/product/BQ2970) for overcharge,
  overdischarge, overcurrent and shorts. Keep the pouch away from heat,
  sharp edges and clamps. Allow expansion and secure the cable per the
  [pouch handling guide](https://www.geyer-power.de/fileadmin/user_upload/batterie/service/DYNAMIS-Handling_Polymere-e.pdf).
- **Discharge and shutdown.** Set warning, cutoff and restart hysteresis from
  the pack specification. Warn, reject new high loads, disable target outputs
  and FPGA, notify before stopping Wi-Fi and switch off system loads. Hardware
  must inhibit TX and target power on brownout or reset independently of
  expander updates. Retain QON button and USB wake. Test off-state leakage and
  restart loops. Report input, charge state, faults, pack voltage and available
  current/temperature readings. Evaluate a fuel gauge for accurate percentages.
- **Downstream regulation.** Design for the full SYS range. Use buck-boost
  for 3.3 V and budget simultaneous CH32, FPGA, radio and target peaks. The
  [module datasheet §6](https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf)
  specifies 3.0–3.6 V, at least 0.5 A supply capability and 345 mA peak for
  the specified 802.11b TX condition. Start [local decoupling](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html)
  with 10 µF and 100 nF. Stop DMA and tri-state crossing pins before cutting
  radio power. Check for backfeeding. Keep charging and radio currents outside
  the target INA237/INA226 shunt.

## 5. Whole-board power targets

The initial targets from 2026-12-31 are **strict upper bounds** for design
iteration. Compare steady-state average input power using the proposed workloads
below. Investigate overruns and allow higher targets when justified. Tighten
targets when multiple boards consistently do better across supply and temperature.
Keep the original targets and record date, revision, test conditions, old and new
values and rationale for each change.

| Mode | Initial target | Proposed workload | Power controls |
| --- | ---: | --- | --- |
| Idle | **< 1 W** | Booted, responsive to local control, capture and radio off, outputs Hi-Z | Reduce CH32 clock and gate unused FPGA and DDR clocks |
| Sleep | **< 100 mW** | Button or USB wake, no networking or DDR retention | Cut C3, FPGA, DDR and front-end power. Check quiescent current, leakage and wake timing |
| Wi-Fi + serial synchronization | **< 3 W** | Station associated, four 115200 8N1 full-duplex streams, 1 Hz status | Keep FPGA UARTs and transport active, stop capture and DDR, batch transfers |
| Full capture | **< 5 W** | 16 channels at 100 MS/s with fixed toggling pattern, trigger, DDR, sustained 200 MB/s USB3, radio off | Disable unrelated logic, size clocks to throughput, measure FPGA core and DDR rails |

- Disable charging and target supply for comparisons. Test each source
  independently and average instantaneous voltage times current at the board
  connector, including internal conversion losses. Record at least 60 seconds
  after warm-up and cover complete periodic wake cycles. Retain USB data during
  battery capture, check VBUS draw and sum both net inputs if both contribute.
  Record firmware, bitstream, temperature, input voltage and RSSI.
- Record startup, TX and load-step peaks separately. Stress target loading,
  charging and concurrent radio/capture while monitoring input and temperatures.
  Size the power path for peaks independently of average targets.
- Inhibit TX before switching domains off. Check UHSIF, SPI, front-end pins and
  pull-ups for backfeeding. Verify rails and FPGA configuration before restoring
  outputs. Only disconnect rails that support independent power sequencing.

### Runtime and transient sizing

A 3.7 V, 5000 mAh example pack at 90% usable energy provides 16.65 Wh.
Average battery input already includes converter losses. These examples use
the target boundaries. Load, temperature, cutoff and pack condition affect runtime.

| Mode | Idle | Sleep | Wi-Fi + serial | Full capture |
| --- | ---: | ---: | ---: | ---: |
| Runtime at boundary | 16.65 h | 166.5 h | 5.55 h | 3.33 h |

$$
t=\frac{E_{pack}\,f_{usable}}{P_{bat,avg}}
\qquad
I_{bat,peak}=\frac{P_{rails,peak}}{V_{bat,min}\,\eta_{peak}}
$$

For a separate transient stress case assume a 6 W base peak plus 3.3 V × 0.5 A
each for radio and external target, totaling 9.3 W at the rails. At 3.2 V
loaded and 85% efficiency this requires **3.42 A**. Allowing 25% margin, screen
packs, protectors, wiring and contacts for **at least 4.3 A continuous** pending
measurement. BQ25622 §7.3 lists 6 A continuous discharge, 3.5 A switch output
and 3.2 A input as distinct limits. USB 5 V / 1.5 A alone cannot sustain this
stress case. At 5 V / 3 A check SYS current, losses, temperature and charging
headroom.

## 6. First bench checks

| Scenario | Proposed acceptance |
| --- | --- |
| Assembled unit at fixed distance, AP and channel on battery, USB3 and USB3 with charging | Four full-duplex ports for 30 minutes with 1 Hz status polling, no loss, cross-talk or duplicates. Separately saturate both ways at 80 kB/s each. Target 95th percentile control round trip within 100 ms |
| Radio absent, reset, network outage, one stalled port and competing writers | USB works independently, gaps are located, other ports remain responsive and outputs become safe on lease expiry |
| Saturated USB3 during wireless TX and charging | 200 MB/s on USB3 and clean capture. Record retries, minimum 3.3 V, target meter error and temperature rise |
| Battery simulator, limited USB source, emulated NTC and hot plug | Verify battery-free startup, charging under load, supplement, unplug, cutoff, restart and charge inhibition on NTC faults. No backfeeding or excess input draw |
| Qualified pouch pack under load | Measure idle, multi-UART, capture and target-load power, temperatures and runtime before setting capacity and limits |

Sources checked 2026-12-31. Schematic, firmware, `phd` network backend and bench
results remain future work.
