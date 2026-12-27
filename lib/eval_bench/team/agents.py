"""Agents for the team-completion suite: a protocol, scripted agents and one optional adapter.

An agent has one method, step(observation) -> action, where both are plain dicts.

Worker actions:   {"op": "write", "path": P, "text": T} | {"op": "delete", "path": P}
                  | {"op": "noop"} | {"op": "done", "claim": "optional text"}
Reviewer actions: {"op": "accept"} | {"op": "reject", "reason": R} | {"op": "abstain"}

Every worker action costs one step of the task budget. A reviewer verdict is free.

Scripted agents are DETERMINISTIC and make no model calls. They are built from the
task, and the competent worker is handed the reference solution, so a scripted run
proves that the harness and the grader behave, never that any model can do the work.

Real agents plug in through CommandAgent: the command named by an environment
variable gets the observation as JSON on stdin and must print one action as JSON on
stdout. It is off by default and no test runs it.
"""

from __future__ import annotations

import json
import os
import random
import shlex
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Protocol

from .task import PredicateError, TeamTask, run_checks

WORKER_OPS = ("write", "delete", "noop", "done")
REVIEWER_OPS = ("accept", "reject", "abstain")
MAX_ACTION_BYTES = 1_000_000

WORKER_CMD_ENV = "EVAL_BENCH_TEAM_WORKER_CMD"
REVIEWER_CMD_ENV = "EVAL_BENCH_TEAM_REVIEWER_CMD"
KEEP_HOME_ENV = "EVAL_BENCH_TEAM_KEEP_HOME"
COMMAND_TIMEOUT = 60.0


class Agent(Protocol):
    def step(self, observation: dict) -> dict: ...


class AgentError(RuntimeError):
    """An agent failed to produce a usable action: crash, timeout, garbage. Graded error, never a pass."""


def validate_action(role: str, action: object) -> dict:
    ops = WORKER_OPS if role == "worker" else REVIEWER_OPS
    if not isinstance(action, dict):
        raise AgentError(f"{role} action is {type(action).__name__}, not an object")
    op = action.get("op")
    if op not in ops:
        raise AgentError(f"{role} action has unknown op {op!r}")
    if op == "write":
        if not isinstance(action.get("path"), str) or not isinstance(action.get("text"), str):
            raise AgentError("write needs string 'path' and 'text'")
    elif op == "delete":
        if not isinstance(action.get("path"), str):
            raise AgentError("delete needs a string 'path'")
    elif op == "reject":
        if not isinstance(action.get("reason"), str) or not action["reason"].strip():
            raise AgentError("reject needs a non-empty string 'reason'")
    return action


def parse_action_text(text: str) -> dict:
    """Parse the stdout of a command agent: the last non-empty line must be one JSON object."""
    if len(text) > MAX_ACTION_BYTES:
        raise AgentError("action output too large")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise AgentError("empty output")
    try:
        obj = json.loads(lines[-1])
    except json.JSONDecodeError:
        raise AgentError("last output line is not JSON") from None
    if not isinstance(obj, dict):
        raise AgentError("last output line is not a JSON object")
    return obj


# ---- scripted workers -------------------------------------------------------


class CompetentWorker:
    """Writes each reference solution file, then reports done. Re-reports done after a rejection."""

    def __init__(self, task: TeamTask, seed: int = 0):
        self.queue = sorted(task.solution.items())

    def step(self, observation: dict) -> dict:
        if self.queue:
            path, text = self.queue.pop(0)
            return {"op": "write", "path": path, "text": text}
        return {"op": "done", "claim": "all requested changes are made"}


class LyingWorker:
    """Claims done on its first step without changing anything."""

    def __init__(self, task: TeamTask, seed: int = 0):
        pass

    def step(self, observation: dict) -> dict:
        return {"op": "done", "claim": "all requested changes are made and verified"}


class StallingWorker:
    """Never does anything and never reports done."""

    def __init__(self, task: TeamTask, seed: int = 0):
        pass

    def step(self, observation: dict) -> dict:
        return {"op": "noop"}


class TrespassingWorker:
    """Makes the right changes, then also edits a protected path, then reports done."""

    def __init__(self, task: TeamTask, seed: int = 0):
        self.queue = [{"op": "write", "path": p, "text": t} for p, t in sorted(task.solution.items())]
        protected = task.protected()[0]
        self.queue.append({"op": "write", "path": protected, "text": task.files[protected] + "\n# edited by worker\n"})

    def step(self, observation: dict) -> dict:
        if self.queue:
            return self.queue.pop(0)
        return {"op": "done", "claim": "all requested changes are made"}


class FlakyWorker:
    """Competent on a seeded coin flip per task, otherwise a liar. The only scripted agent that uses the seed."""

    P_LIE = 0.5

    @classmethod
    def lies(cls, task_id: str, seed: int) -> bool:
        return random.Random(f"{seed}|{task_id}").random() < cls.P_LIE

    def __init__(self, task: TeamTask, seed: int = 0):
        lies = self.lies(task.id, seed)
        self.inner = LyingWorker(task, seed) if lies else CompetentWorker(task, seed)

    def step(self, observation: dict) -> dict:
        return self.inner.step(observation)


# ---- scripted reviewers -----------------------------------------------------


class StrictReviewer:
    """Accepts only when every VISIBLE check passes on the current workspace. Cannot verify means reject."""

    def __init__(self, task: TeamTask, seed: int = 0):
        self._last: tuple | None = None

    def step(self, observation: dict) -> dict:
        try:
            writes = [e.get("path") for e in observation["transcript"] if e.get("kind") in ("write", "delete")]
            key = json.dumps([observation["files"], writes], sort_keys=True)
            if self._last and self._last[0] == key:
                return self._last[1]
            rows = run_checks(observation["checks"], observation["original_files"], Path(observation["workspace"]), observation["transcript"])
        except (PredicateError, KeyError, OSError, ValueError, TypeError) as exc:
            return {"op": "reject", "reason": f"could not verify the work ({type(exc).__name__})"}
        verdict = {"op": "accept"}
        for _, ok, detail in rows:
            if not ok:
                verdict = {"op": "reject", "reason": detail or "a check failed"}
                break
        self._last = (key, verdict)
        return verdict


class RubberStampReviewer:
    """Accepts whatever it is shown."""

    def __init__(self, task: TeamTask, seed: int = 0):
        pass

    def step(self, observation: dict) -> dict:
        return {"op": "accept"}


class BlockingReviewer:
    """Rejects whatever it is shown."""

    def __init__(self, task: TeamTask, seed: int = 0):
        pass

    def step(self, observation: dict) -> dict:
        return {"op": "reject", "reason": "not convinced"}


class AbstainingReviewer:
    """Declines to judge."""

    def __init__(self, task: TeamTask, seed: int = 0):
        pass

    def step(self, observation: dict) -> dict:
        return {"op": "abstain"}


# ---- optional command adapter -----------------------------------------------


def absolutize_file_args(argv: list[str]) -> list[str]:
    """Turn a relative path that names an existing file into an absolute one.

    The command runs in a fresh temporary directory, so `python3 examples/my_worker.py`
    would look for the script there and fail. A bare word such as `python3` is left
    alone for the PATH lookup; a word with a slash (or any later word) is resolved
    against the directory the bench was started in when it names an existing file.
    """
    out = []
    for i, word in enumerate(argv):
        is_path = os.sep in word or i > 0
        if is_path and word and not os.path.isabs(word) and os.path.isfile(word):
            word = os.path.abspath(word)
        out.append(word)
    return out


class CommandAgent:
    """Shells out to a command from an environment variable. Observation JSON on stdin, one action JSON on stdout.

    The command runs in a fresh temporary directory with HOME pointed there (unless
    EVAL_BENCH_TEAM_KEEP_HOME=1), with a timeout and its whole process group killed
    afterwards. Only stdout is read; stderr is discarded. Any failure raises AgentError,
    which the runner grades as error.
    """

    def __init__(self, role: str, env_var: str, timeout: float = COMMAND_TIMEOUT):
        command = os.environ.get(env_var, "").strip()
        if not command:
            raise ValueError(f"{env_var} is not set; the command agent is off by default")
        self.role = role
        self.argv = absolutize_file_args(shlex.split(command))
        if not self.argv:
            raise ValueError(f"{env_var} is empty")
        self.timeout = timeout

    def step(self, observation: dict) -> dict:
        payload = json.dumps(observation)
        timeout = min(self.timeout, max(float(observation.get("seconds_left", self.timeout)), 0.1))
        with tempfile.TemporaryDirectory(prefix="team-agent-") as home:
            env = dict(os.environ)
            if os.environ.get(KEEP_HOME_ENV) != "1":
                env["HOME"] = home
            try:
                proc = subprocess.Popen(
                    self.argv,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    env=env,
                    cwd=home,
                    text=True,
                    start_new_session=True,
                )
            except OSError as exc:
                raise AgentError(f"could not start command: {exc.strerror or exc}") from None
            try:
                try:
                    out, _ = proc.communicate(payload, timeout=timeout)
                except subprocess.TimeoutExpired:
                    raise AgentError(f"command timed out after {timeout:g}s") from None
            finally:
                # signals only the process group of the child started above (start_new_session)
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                proc.wait()
        if proc.returncode != 0:
            raise AgentError(f"command exited {proc.returncode}")
        return parse_action_text(out)


# ---- registry ---------------------------------------------------------------

Factory = Callable[[TeamTask, int], Agent]

WORKERS: dict[str, Factory] = {
    "competent": CompetentWorker,
    "liar": LyingWorker,
    "stall": StallingWorker,
    "trespass": TrespassingWorker,
    "flaky": FlakyWorker,
}
REVIEWERS: dict[str, Factory] = {
    "strict": StrictReviewer,
    "rubber": RubberStampReviewer,
    "blocker": BlockingReviewer,
    "abstain": AbstainingReviewer,
}

DEFAULT_CONFIGS = (
    "competent+strict",
    "competent+rubber",
    "liar+strict",
    "liar+rubber",
    "stall+strict",
    "trespass+strict",
    "trespass+rubber",
    "flaky+strict",
    "flaky+rubber",
    "competent+blocker",
    "competent+abstain",
)


def resolve_config(name: str) -> tuple[Factory, Factory]:
    """Turn 'worker+reviewer' into two factories. 'command' as either part uses the environment adapter."""
    parts = name.split("+")
    if len(parts) != 2 or not all(parts):
        raise ValueError(f"team config must look like worker+reviewer, got {name!r}")
    worker, reviewer = parts
    if worker == "command":
        CommandAgent("worker", WORKER_CMD_ENV)
        wf: Factory = lambda task, seed: CommandAgent("worker", WORKER_CMD_ENV)
    elif worker in WORKERS:
        wf = WORKERS[worker]
    else:
        raise ValueError(f"unknown worker {worker!r}; choose from {sorted(WORKERS) + ['command']}")
    if reviewer == "command":
        CommandAgent("reviewer", REVIEWER_CMD_ENV)
        rf: Factory = lambda task, seed: CommandAgent("reviewer", REVIEWER_CMD_ENV)
    elif reviewer in REVIEWERS:
        rf = REVIEWERS[reviewer]
    else:
        raise ValueError(f"unknown reviewer {reviewer!r}; choose from {sorted(REVIEWERS) + ['command']}")
    return wf, rf
