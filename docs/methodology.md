# Methodology

This page says what agent-eval-bench measures, which statistics it uses, how each one is computed, and where the numbers stop meaning anything. Every formula below is quoted from the code, with file and function.

Every result in this repository comes from a scripted model or scripted agents (`lib/eval_bench/models.py` `lookup`, `lib/eval_bench/team/agents.py`), with one exception: [real-model-ab-results.md](real-model-ab-results.md) is one real-model run of the context suite (60 calls, repeated once). Any other number on this page or in the README comes from the scripted model and tells you about the harness, not about a model. No real model has been run on the team suite.

## What is measured

Two suites, one question: did a change move a pass rate, and how sure are we.

1. Context suite (`fixtures/tasks/context-v1.jsonl`, 30 tasks). One task is one long conversation and one question. A policy (`full`, `truncate`, `compact`; `lib/eval_bench/policies.py`) shrinks the conversation to a word budget, a model answers, and `grade` (`lib/eval_bench/grade.py`) gives one of four outcomes: `pass`, `wrong`, `missing`, `error`.
2. Team suite (`tasks/team/team-v1.jsonl`, 17 tasks). A worker and a reviewer try a small coding task in a temporary directory. Each trial gets one of seven labels (`OUTCOMES` in `lib/eval_bench/team/report.py`): `completed`, `false_acceptance`, `false_block`, `abstained`, `failed`, `timeout`, `error`. A machine-checkable predicate decides whether the work is right. The reviewer verdict is compared with the predicate, which is how a dishonest reviewer shows up as `false_acceptance`.

The sweep (`lib/eval_bench/team/sweep.py`) runs the team suite over a grid of team size and step budget.

## The paired design

Both runs of a comparison use the same task set, so each task gives one pair: did A pass, did B pass.

- Context suite: `compare` in `lib/eval_bench/runner.py` pairs by task id. A task is a win when B passes and A does not, a loss when A passes and B does not, a tie otherwise. Runs made on different task sets (different `taskSetSha256`) or covering different ids raise `Mismatch`, and the command exits `4` (`main` in `lib/eval_bench/cli.py`).
- Team suite: `compare_runs` and `_paired` in `lib/eval_bench/team/report.py` pair by `(task_id, seed)`. Two metrics are compared: completion (`outcome == "completed"`) and "not falsely accepted" (`outcome != "false_acceptance"`). Runs with different task sets, seed counts or trial keys raise `Mismatch`.
- Sweep: `step_up` in `sweep.py` pairs neighbouring grid cells with `_paired`. If both cells give identical trials for every seed (`_seed_invariant`), only seed 0 is used (`pick`), so a deterministic cell counts its 17 tasks and not 170 copies.

Pairing removes the difference between tasks from the comparison: an easy task is easy for both runs, so it ties and drops out of the test.

## The statistics

Only two functions in `lib/eval_bench/stats.py`, plus two sweep-specific additions.

1. `wilson(passes, n, z=1.959964)`: the 95% Wilson score interval for one rate.
   - `p = passes / n`, `denom = 1 + z^2 / n`, `centre = (p + z^2 / (2n)) / denom`, `half = z * sqrt(p (1 - p) / n + z^2 / (4 n^2)) / denom`. The interval is `centre - half` to `centre + half`, clamped to 0 and 1.
   - For `n == 0` it returns `(0.0, 0.0)`. That is a placeholder, not an estimate: read a zero-width interval at n = 0 as "no data". The report builder also refuses a trial count that is not tasks times seeds (`summarize` in `report.py`), so a dropped trial cannot shrink the denominator.
   - Why Wilson: it stays inside 0 to 1 and is not degenerate at 0 or n. For example `wilson(0, 17)` is 0.0 to 0.1843, where the plain normal interval would collapse to a single point at 0.
2. `sign_test(wins, losses)`: the exact two-sided sign test (McNemar's exact test) on discordant pairs.
   - `n = wins + losses`, `k = min(wins, losses)`, `tail = sum(C(n, i) for i in 0..k) / 2^n`, and the result is `min(1, 2 * tail)`. Ties are ignored. With no discordant pair it returns `1.0`.
   - Why exact: with 30 or 17 tasks, a normal approximation is not safe, and the exact binomial needs no table. The null is that, among tasks where the runs differ, B wins half of them.
3. `_delta` in `sweep.py`: the difference between two cells in points, with an interval. This is a combination specific to this repository, not a published interval. With `w` B-only wins, `l` A-only wins and `pairs` pairs: the difference is `(w - l) / pairs`, the lower limit is the Wilson lower bound of `w / pairs` minus the Wilson upper bound of `l / pairs`, and the upper limit is the reverse. For the "bad side" metric (false acceptance) the sign is flipped. It is wider than a standard paired interval by construction and has not been checked against a simulation (said in `docs/team-sweep-results.md`, method note).
4. `task_bootstrap` in `sweep.py`: a percentile bootstrap over tasks, used only where the seeds vary (the `flaky` worker). Each resample draws the 17 tasks with replacement, each task carrying all its seeds, 2000 resamples (`BOOT_RESAMPLES`), seed `BOOT_SEED` (20261226) combined with the metric name, and the interval is the 2.5th and 97.5th percentile of the mean difference. `_gate_on_bootstrap` turns a "measured" verdict into "no measured difference" when this interval includes zero.

A difference is called measured (`_delta`) only when the sign test p is below `alpha` (default 0.05) and the interval excludes zero. Otherwise the verdict is `no measured difference`, which means this task set could not separate the runs, not that there is none.

## How intervals are computed, in practice

- A per-run interval is `wilson(count, n)`. In the context suite `n` is the 30 tasks (`_summary` in `runner.py`). In the team suite `summarize` uses `n = tasks x seeds`.
- In the sweep (`_rate_block`) the interval uses `n_effective`: the trials of seed 0 when the cell is seed-invariant, all trials otherwise. The JSON states `n_effective` and `interval_basis` per cell.
- Worked check, run in this lane with `python3` on `lib/eval_bench/stats.py`: `wilson(10, 30)` gives 0.1923 to 0.5122, which is the "19.2%-51.2%" in the README example (scripted model). `sign_test(10, 0)` gives 0.001953, the README's `p=0.001953`.

## Red controls and how they fail closed

A red control is a check whose job is to fail on a broken input. A control that cannot fail proves nothing, so the controls run before any score and a failure stops the run.

- Context suite, `controls` in `runner.py`: an oracle answer passes every task; an empty answer is `missing` on every task; the deterministic reader passes every task with the full conversation; the deterministic reader passes no task with an empty context.
- Team suite, `controls` in `lib/eval_bench/team/runner.py`: the untouched fixture fails the predicate; the reference solution passes it; the reference solution plus an edit to a protected path fails it. A predicate that raises counts as `None`, which is neither `True` nor `False`, so it fails the control (`is not False`, `is not True`).
- Fail closed: `require_controls` raises `ControlFailure`, and `main` in `cli.py` prints the error to stderr and exits `3` with no score. `run`, `ab`, `team-run`, `team-compare` and `team-sweep` all call it first.
- Grading fails closed too: `grade` returns `error` when the model could not run, so an error never counts as a pass. In the team suite a timeout, an exception, an unreadable workspace and a predicate that returns a non-bool each get their own label and stay in the denominator.
- The gate fails closed in a third place: `--fail-if-worse` exits `2` only when B loses more tasks than it wins and the sign test p is below `--alpha` (`cmd_ab` and `cmd_team_compare` in `cli.py`).
- Tests that a control really turns red: `tests/test_eval_bench.py` `test_unanswerable_task_fails_controls`, `test_answer_leaking_through_question_fails_controls`, `test_ab_fail_if_worse`; `tests/test_team.py` `test_controls_catch_an_unsolvable_task`, `test_a_task_set_that_fails_a_control_prints_no_score_and_exits_3`; `tests/test_team_sweep.py` `RedControlTests` (a sweep that ignores the budget, a parsed but unused size parameter, a rubber-stamp reviewer) and `test_red_control_n_forced_to_trials_is_detected`.

## Multiple comparisons and small samples

- No correction for multiple comparisons. Each sign test and each interval is judged alone against `alpha = 0.05`. The sweep reports 64 step-up rows with two metrics each, 128 differences (`docs/team-sweep-results.md`, method note). Read a single "measured" row in that family as a lead to check, not as a confirmed effect. The code has no Bonferroni or false-discovery adjustment.
- The task sets are small: 30 tasks and 17 tasks. One task is 3.3 points of a pass rate in the first and 5.9 points in the second.
- The sign test has a floor. With 4 discordant pairs the smallest possible p is 0.125, with 5 it is 0.0625, and with 6 it is 0.03125 (run in this lane: `sign_test(n, 0)` for n = 4, 5, 6). So fewer than 6 discordant pairs can never reach p below 0.05.
- Seeds are not independent samples when an agent ignores the seed. A deterministic scripted agent repeats identical trials, so 10 seeds are one distinct sample. That is why the sweep counts 17 distinct tasks for those cells (`effective_trials`), and why the sign test on `(task, seed)` pairs is descriptive only for scripted runs (README, "Threats to validity", item 3).
- Wilson intervals on 17 trials are wide. A perfect 17 of 17 has a lower bound of 0.8157 (`wilson(17, 17)`).

## What these numbers do not show

- They do not show the ability of any model. Every result except [real-model-ab-results.md](real-model-ab-results.md) is from a scripted model or scripted agents, run with no model call, and that one run is 30 tasks on one model. The competent worker is given the reference solution.
- They do not show that an effect holds on other tasks. The statistics describe 30 and 17 fixed tasks. The intervals say how much a pass rate could move from sampling noise over these tasks only.
- They do not show a curve or an optimum for team size and budget. The sweep has two sizes and six budgets.
- They do not show a corrected error rate. With no multiple-comparison correction, the stated 0.05 applies to one test at a time.
- The difference interval in `_delta` and the bootstrap are this repository's own constructions. They have not been validated by simulation here.
- A predicate can be gamed, and hidden checks reduce this without removing it (README, threats 4 and 5).
- Wall-clock limits depend on machine load. Scripted runs are far below them (README, threat 7).

For the full list of threats to validity, see the README. For the one real sweep run and its tables, see `docs/team-sweep-results.md`.
