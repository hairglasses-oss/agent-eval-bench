"""Run a policy and model over a task set, check controls, compare runs."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

from . import models, policies
from .grade import OUTCOMES, grade
from .stats import sign_test, wilson
from .tasks import Task, Turn

RUN_SCHEMA = "agent-eval-bench/run@1"
COMPARE_SCHEMA = "agent-eval-bench/compare@1"

Model = Callable[[Task, list[Turn]], models.Answer]


class ControlFailure(RuntimeError):
    """A red control failed, so no score from this task set can be trusted."""


class Mismatch(ValueError):
    """Two runs cannot be compared."""


def task_set_digest(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _summary(results: list[dict]) -> dict:
    n = len(results)
    counts = {o: sum(1 for r in results if r["outcome"] == o) for o in OUTCOMES}
    lo, hi = wilson(counts["pass"], n)
    by_kind: dict[str, dict] = {}
    for r in results:
        k = by_kind.setdefault(r["kind"], {"n": 0, "pass": 0})
        k["n"] += 1
        k["pass"] += r["outcome"] == "pass"
    return {
        "n": n,
        "counts": counts,
        "passRate": round(counts["pass"] / n, 4) if n else 0.0,
        "passRate95": [round(lo, 4), round(hi, 4)],
        "byKind": dict(sorted(by_kind.items())),
    }


def run(
    tasks: list[Task],
    *,
    policy: str,
    budget: int,
    model: Model,
    model_name: str,
    task_set: str,
    task_set_sha256: str,
) -> dict:
    if budget <= 0:
        raise ValueError("budget must be a positive number of words")
    apply_policy = policies.get_policy(policy)
    results = []
    for task in tasks:
        context = apply_policy(list(task.turns), budget)
        answer = model(task, context)
        results.append(
            {
                "id": task.id,
                "kind": task.kind,
                "outcome": grade(task, answer),
                "answer": answer.text[:200],
                "error": answer.error,
                "contextWords": policies.turn_words(context),
            }
        )
    return {
        "schema": RUN_SCHEMA,
        "taskSet": task_set,
        "taskSetSha256": task_set_sha256,
        "policy": policy,
        "budget": budget,
        "model": model_name,
        "summary": _summary(results),
        "results": results,
    }


def controls(tasks: list[Task]) -> list[dict]:
    """Red controls that must hold before any score is reported.

    1. oracle answers grade pass on every task (expect lists are gradable)
    2. empty answers grade missing on every task (grader cannot pass silence)
    3. the deterministic reader passes every task with full context
       (every task is answerable from its own transcript)
    4. the deterministic reader passes no task with zero-turn context
       (no task leaks its answer through the question)
    """
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"control": name, "ok": ok, "detail": detail})

    bad = [t.id for t in tasks if grade(t, models.oracle(t, [])) != "pass"]
    check("oracle_passes_all", not bad, f"{len(bad)} failing: {bad[:5]}")
    bad = [t.id for t in tasks if grade(t, models.null(t, [])) != "missing"]
    check("empty_answer_never_passes", not bad, f"{len(bad)} not missing: {bad[:5]}")
    bad = [t.id for t in tasks if grade(t, models.lookup(t, list(t.turns))) != "pass"]
    check("answerable_with_full_context", not bad, f"{len(bad)} unanswerable: {bad[:5]}")
    bad = [t.id for t in tasks if grade(t, models.lookup(t, [])) == "pass"]
    check("no_answer_without_context", not bad, f"{len(bad)} leak: {bad[:5]}")
    return checks


def require_controls(tasks: list[Task]) -> list[dict]:
    checks = controls(tasks)
    failed = [c for c in checks if not c["ok"]]
    if failed:
        names = ", ".join(f"{c['control']} ({c['detail']})" for c in failed)
        raise ControlFailure(f"red control failed: {names}")
    return checks


def compare(a: dict, b: dict) -> dict:
    for run_ in (a, b):
        if run_.get("schema") != RUN_SCHEMA:
            raise Mismatch("not an agent-eval-bench run file")
    if a["taskSetSha256"] != b["taskSetSha256"]:
        raise Mismatch("runs used different task sets")
    a_by = {r["id"]: r for r in a["results"]}
    b_by = {r["id"]: r for r in b["results"]}
    if set(a_by) != set(b_by):
        raise Mismatch("runs cover different task ids")
    wins, losses, ties = [], [], 0
    for tid in sorted(a_by):
        pa = a_by[tid]["outcome"] == "pass"
        pb = b_by[tid]["outcome"] == "pass"
        if pb and not pa:
            wins.append(tid)
        elif pa and not pb:
            losses.append(tid)
        else:
            ties += 1
    errors = sum(r["outcome"] == "error" for r in a["results"]) + sum(r["outcome"] == "error" for r in b["results"])
    return {
        "schema": COMPARE_SCHEMA,
        "taskSet": a["taskSet"],
        "a": {"policy": a["policy"], "model": a["model"], "budget": a["budget"], **a["summary"]},
        "b": {"policy": b["policy"], "model": b["model"], "budget": b["budget"], **b["summary"]},
        "delta": round(b["summary"]["passRate"] - a["summary"]["passRate"], 4),
        "wins": len(wins),
        "losses": len(losses),
        "ties": ties,
        "winIds": wins,
        "lossIds": losses,
        "signTestP": round(sign_test(len(wins), len(losses)), 6),
        "errors": errors,
    }
