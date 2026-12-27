"""Sweep the team suite over team size and step budget, and report where more stops paying.

Team size is the number of agents the team model can express: 1 is a worker alone (its
first done is submitted as final, no review), 2 is a worker plus a reviewer. The model
has one worker slot and one reviewer slot, so nothing larger exists here and none is
invented. Budget is the worker step budget per task (each write, delete, noop or done
costs one step), applied as a cap on the task's own max_steps.

Each grid cell runs every task for every seed. Scripted agents only: no model call.
Paired differences between neighbouring cells reuse report._paired (the exact sign
test) and stats.wilson; no other statistical method is added.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import random

from ..stats import wilson
from . import report
from .agents import FlakyWorker, resolve_config
from .runner import run_trial
from .task import TeamTask

SWEEP_SCHEMA = "agent-eval-bench/team-sweep@1"
SIZES = (1, 2)
DEFAULT_BUDGETS = (1, 2, 3, 4, 6, 12)
DEFAULT_WORKERS = ("competent", "flaky", "trespass", "liar")
DEFAULT_REVIEWER = "strict"
NO_DIFFERENCE = "no measured difference"
BOOT_RESAMPLES = 2000
BOOT_SEED = 20261226


class SweepError(ValueError):
    """The sweep grid is malformed or a cell broke an invariant (budget exceeded, trial dropped)."""


def capped(tasks: list[TeamTask], budget: int) -> list[TeamTask]:
    """Every task with its step budget limited to budget (never raised above the task's own)."""
    return [dataclasses.replace(t, max_steps=min(t.max_steps, budget)) for t in tasks]


def _factories(worker: str, reviewer: str, size: int) -> tuple:
    if "command" in (worker, reviewer):
        raise SweepError("team-sweep runs scripted agents only; the command adapter is not allowed")
    if size not in SIZES:
        raise SweepError(f"team size must be one of {list(SIZES)}, got {size!r}")
    wf, rf = resolve_config(f"{worker}+{reviewer}")
    return wf, (rf if size == 2 else None)


def trace_digest(trials: list[dict]) -> str:
    return hashlib.sha256(json.dumps(trials, sort_keys=True).encode("utf-8")).hexdigest()


def effective_trials(trials: list[dict], invariant: bool) -> list[dict]:
    """The trials an interval may count. Seeds of a seed-invariant cell repeat identical trials, so only seed 0 is distinct."""
    return [t for t in trials if t["seed"] == 0] if invariant else trials


def _rate_block(trials: list[dict], seeds: int, hit, invariant: bool) -> dict:
    n = len(trials)
    k = sum(1 for t in trials if hit(t))
    eff = effective_trials(trials, invariant)
    lo, hi = wilson(sum(1 for t in eff if hit(t)), len(eff))
    per_seed = []
    for s in range(seeds):
        sub = [t for t in trials if t["seed"] == s]
        per_seed.append(sum(1 for t in sub if hit(t)) / len(sub))
    return {
        "count": k,
        "rate": round(k / n, 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "seedMin": round(min(per_seed), 4),
        "seedMax": round(max(per_seed), 4),
    }


def _seed_invariant(trials: list[dict]) -> bool:
    seen: dict = {}
    for t in trials:
        key = (t["outcome"], t["steps"], t["reviews"], t["predicate"])
        if seen.setdefault(t["task_id"], key) != key:
            return False
    return True


def run_cell(tasks: list[TeamTask], worker: str, reviewer: str, size: int, budget: int, seeds: int) -> tuple[dict, list[dict]]:
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        raise SweepError(f"budget must be a positive integer, got {budget!r}")
    factories = _factories(worker, reviewer, size)
    trials = [run_trial(t, factories, seed=s) for t in capped(tasks, budget) for s in range(seeds)]
    summary = report.summarize(trials, len(tasks), seeds)
    over = [t["task_id"] for t in trials if t["steps"] > budget]
    if over:
        raise SweepError(f"budget {budget} exceeded by {len(over)} trial(s): {over[:5]}")
    per_seed_steps = [
        sum(t["steps"] for t in trials if t["seed"] == s) / sum(1 for t in trials if t["seed"] == s) for s in range(seeds)
    ]
    invariant = _seed_invariant(trials)
    cell = {
        "worker": worker,
        "reviewer": reviewer if size == 2 else None,
        "agents": size,
        "budget": budget,
        "trials": len(trials),
        "counts": summary["counts"],
        "n_effective": len(effective_trials(trials, invariant)),
        "interval_basis": "distinct tasks" if invariant else "trials",
        "completion": _rate_block(trials, seeds, lambda t: t["outcome"] == "completed", invariant),
        "falseAcceptance": _rate_block(trials, seeds, lambda t: t["outcome"] == "false_acceptance", invariant),
        "abstention": _rate_block(trials, seeds, lambda t: t["outcome"] == "abstained", invariant),
        "stepsSpent": {
            "mean": round(sum(t["steps"] for t in trials) / len(trials), 3),
            "max": max(t["steps"] for t in trials),
            "seedMeanMin": round(min(per_seed_steps), 3),
            "seedMeanMax": round(max(per_seed_steps), 3),
        },
        "seedInvariant": invariant,
        "traceSha256": trace_digest(trials),
    }
    return cell, trials


def _delta(p: dict, sign: int, alpha: float) -> dict:
    """Difference B minus A in points from a paired result. sign +1: the metric is the good side; -1: it is the bad side.

    This sweep own combination of the repo Wilson interval, not a standard published interval:
    the lower limit is the Wilson lower bound of B-only wins minus the Wilson upper bound of
    A-only wins, and the upper limit the reverse. It is wider than a standard paired interval
    by construction. pairs counts distinct pairs (tasks when the seeds repeat identical trials).
    """
    pairs, w, l = p["pairs"], p["bBetter"], p["bWorse"]
    diff = sign * (w - l) / pairs
    wlo, whi = wilson(w, pairs)
    llo, lhi = wilson(l, pairs)
    a, b = wlo - lhi, whi - llo
    lo, hi = (a, b) if sign == 1 else (-b, -a)
    includes_zero = lo <= 0.0 <= hi
    measured = p["signTestP"] < alpha and not includes_zero
    return {
        "bBetter": w,
        "bWorse": l,
        "ties": p["ties"],
        "diffPts": round(100 * diff, 2),
        "ci95Pts": [round(100 * lo, 2), round(100 * hi, 2)],
        "signTestP": p["signTestP"],
        "verdict": (("B higher" if diff > 0 else "B lower") if measured else NO_DIFFERENCE),
    }


def task_bootstrap(a_trials: list[dict], b_trials: list[dict]) -> dict:
    """Percentile bootstrap over tasks (each task resampled with all its seeds), fixed seed.

    The unit is the task, so it states how far the 17 tasks alone move the difference when
    the seeds are coin flips. Differences are B minus A, in points, on the metric itself.
    """

    def per_task(trials, hit):
        tot: dict = {}
        for t in trials:
            row = tot.setdefault(t["task_id"], [0, 0])
            row[0] += bool(hit(t))
            row[1] += 1
        return {k: v[0] / v[1] for k, v in tot.items()}

    out: dict = {"resamples": BOOT_RESAMPLES, "seed": BOOT_SEED, "unit": "tasks, each with all its seeds"}
    for key, hit in (
        ("completion", lambda t: t["outcome"] == "completed"),
        ("falseAcceptance", lambda t: t["outcome"] == "false_acceptance"),
    ):
        ra, rb = per_task(a_trials, hit), per_task(b_trials, hit)
        ids = sorted(ra)
        d = [rb[i] - ra[i] for i in ids]
        n = len(d)
        rng = random.Random(f"{BOOT_SEED}|{key}")
        means = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT_RESAMPLES))
        cut = round(0.025 * BOOT_RESAMPLES)
        out[key] = {"diffPts": round(100 * sum(d) / n, 2), "ci95Pts": [round(100 * means[cut], 2), round(100 * means[-1 - cut], 2)]}
    return out


def _gate_on_bootstrap(delta: dict, boot: dict | None, key: str) -> dict:
    """Where the seeds vary, a measured verdict also needs the task bootstrap interval to exclude zero."""
    if boot is not None and delta["verdict"] != NO_DIFFERENCE:
        lo, hi = boot[key]["ci95Pts"]
        if lo <= 0.0 <= hi:
            delta["verdict"] = NO_DIFFERENCE
            delta["verdictNote"] = "trial pairs alone say measured; the task bootstrap interval includes zero"
    return delta


def step_up(a: dict, b: dict, a_trials: list[dict], b_trials: list[dict], alpha: float) -> dict:
    """B is the next cell up from A. Seed copies of a seed-invariant pair are not extra data: compare seed 0 only."""
    invariant = a["seedInvariant"] and b["seedInvariant"]

    def pick(trials):
        return {(t["task_id"], t["seed"]): t for t in trials if not invariant or t["seed"] == 0}

    ta, tb = pick(a_trials), pick(b_trials)
    comp = report._paired(ta, tb, lambda t: t["outcome"] == "completed", lambda t: t["outcome"] == "completed")
    fa = report._paired(ta, tb, lambda t: t["outcome"] != "false_acceptance", lambda t: t["outcome"] != "false_acceptance")
    axis = "budget" if a["agents"] == b["agents"] else "size"
    boot = None if invariant else task_bootstrap(a_trials, b_trials)
    return {
        "n_effective": comp["pairs"],
        "interval_basis": "distinct tasks" if invariant else "trials",
        "taskBootstrap": boot,
        "worker": a["worker"],
        "axis": axis,
        "from": {"agents": a["agents"], "budget": a["budget"]},
        "to": {"agents": b["agents"], "budget": b["budget"]},
        "unit": "task" if invariant else "task x seed",
        "pairs": comp["pairs"],
        "completion": _gate_on_bootstrap(_delta(comp, 1, alpha), boot, "completion"),
        "falseAcceptance": _gate_on_bootstrap(_delta(fa, -1, alpha), boot, "falseAcceptance"),
    }


def run_sweep(
    tasks: list[TeamTask],
    *,
    workers=DEFAULT_WORKERS,
    reviewer: str = DEFAULT_REVIEWER,
    sizes=SIZES,
    budgets=DEFAULT_BUDGETS,
    seeds: int = 1,
    alpha: float = 0.05,
    task_set: str,
    task_set_sha256: str,
) -> dict:
    if seeds < 1:
        raise SweepError("seeds must be at least 1")
    workers, sizes, budgets = list(dict.fromkeys(workers)), sorted(set(sizes)), sorted(set(budgets))
    if not workers or not sizes or not budgets:
        raise SweepError("the grid needs at least one worker, one size and one budget")
    cells: list[dict] = []
    held: dict = {}
    for w in workers:
        for size in sizes:
            for b in budgets:
                cell, trials = run_cell(tasks, w, reviewer, size, b, seeds)
                cells.append(cell)
                held[(w, size, b)] = (cell, trials)
    ups: list[dict] = []
    for w in workers:
        for size in sizes:
            for lo, hi in zip(budgets, budgets[1:]):
                (ca, ta), (cb, tb) = held[(w, size, lo)], held[(w, size, hi)]
                ups.append(step_up(ca, cb, ta, tb, alpha))
        for b in budgets:
            for lo, hi in zip(sizes, sizes[1:]):
                (ca, ta), (cb, tb) = held[(w, lo, b)], held[(w, hi, b)]
                ups.append(step_up(ca, cb, ta, tb, alpha))
    flaky = None
    if "flaky" in workers:
        draws = [FlakyWorker.lies(t.id, s) for t in tasks for s in range(seeds)]
        flaky = {"pLie": FlakyWorker.P_LIE, "draws": len(draws), "lies": sum(draws)}
    return {
        "flakyDraws": flaky,
        "schema": SWEEP_SCHEMA,
        "taskSet": task_set,
        "taskSetSha256": task_set_sha256,
        "tasks": len(tasks),
        "seeds": seeds,
        "alpha": alpha,
        "reviewer": reviewer,
        "sizes": sizes,
        "budgets": budgets,
        "cells": cells,
        "stepUps": ups,
    }


def render_json(sweep: dict) -> str:
    return json.dumps(sweep, indent=2, sort_keys=True) + "\n"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _cell_rate(b: dict) -> str:
    lo, hi = b["ci95"]
    return f"{_pct(b['rate'])} ({_pct(lo)}-{_pct(hi)}; seeds {_pct(b['seedMin'])}-{_pct(b['seedMax'])})"


def _pts(d: dict) -> str:
    lo, hi = d["ci95Pts"]
    return f"{d['diffPts']:+.1f} ({lo:+.1f} to {hi:+.1f})"


def render_markdown(sweep: dict) -> str:
    n = sweep["tasks"] * sweep["seeds"]
    lines = [
        f"Task set `{sweep['taskSet']}`: {sweep['tasks']} tasks x {sweep['seeds']} seed(s) = {n} trials per cell. Agents: 1 = worker alone, 2 = worker + `{sweep['reviewer']}` reviewer. Budget = worker steps per task.",
        "",
        "| worker | agents | budget | n for intervals | completion (95% CI; seed range) | false acceptance | abstention | steps spent mean (max) |",
        "| --- | ---: | ---: | --- | --- | --- | --- | --- |",
    ]
    for c in sweep["cells"]:
        s = c["stepsSpent"]
        lines.append(
            f"| `{c['worker']}` | {c['agents']} | {c['budget']} | {c['n_effective']} {c['interval_basis']} | {_cell_rate(c['completion'])} | {_cell_rate(c['falseAcceptance'])} | "
            f"{_cell_rate(c['abstention'])} | {s['mean']:.2f} ({s['max']}) |"
        )
    lines += [
        "",
        f"Step-ups: B is the next cell up from A, along budget or from 1 to 2 agents. Differences are B minus A in percentage points, with a 95% interval; a cell is marked `{NO_DIFFERENCE}` when the exact sign test p is at least {sweep['alpha']:g}, or the interval includes zero, or (where the seeds vary) the task bootstrap interval includes zero. Basis `distinct tasks` means the seeds repeated identical trials and only seed 0 is compared (and the per-cell intervals count tasks, not trials). The task bootstrap column resamples the tasks, each with all its seeds ({BOOT_RESAMPLES} resamples, seed {BOOT_SEED}), for the rows whose seeds vary.",
        "",
        "| worker | axis | A (agents/budget) | B (agents/budget) | n pairs (basis) | completion diff pts | false acceptance diff pts | completion | false acceptance | task bootstrap pts (completion; false acceptance) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for u in sweep["stepUps"]:
        fa, co = u["falseAcceptance"], u["completion"]
        tb = u.get("taskBootstrap")
        boot = "-" if not tb else "; ".join(f"{tb[k]['diffPts']:+.1f} ({tb[k]['ci95Pts'][0]:+.1f} to {tb[k]['ci95Pts'][1]:+.1f})" for k in ("completion", "falseAcceptance"))
        lines.append(
            f"| `{u['worker']}` | {u['axis']} | {u['from']['agents']}/{u['from']['budget']} | {u['to']['agents']}/{u['to']['budget']} | {u['n_effective']} {u['interval_basis']} | "
            f"{_pts(co)} | {_pts(fa)} | {co['verdict']} | {fa['verdict']} | {boot} |"
        )
    fl = sweep.get("flakyDraws")
    if fl:
        lines += ["", f"The `flaky` worker lies with probability {fl['pLie']:g} per (task, seed) draw (set in agents.py); observed: {fl['lies']} lies in {fl['draws']} draws."]
    return "\n".join(lines) + "\n"


def render_text(sweep: dict) -> str:
    lines = []
    for c in sweep["cells"]:
        s = c["stepsSpent"]
        lines.append(
            f"{c['worker']:<9} agents={c['agents']} budget={c['budget']:<3} completion {_pct(c['completion']['rate'])}  "
            f"false-acc {_pct(c['falseAcceptance']['rate'])}  abstain {_pct(c['abstention']['rate'])}  steps {s['mean']:.2f} (max {s['max']})"
        )
    return "\n".join(lines)
