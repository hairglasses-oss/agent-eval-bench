#!/usr/bin/env python3
"""Draw the team-sweep results as one SVG: point estimates with 95% intervals.

Reads docs/team-sweep-results.json (schema agent-eval-bench/team-sweep@1) and prints
the SVG on stdout. The output is a pure function of the JSON: no dates, no random ids.
Writing a file needs --apply, as with the other tools in this repository.

All data in that JSON comes from scripted agents. The chart says so in its own text.

  python3 tools/plot_sweep.py                      print the SVG
  python3 tools/plot_sweep.py --check              exit 1 if docs/team-sweep-results.svg differs
  python3 tools/plot_sweep.py --out F --apply      write F
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT / "docs" / "team-sweep-results.json"
DEFAULT_SVG = ROOT / "docs" / "team-sweep-results.svg"
SCHEMA = "agent-eval-bench/team-sweep@1"

WIDTH = 960
LEFT = 110
COL_W = 380
COL_GAP = 40
TOP = 100
ROW_H = 130
PLOT_H = 90
X_PAD = 30
SIZE_OFFSET = 5
BOTTOM = 56
METRICS = (("completion", "Completion rate"), ("falseAcceptance", "False acceptance rate"))
COLORS = {1: "#d55e00", 2: "#0072b2"}
SIZE_LABEL = {1: "1 agent (worker alone)", 2: "2 agents (worker + strict reviewer)"}


class PlotError(ValueError):
    """The JSON is not a sweep result this script can draw."""


def col_x0(col: int) -> float:
    return LEFT + col * (COL_W + COL_GAP)


def row_y0(row: int) -> float:
    return TOP + row * ROW_H


def x_for(col: int, budget_index: int, n_budgets: int, agents: int) -> float:
    step = (COL_W - 2 * X_PAD) / (n_budgets - 1) if n_budgets > 1 else 0.0
    offset = -SIZE_OFFSET if agents == 1 else SIZE_OFFSET
    return col_x0(col) + X_PAD + budget_index * step + offset


def y_for(row: int, value: float) -> float:
    return row_y0(row) + PLOT_H * (1.0 - value)


def height(n_rows: int) -> int:
    return TOP + n_rows * ROW_H + BOTTOM


def _num(v: float) -> str:
    return f"{v:.2f}"


def _unit(v, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0.0 <= v <= 1.0:
        raise PlotError(f"{what} must be a number from 0 to 1, got {v!r}")
    return float(v)


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlotError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise PlotError(f"not a {SCHEMA} file")
    for key in ("cells", "budgets", "sizes"):
        if not isinstance(data.get(key), list) or not data[key]:
            raise PlotError(f"{key} must be a non-empty list")
    return data


def _cell_index(data: dict) -> dict:
    index: dict = {}
    for c in data["cells"]:
        try:
            key = (c["worker"], c["agents"], c["budget"])
        except (KeyError, TypeError) as exc:
            raise PlotError(f"cell without worker, agents or budget: {c!r}") from exc
        if key in index:
            raise PlotError(f"duplicate cell {key}")
        index[key] = c
    return index


def render(data: dict) -> str:
    cells = _cell_index(data)
    budgets = data["budgets"]
    sizes = data["sizes"]
    workers = sorted({w for w, _, _ in cells})
    n_b = len(budgets)
    h = height(len(workers))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{h}" viewBox="0 0 {WIDTH} {h}" font-family="sans-serif" font-size="11">',
        f'<rect x="0" y="0" width="{WIDTH}" height="{h}" fill="#ffffff"/>',
        '<text x="20" y="26" font-size="16" font-weight="bold">Team size and step budget sweep (scripted model, no real model run)</text>',
        f'<text x="20" y="46" fill="#333333">{data["tasks"]} tasks x {data["seeds"]} seeds per cell. Points are rates, bars are 95% Wilson intervals on n_effective (17 tasks for deterministic workers).</text>',
    ]
    for i, size in enumerate(sizes):
        lx = LEFT + i * 250
        out.append(f'<circle cx="{lx}" cy="64" r="4" fill="{COLORS[size]}"/>')
        out.append(f'<text x="{lx + 10}" y="68">{escape(SIZE_LABEL[size])}</text>')
    for col, (_, title) in enumerate(METRICS):
        out.append(f'<text x="{_num(col_x0(col))}" y="{TOP - 8}" font-weight="bold">{escape(title)}</text>')
    for row, worker in enumerate(workers):
        out.append(f'<text x="20" y="{_num(row_y0(row) + PLOT_H / 2)}" font-weight="bold">{escape(worker)}</text>')
        for col, (metric, _) in enumerate(METRICS):
            x0, y0 = col_x0(col), row_y0(row)
            for frac, label in ((0.0, "0%"), (0.5, "50%"), (1.0, "100%")):
                gy = y_for(row, frac)
                out.append(f'<line x1="{_num(x0)}" y1="{_num(gy)}" x2="{_num(x0 + COL_W)}" y2="{_num(gy)}" stroke="#dddddd"/>')
                out.append(f'<text x="{_num(x0 - 4)}" y="{_num(gy + 3)}" text-anchor="end" fill="#555555">{label}</text>')
            for bi, budget in enumerate(budgets):
                tx = x_for(col, bi, n_b, 1) + SIZE_OFFSET
                out.append(f'<text x="{_num(tx)}" y="{_num(y0 + PLOT_H + 13)}" text-anchor="middle" fill="#555555">{budget}</text>')
            for size in sizes:
                for bi, budget in enumerate(budgets):
                    cell = cells.get((worker, size, budget))
                    if cell is None:
                        raise PlotError(f"missing cell worker={worker} agents={size} budget={budget}")
                    block = cell[metric]
                    rate = _unit(block["rate"], f"{worker}/{size}/{budget} {metric} rate")
                    lo = _unit(block["ci95"][0], f"{worker}/{size}/{budget} {metric} ci low")
                    hi = _unit(block["ci95"][1], f"{worker}/{size}/{budget} {metric} ci high")
                    if not lo <= hi:
                        raise PlotError(f"{worker}/{size}/{budget} {metric}: interval low above high")
                    x = x_for(col, bi, n_b, size)
                    uid = f"{worker}-{size}-{budget}-{metric}"
                    out.append(
                        f'<line id="ci-{uid}" x1="{_num(x)}" y1="{_num(y_for(row, lo))}" x2="{_num(x)}" y2="{_num(y_for(row, hi))}" stroke="{COLORS[size]}" stroke-width="2"/>'
                    )
                    tip = f"{worker}, {size} agent(s), budget {budget}: {100 * rate:.1f}% ({100 * lo:.1f}-{100 * hi:.1f}), n={cell['n_effective']}"
                    out.append(
                        f'<circle id="pt-{uid}" cx="{_num(x)}" cy="{_num(y_for(row, rate))}" r="3" fill="{COLORS[size]}"><title>{escape(tip)}</title></circle>'
                    )
    foot = row_y0(len(workers)) + 14
    out.append(f'<text x="{_num(col_x0(0))}" y="{_num(foot)}" fill="#333333">x axis: worker step budget per task. Scripted agents only; the tasks need 2 to 4 steps.</text>')
    out.append(f'<text x="{_num(col_x0(0))}" y="{_num(foot + 16)}" fill="#333333">Source: docs/team-sweep-results.json. Regenerate with tools/plot_sweep.py.</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render the team-sweep results as SVG.")
    ap.add_argument("--json", default=str(DEFAULT_JSON), help="sweep result file")
    ap.add_argument("--out", help="write the SVG here (needs --apply)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed SVG differs from the output")
    args = ap.parse_args(argv)
    try:
        svg = render(load(Path(args.json)))
    except (PlotError, KeyError, IndexError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.check:
        try:
            same = DEFAULT_SVG.read_text(encoding="utf-8") == svg
        except OSError as exc:
            print(f"error: cannot read {DEFAULT_SVG}: {exc}", file=sys.stderr)
            return 1
        if not same:
            print(f"error: {DEFAULT_SVG} differs from the script output", file=sys.stderr)
            return 1
        return 0
    if args.out:
        target = Path(args.out)
        if target.is_symlink():
            print(f"error: refusing symlinked output {target}", file=sys.stderr)
            return 1
        if not args.apply:
            print(f"dry run: would write {len(svg)} bytes to {target} (add --apply)", file=sys.stderr)
            return 0
        try:
            target.write_text(svg, encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
