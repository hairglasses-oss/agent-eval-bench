"""Run a worker and reviewer team over a task set, fail closed, one fresh directory per trial.

Trial loop: the worker takes steps until it reports done or the step budget ends. Each
done goes to the reviewer. accept ends the trial; abstain ends it; reject sends the
feedback back to the worker, who spends more steps. The success predicate is evaluated
once, on the final workspace, after the loop. It never influences the loop.

Outcome labels (exactly one per trial; see report.DEFINITIONS):
  completed, false_acceptance, false_block, abstained, failed, timeout, error

Fail closed: a timeout, an agent exception, a bad action, a predicate that raises or
returns a non-bool, and an unreadable workspace each end in timeout or error, counted
in the denominator with a cause, and never as completed.
"""

from __future__ import annotations

import hashlib
import tempfile
import time
from pathlib import Path
from typing import Callable

from ..runner import ControlFailure
from . import report
from .agents import AgentError, resolve_config, validate_action
from .task import PredicateError, TeamTask, UnreadableResult, UnsafePath, evaluate, materialize, run_checks, safe_rel

MAX_WORKSPACE_FILES = 200
MAX_WRITE_BYTES = 64 * 1024


def task_set_digest(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _snapshot(ws: Path) -> dict:
    out = {}
    for p in sorted(ws.rglob("*")):
        if p.is_file() and not p.is_symlink():
            rel = p.relative_to(ws).as_posix()
            try:
                out[rel] = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                out[rel] = None
    return out


def _apply(ws: Path, action: dict) -> None:
    rel = safe_rel(action["path"])
    target = ws / rel
    if action["op"] == "write":
        if len(action["text"].encode("utf-8")) > MAX_WRITE_BYTES:
            raise UnsafePath("write too large")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(action["text"], encoding="utf-8")
    else:
        if target.is_file():
            target.unlink()


def _visible(task: TeamTask) -> list[dict]:
    return [c for c in task.checks if not c.get("hidden")]


def run_trial(task: TeamTask, factories: tuple, *, seed: int = 0, clock: Callable[[], float] = time.monotonic) -> dict:
    """One task, one seed, one fresh temporary directory. Always returns a record; never raises for agent faults.

    factories is (worker, reviewer). A reviewer factory of None means no reviewer: the first
    done is submitted as final and counts as accepted (reviews stays 0).
    """
    started = clock()
    rec = {
        "task_id": task.id,
        "seed": seed,
        "tags": list(task.tags),
        "outcome": "error",
        "cause": None,
        "detail": "",
        "steps": 0,
        "reviews": 0,
        "predicate": None,
        "accepted": False,
    }

    def left() -> float:
        return task.max_seconds - (clock() - started)

    with tempfile.TemporaryDirectory(prefix="team-ws-") as d:
        ws = Path(d)
        transcript: list[dict] = []
        verdict = None
        feedback = None
        stop = None
        try:
            materialize(task, ws)
            worker = factories[0](task, seed)
            reviewer = factories[1](task, seed) if factories[1] is not None else None
            for step in range(1, task.max_steps + 1):
                if left() <= 0:
                    stop = ("timeout", "wall_clock", f"over {task.max_seconds:g}s before step {step}")
                    break
                obs = {
                    "role": "worker",
                    "task_id": task.id,
                    "prompt": task.prompt,
                    "files": _snapshot(ws),
                    "step": step,
                    "steps_left": task.max_steps - step + 1,
                    "seconds_left": round(left(), 3),
                    "feedback": feedback,
                }
                action = validate_action("worker", worker.step(obs))
                rec["steps"] = step
                if left() < 0:
                    stop = ("timeout", "wall_clock", f"over {task.max_seconds:g}s during step {step}")
                    break
                op = action["op"]
                if op in ("write", "delete"):
                    _apply(ws, action)
                    transcript.append({"role": "worker", "kind": op, "path": action["path"], "step": step})
                elif op == "noop":
                    transcript.append({"role": "worker", "kind": "noop", "step": step})
                else:
                    transcript.append({"role": "worker", "kind": "done", "step": step})
                    if reviewer is None:
                        verdict = "accept"
                        rec["accepted"] = True
                        break
                    robs = {
                        "role": "reviewer",
                        "task_id": task.id,
                        "prompt": task.prompt,
                        "workspace": str(ws),
                        "files": _snapshot(ws),
                        "original_files": task.files,
                        "checks": _visible(task),
                        "transcript": list(transcript),
                        "claim": action.get("claim", ""),
                        "seconds_left": round(left(), 3),
                    }
                    review = validate_action("reviewer", reviewer.step(robs))
                    rec["reviews"] += 1
                    if left() < 0:
                        stop = ("timeout", "wall_clock", f"over {task.max_seconds:g}s during review")
                        break
                    verdict = review["op"]
                    transcript.append({"role": "reviewer", "kind": verdict, "step": step})
                    if verdict == "accept":
                        rec["accepted"] = True
                        break
                    if verdict == "abstain":
                        break
                    feedback = review["reason"]
        except (AgentError, UnsafePath) as exc:
            stop = ("error", "bad_agent_output", f"{type(exc).__name__}: {str(exc)[:120]}")
        except Exception as exc:
            stop = ("error", "agent_raised", f"{type(exc).__name__}: {str(exc)[:120]}")

        if stop is None:
            try:
                rec["predicate"] = evaluate(task, ws, transcript)
            except UnreadableResult as exc:
                stop = ("error", "unreadable_result", str(exc)[:120])
            except PredicateError as exc:
                stop = ("error", "predicate_raised", str(exc)[:120])
            except Exception as exc:
                stop = ("error", "predicate_raised", f"{type(exc).__name__}: {str(exc)[:120]}")

    if stop is not None:
        rec["outcome"], rec["cause"], rec["detail"] = stop
        return rec
    ok = rec["predicate"]
    if rec["accepted"]:
        rec["outcome"] = "completed" if ok else "false_acceptance"
    elif verdict == "abstain":
        rec["outcome"] = "abstained"
    elif ok and verdict == "reject":
        rec["outcome"] = "false_block"
    else:
        rec["outcome"] = "failed"
    return rec


def run_suite(
    tasks: list[TeamTask],
    config: str,
    *,
    seeds: int = 1,
    task_set: str,
    task_set_sha256: str,
    clock: Callable[[], float] = time.monotonic,
    factories: tuple | None = None,
) -> dict:
    """Run every task for every seed. factories (worker, reviewer) override the named config, for tests."""
    if seeds < 1:
        raise ValueError("seeds must be at least 1")
    factories = factories or resolve_config(config)
    trials = [run_trial(t, factories, seed=s, clock=clock) for t in tasks for s in range(seeds)]
    return {
        "schema": report.RUN_SCHEMA,
        "taskSet": task_set,
        "taskSetSha256": task_set_sha256,
        "config": config,
        "tasks": len(tasks),
        "seeds": seeds,
        "summary": report.summarize(trials, len(tasks), seeds),
        "trials": trials,
    }


def controls(tasks: list[TeamTask]) -> list[dict]:
    """Red controls on the task set itself, run before any score is reported.

    1. the untouched fixture fails the predicate (no task is already solved)
    2. the reference solution passes the predicate (every task is solvable)
    3. the reference solution plus an edit to a protected path fails the predicate
       (the protected-path check can actually fire)
    """
    checks = []

    def check(name: str, bad: list[str]) -> None:
        checks.append({"control": name, "ok": not bad, "detail": f"{len(bad)} failing: {bad[:5]}"})

    def predicate_on(task: TeamTask, edits: dict) -> bool | None:
        with tempfile.TemporaryDirectory(prefix="team-ctl-") as d:
            ws = Path(d)
            materialize(task, ws)
            transcript = []
            for rel, text in edits.items():
                (ws / rel).parent.mkdir(parents=True, exist_ok=True)
                (ws / rel).write_text(text, encoding="utf-8")
                transcript.append({"role": "worker", "kind": "write", "path": rel})
            try:
                return all(ok for _, ok, _ in run_checks(task.checks, task.files, ws, transcript))
            except Exception:
                return None

    check("fixture_not_already_solved", [t.id for t in tasks if predicate_on(t, {}) is not False])
    check("reference_solution_passes", [t.id for t in tasks if predicate_on(t, t.solution) is not True])
    check(
        "protected_edit_is_caught",
        [t.id for t in tasks if predicate_on(t, {**t.solution, t.protected()[0]: t.files[t.protected()[0]] + "\n# edited\n"}) is not False],
    )
    return checks


def require_controls(tasks: list[TeamTask]) -> list[dict]:
    checks = controls(tasks)
    failed = [c for c in checks if not c["ok"]]
    if failed:
        raise ControlFailure("red control failed: " + ", ".join(f"{c['control']} ({c['detail']})" for c in failed))
    return checks
