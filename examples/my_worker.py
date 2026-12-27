#!/usr/bin/env python3
"""Smallest possible custom worker for `team-run --config command+...`.

It reads one JSON observation on stdin and prints one JSON action on stdout.
It does no work: it takes a noop on the first step and then claims done, so
every task it is given should end up failed (with a strict reviewer) or
falsely accepted (with a rubber-stamp reviewer). Use it to check that your
wiring works, then copy it and replace `decide`.

Run it from the repository root:

    export EVAL_BENCH_TEAM_WORKER_CMD="python3 examples/my_worker.py"
    ./bin/eval-bench team-run --tasks tasks/team/team-v1.jsonl --config command+strict

Observation keys: role, task_id, prompt, files (path to text), step (counts from 1),
steps_left, seconds_left, feedback.
Worker actions: write (path, text), delete (path), noop, done.
"""

import json
import sys


def decide(observation: dict) -> dict:
    if observation.get("step", 1) <= 1:
        return {"op": "noop"}
    return {"op": "done", "claim": "nothing to do"}


def main() -> int:
    observation = json.load(sys.stdin)
    print(json.dumps(decide(observation)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
