[English](../v2-bom.md) · **简体中文**

# PicoHarness v2.0 首轮 BOM 估算

**2026-12-31，按 100 套采购，每套人民币。** 按 [v2 主板](v2-mainboard.md)
的 CH32H417QEU6、512 MiB DDR、16 路分离 TX/RX、ESP32-C3、FPC 天线和板载
软包充放电管理计价。六层主板暂按 100 × 80 mm 估算，板框未定。

**架构基线 GW5AT-60 PG484A** 缺可靠裸片报价，主板按 **¥312.16 + FPGA 单价**
估算。下表用已有分销价格的 **PGL50H-6IFBG484** 作成本参考。替换单价仅比较
预算，实际改选还要复核封装、供电、时钟、DDR IP 和 PCB。两种 FPGA 只计一片。

| 范围 | 低估 | 计划值 | 高估 |
| --- | ---: | ---: | ---: |
| 主板元件，含天线 | 361.28 | 391.28 | 442.28 |
| 主板 BOM，含六层 PCB | 376.28 | **416.28** | 487.28 |
| 一套物料，含一块无源 IO 小板及一只 5000 mAh 软包 | 430.28 | **491.28** | 597.28 |
| 一套含贴装与基础测试 | 450.28 | **526.28** | 657.28 |

低估和高估只浮动缺少确定报价的预留项，公开标价保持不变。合计从未舍入单价计算。
未计机壳、探头线、运费、进口税费、损耗、一次性工程费用和认证。实际采购需按库存、
最小订货量和含税报价重算。

## 单板成本构成

| 分组 | 计划值 (¥) | 计价范围 |
| --- | ---: | --- |
| [CH32H417QEU6](https://www.lcsc.com/product-image/C49363240.html?whichImg=pcb) | 27.50 | 1 颗 |
| [PGL50H-6IFBG484](https://www.lcsc.com/brand/939-12416.html) | 104.12 | C48982675，60 件档 $15.5404，页面仅显示 20 件，需询交期 |
| [512 MiB DDR3L](https://www.lcsc.com/product-detail/C2940213.html) | 83.91 | 1 颗 K4B4G1646E-BYMA，4 Gbit ×16 接口 |
| 配置与时钟 | 19.16 | 一颗 128 Mbit 配置 Flash、晶振、板 ID 和恢复器件，待核实镜像大小 |
| [16 路前端](v2-io-driver-selection.md) | 30.56 | 16 TX、16 RX、1 扩展器、4 TVS、16 钳位，另留触发、时钟、开漏和联锁 |
| USB-C | 15.93 | 接口、方向切换、ESD、滤波、输入保护 |
| 目标供电与测量 | 8.75 | INA226、分流器、稳压及限流开关 |
| [Wi‑Fi](v2-wifi-power.md) | 20.70 | ESP32-C3-WROOM-02U-N4、FPC 天线与同轴线、支路开关和局部无源件 |
| [充放电管理](https://www.lcsc.com/product-detail/battery-management_ti-bq25622rykr_C6135214.html) | 32.64 | BQ25622、外围、三针座、熔断与防反接 |
| 整板电源树 | 32.00 | 3.3 V 升降压、FPGA/DDR 分轨、电源时序、电感和储能电容 |
| 其他 | 16.00 | 主板侧 BTB、调试口、按键、指示、其余阻容及测试点 |
| 主板 PCB | 25.00 | 六层，尺寸、阻抗、过孔工艺和拼板方式待定 |

**优先询价 FPGA、DDR 和电源树**。若允许降到 [256 MiB DDR3](https://www.lcsc.com/product-detail/C2641277.html)，
按 W632GG6NB-09 单价估算每套节省 **¥36.18**，主板约 **¥380.09**，须复核电压、
引脚和时序。无线和充电支路合计约 **¥53.34**，不含共用电源和软包。另预留无源小板
¥15、带保护和 NTC 的软包与线束 ¥60、两板贴装与基础测试 ¥35。
[软包参考规格](https://asolbattery.com/product/asol-105080-3-7v-5000mah-lithium-polymer/)
仅用于询价，需验证成包后的持续电流。天线促销价格和 FPGA 库存均需复核。

## 更新估算

[逐项 CSV](../v2-bom.csv) 记录用量、币种、阶梯价、预留范围和来源。
美元按 6.70 折算，参考[中国外汇交易中心 2026-12-30 中间价](https://www.chinamoney.com.cn/chinese/ccprnoticecontent/index.html?searchDate=2026-12-30)。
[估算脚本](../../script/v2_bom_estimate.py) 默认计 512 MiB 和 PGL50H。
`--fpga-cny` 可传入实际单片人民币报价，下面的 150 仅演示参数。

```sh
python3 script/v2_bom_estimate.py
python3 script/v2_bom_estimate.py --ddr-mib 256
python3 script/v2_bom_estimate.py --fpga-cny 150 --usd-cny 6.70
```
