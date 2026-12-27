#!/usr/bin/env python3
"""Adapter skeleton: where a real agent plugs into a custom worker.

The bench starts this command once per step. It reads one JSON observation on
stdin and prints one JSON action on stdout. Nothing is kept between steps, so the
adapter works from the `files` snapshot in each observation: it asks the agent
what the files should look like, writes the first file that differs, and says
done when nothing differs.

By default this file runs a STUB. The stub is `ask_agent` below: it makes no
model call and no network call, and it returns no edits, so every task ends up
failed. To measure a real agent, replace the body of `ask_agent` (the one marked
REPLACE HERE) and set `STUB = False`. Keep the return value: a dict that maps a
relative file path to the full new text of that file.

Run it from the repository root:

    export EVAL_BENCH_TEAM_WORKER_CMD="python3 examples/real_agent_worker.py"
    ./bin/eval-bench team-run --tasks tasks/team/team-v1.jsonl --config command+strict --seeds 1

Cost note: `ask_agent` runs on every step, so one task can call the agent as many
times as it has steps. Cache by prompt and file contents if your agent is slow or
paid. Run a real agent only in a container or VM: the task checkers run
worker-written code (see "Threats to validity" in the README).
"""

import json
import sys

STUB = True


def ask_agent(prompt: str, files: dict, feedback) -> dict:
    """Return {relative path: full new text} for the files the agent wants changed.

    STUB: returns no edits. REPLACE HERE with a call to your agent, for example a
    subprocess that runs a coding-agent CLI in a temporary copy of `files` and then
    reads the changed files back. `feedback` is the reviewer's last rejection reason,
    or None.
    """
    return {}


def decide(observation: dict) -> dict:
    wanted = ask_agent(observation.get("prompt", ""), observation.get("files", {}), observation.get("feedback"))
    current = observation.get("files", {})
    for path in sorted(wanted):
        if current.get(path) != wanted[path]:
            return {"op": "write", "path": path, "text": wanted[path]}
    claim = "stub: no agent was called" if STUB else "no further changes"
    return {"op": "done", "claim": claim}


def main() -> int:
    observation = json.load(sys.stdin)
    print(json.dumps(decide(observation)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
