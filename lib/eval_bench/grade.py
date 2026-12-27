"""Grading. Three outcomes per task, and an error never counts as a pass.

  pass      an expected answer is present and no forbidden answer is
  wrong     a forbidden answer is present (confidently wrong, e.g. stale)
  missing   neither: no answer, "I don't know", or something else
  error     the model could not be run for this task
"""

from __future__ import annotations

from .models import Answer
from .tasks import Task

OUTCOMES = ("pass", "wrong", "missing", "error")


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def grade(task: Task, answer: Answer) -> str:
    if answer.error is not None:
        return "error"
    text = _norm(answer.text)
    if not text:
        return "missing"
    if any(_norm(f) in text for f in task.forbid):
        return "wrong"
    if any(_norm(e) in text for e in task.expect):
        return "pass"
    return "missing"
