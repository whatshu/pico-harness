#!/usr/bin/env python3
"""Parameterized FPGA/MCU resource estimate for PicoHarness v2.0.

This is a planning model, not a synthesis result. It produces a reproducible
Markdown/CSV report so the assumptions can be revised when the RTL and the
Gowin resource report are available.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Params:
    # PHEE
    rules: int = 64
    condition_ops: int = 16
    actions_per_rule: int = 8
    parallel_rules: int = 16
    states: int = 16
    counters: int = 8
    timers: int = 8
    event_sources: int = 32
    outputs: int = 16

    # Capture / DDR
    capture_channels: int = 16
    capture_width_bits: int = 16
    capture_fifo_kib: int = 64
    capture_rate_msps: int = 100
    hard_ddr: bool = False

    # Codec / link
    codec_protocols: int = 4
    uhsif_width: int = 32
    uhsif_mhz: int = 125

    # Board I/O groups (approximate)
    io_uhsif: int = 37
    io_ddr: int = 46
    # 16 external data ports x 2 FPGA pins (split TX/RX) + 4 trigger/clock.
    # TX-enable lines are on an external GPIO expander, not FPGA pins.
    io_target: int = 36
    io_config: int = 12
    io_irq: int = 1
    io_frontend: int = 0

    # Design margin
    margin: float = 0.30

    def validate(self) -> None:
        if self.rules <= 0 or self.parallel_rules <= 0:
            raise ValueError("rules and parallel_rules must be positive")
        if self.parallel_rules > self.rules:
            raise ValueError("parallel_rules cannot exceed rules")
        if self.condition_ops <= 0 or self.actions_per_rule <= 0:
            raise ValueError("condition/action counts must be positive")
        if self.capture_channels <= 0 or self.capture_width_bits <= 0:
            raise ValueError("capture dimensions must be positive")
        if self.capture_fifo_kib <= 0:
            raise ValueError("capture_fifo_kib must be positive")
        if self.uhsif_width not in (8, 16, 32):
            raise ValueError("uhsif_width must be 8, 16, or 32")
        if not 0.0 <= self.margin < 1.0:
            raise ValueError("margin must be in [0, 1)")


@dataclass(frozen=True)
class Block:
    name: str
    lut: int
    bram_kib: float
    dsp: int
    note: str = ""


@dataclass(frozen=True)
class Device:
    name: str
    lut: int
    bram_kib: float
    dsp: int
    io: int | None = None
    serdes: int | None = None


DEVICES = (
    Device("Gowin GW5AT-60 (PG484A)", 59_904, 2_124 / 8, 118, io=297, serdes=4),
    Device("Gowin GW5AT-60 (UG225)", 59_904, 2_124 / 8, 118, io=113, serdes=4),
    Device("Gowin GW5A-25", 23_040, 1_008 / 8, 28, io=None),
    Device("Lattice ECP5-45", 44_000, 1_944 / 8, 72, io=285),
    Device("Lattice ECP5-85 (BG381)", 84_000, 3_744 / 8, 156, io=205),
    Device("AMD Artix-7 35T", 33_000, 1_800 / 8, 90, io=210),
    Device("AMD Artix-7 50T", 52_160, 2_700 / 8, 120, io=None),
)


def estimate_phee(p: Params) -> Block:
    per_rule = 40 + 8 * p.condition_ops + 12 * p.actions_per_rule
    active = min(p.rules, p.parallel_rules)
    lut = (
        active * per_rule
        + p.rules * 8
        + p.states * 16
        + p.counters * 32
        + p.timers * 32
        + p.event_sources * 4
        + p.outputs * 8
    )
    return Block(
        "PHEE rules/FSM",
        lut,
        16,
        2,
        f"{active}/{p.rules} rules in parallel, {p.condition_ops} ops/rule",
    )


def estimate_capture(p: Params) -> Block:
    lut = 1_000 + p.capture_channels * 50 + p.capture_width_bits * 4
    return Block(
        "Capture + trigger",
        lut,
        p.capture_fifo_kib,
        0,
        f"{p.capture_channels} ch x {p.capture_rate_msps} MS/s, {p.capture_fifo_kib} KiB FIFO",
    )


def estimate_ddr(p: Params) -> Block:
    if p.hard_ddr:
        return Block("DDR3 controller (hard)", 0, 0, 0, "hard controller assumed")
    return Block("DDR3 controller (soft)", 4_000, 24, 0, "soft controller; hard IP would save LUT/BRAM")


def estimate_codec(p: Params) -> Block:
    return Block(
        "Protocol codec",
        600 * p.codec_protocols,
        4 * p.codec_protocols,
        0,
        f"{p.codec_protocols} protocols",
    )


def estimate_uhsif(p: Params) -> Block:
    return Block(
        "UHSIF / MCU link",
        1_200 + p.uhsif_width * 10,
        16,
        0,
        f"{p.uhsif_width}-bit, {p.uhsif_mhz} MHz",
    )


def estimate_glue(_: Params) -> Block:
    return Block("Glue, clock, reset, config", 2_000, 8, 0, "")


def estimate(p: Params) -> list[Block]:
    p.validate()
    return [
        estimate_phee(p),
        estimate_capture(p),
        estimate_ddr(p),
        estimate_codec(p),
        estimate_uhsif(p),
        estimate_glue(p),
    ]


def totals(blocks: Iterable[Block]) -> Block:
    blocks = list(blocks)
    return Block(
        "Total (raw)",
        sum(b.lut for b in blocks),
        sum(b.bram_kib for b in blocks),
        sum(b.dsp for b in blocks),
    )


def with_margin(total: Block, margin: float) -> Block:
    return Block(
        "Total (+margin)",
        round(total.lut * (1 + margin)),
        round(total.bram_kib * (1 + margin), 1),
        round(total.dsp * (1 + margin), 1),
    )


def io_total(p: Params) -> int:
    return p.io_uhsif + p.io_ddr + p.io_target + p.io_config + p.io_irq + p.io_frontend


def utilization(total: Block, device: Device, io: int | None = None) -> dict[str, float | None]:
    return {
        "lut_pct": 100.0 * total.lut / device.lut,
        "bram_pct": 100.0 * total.bram_kib / device.bram_kib,
        "dsp_pct": 100.0 * total.dsp / device.dsp,
        "io_pct": None if device.io is None or io is None else 100.0 * io / device.io,
    }


def scenario(p: Params, **changes) -> Params:
    data = asdict(p)
    data.update(changes)
    return Params(**data)


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def render_markdown(p: Params) -> str:
    blocks = estimate(p)
    raw = totals(blocks)
    marg = with_margin(raw, p.margin)
    io = io_total(p)
    io_margin = round(io * (1 + p.margin))

    out: list[str] = []
    out.append("# PicoHarness v2.0 resource estimate")
    out.append("")
    out.append(
        "Planning model output. This is not a synthesis result; replace it with the "
        "Gowin place-and-route report when RTL exists."
    )
    out.append("")
    out.append("## Assumptions")
    out.append("")
    out.append(
        md_table(
            ["Parameter", "Value"],
            [
                ["PHEE rules / parallel", f"{p.rules} / {p.parallel_rules}"],
                ["PHEE condition ops / actions", f"{p.condition_ops} / {p.actions_per_rule}"],
                ["PHEE states / counters / timers / outputs", f"{p.states} / {p.counters} / {p.timers} / {p.outputs}"],
                ["Capture channels / width / rate", f"{p.capture_channels} / {p.capture_width_bits} bit / {p.capture_rate_msps} MS/s"],
                ["Capture FIFO", f"{p.capture_fifo_kib} KiB"],
                ["DDR controller", "hard" if p.hard_ddr else "soft"],
                ["Codec protocols", str(p.codec_protocols)],
                ["UHSIF", f"{p.uhsif_width}-bit @ {p.uhsif_mhz} MHz"],
                ["Front-end FPGA DIR/OE (TX_EN on GPIO expander)", str(p.io_frontend)],
                ["Design margin", f"{p.margin:.0%}"],
            ],
        )
    )
    out.append("")
    out.append("## Block estimate")
    out.append("")
    out.append(
        md_table(
            ["Block", "LUT", "BRAM (KiB)", "DSP", "Note"],
            [
                [b.name, f"{b.lut:,}", f"{b.bram_kib:g}", f"{b.dsp:g}", b.note]
                for b in blocks
            ]
            + [[raw.name, f"{raw.lut:,}", f"{raw.bram_kib:g}", f"{raw.dsp:g}", ""]]
            + [[marg.name, f"{marg.lut:,}", f"{marg.bram_kib:g}", f"{marg.dsp:g}", f"+{p.margin:.0%}"],],
        )
    )
    out.append("")
    out.append("## GW5AT-60 utilization")
    out.append("")
    dev = DEVICES[0]
    util = utilization(marg, dev, io)
    out.append(
        md_table(
            ["Resource", "Used (+margin)", "Device", "Utilization"],
            [
                ["LUT4", f"{marg.lut:,}", f"{dev.lut:,}", f"{util['lut_pct']:.1f}%"],
                ["BSRAM", f"{marg.bram_kib:g} KiB ({marg.bram_kib * 8 / 1024:.2f} Mb)", f"{dev.bram_kib:g} KiB ({dev.bram_kib * 8 / 1024:.2f} Mb)", f"{util['bram_pct']:.1f}%"],
                ["DSP", f"{marg.dsp:g}", f"{dev.dsp}", f"{util['dsp_pct']:.1f}%"],
                ["I/O", f"{io_margin}", f"{dev.io}", f"{100.0 * io_margin / dev.io:.1f}%"],
            ],
        )
    )
    out.append("")
    out.append("## Sensitivity")
    out.append("")
    rows = []
    for parallel in (8, 16, 64):
        s = scenario(p, parallel_rules=parallel)
        t = totals(estimate(s))
        m = with_margin(t, s.margin)
        rows.append([f"PHEE parallel rules = {parallel}", f"{m.lut:,}", f"{m.bram_kib:g}", f"{utilization(m, dev)['lut_pct']:.1f}%"])
    for fifo in (32, 64, 128):
        s = scenario(p, capture_fifo_kib=fifo)
        t = totals(estimate(s))
        m = with_margin(t, s.margin)
        rows.append([f"Capture FIFO = {fifo} KiB", f"{m.lut:,}", f"{m.bram_kib:g}", f"{utilization(m, dev)['bram_pct']:.1f}% BRAM"])
    for hard in (False, True):
        s = scenario(p, hard_ddr=hard)
        t = totals(estimate(s))
        m = with_margin(t, s.margin)
        rows.append([f"DDR controller = {'hard' if hard else 'soft'}", f"{m.lut:,}", f"{m.bram_kib:g}", f"{utilization(m, dev)['lut_pct']:.1f}% LUT"])
    out.append(md_table(["Scenario", "LUT (+margin)", "BRAM KiB (+margin)", "GW5AT-60 impact"], rows))
    out.append("")
    out.append("## Device comparison")
    out.append("")
    rows = []
    for d in DEVICES:
        u = utilization(marg, d, io_margin)
        rows.append([
            d.name,
            f"{u['lut_pct']:.1f}%",
            f"{u['bram_pct']:.1f}%",
            f"{u['dsp_pct']:.1f}%",
            "n/a" if u["io_pct"] is None else f"{u['io_pct']:.1f}%",
        ])
    out.append(md_table(["Device", "LUT", "BRAM", "DSP", "I/O"], rows))
    out.append("")
    out.append("## Interpretation")
    out.append("")
    out.append(
        "- The default model is a 64-rule PHEE, 16-channel 100 MS/s capture, 64 KiB "
        "capture FIFO, soft DDR3 controller, and 32-bit UHSIF."
    )
    out.append(
        "- GW5AT-60 has ample LUT/DSP/I/O headroom; BSRAM is the resource to watch. "
        "A 128 KiB capture FIFO pushes the 30% margin budget over the device BSRAM, "
        "so use DDR3 for deep capture and keep the on-chip FIFO at 64 KiB or less."
    )
    out.append(
        "- Parallelizing all 64 PHEE rules raises LUT use substantially; a "
        "time-multiplexed 8–16-rule engine is the cost-effective default."
    )
    out.append(
        "- A hard DDR controller would save ~4K LUT and ~24 KiB BSRAM; confirm what "
        "the GW5AT-60 DDR3 IP actually provides."
    )
    out.append(
        "- Package I/O matters: UG225 has 113 user I/O, so the full 32-bit UHSIF + "
        "DDR3 x16 + 16 split-TX/RX target-channel budget (132 raw) does not fit. "
        "PG484A (297 I/O) is required for the full baseline; UG225 can fit 16-bit "
        "UHSIF + 8 split-TX/RX target ports (100 raw), but not 16-bit UHSIF + 16 "
        "ports (116 raw) or the full 132-raw baseline."
    )
    return "\n".join(out) + "\n"


def write_csv(p: Params, path: Path) -> None:
    blocks = estimate(p)
    raw = totals(blocks)
    marg = with_margin(raw, p.margin)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["block", "lut", "bram_kib", "dsp", "note"])
        for b in blocks + [raw, marg]:
            writer.writerow([b.name, b.lut, b.bram_kib, b.dsp, b.note])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", type=Path, help="write Markdown report")
    parser.add_argument("--csv", type=Path, help="write CSV block table")
    parser.add_argument("--json", action="store_true", help="print parameters/results as JSON")
    parser.add_argument("--rules", type=int, default=Params.rules)
    parser.add_argument("--parallel-rules", type=int, default=Params.parallel_rules)
    parser.add_argument("--capture-fifo-kib", type=int, default=Params.capture_fifo_kib)
    parser.add_argument("--capture-channels", type=int, default=Params.capture_channels)
    parser.add_argument("--hard-ddr", action="store_true")
    args = parser.parse_args()

    p = Params(
        rules=args.rules,
        parallel_rules=args.parallel_rules,
        capture_fifo_kib=args.capture_fifo_kib,
        capture_channels=args.capture_channels,
        hard_ddr=args.hard_ddr,
    )
    p.validate()

    if args.json:
        blocks = estimate(p)
        raw = totals(blocks)
        marg = with_margin(raw, p.margin)
        print(json.dumps(
            {
                "params": asdict(p),
                "blocks": [asdict(b) for b in blocks],
                "raw": asdict(raw),
                "margin": asdict(marg),
                "io": io_total(p),
                "gw5at60": utilization(marg, DEVICES[0], io_total(p)),
            },
            indent=2,
        ))
    if args.markdown:
        args.markdown.write_text(render_markdown(p), encoding="utf-8")
    if args.csv:
        write_csv(p, args.csv)
    if not (args.markdown or args.csv or args.json):
        print(render_markdown(p), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
