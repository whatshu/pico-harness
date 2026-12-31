**English** · [简体中文](zh-CN/v2-bom.md)

# PicoHarness v2.0 preliminary BOM

**2026-12-31, CNY per unit for a 100-set purchase.** The [v2 mainboard](v2-mainboard.md)
includes CH32H417QEU6, 512 MiB DDR, 16 split TX/RX ports, ESP32-C3, an FPC
antenna and onboard pouch battery management. Assume a 100 × 80 mm six-layer
mainboard for costing until the outline is known.

For the **GW5AT-60 PG484A architecture baseline**, budget **¥312.16 plus the
FPGA unit price** per mainboard pending a reliable chip quote. The table uses
the distributor-priced **PGL50H-6IFBG484** as a cost reference. Substituting
the price models cost only. Check package, rails, clocks, DDR IP and layout
before changing the FPGA. Each board uses one FPGA.

| Scope | Low | Plan | High |
| --- | ---: | ---: | ---: |
| Mainboard components including antenna | 361.28 | 391.28 | 442.28 |
| Mainboard BOM including six-layer PCB | 376.28 | **416.28** | 487.28 |
| Set BOM including one passive IO daughterboard and 5000 mAh pack | 430.28 | **491.28** | 597.28 |
| Set with assembly and basic test | 450.28 | **526.28** | 657.28 |

Low and high cases vary only the allowances. Published prices are held fixed.
Totals use unrounded line items. Excludes enclosure, probe leads, freight,
import duties, yield losses, nonrecurring engineering and certification.
Reprice for stock, minimum orders and applicable taxes before purchasing.

## Mainboard breakdown

| Group | Plan (CNY) | Included |
| --- | ---: | --- |
| [CH32H417QEU6](https://www.lcsc.com/product-image/C49363240.html?whichImg=pcb) | 27.50 | One MCU |
| [PGL50H-6IFBG484](https://www.lcsc.com/brand/939-12416.html) | 104.12 | C48982675 at USD 15.5404 for 60+. Only 20 listed, confirm lead time |
| [512 MiB DDR3L](https://www.lcsc.com/product-detail/C2940213.html) | 83.91 | One K4B4G1646E-BYMA, 4 Gbit, x16 interface |
| Configuration and clocks | 19.16 | One 128 Mbit configuration flash, crystals, board ID and recovery. Verify image size |
| [16-port front end](v2-io-driver-selection.md) | 30.56 | 16 TX, 16 RX, one expander, four TVS, 16 clamps plus trigger, clock, open-drain and interlock allowance |
| USB-C | 15.93 | Receptacle, orientation mux, ESD, filtering and input protection |
| Target power and measurement | 8.75 | INA226, shunt, regulator and limiting switch |
| [Wi-Fi](v2-wifi-power.md) | 20.70 | ESP32-C3-WROOM-02U-N4, FPC antenna with coax, switch and local passives |
| [Battery management](https://www.lcsc.com/product-detail/battery-management_ti-bq25622rykr_C6135214.html) | 32.64 | BQ25622, support circuit, three-pin socket, fuse and reverse protection |
| Board power | 32.00 | 3.3 V buck-boost, FPGA/DDR rails, sequencing, magnetics and bulk capacitors |
| Other | 16.00 | Mainboard BTB half, debug header, controls, indicators, remaining passives and test points |
| Mainboard PCB | 25.00 | Six layers, size, impedance, via process and panelization to confirm |

Prioritize quotes for FPGA, DDR and power. The [256 MiB DDR3 alternative](https://www.lcsc.com/product-detail/C2641277.html)
using W632GG6NB-09 would save **¥36.18** per set for a mainboard estimate of
**¥380.09**, pending voltage, pinout and timing review. Radio and charger
together cost about **¥53.34** excluding shared rails and battery. Allow ¥15 for
the passive board, ¥60 for a protected pack with NTC and harness, and ¥35 for
assembly and basic test of both boards. Use the [pouch specification](https://asolbattery.com/product/asol-105080-3-7v-5000mah-lithium-polymer/)
for sourcing only. Verify continuous current of the finished pack. Recheck
the promotional antenna price and FPGA stock.

## Repricing

The [itemized CSV](v2-bom.csv) tracks quantities, currencies, price tiers,
allowances and sources. Use 6.70 CNY per USD based on the
[2026-12-30 CFETS reference](https://www.chinamoney.com.cn/chinese/ccprnoticecontent/index.html?searchDate=2026-12-30).
The [estimator](../script/v2_bom_estimate.py) defaults to 512 MiB and PGL50H.
Use `--fpga-cny` for a chip quote. The value 150 illustrates the option.

```sh
python3 script/v2_bom_estimate.py
python3 script/v2_bom_estimate.py --ddr-mib 256
python3 script/v2_bom_estimate.py --fpga-cny 150 --usd-cny 6.70
```
