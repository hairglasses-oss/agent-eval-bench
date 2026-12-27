#!/usr/bin/env python3
"""Print one saved run file as readable text, one line per task or trial.

Reads what the bench stores and nothing else. A context run (agent-eval-bench/run@1,
written by `eval-bench run --out F --apply`) stores, per task: kind, outcome, the answer
and the context size. A team run or report (agent-eval-bench/team-run@1 or team-report@1,
written by `team-run --out F --apply`) stores, per trial: outcome, worker steps, reviews,
the predicate result and the cause. The bench does not store a step-by-step transcript,
so none is shown. Read-only.

  python3 tools/show_run.py runs/compact.json
  python3 tools/show_run.py report.json --run liar+rubber --outcome false_acceptance
  python3 tools/show_run.py runs/compact.json --task recent-01
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CONTEXT_SCHEMA = "agent-eval-bench/run@1"
TEAM_RUN_SCHEMA = "agent-eval-bench/team-run@1"
TEAM_REPORT_SCHEMA = "agent-eval-bench/team-report@1"
NOTE = "Per-task records only: the bench stores no step-by-step transcript."


class ShowError(ValueError):
    """The file is not a run this tool can show."""


def load(path: str) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ShowError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ShowError("run file must be a JSON object")
    return data


def _rows(data: dict, key: str) -> list[dict]:
    rows = data.get(key)
    if not isinstance(rows, list):
        raise ShowError(f"{key} must be a list")
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get("outcome"), str):
            raise ShowError(f"every row in {key} needs an outcome string, got {r!r}")
    return rows


def _flat(v) -> str:
    if v is None or v == "":
        return "-"
    return " ".join(str(v).split())


def show_context(run: dict, task: str | None, outcome: str | None) -> list[str]:
    rows = _rows(run, "results")
    for r in rows:
        if not isinstance(r.get("id"), str):
            raise ShowError(f"every result needs an id string, got {r!r}")
    picked = [r for r in rows if (task is None or r["id"] == task) and (outcome is None or r["outcome"] == outcome)]
    out = [f"context run: policy={_flat(run.get('policy'))} model={_flat(run.get('model'))} budget={_flat(run.get('budget'))} task set={_flat(run.get('taskSet'))}"]
    for r in picked:
        out.append(
            f"{r['id']}  kind={_flat(r.get('kind'))}  verdict={r['outcome']}  context_words={_flat(r.get('contextWords'))}  answer={_flat(r.get('answer'))}  error={_flat(r.get('error'))}"
        )
    out.append(f"{len(picked)} of {len(rows)} tasks shown")
    return out


def show_team(run: dict, task: str | None, outcome: str | None) -> list[str]:
    rows = _rows(run, "trials")
    for r in rows:
        if not isinstance(r.get("task_id"), str):
            raise ShowError(f"every trial needs a task_id string, got {r!r}")
    picked = [r for r in rows if (task is None or r["task_id"] == task) and (outcome is None or r["outcome"] == outcome)]
    out = [f"team run: config={_flat(run.get('config'))} task set={_flat(run.get('taskSet'))} seeds={_flat(run.get('seeds'))}"]
    for r in picked:
        out.append(
            f"{r['task_id']}  seed={_flat(r.get('seed'))}  verdict={r['outcome']}  steps={_flat(r.get('steps'))}  reviews={_flat(r.get('reviews'))}"
            f"  predicate={_flat(r.get('predicate'))}  accepted={_flat(r.get('accepted'))}  cause={_flat(r.get('cause'))}  detail={_flat(r.get('detail'))}"
        )
    out.append(f"{len(picked)} of {len(rows)} trials shown")
    return out


def render(data: dict, run: str | None = None, task: str | None = None, outcome: str | None = None) -> str:
    schema = data.get("schema")
    if schema == CONTEXT_SCHEMA:
        if run is not None:
            raise ShowError("--run applies to a team report only")
        lines = show_context(data, task, outcome)
    elif schema == TEAM_RUN_SCHEMA:
        lines = show_team(data, task, outcome)
    elif schema == TEAM_REPORT_SCHEMA:
        runs = data.get("runs")
        if not isinstance(runs, list) or not all(isinstance(r, dict) for r in runs):
            raise ShowError("runs must be a list of objects")
        chosen = [r for r in runs if run is None or r.get("config") == run]
        if not chosen:
            names = [str(r.get("config")) for r in runs]
            raise ShowError(f"no run named {run!r}; the report holds {names}")
        lines = []
        for r in chosen:
            if r.get("schema") != TEAM_RUN_SCHEMA:
                raise ShowError("a run inside the report is not a team-run@1 object")
            lines += show_team(r, task, outcome) + [""]
        lines.pop()
    else:
        raise ShowError(f"unknown schema {schema!r}; expected {CONTEXT_SCHEMA}, {TEAM_RUN_SCHEMA} or {TEAM_REPORT_SCHEMA}")
    return "\n".join(lines + [NOTE]) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Print one saved eval-bench run as readable text.")
    ap.add_argument("file", help="a run or report JSON file written with --out ... --apply")
    ap.add_argument("--run", help="team report only: show only the run with this config name")
    ap.add_argument("--task", help="show only this task id")
    ap.add_argument("--outcome", help="show only this outcome, for example false_acceptance or wrong")
    args = ap.parse_args(argv)
    try:
        text = render(load(args.file), args.run, args.task, args.outcome)
    except ShowError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
