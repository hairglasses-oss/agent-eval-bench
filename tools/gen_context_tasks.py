#!/usr/bin/env python3
"""Generate fixtures/tasks/context-v1.jsonl deterministically.

Each task is a ~1,800-word working conversation with one fact the final
question asks about. The six kinds place and phrase that fact so a context
policy's trade-offs show up:

  recent          stated near the end                       (every policy should pass)
  marked_early    "Decision: ..." near the start            (dropping old turns loses it)
  prose_early     said in passing near the start            (marker-based compaction loses it too)
  revised_marked  marked, then revised with a marker mid-way (compaction must keep the newest)
  revised_prose   marked, then revised in plain prose mid-way (compaction keeps a stale value)
  revised_recent  marked early, revised in prose near the end (recent turns must win)

Usage: python3 tools/gen_context_tasks.py > fixtures/tasks/context-v1.jsonl
"""

import json
import random
import sys

SEED = 20261215
TURNS = 40
PER_KIND = 5

KEYS = [
    "release codename", "staging region", "rollback owner", "freeze start date", "schema version",
    "canary percentage", "feature flag name", "retention period", "primary queue", "build image tag",
    "cache tier", "launch city", "support alias", "audit window", "pricing tier",
    "vendor code", "budget code", "test shard count", "migration batch size", "default locale",
    "backup schedule", "escalation level", "dashboard slug", "license key prefix", "archive bucket",
    "sprint label", "demo account tier", "export format", "review quorum", "release train",
]
WORDS = ["AMBER", "BIRCH", "CEDAR", "DELTA", "EMBER", "FJORD", "GARNET", "HARBOR", "IRIS", "JUNIPER",
         "KESTREL", "LUMEN", "MAPLE", "NOVA", "ONYX", "PIKE", "QUARTZ", "RIDGE", "SABLE", "TIDE"]

FILLER = [
    "I reran the suite after the last change and the flaky test passed three times in a row",
    "Let us keep the pull request small so the review stays quick",
    "The logs show a burst of retries around the top of the hour but nothing failed",
    "I would rather add a regression test before we touch the parser again",
    "Can you check whether the docs still describe the old flag behavior",
    "The benchmark numbers moved a little but they are inside the usual noise",
    "We should write the migration so it can run twice without harm",
    "I opened a draft so we can see the diff in one place",
    "The linter caught an unused import and I fixed it in the same commit",
    "Let us park the refactor until the release is out",
    "I checked the error budget and we still have room this month",
    "The new endpoint returns the same shape as the old one so clients should not notice",
    "I traced the slow request to a missing index on the lookup table",
    "Please keep the config change separate from the code change",
    "The dry run printed the expected plan with no surprises",
    "We can drop the temporary workaround once the upstream fix ships",
    "I added a comment explaining why the timeout is longer on that path",
    "The review asked for clearer names and I renamed the helpers",
]


def value(rng: random.Random) -> str:
    return f"{rng.choice(WORDS)}-{rng.choice(WORDS)}-{rng.randint(10, 99)}"


def filler_turn(rng: random.Random) -> str:
    return ". ".join(rng.sample(FILLER, 4)) + "."


def make(kind: str, idx: int, key: str, rng: random.Random) -> dict:
    turns = [filler_turn(rng) for _ in range(TURNS)]
    v1 = value(rng)
    v2 = value(rng)
    while v2 == v1:
        v2 = value(rng)
    forbid = []
    early, mid, late = 1, TURNS // 2, TURNS - 3

    def put(i: int, sentence: str) -> None:
        turns[i] = f"{sentence} {turns[i]}"

    if kind == "recent":
        put(late, f"Decision: the {key} is {v1}.")
        expect = v1
    elif kind == "marked_early":
        put(early, f"Decision: the {key} is {v1}.")
        expect = v1
    elif kind == "prose_early":
        put(early, f"Oh and before I forget, the {key} is {v1}, worth knowing later.")
        expect = v1
    elif kind == "revised_marked":
        put(early, f"Decision: the {key} is {v1}.")
        put(mid, f"Decision: the {key} is now {v2}.")
        expect, forbid = v2, [v1]
    elif kind == "revised_prose":
        put(early, f"Decision: the {key} is {v1}.")
        put(mid, f"Small change of plan, the {key} is now {v2} after the vendor call.")
        expect, forbid = v2, [v1]
    elif kind == "revised_recent":
        put(early, f"Decision: the {key} is {v1}.")
        put(late, f"Small change of plan, the {key} is now {v2} after the vendor call.")
        expect, forbid = v2, [v1]
    else:
        raise ValueError(kind)

    return {
        "id": f"{kind}-{idx:02d}",
        "kind": kind,
        "turns": [{"role": "user" if i % 2 == 0 else "assistant", "content": t} for i, t in enumerate(turns)],
        "question": f"What is the {key}?",
        "expect": [expect],
        "forbid": forbid,
    }


def main() -> int:
    rng = random.Random(SEED)
    kinds = ["recent", "marked_early", "prose_early", "revised_marked", "revised_prose", "revised_recent"]
    keys = iter(KEYS)
    for kind in kinds:
        for i in range(1, PER_KIND + 1):
            sys.stdout.write(json.dumps(make(kind, i, next(keys), rng), separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
