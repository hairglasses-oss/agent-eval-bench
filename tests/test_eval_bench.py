"""Unit tests and red controls for eval_bench. Run: python3 -m unittest discover -s tests"""

import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

from eval_bench import models, policies  # noqa: E402
from eval_bench.cli import main  # noqa: E402
from eval_bench.grade import grade  # noqa: E402
from eval_bench.runner import ControlFailure, Mismatch, compare, require_controls, run  # noqa: E402
from eval_bench.stats import sign_test, wilson  # noqa: E402
from eval_bench.tasks import Task, TaskFileError, Turn, load_tasks, parse_task  # noqa: E402

TASKS = ROOT / "fixtures" / "tasks" / "context-v1.jsonl"


def task(**kw):
    base = {
        "id": "t1",
        "kind": "k",
        "turns": [{"role": "user", "content": "Decision: the build tag is ONYX-1."}],
        "question": "What is the build tag?",
        "expect": ["ONYX-1"],
    }
    base.update(kw)
    return parse_task(base, "test")


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TaskFileTests(unittest.TestCase):
    def test_fixture_loads(self):
        tasks = load_tasks(TASKS)
        self.assertEqual(len(tasks), 30)
        self.assertEqual(len({t.id for t in tasks}), 30)

    def test_fixture_is_reproducible(self):
        out = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools" / "gen_context_tasks.py")],
            capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL,
        ).stdout
        self.assertEqual(out, TASKS.read_text(encoding="utf-8"))

    def test_rejects_bad_rows(self):
        bad = [
            {"expect": []},
            {"expect": [""]},
            {"turns": []},
            {"turns": [{"role": "system", "content": "x"}]},
            {"question": ""},
            {"expect": ["A"], "forbid": ["a"]},
        ]
        for patch in bad:
            with self.subTest(patch=patch), self.assertRaises(TaskFileError):
                task(**patch)

    def test_rejects_duplicates_invalid_json_and_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            row = json.dumps({"id": "a", "kind": "k", "turns": [{"role": "user", "content": "x"}], "question": "q", "expect": ["x"]})
            dup = Path(d, "dup.jsonl")
            dup.write_text(row + "\n" + row + "\n")
            with self.assertRaises(TaskFileError):
                load_tasks(dup)
            broken = Path(d, "broken.jsonl")
            broken.write_text("{not json\n")
            with self.assertRaises(TaskFileError):
                load_tasks(broken)
            empty = Path(d, "empty.jsonl")
            empty.write_text("\n")
            with self.assertRaises(TaskFileError):
                load_tasks(empty)
            link = Path(d, "link.jsonl")
            link.symlink_to(TASKS)
            with self.assertRaises(TaskFileError):
                load_tasks(link)


class GradeTests(unittest.TestCase):
    def test_outcomes(self):
        t = task(expect=["NEW-2"], forbid=["OLD-1"])
        self.assertEqual(grade(t, models.Answer("new-2")), "pass")
        self.assertEqual(grade(t, models.Answer("OLD-1")), "wrong")
        self.assertEqual(grade(t, models.Answer("OLD-1 or NEW-2")), "wrong")
        self.assertEqual(grade(t, models.Answer("I don't know")), "missing")
        self.assertEqual(grade(t, models.Answer("   ")), "missing")

    def test_error_never_passes(self):
        t = task()
        self.assertEqual(grade(t, models.Answer("ONYX-1", error="boom")), "error")


class PolicyTests(unittest.TestCase):
    def turns(self, n, words_each=10):
        return [Turn("user", " ".join(["w"] * words_each)) for _ in range(n)]

    def test_truncate_respects_budget(self):
        kept = policies.truncate(self.turns(10), 35)
        self.assertEqual(len(kept), 3)
        self.assertLessEqual(policies.turn_words(kept), 35)

    def test_compact_respects_budget_and_keeps_markers(self):
        turns = [Turn("user", "Decision: the cache tier is RIDGE-7. " + " ".join(["w"] * 40))] + self.turns(20)
        out = policies.compact(turns, 100)
        self.assertLessEqual(policies.turn_words(out), 100)
        self.assertTrue(out[0].content.startswith(policies.COMPACTION_PREFIX))
        self.assertIn("RIDGE-7", out[0].content)

    def test_compact_is_identity_under_budget(self):
        turns = self.turns(3)
        self.assertEqual(policies.compact(turns, 100), turns)

    def test_unknown_policy(self):
        with self.assertRaises(ValueError):
            policies.get_policy("nope")


class StatsTests(unittest.TestCase):
    def test_sign_test_exact_values(self):
        self.assertEqual(sign_test(0, 0), 1.0)
        self.assertAlmostEqual(sign_test(10, 0), 2 / 1024)
        self.assertAlmostEqual(sign_test(5, 5), 1.0)
        self.assertAlmostEqual(sign_test(8, 2), 2 * (1 + 10 + 45) / 1024)

    def test_wilson_bounds(self):
        lo, hi = wilson(30, 30)
        self.assertEqual(hi, 1.0)
        self.assertGreater(lo, 0.85)
        self.assertEqual(wilson(0, 0), (0.0, 0.0))


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tasks = load_tasks(TASKS)

    def _run(self, policy, model=models.lookup):
        return run(self.tasks, policy=policy, budget=400, model=model, model_name="m", task_set="t", task_set_sha256="x")

    def test_expected_tradeoffs(self):
        full = self._run("full")["summary"]
        trunc = self._run("truncate")["summary"]
        comp = self._run("compact")["summary"]
        self.assertEqual(full["counts"]["pass"], 30)
        self.assertEqual(trunc["counts"], {"pass": 10, "wrong": 0, "missing": 20, "error": 0})
        self.assertEqual(comp["counts"], {"pass": 20, "wrong": 5, "missing": 5, "error": 0})
        self.assertEqual(comp["byKind"]["revised_prose"]["pass"], 0)

    def test_compare_is_paired(self):
        c = compare(self._run("truncate"), self._run("compact"))
        self.assertEqual((c["wins"], c["losses"], c["ties"]), (10, 0, 20))
        self.assertLess(c["signTestP"], 0.01)

    def test_compare_refuses_mismatched_runs(self):
        a = self._run("truncate")
        b = dict(self._run("compact"), taskSetSha256="other")
        with self.assertRaises(Mismatch):
            compare(a, b)
        b = self._run("compact")
        b["results"] = b["results"][:-1]
        with self.assertRaises(Mismatch):
            compare(a, b)


class RedControlTests(unittest.TestCase):
    """Each control must fail closed on a task set built to break it."""

    def write(self, d, rows):
        p = Path(d, "tasks.jsonl")
        p.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return p

    def row(self, **kw):
        r = {"id": "r1", "kind": "k", "turns": [{"role": "user", "content": "Decision: the build tag is ONYX-1."}],
             "question": "What is the build tag?", "expect": ["ONYX-1"]}
        r.update(kw)
        return r

    def test_controls_pass_on_fixture(self):
        self.assertTrue(all(c["ok"] for c in require_controls(load_tasks(TASKS))))

    def test_unanswerable_task_fails_controls(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, [self.row(turns=[{"role": "user", "content": "nothing useful"}])])
            with self.assertRaises(ControlFailure):
                require_controls(load_tasks(p))
            code, _, err = cli("run", "--tasks", str(p), "--policy", "full")
            self.assertEqual(code, 3)
            self.assertIn("answerable_with_full_context", err)

    def test_answer_leaking_through_question_fails_controls(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, [self.row(question="What is the build tag?", expect=["build tag"])])
            with self.assertRaises(ControlFailure):
                require_controls(load_tasks(p))

    def test_ab_fail_if_worse(self):
        code, out, err = cli("ab", "--tasks", str(TASKS), "--a", "compact", "--b", "truncate", "--fail-if-worse")
        self.assertEqual(code, 2)
        code, _, _ = cli("ab", "--tasks", str(TASKS), "--a", "truncate", "--b", "compact", "--fail-if-worse")
        self.assertEqual(code, 0)


class CommandModelTests(unittest.TestCase):
    def script(self, d, body):
        p = Path(d, "model.py")
        p.write_text(textwrap.dedent(body))
        return f"{sys.executable} -I {p}"

    def test_command_model_reads_prompt_and_isolates_home(self):
        real_home = Path(os.path.expanduser("~"))
        sentinel = f"eval-bench-sentinel-{os.getpid()}.txt"
        with tempfile.TemporaryDirectory() as d:
            cmd = self.script(d, f"""
                import os, re, sys
                prompt = sys.stdin.read()
                assert os.environ["HOME"] != {str(real_home)!r}
                open(os.path.join(os.environ["HOME"], {sentinel!r}), "w").write("x")
                m = re.findall(r"the build tag is (?:now )?([A-Z0-9-]+)", prompt)
                print(m[-1] if m else "I don't know")
            """)
            model = models.CommandModel(cmd, timeout=30)
            ans = model(task(), [Turn("user", "Decision: the build tag is ONYX-1.")])
            self.assertEqual(ans.text, "ONYX-1")
            self.assertIsNone(ans.error)
            self.assertFalse((real_home / sentinel).exists())

    def test_command_failures_are_errors_not_answers(self):
        with tempfile.TemporaryDirectory() as d:
            failing = models.CommandModel(self.script(d, "import sys; print('ONYX-1'); sys.exit(1)"), timeout=30)
            self.assertEqual(grade(task(), failing(task(), [])), "error")
            slow = models.CommandModel(self.script(d, "import time; time.sleep(5); print('ONYX-1')"), timeout=0.5)
            ans = slow(task(), [])
            self.assertIn("timeout", ans.error)
            self.assertEqual(grade(task(), ans), "error")
            missing = models.CommandModel("/nonexistent/model-binary", timeout=5)
            self.assertEqual(grade(task(), missing(task(), [])), "error")


class CliWriteTests(unittest.TestCase):
    def test_out_is_dry_run_without_apply(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "r.json")
            code, _, err = cli("run", "--tasks", str(TASKS), "--policy", "compact", "--out", str(out))
            self.assertEqual(code, 0)
            self.assertIn("dry-run", err)
            self.assertFalse(out.exists())
            code, _, _ = cli("run", "--tasks", str(TASKS), "--policy", "compact", "--out", str(out), "--apply")
            self.assertEqual(json.loads(out.read_text())["policy"], "compact")
            code, _, err = cli("run", "--tasks", str(TASKS), "--policy", "truncate", "--out", str(out), "--apply")
            self.assertIn("previous copy kept", err)
            self.assertEqual(len(list(Path(d).glob("r.json.bak.*"))), 1)

    def test_refuses_symlinked_out(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d, "target.json")
            target.write_text("{}")
            link = Path(d, "link.json")
            link.symlink_to(target)
            code, _, err = cli("run", "--tasks", str(TASKS), "--policy", "full", "--out", str(link), "--apply")
            self.assertEqual(code, 1)
            self.assertEqual(target.read_text(), "{}")

    def test_saved_runs_compare(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d, "a.json"), Path(d, "b.json")
            cli("run", "--tasks", str(TASKS), "--policy", "truncate", "--out", str(a), "--apply")
            cli("run", "--tasks", str(TASKS), "--policy", "compact", "--out", str(b), "--apply")
            code, out, _ = cli("compare", str(a), str(b), "--json")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["wins"], 10)
            code, _, _ = cli("compare", str(a), str(Path(d, "missing.json")))
            self.assertEqual(code, 4)


if __name__ == "__main__":
    unittest.main()
