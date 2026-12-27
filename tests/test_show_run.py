"""Tests for tools/show_run.py. Run: python3 -m unittest discover -s tests"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "tools"))

import show_run  # noqa: E402
from eval_bench.cli import main as bench  # noqa: E402

CONTEXT_TASKS = ROOT / "fixtures" / "tasks" / "context-v1.jsonl"
TEAM_TASKS = ROOT / "tasks" / "team" / "team-v1.jsonl"


def call(fn, *argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = fn(list(argv))
    return code, out.getvalue(), err.getvalue()


class ShowRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        d = Path(cls.tmp.name)
        cls.context = d / "context.json"
        cls.report = d / "report.json"
        code = call(bench, "run", "--tasks", str(CONTEXT_TASKS), "--policy", "compact", "--budget", "400", "--out", str(cls.context), "--apply")[0]
        assert code == 0
        code = call(
            bench, "team-run", "--tasks", str(TEAM_TASKS), "--config", "liar+rubber", "--config", "competent+strict", "--out", str(cls.report), "--apply"
        )[0]
        assert code == 0

    def test_context_run_lists_every_task_with_its_verdict(self):
        code, out, _ = call(show_run.main, str(self.context))
        self.assertEqual(code, 0)
        self.assertIn("context run: policy=compact model=lookup budget=400", out)
        self.assertIn("recent-01  kind=recent  verdict=pass", out)
        self.assertIn("30 of 30 tasks shown", out)
        self.assertIn("no step-by-step transcript", out)

    def test_context_filters_by_outcome_and_task(self):
        saved = json.loads(self.context.read_text(encoding="utf-8"))
        wrong = sum(1 for r in saved["results"] if r["outcome"] == "wrong")
        self.assertGreater(wrong, 0)
        _, out, _ = call(show_run.main, str(self.context), "--outcome", "wrong")
        self.assertIn(f"{wrong} of 30 tasks shown", out)
        self.assertNotIn("verdict=pass", out)
        _, out, _ = call(show_run.main, str(self.context), "--task", "recent-01")
        self.assertIn("1 of 30 tasks shown", out)

    def test_team_report_shows_each_run_with_steps_and_verdict(self):
        code, out, _ = call(show_run.main, str(self.report))
        self.assertEqual(code, 0)
        self.assertIn("team run: config=liar+rubber", out)
        self.assertIn("team run: config=competent+strict", out)
        self.assertIn("fix-clamp  seed=0  verdict=false_acceptance  steps=1", out)
        self.assertIn("fix-clamp  seed=0  verdict=completed", out)

    def test_team_filters(self):
        _, out, _ = call(show_run.main, str(self.report), "--run", "liar+rubber", "--outcome", "false_acceptance")
        self.assertIn("17 of 17 trials shown", out)
        self.assertNotIn("competent+strict", out)
        _, out, _ = call(show_run.main, str(self.report), "--run", "competent+strict", "--outcome", "false_acceptance")
        self.assertIn("0 of 17 trials shown", out)

    def test_the_counts_match_the_stored_summary(self):
        saved = json.loads(self.report.read_text(encoding="utf-8"))
        liar = next(r for r in saved["runs"] if r["config"] == "liar+rubber")
        _, out, _ = call(show_run.main, str(self.report), "--run", "liar+rubber", "--outcome", "false_acceptance")
        self.assertIn(f"{liar['summary']['counts']['false_acceptance']} of {liar['summary']['n']} trials shown", out)


class RefusalTests(unittest.TestCase):
    def check(self, content, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            p.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            return call(show_run.main, str(p), *extra)

    def test_garbage_and_wrong_types_exit_1_with_no_output(self):
        for content in ("not json", "[]", "null", "42", '{"schema": "other@1"}', {}):
            code, out, err = self.check(content)
            self.assertEqual((code, out), (1, ""), content)
            self.assertIn("error:", err)

    def test_missing_file_exits_1(self):
        self.assertEqual(call(show_run.main, "/nonexistent/run.json")[0], 1)

    def test_rows_of_the_wrong_shape_exit_1(self):
        bad = [
            {"schema": show_run.CONTEXT_SCHEMA, "results": "x"},
            {"schema": show_run.CONTEXT_SCHEMA, "results": [1]},
            {"schema": show_run.CONTEXT_SCHEMA, "results": [{"id": "a"}]},
            {"schema": show_run.CONTEXT_SCHEMA, "results": [{"outcome": "pass"}]},
            {"schema": show_run.TEAM_RUN_SCHEMA, "trials": None},
            {"schema": show_run.TEAM_RUN_SCHEMA, "trials": [{"outcome": "failed"}]},
            {"schema": show_run.TEAM_REPORT_SCHEMA, "runs": [1]},
            {"schema": show_run.TEAM_REPORT_SCHEMA, "runs": [{"schema": "other"}]},
        ]
        for content in bad:
            code, out, _ = self.check(content)
            self.assertEqual((code, out), (1, ""), content)

    def test_unknown_run_name_and_misplaced_run_flag_exit_1(self):
        report = {"schema": show_run.TEAM_REPORT_SCHEMA, "runs": [{"schema": show_run.TEAM_RUN_SCHEMA, "config": "a+b", "trials": []}]}
        code, _, err = self.check(report, "--run", "nope")
        self.assertEqual(code, 1)
        self.assertIn("no run named", err)
        ctx = {"schema": show_run.CONTEXT_SCHEMA, "results": []}
        self.assertEqual(self.check(ctx, "--run", "x")[0], 1)

    def test_an_empty_list_is_shown_as_zero_not_refused(self):
        code, out, _ = self.check({"schema": show_run.CONTEXT_SCHEMA, "results": []})
        self.assertEqual(code, 0)
        self.assertIn("0 of 0 tasks shown", out)


if __name__ == "__main__":
    unittest.main()
