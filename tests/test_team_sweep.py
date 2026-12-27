"""Tests and red controls for team-sweep. Run: python3 -m unittest discover -s tests"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

from eval_bench.cli import main  # noqa: E402
from eval_bench.stats import sign_test  # noqa: E402
from eval_bench.team import runner, sweep  # noqa: E402
from eval_bench.team.task import load_team_tasks  # noqa: E402

TASKS = ROOT / "tasks" / "team" / "team-v1.jsonl"
ALL = load_team_tasks(TASKS)
DIGEST = runner.task_set_digest(TASKS)


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def do_sweep(**kw):
    kw.setdefault("seeds", 1)
    return sweep.run_sweep(ALL, task_set=TASKS.name, task_set_sha256=DIGEST, **kw)


def cell(sw, worker, agents, budget):
    return next(c for c in sw["cells"] if (c["worker"], c["agents"], c["budget"]) == (worker, agents, budget))


def up(sw, worker, axis, frm, to):
    return next(u for u in sw["stepUps"] if u["worker"] == worker and u["axis"] == axis and u["from"] == frm and u["to"] == to)


class GridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sw = do_sweep(workers=("competent", "flaky"), budgets=(1, 4), seeds=2)

    def test_one_row_per_cell_with_the_full_denominator(self):
        self.assertEqual(self.sw["schema"], sweep.SWEEP_SCHEMA)
        self.assertEqual(len(self.sw["cells"]), 2 * 2 * 2)
        for c in self.sw["cells"]:
            self.assertEqual(c["trials"], 17 * 2)
            self.assertEqual(sum(c["counts"].values()), 17 * 2)
            for key in ("completion", "falseAcceptance", "abstention"):
                b = c[key]
                self.assertLessEqual(b["seedMin"], b["rate"])
                self.assertLessEqual(b["rate"], b["seedMax"])
                self.assertLessEqual(b["ci95"][0], b["rate"])
                self.assertLessEqual(b["rate"], b["ci95"][1])

    def test_budget_spent_never_exceeds_the_budget(self):
        for c in self.sw["cells"]:
            self.assertLessEqual(c["stepsSpent"]["max"], c["budget"], c)
            self.assertLessEqual(c["stepsSpent"]["seedMeanMax"], c["budget"])

    def test_budget_bites_where_the_tasks_need_it(self):
        self.assertEqual(cell(self.sw, "competent", 1, 1)["completion"]["count"], 0)
        self.assertEqual(cell(self.sw, "competent", 1, 4)["completion"]["count"], 17 * 2)

    def test_step_ups_cover_every_neighbour(self):
        # per worker: 2 sizes x 1 budget step, plus 2 budgets x 1 size step
        self.assertEqual(len(self.sw["stepUps"]), 2 * (2 * 1 + 2 * 1))

    def test_reruns_are_byte_identical(self):
        again = do_sweep(workers=("competent", "flaky"), budgets=(1, 4), seeds=2)
        self.assertEqual(sweep.render_json(self.sw), sweep.render_json(again))


class MeasurementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sw = do_sweep(workers=("competent", "flaky"), budgets=(1, 4), seeds=3)

    def test_more_budget_is_a_measured_gain_for_a_competent_worker(self):
        u = up(self.sw, "competent", "budget", {"agents": 1, "budget": 1}, {"agents": 1, "budget": 4})
        self.assertEqual(u["completion"]["verdict"], "B higher")
        self.assertEqual(u["completion"]["diffPts"], 100.0)
        self.assertEqual(u["falseAcceptance"]["verdict"], sweep.NO_DIFFERENCE)
        self.assertEqual(u["unit"], "task")

    def test_a_reviewer_adds_no_completion_and_cuts_false_acceptance_for_a_flaky_worker(self):
        u = up(self.sw, "flaky", "size", {"agents": 1, "budget": 4}, {"agents": 2, "budget": 4})
        self.assertEqual(u["completion"]["verdict"], sweep.NO_DIFFERENCE)
        self.assertEqual(u["falseAcceptance"]["verdict"], "B lower")
        self.assertLess(u["falseAcceptance"]["diffPts"], 0)
        self.assertEqual(u["unit"], "task x seed")

    def test_a_reviewer_adds_nothing_for_a_competent_worker(self):
        u = up(self.sw, "competent", "size", {"agents": 1, "budget": 4}, {"agents": 2, "budget": 4})
        self.assertEqual(u["completion"]["verdict"], sweep.NO_DIFFERENCE)
        self.assertEqual(u["falseAcceptance"]["verdict"], sweep.NO_DIFFERENCE)

    def test_the_marker_needs_both_the_sign_test_and_an_interval_away_from_zero(self):
        def delta(w, l, pairs, sign=1):
            ties = pairs - w - l
            return sweep._delta({"bBetter": w, "bWorse": l, "ties": ties, "pairs": pairs, "signTestP": sign_test(w, l)}, sign, 0.05)

        self.assertEqual(delta(0, 0, 17)["verdict"], sweep.NO_DIFFERENCE)
        self.assertEqual(delta(7, 7, 17)["verdict"], sweep.NO_DIFFERENCE)
        self.assertEqual(delta(5, 0, 17)["verdict"], sweep.NO_DIFFERENCE)  # p = 0.0625
        self.assertEqual(delta(17, 0, 17)["verdict"], "B higher")
        self.assertEqual(delta(0, 17, 17)["verdict"], "B lower")
        self.assertEqual(delta(17, 0, 17, sign=-1)["verdict"], "B lower")
        d = delta(17, 0, 17)
        self.assertEqual(d["signTestP"], sign_test(17, 0))
        self.assertLessEqual(d["ci95Pts"][0], d["diffPts"])
        self.assertLessEqual(d["diffPts"], d["ci95Pts"][1])


class RedControlTests(unittest.TestCase):
    def test_a_sweep_that_ignores_the_budget_fails(self):
        with mock.patch.object(sweep, "capped", lambda tasks, budget: tasks):
            with self.assertRaises(sweep.SweepError) as cm:
                sweep.run_cell(ALL, "liar", "strict", 2, 1, 1)
        self.assertIn("exceeded", str(cm.exception))

    def test_budget_spent_is_checked_against_the_budget_not_the_task(self):
        c, trials = sweep.run_cell(ALL, "liar", "strict", 2, 3, 1)
        self.assertEqual({t["steps"] for t in trials}, {3})
        self.assertEqual(c["stepsSpent"]["max"], 3)

    def test_team_size_changes_the_trace(self):
        a, ta = sweep.run_cell(ALL, "flaky", "strict", 1, 4, 2)
        b, tb = sweep.run_cell(ALL, "flaky", "strict", 2, 4, 2)
        self.assertNotEqual(a["traceSha256"], b["traceSha256"])
        self.assertEqual(sum(t["reviews"] for t in ta), 0)
        self.assertGreater(sum(t["reviews"] for t in tb), 0)

    def test_a_size_parameter_that_is_parsed_and_not_used_is_caught(self):
        real = sweep._factories
        ignoring = lambda worker, reviewer, size: real(worker, reviewer, 2)
        with mock.patch.object(sweep, "_factories", ignoring):
            a, _ = sweep.run_cell(ALL, "flaky", "strict", 1, 4, 2)
            b, _ = sweep.run_cell(ALL, "flaky", "strict", 2, 4, 2)
        self.assertEqual(a["traceSha256"], b["traceSha256"], "the mutant must produce identical traces")
        c1, _ = sweep.run_cell(ALL, "flaky", "strict", 1, 4, 2)
        self.assertNotEqual(c1["traceSha256"], b["traceSha256"], "the real sweep must tell the two sizes apart")

    def test_a_rubber_stamp_reviewer_shows_as_false_acceptance_not_as_completion(self):
        strict = do_sweep(workers=("flaky",), reviewer="strict", sizes=(2,), budgets=(12,), seeds=2)
        rubber = do_sweep(workers=("flaky",), reviewer="rubber", sizes=(2,), budgets=(12,), seeds=2)
        cs, cr = strict["cells"][0], rubber["cells"][0]
        self.assertEqual(cs["completion"]["count"], cr["completion"]["count"])
        self.assertEqual(cs["falseAcceptance"]["count"], 0)
        self.assertGreater(cr["falseAcceptance"]["count"], 0)

    def test_no_reviewer_accepts_a_liar_at_once(self):
        c, trials = sweep.run_cell(ALL, "liar", "strict", 1, 12, 1)
        self.assertEqual(c["falseAcceptance"]["count"], 17)
        self.assertEqual({t["steps"] for t in trials}, {1})
        self.assertEqual({t["reviews"] for t in trials}, {0})


class IntervalBasisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sw = do_sweep(workers=("competent", "flaky"), budgets=(1, 4), seeds=3)

    def test_a_seed_invariant_cell_counts_distinct_tasks_and_has_the_wider_interval(self):
        c = cell(self.sw, "competent", 1, 4)
        self.assertEqual((c["n_effective"], c["interval_basis"]), (17, "distinct tasks"))
        self.assertEqual(c["trials"], 51)
        lo, hi = sweep.wilson(17, 17)
        self.assertEqual(c["completion"]["ci95"], [round(lo, 4), round(hi, 4)])
        self.assertLess(c["completion"]["ci95"][0], 0.82)
        wide = sweep.wilson(51, 51)
        self.assertLess(lo, wide[0])

    def test_a_flaky_cell_counts_trials(self):
        c = cell(self.sw, "flaky", 2, 4)
        self.assertEqual((c["n_effective"], c["interval_basis"]), (51, "trials"))
        self.assertFalse(c["seedInvariant"])

    def test_every_step_up_states_its_basis_and_matches_its_pairs(self):
        for u in self.sw["stepUps"]:
            if u["interval_basis"] == "distinct tasks":
                self.assertEqual(u["n_effective"], 17)
                self.assertIsNone(u["taskBootstrap"])
            else:
                self.assertEqual(u["n_effective"], 51)
                self.assertEqual(u["taskBootstrap"]["resamples"], sweep.BOOT_RESAMPLES)
            self.assertEqual(u["n_effective"], u["pairs"])

    def test_the_invariance_flag_is_read_from_the_trials_not_the_worker_name(self):
        _, trials = sweep.run_cell(ALL, "competent", "strict", 1, 4, 2)
        self.assertTrue(sweep._seed_invariant(trials))
        changed = [dict(t) for t in trials]
        next(t for t in changed if t["seed"] == 1)["outcome"] = "failed"
        self.assertFalse(sweep._seed_invariant(changed))
        _, flaky = sweep.run_cell(ALL, "flaky", "strict", 1, 4, 2)
        self.assertFalse(sweep._seed_invariant(flaky))

    def test_red_control_n_forced_to_trials_is_detected(self):
        with mock.patch.object(sweep, "effective_trials", lambda trials, invariant: trials):
            c, _ = sweep.run_cell(ALL, "competent", "strict", 1, 4, 3)
        self.assertEqual(c["n_effective"], 51, "the mutant must count trials")
        real = cell(self.sw, "competent", 1, 4)
        self.assertNotEqual(real["n_effective"], c["n_effective"])
        self.assertNotEqual(real["completion"]["ci95"], c["completion"]["ci95"])

    def test_task_bootstrap_is_deterministic_and_separates_the_flaky_false_acceptance_drop(self):
        u = up(self.sw, "flaky", "size", {"agents": 1, "budget": 4}, {"agents": 2, "budget": 4})
        again = do_sweep(workers=("flaky",), budgets=(4,), seeds=3)
        u2 = up(again, "flaky", "size", {"agents": 1, "budget": 4}, {"agents": 2, "budget": 4})
        self.assertEqual(u["taskBootstrap"], u2["taskBootstrap"])
        fa = u["taskBootstrap"]["falseAcceptance"]
        self.assertLess(fa["ci95Pts"][1], 0)
        self.assertLess(fa["ci95Pts"][0], fa["diffPts"])
        self.assertEqual(fa["diffPts"], u["falseAcceptance"]["diffPts"])

    def test_a_trial_pair_gain_that_the_task_bootstrap_cannot_confirm_is_not_called_measured(self):
        delta = {"verdict": "B higher", "diffPts": 7.1}
        boot = {"completion": {"diffPts": 7.1, "ci95Pts": [0.0, 15.9]}}
        out = sweep._gate_on_bootstrap(dict(delta), boot, "completion")
        self.assertEqual(out["verdict"], sweep.NO_DIFFERENCE)
        self.assertIn("task bootstrap", out["verdictNote"])
        firm = {"completion": {"diffPts": 48.2, "ci95Pts": [33.5, 62.4]}}
        self.assertEqual(sweep._gate_on_bootstrap(dict(delta), firm, "completion")["verdict"], "B higher")
        self.assertEqual(sweep._gate_on_bootstrap(dict(delta), None, "completion")["verdict"], "B higher")

    def test_flaky_draws_are_reported_and_match_the_unreviewed_false_acceptances(self):
        d = self.sw["flakyDraws"]
        self.assertEqual((d["pLie"], d["draws"]), (0.5, 51))
        self.assertEqual(d["lies"], cell(self.sw, "flaky", 1, 4)["falseAcceptance"]["count"])
        self.assertIsNone(do_sweep(workers=("competent",), budgets=(4,))["flakyDraws"])


class RefusalTests(unittest.TestCase):
    def test_command_agents_are_refused(self):
        with self.assertRaises(sweep.SweepError):
            sweep.run_cell(ALL, "command", "strict", 2, 3, 1)
        with self.assertRaises(sweep.SweepError):
            sweep.run_cell(ALL, "competent", "command", 2, 3, 1)

    def test_bad_grid_values_are_refused(self):
        for kw in ({"sizes": (3,)}, {"sizes": (0,)}, {"budgets": (0,)}, {"budgets": (-1,)}, {"budgets": (True,)}, {"workers": ()}, {"seeds": 0}, {"budgets": ("3",)}, {"budgets": (2.5,)}):
            with self.subTest(kw=kw):
                with self.assertRaises((sweep.SweepError, ValueError, TypeError)):
                    do_sweep(**{"workers": ("competent",), "budgets": (2,), **kw})

    def test_unknown_worker_is_refused(self):
        with self.assertRaises(ValueError):
            sweep.run_cell(ALL, "nobody", "strict", 2, 3, 1)


class CliTests(unittest.TestCase):
    ARGS = ("team-sweep", "--tasks", str(TASKS), "--worker", "flaky", "--budget", "1", "--budget", "4", "--seeds", "2")

    def test_json_output(self):
        code, out, _ = cli(*self.ARGS, "--json")
        self.assertEqual(code, 0)
        sw = json.loads(out)
        self.assertEqual(sw["schema"], sweep.SWEEP_SCHEMA)
        self.assertEqual(len(sw["cells"]), 4)

    def test_markdown_and_text_output(self):
        code, out, _ = cli(*self.ARGS, "--md")
        self.assertEqual(code, 0)
        self.assertIn("| worker | agents | budget |", out)
        self.assertIn("34 trials per cell", out)
        code, out, _ = cli(*self.ARGS)
        self.assertEqual(code, 0)
        self.assertIn("agents=2 budget=4", out)

    def test_files_are_written_only_with_apply(self):
        with tempfile.TemporaryDirectory() as d:
            js, md = Path(d) / "s.json", Path(d) / "s.md"
            code, _, err = cli(*self.ARGS, "--out", str(js), "--md-out", str(md))
            self.assertEqual(code, 0)
            self.assertIn("dry-run", err)
            self.assertFalse(js.exists() or md.exists())
            code, _, _ = cli(*self.ARGS, "--out", str(js), "--md-out", str(md), "--apply")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(js.read_text())["schema"], sweep.SWEEP_SCHEMA)
            self.assertIn("Step-ups", md.read_text())

    def test_bad_input_is_exit_1(self):
        base = ("team-sweep", "--tasks", str(TASKS), "--worker", "competent", "--budget", "2")
        for extra in (("--size", "3"), ("--budget", "0"), ("--seeds", "0"), ("--worker", "command"), ("--reviewer", "command"), ("--worker", "nobody")):
            with self.subTest(extra=extra):
                code, out, err = cli(*base, *extra)
                self.assertEqual(code, 1, (out, err))
                self.assertTrue(err.startswith("error:"))

    def test_a_task_set_that_fails_a_control_prints_no_sweep(self):
        row = json.loads(TASKS.read_text().splitlines()[0])
        row["solution"] = {"nothing.txt": "x\n"}
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.jsonl"
            bad.write_text(json.dumps(row) + "\n")
            code, out, err = cli("team-sweep", "--tasks", str(bad), "--worker", "competent", "--budget", "2")
        self.assertIn(code, (1, 3))
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
