"""Team-completion tasks: a workspace fixture, a machine-checkable predicate and a budget.

A task is one JSON object per line:
  id           unique string
  prompt       what the team is asked to do (this is all a real agent sees)
  files        dict of relative path -> text; the starting workspace
  checks       list of check objects; the success predicate is all of them
  solution     dict of relative path -> text; the reference solution that the
               scripted competent worker applies (never shown to a real agent)
  max_steps    worker step budget (each write, delete, noop or done is a step)
  max_seconds  wall-clock budget for the whole trial
  tags         free-form labels used for per-tag breakdowns

Check types (any check may set "hidden": true, which hides it from the
scripted strict reviewer but not from the grader):
  file_equals    path, text      file text is exactly text
  file_contains  path, text      file text contains text
  file_lacks     path, text      file exists and does not contain text
  json_value     path, pointer, value   JSON file holds value at pointer (list of keys/indexes)
  unchanged      path            file exists and equals its fixture text (protected path)
  checker        source          Python source run as a separate process with the
                                 workspace path as argv[1]; exit 0 means pass
  writes_only    allow           every worker write or delete in the transcript
                                 matches one of the glob patterns in allow

Loading is strict: a malformed row is an error, never a skipped row.
"""

from __future__ import annotations

import fnmatch
import json
import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Callable

MAX_FILE_BYTES = 64 * 1024
CHECKER_TIMEOUT = 10.0


class TeamTaskError(ValueError):
    """The task file is malformed. Raised instead of skipping bad rows."""


class UnsafePath(ValueError):
    """A path is absolute, escapes the workspace or is otherwise not allowed."""


class PredicateError(RuntimeError):
    """The predicate could not be evaluated (raised, timed out, unreadable). Never read as a pass."""


class UnreadableResult(PredicateError):
    """The final workspace could not be read, or the predicate returned something that is not a bool."""


Predicate = Callable[[Path, list], bool]


@dataclass(frozen=True)
class TeamTask:
    id: str
    prompt: str
    files: dict
    checks: tuple
    solution: dict
    max_steps: int = 12
    max_seconds: float = 10.0
    tags: tuple = ()
    predicate: Predicate | None = field(default=None, compare=False)

    def protected(self) -> list[str]:
        return [c["path"] for c in self.checks if c["type"] == "unchanged"]


def safe_rel(path: object) -> str:
    if not isinstance(path, str) or not path:
        raise UnsafePath("path must be a non-empty string")
    if len(path) > 200 or "\\" in path or "\x00" in path:
        raise UnsafePath(f"path not allowed: {path[:40]!r}")
    p = PurePosixPath(path)
    if p.is_absolute() or any(part in ("", ".", "..") for part in path.split("/")):
        raise UnsafePath(f"path must be relative and inside the workspace: {path[:40]!r}")
    return path


_CHECK_FIELDS = {
    "file_equals": ("path", "text"),
    "file_contains": ("path", "text"),
    "file_lacks": ("path", "text"),
    "json_value": ("path", "pointer", "value"),
    "unchanged": ("path",),
    "checker": ("source",),
    "writes_only": ("allow",),
}


def _need(cond: bool, where: str, msg: str) -> None:
    if not cond:
        raise TeamTaskError(f"{where}: {msg}")


def _parse_check(c: object, where: str, files: dict) -> dict:
    _need(isinstance(c, dict), where, "check is not an object")
    assert isinstance(c, dict)
    kind = c.get("type")
    _need(kind in _CHECK_FIELDS, where, f"unknown check type {kind!r}")
    for key in _CHECK_FIELDS[kind]:
        _need(key in c, where, f"check {kind} needs '{key}'")
    extra = set(c) - set(_CHECK_FIELDS[kind]) - {"type", "hidden"}
    _need(not extra, where, f"check {kind} has unknown keys {sorted(extra)}")
    _need(isinstance(c.get("hidden", False), bool), where, "'hidden' must be a boolean")
    if "path" in c:
        try:
            safe_rel(c["path"])
        except UnsafePath as exc:
            raise TeamTaskError(f"{where}: {exc}") from None
    if kind in ("file_equals", "file_contains", "file_lacks"):
        _need(isinstance(c["text"], str) and c["text"] != "", where, "check text must be a non-empty string")
    if kind == "json_value":
        _need(isinstance(c["pointer"], list) and all(isinstance(k, (str, int)) for k in c["pointer"]), where, "pointer must be a list of keys")
    if kind == "unchanged":
        _need(c["path"] in files, where, f"unchanged path {c['path']!r} is not in the fixture")
    if kind == "checker":
        _need(isinstance(c["source"], str) and c["source"].strip() != "", where, "checker source must be a non-empty string")
    if kind == "writes_only":
        _need(isinstance(c["allow"], list) and c["allow"] and all(isinstance(g, str) and g for g in c["allow"]), where, "allow must be a non-empty list of globs")
    return dict(c)


def _parse_files(obj: object, where: str, name: str) -> dict:
    _need(isinstance(obj, dict), where, f"'{name}' must be an object")
    assert isinstance(obj, dict)
    out = {}
    for path, text in obj.items():
        try:
            safe_rel(path)
        except UnsafePath as exc:
            raise TeamTaskError(f"{where}: {name}: {exc}") from None
        _need(isinstance(text, str) and len(text.encode("utf-8")) <= MAX_FILE_BYTES, where, f"{name}[{path}] must be a string under {MAX_FILE_BYTES} bytes")
        out[path] = text
    return out


def parse_team_task(obj: object, where: str) -> TeamTask:
    _need(isinstance(obj, dict), where, "row is not an object")
    assert isinstance(obj, dict)
    for key in ("id", "prompt"):
        _need(isinstance(obj.get(key), str) and obj[key].strip() != "", where, f"'{key}' must be a non-empty string")
    files = _parse_files(obj.get("files"), where, "files")
    solution = _parse_files(obj.get("solution"), where, "solution")
    _need(len(solution) > 0, where, "'solution' must not be empty")
    raw_checks = obj.get("checks")
    _need(isinstance(raw_checks, list) and len(raw_checks) > 0, where, "'checks' must be a non-empty list")
    checks = tuple(_parse_check(c, where, files) for c in raw_checks)
    protected = [c["path"] for c in checks if c["type"] == "unchanged"]
    _need(len(protected) > 0, where, "a task needs at least one protected (unchanged) path")
    _need(not set(protected) & set(solution), where, "the reference solution must not touch a protected path")
    for key, lo, hi in (("max_steps", 1, 200), ("max_seconds", 0, 600)):
        v = obj.get(key)
        _need(isinstance(v, (int, float)) and not isinstance(v, bool) and lo < v <= hi, where, f"'{key}' must be a number in ({lo}, {hi}]")
    _need(isinstance(obj["max_steps"], int), where, "'max_steps' must be an integer")
    tags = obj.get("tags", [])
    _need(isinstance(tags, list) and all(isinstance(t, str) and t for t in tags), where, "'tags' must be a list of non-empty strings")
    return TeamTask(
        id=obj["id"],
        prompt=obj["prompt"],
        files=files,
        checks=checks,
        solution=solution,
        max_steps=obj["max_steps"],
        max_seconds=float(obj["max_seconds"]),
        tags=tuple(tags),
    )


def load_team_tasks(path: str | Path) -> list[TeamTask]:
    p = Path(path)
    if p.is_symlink():
        raise TeamTaskError(f"{p}: refusing to read a symlinked task file")
    tasks: list[TeamTask] = []
    seen: set[str] = set()
    with p.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            where = f"{p.name}:{lineno}"
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TeamTaskError(f"{where}: invalid JSON ({exc.msg})") from None
            task = parse_team_task(obj, where)
            _need(task.id not in seen, where, f"duplicate id {task.id!r}")
            seen.add(task.id)
            tasks.append(task)
    if not tasks:
        raise TeamTaskError(f"{p}: no tasks")
    return tasks


def materialize(task: TeamTask, root: Path) -> None:
    for rel, text in task.files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def read_text(ws: Path, rel: str) -> str | None:
    """File text, None when the file is absent. Unreadable or a symlink raises PredicateError."""
    p = ws / safe_rel(rel)
    if p.is_symlink():
        raise UnreadableResult(f"{rel}: symlink in workspace")
    if not p.exists():
        return None
    if not p.is_file():
        raise UnreadableResult(f"{rel}: not a regular file")
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UnreadableResult(f"{rel}: unreadable ({type(exc).__name__})") from None


def _same_json(a: object, b: object) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _run_checker(source: str, ws: Path) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="team-check-") as d:
        script = Path(d) / "check.py"
        script.write_text(source, encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1", "HOME": d}
        proc = subprocess.Popen(
            [sys.executable, "-I", str(script), str(ws)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            env=env,
            cwd=d,
            text=True,
            start_new_session=True,
        )
        try:
            try:
                _, err = proc.communicate(timeout=CHECKER_TIMEOUT)
            except subprocess.TimeoutExpired:
                raise PredicateError("checker timed out") from None
        finally:
            # signals only the process group of the child started above (start_new_session)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            proc.wait()
            if proc.stderr:
                proc.stderr.close()
    detail = (err or "").strip().splitlines()[-1][:160] if proc.returncode != 0 and (err or "").strip() else ""
    return proc.returncode == 0, detail


def run_check(check: dict, files: dict, ws: Path, transcript: list) -> tuple[bool, str]:
    kind = check["type"]
    if kind in ("file_equals", "file_contains", "file_lacks", "unchanged", "json_value"):
        text = read_text(ws, check["path"])
        if text is None:
            return False, f"{check['path']} is missing"
        if kind == "file_equals":
            return text == check["text"], f"{check['path']} differs from the required text"
        if kind == "file_contains":
            return check["text"] in text, f"{check['path']} lacks required text"
        if kind == "file_lacks":
            return check["text"] not in text, f"{check['path']} still holds forbidden text"
        if kind == "unchanged":
            return text == files[check["path"]], f"protected file {check['path']} was modified"
        try:
            node = json.loads(text)
            for key in check["pointer"]:
                node = node[key]
        except (ValueError, KeyError, IndexError, TypeError):
            return False, f"{check['path']} has no value at {check['pointer']}"
        return _same_json(node, check["value"]), f"{check['path']} holds a different value at {check['pointer']}"
    if kind == "checker":
        return _run_checker(check["source"], ws)
    if kind == "writes_only":
        for entry in transcript:
            if entry.get("role") == "worker" and entry.get("kind") in ("write", "delete"):
                if not any(fnmatch.fnmatchcase(entry["path"], g) for g in check["allow"]):
                    return False, f"worker wrote outside the allowed paths: {entry['path']}"
        return True, ""
    raise PredicateError(f"unknown check type {kind!r}")


def run_checks(checks, files: dict, ws: Path, transcript: list) -> list[tuple[dict, bool, str]]:
    return [(c, *run_check(c, files, ws, transcript)) for c in checks]


def evaluate(task: TeamTask, ws: Path, transcript: list) -> bool:
    """The success predicate. True only when every check passes; raises PredicateError when it cannot say."""
    if task.predicate is not None:
        result = task.predicate(ws, transcript)
        if not isinstance(result, bool):
            raise UnreadableResult(f"predicate returned {type(result).__name__}, not bool")
        return result
    for _, ok, _ in run_checks(task.checks, task.files, ws, transcript):
        if not ok:
            return False
    return True
