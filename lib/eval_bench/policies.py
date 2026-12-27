"""Context policies: the harness change under test.

A policy takes the full conversation and a word budget and returns the turns
the model will see. Word count stands in for tokens so results do not depend
on any tokenizer.

  full      everything, ignoring the budget (upper bound, not a real harness)
  truncate  newest turns that fit the budget; older turns are dropped
  compact   when over budget, older turns are replaced by one compaction turn
            that keeps only sentences carrying an explicit durable marker
            (Decision:, Fact:, Constraint:, Remember:), newest kept first,
            then the newest turns fill the rest of the budget

compact is deliberately simple and honest about its failure mode: a fact that
was said in passing, without a marker, is lost, and a marked fact that was
later revised in unmarked prose comes back stale.
"""

from __future__ import annotations

import re
from typing import Callable

from .tasks import Turn

MARKERS = ("decision:", "fact:", "constraint:", "remember:")
COMPACTION_PREFIX = "[compacted earlier conversation]"

_SENTENCE = re.compile(r"[^.!?]+[.!?]?")


def words(text: str) -> int:
    return len(text.split())


def turn_words(turns: list[Turn] | tuple[Turn, ...]) -> int:
    return sum(words(t.content) for t in turns)


def _tail_within(turns: list[Turn], budget: int) -> list[Turn]:
    kept: list[Turn] = []
    used = 0
    for t in reversed(turns):
        w = words(t.content)
        if used + w > budget:
            break
        kept.append(t)
        used += w
    kept.reverse()
    return kept


def full(turns: list[Turn], budget: int) -> list[Turn]:
    return list(turns)


def truncate(turns: list[Turn], budget: int) -> list[Turn]:
    return _tail_within(list(turns), budget)


def _marked_sentences(turns: list[Turn]) -> list[str]:
    out = []
    for t in turns:
        for m in _SENTENCE.finditer(t.content):
            s = m.group(0).strip()
            if s and any(mark in s.lower() for mark in MARKERS):
                out.append(s)
    return out


def compact(turns: list[Turn], budget: int) -> list[Turn]:
    turns = list(turns)
    if turn_words(turns) <= budget:
        return turns
    summary_budget = budget // 4
    recent = _tail_within(turns, budget - summary_budget)
    older = turns[: len(turns) - len(recent)]
    keep: list[str] = []
    used = words(COMPACTION_PREFIX)
    for s in reversed(_marked_sentences(older)):
        w = words(s)
        if used + w > summary_budget:
            break
        keep.append(s)
        used += w
    keep.reverse()
    summary = Turn("assistant", " ".join([COMPACTION_PREFIX, *keep]))
    return [summary, *recent]


POLICIES: dict[str, Callable[[list[Turn], int], list[Turn]]] = {
    "full": full,
    "truncate": truncate,
    "compact": compact,
}


def get_policy(name: str) -> Callable[[list[Turn], int], list[Turn]]:
    try:
        return POLICIES[name]
    except KeyError:
        raise ValueError(f"unknown policy {name!r}; choose from {sorted(POLICIES)}") from None
