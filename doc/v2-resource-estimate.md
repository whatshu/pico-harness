**English** · [简体中文](zh-CN/v2-resource-estimate.md)

# PicoHarness v2.0 resource estimate

Status: **planning estimate**, 2026-12-07. Selected devices: **CH32H417QEU6** and
**GW5AT-60 (PG484A)**. This is not a synthesis result; replace the block numbers
with the Gowin place-and-route report when RTL exists.

The reproducible model is in
[`script/v2_resource_estimate.py`](../script/v2_resource_estimate.py).

## 1. Application scenario

| Parameter | Baseline |
| --- | --- |
| Capture | 16 channels at 100 MS/s (1.6 GSa/s aggregate) |
| Capture memory | 256–512 MiB DDR3 |
| USB3 stream | 200 MB/s sustained, 300 MB/s stretch |
| PHEE | 64 rules, 16 states, 8 counters, 8 timers, 16 outputs, 16/64 rules in parallel |
| Target I/O | 16 external ports (split TX/RX: 32 FPGA pins) + trigger + SWD/UART/SPI/I2C |
| On-chip capture FIFO | 64 KiB (deep capture goes to DDR3) |

The estimate assumes a soft DDR3 controller. If the GW5AT-60 DDR3 IP is hard, the
LUT/BRAM numbers improve; if it is a larger soft controller, they get worse.

## 2. FPGA block estimate

| Block | LUT | BRAM (KiB) | DSP | Note |
| --- | ---: | ---: | ---: | --- |
| PHEE rules/FSM | 5,760 | 16 | 2 | 16 of 64 rules in parallel, 16 ops/rule |
| Capture + trigger | 1,864 | 64 | 0 | 16 ch × 100 MS/s, 64 KiB FIFO |
| DDR3 controller (soft) | 4,000 | 24 | 0 | Hard IP would save LUT/BRAM |
| Protocol codec | 2,400 | 16 | 0 | SPI/I²C/UART/SWD |
| UHSIF / MCU link | 1,520 | 16 | 0 | 32-bit, 125 MHz |
| Glue, clock, reset, config | 2,000 | 8 | 0 | |
| **Total (raw)** | **17,544** | **144** | **2** | |
| **Total (+30% margin)** | **22,807** | **187.2** | **2.6** | |

The PHEE block includes a small action serializer; a 64-byte response buffer adds
roughly 1K LUT and 4 KiB BRAM, inside the 30% margin.

I/O budget: 37 (UHSIF) + 46 (DDR3) + 36 (16 split-TX/RX data ports + trigger/clock)
+ 12 (config) + 1 (IRQ) + 0 (TX_EN on external GPIO expander) = **132 raw**,
**172 with 30% spares**. The target is 3.3 V only; each port uses 2 FPGA pins
(TX/RX) with separate buffers, and TX enable is controlled by an external GPIO
expander. If trigger/clock are also split into TX/RX pairs, target is 40 pins
(136 raw / 177 margin). All active front-end buffers stay on the mainboard; the
BTB-connected IO daughterboard is passive form-factor adaptation only and does
not change the FPGA pin count. See [v2-io-frontend.md](v2-io-frontend.md) for the
protection topology.

## 3. GW5AT-60 utilization

GW5AT-60: 59,904 LUT4, 2,124 Kb BSRAM (265.5 KiB), 118 DSP, 4 SerDes. The
PG484A package has 297 I/O; the UG225 package has **113 I/O**.

| Resource | Used (+30%) | Device | Utilization |
| --- | ---: | ---: | ---: |
| LUT4 | 22,807 | 59,904 | **38.1%** |
| BSRAM | 187.2 KiB (1.46 Mb) | 265.5 KiB (2.07 Mb) | **70.5%** |
| DSP | 2.6 | 118 | **2.2%** |
| I/O (PG484A) | 172 | 297 | **57.9%** |
| I/O (UG225) | 172 | 113 | **152.2%** |

## 3.1 UG225 package check

The **GW5AT-LV60UG225** package is 13×13 mm with 113 user I/O and 4×10.3125 Gbit/s
transceivers. The full baseline needs 132 FPGA I/O before any spare margin, so
**UG225 cannot carry the full 32-bit UHSIF + DDR3 x16 + 16 split-TX/RX target
ports design**.

| Configuration | UHSIF | Target | DDR3 | Config+IRQ | FPGA I/O | UG225 (113) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 32-bit + 16 target (baseline) | 37 | 36 | 46 | 13 | 132 | **116.8%** — no |
| 32-bit + 8 target | 37 | 20 | 46 | 13 | 116 | **102.7%** — no |
| 16-bit + 16 target | 21 | 36 | 46 | 13 | 116 | **102.7%** — no |
| 16-bit + 8 target | 21 | 20 | 46 | 13 | 100 | 88.5% — 13 spare |

Notes:

- 16-bit UHSIF at 125 MHz is 250 MB/s theoretical; the 200 MB/s baseline is 80%
  utilization, so 16-bit is marginal, not comfortable.
- The 30% I/O margin is not achievable on UG225; 16-bit UHSIF + 8 split-TX/RX
  target ports fits at 100 I/O with 13 spare, but 16 ports need 116 and the full
  32-bit/16-port baseline is 132, so neither fits.
- The common UG225 dev boards do not expose a 16/32-bit UHSIF header: the
  DK_START board has only 4 GPIO at 1.8 V, and the DK_VIDEO board exposes a
  5-pair LVDS interface plus six control signals. They are useful for PHEE, DDR3,
  and resource/timing validation, but **not for the full MCU↔FPGA UHSIF link**.
- For the full baseline, the custom board should use **PG484A (297 I/O)**. UG225
  is a reduced-design/dev-board package, not a drop-in for the full I/O budget.

## 4. Sensitivity

| Scenario | LUT (+30%) | BRAM (+30%) | GW5AT-60 impact |
| --- | ---: | ---: | --- |
| PHEE 8 rules parallel | 20,062 | 187.2 KiB | 33.5% LUT |
| PHEE 16 rules parallel (default) | 22,807 | 187.2 KiB | 38.1% LUT |
| PHEE 64 rules parallel | 39,281 | 187.2 KiB | 65.6% LUT |
| Capture FIFO 32 KiB | 22,807 | 145.6 KiB | 54.8% BSRAM |
| Capture FIFO 64 KiB (default) | 22,807 | 187.2 KiB | 70.5% BSRAM |
| Capture FIFO 128 KiB | 22,807 | 270.4 KiB | **101.8% BSRAM** |
| Soft DDR3 controller | 22,807 | 187.2 KiB | 38.1% LUT |
| Hard DDR3 controller | 17,607 | 156 KiB | 29.4% LUT |

Key findings:

- **BSRAM is the resource to watch.** A 64 KiB on-chip capture FIFO with 30%
  margin already uses ~70% of GW5AT-60 BSRAM. A 128 KiB FIFO exceeds it. Deep
  capture must go to DDR3; keep the on-chip FIFO at 64 KiB or less.
- **PHEE parallelism drives LUT use.** 16 parallel rules is a good default; all
  64 parallel still fits (~66% LUT) but leaves less margin and may hurt timing.
- **A hard DDR3 controller would help,** but it is not assumed. Confirm what the
  GW5AT-60 DDR3 IP provides before changing the budget.
- LUT use is only ~38%; the device is not "LUT-overkill". The earlier 35K–45K
  LUT sweet spot was based on LUT alone; once BSRAM and I/O are counted, GW5AT-60
  is a reasonable fit rather than a large over-spec.

## 5. Device comparison

| Device | LUT | BRAM | DSP | I/O |
| --- | ---: | ---: | ---: | ---: |
| **GW5AT-60 (PG484A)** | 38.1% | 70.5% | 2.2% | 57.9% |
| **GW5AT-60 (UG225)** | 38.1% | 70.5% | 2.2% | **152.2%** |
| GW5A-25 | **99.0%** | **148.6%** | 9.3% | n/a |
| ECP5-45 | 51.8% | 77.0% | 3.6% | 60.4% |
| ECP5-85 (LFE5U-85F-6BG381) | 27.2% | 40.0% | 1.7% | 83.9% |
| Artix-7 35T | 69.1% | 83.2% | 2.9% | 81.9% |
| Artix-7 50T | 43.7% | 55.5% | 2.2% | n/a |

Interpretation:

- The I/O column uses the +30% margin budget (172). **UG225 is 152.2%** (132 raw
  I/O is 116.8% of 113), so it cannot carry the full baseline.
- **GW5A-25 cannot fit** the default model (LUT 99%, BSRAM 149%). It is only a
  candidate for a reduced PHEE/FIFO design.
- **ECP5-45** fits but is tight on BSRAM (77%) and I/O (60%); it is a cross-vendor
  alternative, not a clear cost win once toolchain/board work is counted.
- **Artix-7 35T** is tight on BSRAM (83%) and I/O (82%); not a comfortable fit
  for the full model.
- **GW5AT-60 PG484A** has the most balanced headroom: LUT 38%, BSRAM 70.5%,
  DSP 2.2%, I/O 57.9%. The 60K device is justified by BSRAM/I/O, not by LUT.
- The ECP5-85 row is `LFE5U-85F-6BG381`: 205 I/O, no SerDes, -6 (slowest) speed
  grade, ~$24.68 single-unit. Verify 125 MHz UHSIF and DDR3 800 timing at -6;
  `LFE5UM-85F` adds 3.2 Gbit/s SerDes if needed.

### 5.1 Domestic shortlist

| Device | LUT | BSRAM | DSP | I/O | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| **Pango PGL50H-6IFBG484** | 44.4% | 62.1% | 3.1% | 56.6% | Best all-round domestic; 304 I/O |
| **Gowin GW5A-60** | 38.0% | 70.5% | 2.2% | 76.1–83.9% | Gowin route; 15×15, no SerDes; 226–205 I/O |
| **Gowin GW2A-55** | 41.7% | 59.4% | 6.5% | n/a | 55 nm budget; package-dependent I/O |
| **Anlogic EG4S20** | 116.4% | 146.3% | 8.9% | 89.1% | Too small for the full design |
| **Pango PGL25G** | 84.2% | 138.7% | 6.5% | 130.3% | LUT/BRAM too tight |
| **Efinix Ti60** | 36.8% | 57.2% | 1.6% | 101.8% | I/O exceeds 30% margin; no SerDes |

## 6. MCU budget

| Resource | Estimate | CH32H417QEU6 capacity | Utilization |
| --- | ---: | ---: | ---: |
| USB3 stack + DMA CPU (V5F) | 30–45% at 200 MB/s | 400 MHz | 30–45% |
| Protocol + PHP + PHEE control | 15–25% | 400 MHz | 15–25% |
| Board management/measurement (V3F) | 30–50% | 144–160 MHz | 30–50% |
| SRAM: USB buffers + protocol + PHP + stacks | 300–380 KiB | 896 KiB | 33–42% |
| Flash: bootloader + runtime + app + metadata | 600–700 KiB | 960 KiB | 63–73% |
| UHSIF throughput | 200 MB/s | ~500 MB/s theoretical | ~40% |
| USB3 throughput | 200 MB/s | ~450 MB/s measured | ~44% |

Conclusions:

- CH32H417QEU6 has enough CPU/SRAM headroom for USB3 + PHP + PHEE control. The
  V5F/V3F split is useful: V5F for USB3/data path, V3F for board/measurement.
- **Flash is the tighter resource.** A dual-bank full image may not fit in 960 KiB;
  use a single-bank bootloader with a golden recovery image, or external QSPI
  flash for app slots. This validates the PHP `full-image`/recovery discussion.
- UHSIF and USB3 run at ~40–44% of their measured/theoretical limits at the
  200 MB/s baseline, leaving room for 300 MB/s stretch.

The [Wi-Fi proposal](v2-wifi-power.md) adds 32 KiB for four bidirectional
serial queues on CH32, bringing the provisional subtotal to 332–412 KiB
before SPI DMA and bridge overhead. Radio and charger wiring add no FPGA
pins. Synthesize four independent UART engines and their FIFOs separately
before claiming they fit the codec block.

## 7. Dev-board measurement plan

When the CH32H417 EVT and GW5AT-LV60UG225 development boards arrive:

Dev-board caveat: the UG225 boards checked (DK_START/DK_VIDEO) do not expose a
16/32-bit UHSIF header — DK_START has 4 GPIO at 1.8 V, DK_VIDEO exposes a 5-pair
LVDS interface plus six control signals. Use them for PHEE, DDR3, and
resource/timing validation. The CH32H417 EVT kit includes UHSIF evaluation-board
schematics (`03-...UHSIF-Top/Bottom`); confirm whether the QEU6 board exposes the
UHSIF header. For the full UHSIF link, build a custom adapter/interposer or the
final PG484A board.

| Test | Setup | Pass criterion |
| --- | --- | --- |
| UHSIF loopback | 32-bit, 125 MHz, 1 GiB, both directions | ≥250 MB/s, zero errors, latency recorded; requires adapter/PG484A |
| USB3 bulk | CH32H417 USB3 to host, 1 GiB IN/OUT | ≥200 MB/s baseline; ≥300 MB/s if the board supports it |
| PHEE resource/timing | Synthesize the PHEE + capture skeleton for UG225/PG484A | Report LUT/BSRAM/DSP; event-to-trigger latency ≤100 ns |
| Capture/DDR3 | 16 ch × 100 MS/s into DDR3, 256 MiB | No overflow/gap; timestamp and trigger position correct |
| Flash/IAP | Load a test image via the CH32H417 IAP path | Recovery from a corrupt image works |
| Power/thermal | Sustained UHSIF + DDR3 + USB3 | No throttle; junction/board temperature recorded |
| Signal integrity | Scope/LA on UHSIF PCLK/DQ and DDR3 | Eye/skew within the board budget; no retries |

The UG225 board is still useful: it can validate PHEE logic/timing, DDR3, and the
resource estimate. It cannot prove the full UHSIF link without a custom adapter.

## 8. Reproduce

```sh
python3 script/v2_resource_estimate.py \
  --markdown BUILD/v2-resource-estimate.md \
  --csv BUILD/v2-resource-estimate.csv
```

Change `--rules`, `--parallel-rules`, `--capture-fifo-kib`, `--capture-channels`,
or `--hard-ddr` to explore scenarios.

## 9. Caveats

- The block estimates are planning numbers with roughly ±30–50% uncertainty; the
  PHEE rule engine and DDR3 IP dominate.
- The model assumes a soft DDR3 controller and a 64 KiB on-chip FIFO. Confirm the
  Gowin DDR3 IP and the actual capture FIFO requirement.
- The full-I/O number assumes PG484A (297 I/O). UG225 has only 113 user I/O; it can
  fit 16-bit UHSIF + 8 split-TX/RX target ports (100 I/O, 13 spare), but not 16
  ports (116 I/O) or the full 32-bit/16-port baseline (132 I/O).
- Exact UHSIF signal names, polarity, and setup/hold must come from the WCH EVT
  UHSIF timing manual.
- Synthesis, place-and-route, timing closure, and board signal integrity are the
  real gates; this report only bounds the resource conversation.
