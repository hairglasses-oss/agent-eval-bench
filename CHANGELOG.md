# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project is `incubating`, so anything here can still change.

## [Unreleased]

### Added

- `docs/real-model-ab-results.md` and `docs/real-model-ab-results.json`: truncate vs compact on the context suite with a real model (Claude Sonnet 5.6 through the `command` model, 30 tasks x 2 policies, run twice). Same counts as the `lookup` reader in every cell.
- CI job on Python 3.10, the declared minimum.
- README: a related-work note (agent-sdk-harness, Inspect, Harbor).

## [0.1.0] - 2026-12-26

First public version. No tag has been created for it yet.

### Added

- Context suite: `controls`, `run`, `ab` and `compare` over `fixtures/tasks/context-v1.jsonl` (30 tasks). Policies `full`, `truncate` and `compact`; a deterministic `lookup` reader and a `command` model that pipes the prompt to any CLI. Four red controls run before any score is printed (exit 3 when one fails). Wilson intervals per run and an exact sign test on paired tasks.
- Team completion suite: `team-controls`, `team-run`, `team-compare` over `tasks/team/team-v1.jsonl` (17 tasks), with scripted workers and reviewers, seven outcome labels, fail-closed grading and an optional `command` adapter configured by `EVAL_BENCH_TEAM_WORKER_CMD` and `EVAL_BENCH_TEAM_REVIEWER_CMD`.
- `team-sweep`: team size and worker step budget, with paired step-ups, a task-level bootstrap for the `flaky` worker, and the committed results in `docs/team-sweep-results.md`, `docs/team-sweep-results.json` and `docs/team-sweep-tables.md`.
- `tools/gen_context_tasks.py` and `tools/gen_team_tasks.py` (task files reproduce byte for byte), `tools/show_run.py` (print a saved run) and `tools/plot_sweep.py` (redraw `docs/team-sweep-results.svg`).
- `docs/extending.md` (add a policy and a suite) and `docs/release-and-compatibility.md`.
- `docs/methodology.md` (formulas, limits), a terminal recording (`docs/demo.gif`, `docs/demo.tape`) and a pipeline diagram in the README.
- `bin/gate`: governance checks, Node tests and Python tests. A GitHub Actions workflow runs it on every push and pull request, checks that the task file reproduces from its generator, and runs one red control (the gate must fail when a forbidden term is present).
- `pyproject.toml` with a console script `eval-bench` (the same `eval_bench.cli:main` that `bin/eval-bench` calls) and no dependencies. Nothing is published to PyPI.
- `examples/my_worker.py` (smallest custom worker) and `examples/real_agent_worker.py` (adapter skeleton with a stub that calls no model). The command runs in a temporary directory, so a relative script path in the command, such as `python3 examples/my_worker.py`, is resolved against the directory the bench was started in.

### Not included

- No result from a real model. All results come from scripted agents.
- No package on PyPI and no tag. `pip install .` from a clone installs the `eval-bench` command; the package is not published.

[0.1.0]: https://github.com/hairglasses-oss/agent-eval-bench/tree/main
