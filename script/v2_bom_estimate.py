#!/usr/bin/env python3
"""Estimate per-unit CNY costs for 100 PicoHarness v2 sets from doc/v2-bom.csv."""

import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

BOM = Path(__file__).resolve().parents[1] / "doc" / "v2-bom.csv"


def positive(value):
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("Expected a number") from exc
    if not number.is_finite() or number <= 0:
        raise argparse.ArgumentTypeError("Expected a positive finite number")
    return number


def estimate(usd_cny, ddr_mib, fpga_cny):
    groups = {}
    with BOM.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            group = row["group"]
            if group.startswith("ddr") and group != f"ddr{ddr_mib}":
                continue
            scale = {"USD": usd_cny, "CNY": 1}[row["currency"]] * int(row["qty"])
            costs = [positive(row[key] or row["unit"]) * scale for key in ("low", "unit", "high")]
            if group == "fpga" and fpga_cny is not None:
                costs = [fpga_cny] * 3
            if not costs[0] <= costs[1] <= costs[2]:
                raise ValueError(f"Invalid range for {row['item']}")
            totals = groups.setdefault(group, [0, 0, 0])
            for i, cost in enumerate(costs):
                totals[i] += cost
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usd-cny", type=positive, default="6.70")
    parser.add_argument("--ddr-mib", type=int, choices=(256, 512), default=512)
    parser.add_argument("--fpga-cny", type=positive, help="replace the PGL50H reference price")
    args = parser.parse_args()
    groups = estimate(args.usd_cny, args.ddr_mib, args.fpga_cny)
    print(f"{args.ddr_mib} MiB / {args.usd_cny} CNY per USD / "
          f"FPGA: {args.fpga_cny or 'PGL50H reference'}")
    print(f"{'CNY per unit':32} {'low':>10} {'plan':>10} {'high':>10}")

    def display(label, costs):
        print(f"{label:32}", *(f"{value:10.2f}" for value in costs))

    for name, costs in groups.items():
        display(name, costs)

    def subtotal(label, names):
        display(label, [sum(groups[name][i] for name in names) for i in range(3)])

    print("-" * 65)
    parts = groups.keys() - {"pcb", "adapter", "pack", "assembly"}
    subtotal("Mainboard parts", parts)
    mainboard = parts | {"pcb"}
    subtotal("Mainboard BOM", mainboard)
    subtotal("Mainboard BOM excluding FPGA", mainboard - {"fpga"})
    subtotal("Set BOM incl. adapter and pack", mainboard | {"adapter", "pack"})
    subtotal("Set with assembly and test", groups)


if __name__ == "__main__":
    main()
