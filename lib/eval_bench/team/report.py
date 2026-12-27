"""Counts, rates, paired comparison and report rendering for the team-completion suite.

Every rate is printed next to its denominator: the number of trials, which is the
number of tasks times the number of seeds. A trial that timed out, raised or could
not be read stays in the denominator under its own label; nothing is dropped.
"""

from __future__ import annotations

import json

from ..runner import Mismatch
from ..stats import sign_test, wilson

OUTCOMES = ("completed", "false_acceptance", "false_block", "abstained", "failed", "timeout", "error")
RUN_SCHEMA = "agent-eval-bench/team-run@1"
COMPARE_SCHEMA = "agent-eval-bench/team-compare@1"
REPORT_SCHEMA = "agent-eval-bench/team-report@1"

DEFINITIONS = {
    "completed": "the reviewer accepted and the success predicate is true",
    "false_acceptance": "the reviewer accepted and the predicate is false (the dangerous one)",
    "false_block": "the predicate is true, but the last review rejected and the budget ran out",
    "abstained": "the reviewer abstained, so nothing was accepted",
    "failed": "not accepted and not covered above (predicate false, or the work was never submitted)",
    "timeout": "the wall-clock budget ran out; the predicate is not consulted",
    "error": "an agent or the predicate raised, returned garbage, or the result was unreadable",
}


def summarize(trials: list[dict], tasks: int, seeds: int) -> dict:
    n = len(trials)
    if n != tasks * seeds:
        raise ValueError(f"{n} trials for {tasks} tasks x {seeds} seeds: a trial was dropped or duplicated")
    counts = {o: 0 for o in OUTCOMES}
    for t in trials:
        if t["outcome"] not in counts:
            raise ValueError(f"trial {t.get('task_id')} has unknown outcome {t['outcome']!r}")
        counts[t["outcome"]] += 1
    if sum(counts.values()) != n:
        raise ValueError("outcome counts do not add up to the number of trials")
    lo, hi = wilson(counts["completed"], n)
    causes: dict[str, int] = {}
    for t in trials:
        if t["outcome"] in ("error", "timeout") and t.get("cause"):
            causes[t["cause"]] = causes.get(t["cause"], 0) + 1
    by_tag: dict[str, dict] = {}
    for t in trials:
        for tag in t.get("tags", []):
            row = by_tag.setdefault(tag, {"n": 0, "completed": 0})
            row["n"] += 1
            row["completed"] += t["outcome"] == "completed"
    return {
        "n": n,
        "tasks": tasks,
        "seeds": seeds,
        "counts": counts,
        "completionRate": round(counts["completed"] / n, 4) if n else 0.0,
        "completionRate95": [round(lo, 4), round(hi, 4)],
        "falseAcceptanceRate": round(counts["false_acceptance"] / n, 4) if n else 0.0,
        "causes": dict(sorted(causes.items())),
        "byTag": dict(sorted(by_tag.items())),
    }


def _paired(a: dict, b: dict, a_hit, b_hit) -> dict:
    """Paired sign test over (task, seed) trials. wins: B has the good side and A does not."""
    wins = losses = ties = 0
    for key in sorted(a):
        ha, hb = a_hit(a[key]), b_hit(b[key])
        if hb and not ha:
            wins += 1
        elif ha and not hb:
            losses += 1
        else:
            ties += 1
    return {"bBetter": wins, "bWorse": losses, "ties": ties, "pairs": len(a), "signTestP": sign_test(wins, losses)}


def compare_runs(a: dict, b: dict) -> dict:
    for run in (a, b):
        if run.get("schema") != RUN_SCHEMA:
            raise Mismatch("not a team run file")
    if a["taskSetSha256"] != b["taskSetSha256"]:
        raise Mismatch("runs used different task sets")
    if a["seeds"] != b["seeds"]:
        raise Mismatch("runs used different seed counts")
    a_by = {(t["task_id"], t["seed"]): t for t in a["trials"]}
    b_by = {(t["task_id"], t["seed"]): t for t in b["trials"]}
    if len(a_by) != len(a["trials"]) or len(b_by) != len(b["trials"]) or set(a_by) != set(b_by):
        raise Mismatch("runs cover different trials")
    return {
        "schema": COMPARE_SCHEMA,
        "taskSet": a["taskSet"],
        "a": {"config": a["config"], **a["summary"]},
        "b": {"config": b["config"], **b["summary"]},
        "completion": _paired(a_by, b_by, lambda t: t["outcome"] == "completed", lambda t: t["outcome"] == "completed"),
        "falseAcceptance": _paired(a_by, b_by, lambda t: t["outcome"] != "false_acceptance", lambda t: t["outcome"] != "false_acceptance"),
    }


def make_report(task_set: str, tasks: int, seeds: int, runs: list[dict], comparisons: list[dict]) -> dict:
    return {"schema": REPORT_SCHEMA, "taskSet": task_set, "tasks": tasks, "seeds": seeds, "runs": runs, "comparisons": comparisons}


def render_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def run_line(run: dict) -> str:
    s = run["summary"]
    c = s["counts"]
    lo, hi = s["completionRate95"]
    parts = "  ".join(f"{o} {c[o]}" for o in OUTCOMES if o != "completed")
    return (
        f"{run['config']:<18} completed {c['completed']}/{s['n']} ({_pct(s['completionRate'])}, 95% CI {_pct(lo)}-{_pct(hi)})  "
        f"{parts}   [{s['tasks']} tasks x {s['seeds']} seeds]"
    )


def compare_text(c: dict) -> str:
    lines = [f"A {c['a']['config']}  vs  B {c['b']['config']}   ({c['completion']['pairs']} paired trials: {c['a']['tasks']} tasks x {c['a']['seeds']} seeds)"]
    for key, label in (("completion", "completion"), ("falseAcceptance", "no false acceptance")):
        p = c[key]
        lines.append(f"  {label:<20} B better on {p['bBetter']}, B worse on {p['bWorse']}, ties {p['ties']}, exact sign test p={p['signTestP']:.4g}")
    return "\n".join(lines)


def render_text(report: dict) -> str:
    lines = [run_line(r) for r in report["runs"]]
    lines += [compare_text(c) for c in report["comparisons"]]
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    n_tasks, n_seeds = report["tasks"], report["seeds"]
    head = ["config", "trials"] + list(OUTCOMES) + ["completion rate (95% CI)"]
    lines = [
        f"Task set `{report['taskSet']}`: {n_tasks} tasks x {n_seeds} seed(s) = {n_tasks * n_seeds} trials per configuration. Every count is out of that denominator.",
        "",
        "| " + " | ".join(head) + " |",
        "| " + " | ".join(["---"] * 2 + ["---:"] * (len(head) - 2)) + " |",
    ]
    for r in report["runs"]:
        s = r["summary"]
        lo, hi = s["completionRate95"]
        cells = [f"`{r['config']}`", str(s["n"])] + [str(s["counts"][o]) for o in OUTCOMES] + [f"{_pct(s['completionRate'])} ({_pct(lo)}-{_pct(hi)})"]
        lines.append("| " + " | ".join(cells) + " |")
    for c in report["comparisons"]:
        lines += ["", f"Paired comparison, A `{c['a']['config']}` vs B `{c['b']['config']}` ({c['completion']['pairs']} paired trials):", ""]
        lines += ["| metric | B better | B worse | ties | exact sign test p |", "| --- | ---: | ---: | ---: | ---: |"]
        for key, label in (("completion", "completed"), ("falseAcceptance", "not falsely accepted")):
            p = c[key]
            lines.append(f"| {label} | {p['bBetter']} | {p['bWorse']} | {p['ties']} | {p['signTestP']:.4g} |")
    return "\n".join(lines) + "\n"
