"""Models that answer a question from the context a policy produced.

  lookup   deterministic reader: answers "What is the <key>?" with the value of
           the last "the <key> is [now] <VALUE>" in its context, else
           "I don't know". It cannot see anything the policy dropped, so
           differences between policies show up without any API calls.
  oracle   grader control: always returns the first expected answer.
  null     grader control: always returns an empty answer.
  command  pipes the prompt to an external command on stdin and reads the
           answer from stdout (for example a CLI for a real model). Runs with
           HOME set to a fresh temporary directory, closed stdin after the
           prompt, and a timeout. Any failure is reported as an error, never
           as an answer.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import tempfile
from dataclasses import dataclass

from .tasks import Task, Turn

UNKNOWN = "I don't know"
_QUESTION = re.compile(r"^\s*what is the (?P<key>.+?)\s*\?\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Answer:
    text: str
    error: str | None = None


def render_prompt(context: list[Turn], question: str) -> str:
    lines = ["Conversation so far:"]
    for t in context:
        lines.append(f"[{t.role}] {t.content}")
    lines.append("")
    lines.append(f"Question: {question}")
    lines.append(f"Answer with the value only. If the conversation does not say, answer \"{UNKNOWN}\".")
    return "\n".join(lines) + "\n"


def lookup(task: Task, context: list[Turn]) -> Answer:
    m = _QUESTION.match(task.question)
    if not m:
        return Answer(UNKNOWN)
    key = re.escape(m.group("key").strip())
    pattern = re.compile(rf"\bthe {key} is (?:now )?(?P<val>[A-Z0-9][A-Z0-9-]*)\b", re.IGNORECASE)
    value = None
    for t in context:
        for hit in pattern.finditer(t.content):
            value = hit.group("val")
    return Answer(value if value is not None else UNKNOWN)


def oracle(task: Task, context: list[Turn]) -> Answer:
    return Answer(task.expect[0])


def null(task: Task, context: list[Turn]) -> Answer:
    return Answer("")


class CommandModel:
    def __init__(self, command: str, timeout: float = 120.0, isolate_home: bool = True):
        self.argv = shlex.split(command)
        if not self.argv:
            raise ValueError("empty model command")
        self.timeout = timeout
        self.isolate_home = isolate_home

    def __call__(self, task: Task, context: list[Turn]) -> Answer:
        prompt = render_prompt(context, task.question)
        with tempfile.TemporaryDirectory(prefix="eval-bench-home-") as home:
            env = dict(os.environ)
            if self.isolate_home:
                for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
                    env.pop(k, None)
                env["HOME"] = home
            try:
                proc = subprocess.run(
                    self.argv,
                    input=prompt,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    env=env,
                    cwd=home,
                )
            except subprocess.TimeoutExpired:
                return Answer("", error=f"timeout after {self.timeout:g}s")
            except OSError as exc:
                return Answer("", error=f"could not start model command: {exc.strerror or exc}")
        if proc.returncode != 0:
            return Answer("", error=f"model command exited {proc.returncode}")
        return Answer(proc.stdout.strip())


BUILTIN = {"lookup": lookup, "oracle": oracle, "null": null}
