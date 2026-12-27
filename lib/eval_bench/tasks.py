"""Fixed task sets: load and validate JSONL task files.

A task is one long conversation followed by a question about something said
in it. The harness under test decides what part of the conversation the model
gets to see; the grader checks the answer.

Schema (one JSON object per line):
  id        unique string
  kind      free-form label used for per-kind breakdowns
  turns     list of {"role": "user"|"assistant", "content": str}
  question  str
  expect    non-empty list of acceptable answers (case-insensitive substring)
  forbid    optional list of answers that make the response wrong even if an
            expected answer is also present (for example a stale value)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class TaskFileError(ValueError):
    """The task file is malformed. Raised instead of skipping bad rows."""


@dataclass(frozen=True)
class Turn:
    role: str
    content: str


@dataclass(frozen=True)
class Task:
    id: str
    kind: str
    turns: tuple[Turn, ...]
    question: str
    expect: tuple[str, ...]
    forbid: tuple[str, ...] = field(default_factory=tuple)


_ROLES = {"user", "assistant"}


def _require(cond: bool, where: str, msg: str) -> None:
    if not cond:
        raise TaskFileError(f"{where}: {msg}")


def parse_task(obj: object, where: str) -> Task:
    _require(isinstance(obj, dict), where, "row is not an object")
    assert isinstance(obj, dict)
    for key in ("id", "kind", "question"):
        _require(isinstance(obj.get(key), str) and obj[key].strip() != "", where, f"'{key}' must be a non-empty string")
    turns = obj.get("turns")
    _require(isinstance(turns, list) and len(turns) > 0, where, "'turns' must be a non-empty list")
    parsed_turns = []
    for i, t in enumerate(turns):
        _require(isinstance(t, dict), where, f"turn {i} is not an object")
        _require(t.get("role") in _ROLES, where, f"turn {i} role must be user or assistant")
        _require(isinstance(t.get("content"), str), where, f"turn {i} content must be a string")
        parsed_turns.append(Turn(t["role"], t["content"]))
    expect = obj.get("expect")
    _require(
        isinstance(expect, list) and len(expect) > 0 and all(isinstance(e, str) and e.strip() for e in expect),
        where,
        "'expect' must be a non-empty list of non-empty strings",
    )
    forbid = obj.get("forbid", [])
    _require(isinstance(forbid, list) and all(isinstance(f, str) and f.strip() for f in forbid), where, "'forbid' must be a list of non-empty strings")
    overlap = {e.lower() for e in expect} & {f.lower() for f in forbid}
    _require(not overlap, where, f"'expect' and 'forbid' overlap: {sorted(overlap)}")
    return Task(
        id=obj["id"],
        kind=obj["kind"],
        turns=tuple(parsed_turns),
        question=obj["question"],
        expect=tuple(expect),
        forbid=tuple(forbid),
    )


def load_tasks(path: str | Path) -> list[Task]:
    p = Path(path)
    if p.is_symlink():
        raise TaskFileError(f"{p}: refusing to read a symlinked task file")
    tasks: list[Task] = []
    seen: set[str] = set()
    with p.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            where = f"{p.name}:{lineno}"
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TaskFileError(f"{where}: invalid JSON ({exc.msg})") from None
            task = parse_task(obj, where)
            _require(task.id not in seen, where, f"duplicate id {task.id!r}")
            seen.add(task.id)
            tasks.append(task)
    if not tasks:
        raise TaskFileError(f"{p}: no tasks")
    return tasks
