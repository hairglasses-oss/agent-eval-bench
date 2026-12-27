# Extending the bench

How to add a context policy and a context task set (a suite). Both were done once in a scratch copy of this repository, with the commands and output shown below.

## Add a policy

A policy is a function `(turns, budget) -> turns`. It gets the whole conversation and a budget in words, and returns the turns the model will see. Register it in `POLICIES` in `lib/eval_bench/policies.py`; the name you use there is the name `--policy`, `--a` and `--b` accept.

Example: keep only the two newest turns, whatever the budget.

```python
def keep_last_two(turns: list[Turn], budget: int) -> list[Turn]:
    return list(turns)[-2:]


POLICIES = {
    "full": full,
    "truncate": truncate,
    "compact": compact,
    "keep_last_two": keep_last_two,
}
```

Add a test next to it (see `PolicyTests` in `tests/test_eval_bench.py`). A policy test should cover the budget edge (a conversation that fits is returned unchanged) and the case where something must be dropped.

## Add a suite

A suite is a JSONL file, one task per line, passed with `--tasks`. Fields: `id` (unique), `kind` (a label used in the per-kind table), `turns` (a list of `{"role", "content"}`), `question`, `expect` (non-empty list of accepted answers) and optional `forbid` (answers that count as `wrong`, for example a stale value). The loader refuses duplicate ids, empty `expect`, unknown roles, an answer that is in both `expect` and `forbid`, and a symlinked file.

The built-in `lookup` reader only answers questions of the form `What is the <key>?`, from the last sentence in its context of the form `the <key> is [now] <VALUE>`, where VALUE is capital letters, digits and hyphens. Write tasks in that form to use it. For free-form questions, use `--model command` with a real model.

Example, `fixtures/tasks/deploy-v1.jsonl` (two tasks):

```jsonl
{"id":"deploy-01","kind":"early","turns":[{"role":"user","content":"Decision: the deploy window is TUE-0400. Please note it."},{"role":"assistant","content":"Noted. Anything else?"},{"role":"user","content":"Not now. I will check the dashboard."},{"role":"assistant","content":"Ok."}],"question":"What is the deploy window?","expect":["TUE-0400"]}
{"id":"deploy-02","kind":"revised","turns":[{"role":"user","content":"The rollback owner is ANA-1 for now."},{"role":"assistant","content":"Noted."},{"role":"user","content":"Update: the rollback owner is now BOB-2."},{"role":"assistant","content":"Noted."}],"question":"What is the rollback owner?","expect":["BOB-2"],"forbid":["ANA-1"]}
```

Run the red controls first. They check the task set, not any policy: an oracle passes every task, an empty answer passes none, the `lookup` reader passes every task with the full conversation and none with an empty one. If a task fails one, `eval-bench` exits `3` and prints no score.

```console
$ ./bin/eval-bench controls --tasks fixtures/tasks/deploy-v1.jsonl
ok  oracle_passes_all
ok  empty_answer_never_passes
ok  answerable_with_full_context
ok  no_answer_without_context
$ ./bin/eval-bench ab --tasks fixtures/tasks/deploy-v1.jsonl --a truncate --b keep_last_two --budget 12
truncate  budget=12    model=lookup  pass 1/2 (50.0%, 95% CI 9.4%-90.5%)  wrong 0  missing 1  error 0
keep_last_two budget=12    model=lookup  pass 1/2 (50.0%, 95% CI 9.4%-90.5%)  wrong 0  missing 1  error 0
A truncate: 50.0%   B keep_last_two: 50.0%   delta +0.0 pts
paired: B wins 0, B losses 0, ties 2, exact sign test p=1
  early          A 0/1   B 0/1
  revised        A 1/1   B 1/1
```

The two policies tie here, and two tasks are far too few to say anything else. A real suite needs enough tasks for the interval and the sign test to mean something (the built-in set has 30).

## Add a team task

The team suite reads `tasks/team/team-v1.jsonl`, which `tools/gen_team_tasks.py` generates; a test and the CI workflow check that the file equals the generator output. The task fields and the check types (`file_equals`, `file_contains`, `file_lacks`, `json_value`, `unchanged`, `checker`, `writes_only`) are listed under "Task format" in the README. `team-controls` runs the red controls: the untouched fixture must fail the predicate, the reference solution must pass it, and an edit to a protected path must fail it. This path was not exercised for this page.

## What was run

In a scratch copy of this repository at the commit that added this page, with the policy and task file above added:

- `./bin/eval-bench controls --tasks fixtures/tasks/deploy-v1.jsonl` and the `ab` command shown above (output pasted from that run).
- A two-test unit file for `keep_last_two` (newest two turns kept; a one-turn conversation unchanged): `python3 -I -m unittest discover -s tests -p test_keep_last_two.py`, 2 tests, OK.
- `python3 -I -m unittest discover -s tests -p test_eval_bench.py` in the same copy, with the new policy registered: 24 tests, OK.

## Related

[agent-sdk-harness](https://github.com/hairglasses-oss/agent-sdk-harness) is a separate repository. This bench does not import or run it. A change to a harness like it can be scored by running an agent built on each version through the `command` adapter (see `examples/real_agent_worker.py` and "Plugging in a real agent" in the README). No such run is recorded in this repository.

## Limits

- The `lookup` reader and the scripted agents prove that the harness, grader and statistics behave. They say nothing about any model.
- Adding a policy or a task set changes what is measured. Compare only runs made on the same task file; `compare` refuses runs made on different ones.
- The scratch check covered a policy and a context task set only.
