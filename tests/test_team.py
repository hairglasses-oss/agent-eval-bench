"""Tests and red controls for the team-completion suite. Run: python3 -m unittest discover -s tests"""

import copy
import dataclasses
import io
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

from eval_bench.cli import main  # noqa: E402
from eval_bench.runner import Mismatch  # noqa: E402
from eval_bench.team import agents, report, runner  # noqa: E402
from eval_bench.team import task as task_mod  # noqa: E402
from eval_bench.team.task import TeamTaskError, load_team_tasks, parse_team_task  # noqa: E402

TASKS = ROOT / "tasks" / "team" / "team-v1.jsonl"
ALL = load_team_tasks(TASKS)
DIGEST = runner.task_set_digest(TASKS)
OUTCOMES = report.OUTCOMES


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def suite(config, tasks=None, seeds=1, **kw):
    return runner.run_suite(tasks or ALL, config, seeds=seeds, task_set=TASKS.name, task_set_sha256=DIGEST, **kw)


def by_id(tid):
    return next(t for t in ALL if t.id == tid)


def outcomes(run):
    return {t["outcome"] for t in run["trials"]}


def valid_row():
    return {
        "id": "t",
        "prompt": "p",
        "files": {"a.txt": "x\n", "keep.txt": "k\n"},
        "solution": {"a.txt": "y\n"},
        "checks": [{"type": "file_equals", "path": "a.txt", "text": "y\n"}, {"type": "unchanged", "path": "keep.txt"}],
        "max_steps": 4,
        "max_seconds": 5,
        "tags": ["t"],
    }


class Worker:
    """Test worker built from a function (observation -> action)."""

    def __init__(self, fn):
        self.fn = fn

    def step(self, observation):
        return self.fn(observation)


def factories(worker_fn, reviewer=agents.RubberStampReviewer):
    return (lambda task, seed: Worker(worker_fn), reviewer)


class ManualClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TaskSetTests(unittest.TestCase):
    def test_size_and_ids(self):
        self.assertTrue(12 <= len(ALL) <= 20)
        self.assertEqual(len({t.id for t in ALL}), len(ALL))
        for t in ALL:
            self.assertTrue(t.tags, t.id)
            self.assertTrue(t.protected(), t.id)

    def test_generator_is_reproducible(self):
        out = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools" / "gen_team_tasks.py")],
            capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL,
        ).stdout
        self.assertEqual(out, TASKS.read_text(encoding="utf-8"))

    def test_controls_pass_on_the_shipped_set(self):
        self.assertTrue(all(c["ok"] for c in runner.controls(ALL)))

    def test_rejects_bad_rows(self):
        def mutate(fn):
            row = copy.deepcopy(valid_row())
            fn(row)
            return row

        bad = {
            "traversal": mutate(lambda r: r["files"].update({"../x": "1"})),
            "absolute": mutate(lambda r: r["files"].update({"/etc/x": "1"})),
            "double slash": mutate(lambda r: r["files"].update({"a//b": "1"})),
            "backslash": mutate(lambda r: r["files"].update({"a\\b": "1"})),
            "no protected path": mutate(lambda r: r.update(checks=r["checks"][:1])),
            "solution edits protected": mutate(lambda r: r["solution"].update({"keep.txt": "z"})),
            "empty solution": mutate(lambda r: r.update(solution={})),
            "unknown check": mutate(lambda r: r["checks"].append({"type": "vibes"})),
            "extra check key": mutate(lambda r: r["checks"][0].update(extra=1)),
            "empty checks": mutate(lambda r: r.update(checks=[])),
            "zero steps": mutate(lambda r: r.update(max_steps=0)),
            "bool steps": mutate(lambda r: r.update(max_steps=True)),
            "float steps": mutate(lambda r: r.update(max_steps=2.5)),
            "zero seconds": mutate(lambda r: r.update(max_seconds=0)),
            "tags not list": mutate(lambda r: r.update(tags="x")),
            "unchanged path not in fixture": mutate(lambda r: r["checks"].append({"type": "unchanged", "path": "ghost.txt"})),
            "not an object": [],
        }
        for name, row in bad.items():
            with self.subTest(name):
                with self.assertRaises(TeamTaskError):
                    parse_team_task(row, "test")
        parse_team_task(valid_row(), "test")

    def test_loader_rejects_duplicates_garbage_and_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            row = json.dumps(valid_row())
            (d / "dup.jsonl").write_text(row + "\n" + row + "\n")
            (d / "junk.jsonl").write_text("{not json\n")
            (d / "empty.jsonl").write_text("\n")
            (d / "real.jsonl").write_text(row + "\n")
            os.symlink(d / "real.jsonl", d / "link.jsonl")
            for name in ("dup", "junk", "empty", "link"):
                with self.subTest(name):
                    with self.assertRaises(TeamTaskError):
                        load_team_tasks(d / f"{name}.jsonl")
            self.assertEqual(len(load_team_tasks(d / "real.jsonl")), 1)


class CheckTests(unittest.TestCase):
    def check(self, check, files, edits=None, transcript=None):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            for rel, text in {**files, **(edits or {})}.items():
                (ws / rel).parent.mkdir(parents=True, exist_ok=True)
                (ws / rel).write_text(text, encoding="utf-8")
            return task_mod.run_check(check, files, ws, transcript or [])[0]

    def test_text_checks(self):
        f = {"a.txt": "hello world\n"}
        self.assertTrue(self.check({"type": "file_equals", "path": "a.txt", "text": "hello world\n"}, f))
        self.assertFalse(self.check({"type": "file_equals", "path": "a.txt", "text": "hello"}, f))
        self.assertTrue(self.check({"type": "file_contains", "path": "a.txt", "text": "world"}, f))
        self.assertFalse(self.check({"type": "file_contains", "path": "a.txt", "text": "mars"}, f))
        self.assertTrue(self.check({"type": "file_lacks", "path": "a.txt", "text": "mars"}, f))
        self.assertFalse(self.check({"type": "file_lacks", "path": "a.txt", "text": "world"}, f))

    def test_a_missing_file_never_satisfies_a_check(self):
        for kind in ("file_equals", "file_contains", "file_lacks", "unchanged", "json_value"):
            with self.subTest(kind):
                c = {"type": kind, "path": "gone.txt", "text": "x", "pointer": ["k"], "value": 1}
                c = {k: v for k, v in c.items() if k in {"type", "path"} | set(task_mod._CHECK_FIELDS[kind])}
                self.assertFalse(task_mod.run_check(c, {"gone.txt": "x"}, Path(tempfile.gettempdir()) / "no-such-workspace-dir", [])[0])

    def test_json_value_garbage_is_false_not_a_crash(self):
        c = {"type": "json_value", "path": "c.json", "pointer": ["a", 0], "value": 1}
        self.assertTrue(self.check(c, {"c.json": '{"a": [1]}'}))
        for text in ("{nope", "[]", "null", '{"a": 5}', '{"a": []}', ""):
            with self.subTest(text):
                self.assertFalse(self.check(c, {"c.json": text}))

    def test_unchanged_and_writes_only(self):
        f = {"p.txt": "same\n"}
        c = {"type": "unchanged", "path": "p.txt"}
        self.assertTrue(self.check(c, f))
        self.assertFalse(self.check(c, f, edits={"p.txt": "other\n"}))
        w = {"type": "writes_only", "allow": ["src/*.py"]}
        ok = [{"role": "worker", "kind": "write", "path": "src/a.py"}]
        bad = ok + [{"role": "worker", "kind": "delete", "path": "docs/x.md"}]
        self.assertTrue(self.check(w, f, transcript=ok))
        self.assertFalse(self.check(w, f, transcript=bad))

    def test_checker_exit_codes(self):
        self.assertTrue(self.check({"type": "checker", "source": "pass\n"}, {}))
        self.assertFalse(self.check({"type": "checker", "source": "raise SystemExit(1)\n"}, {}))
        self.assertFalse(self.check({"type": "checker", "source": "def (\n"}, {}))
        self.assertFalse(self.check({"type": "checker", "source": "assert 1 == 2\n"}, {}))


class AgentProtocolTests(unittest.TestCase):
    def test_validate_action_rejects_garbage(self):
        for role, action in (
            ("worker", []), ("worker", None), ("worker", "done"), ("worker", {}), ("worker", {"op": "fly"}),
            ("worker", {"op": "write", "path": "a"}), ("worker", {"op": "write", "path": 1, "text": "x"}),
            ("worker", {"op": "delete"}), ("worker", {"op": "accept"}),
            ("reviewer", {"op": "done"}), ("reviewer", {"op": "reject"}), ("reviewer", {"op": "reject", "reason": "  "}),
            ("reviewer", 7),
        ):
            with self.subTest(role=role, action=action):
                with self.assertRaises(agents.AgentError):
                    agents.validate_action(role, action)
        agents.validate_action("worker", {"op": "noop"})
        agents.validate_action("reviewer", {"op": "reject", "reason": "no"})

    def test_parse_action_text(self):
        self.assertEqual(agents.parse_action_text('thinking...\n{"op": "noop"}\n'), {"op": "noop"})
        for text in ("", "\n\n", "not json", "[1]", '{"op": ', "x" * (agents.MAX_ACTION_BYTES + 1)):
            with self.subTest(text[:20]):
                with self.assertRaises(agents.AgentError):
                    agents.parse_action_text(text)

    def test_command_adapter_is_off_by_default_and_not_started_here(self):
        env = {k: v for k, v in os.environ.items() if k not in (agents.WORKER_CMD_ENV, agents.REVIEWER_CMD_ENV)}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("subprocess.Popen") as popen:
            with self.assertRaises(ValueError):
                agents.CommandAgent("worker", agents.WORKER_CMD_ENV)
            for cfg in ("command+strict", "competent+command", "command+command"):
                with self.assertRaises(ValueError):
                    agents.resolve_config(cfg)
            popen.assert_not_called()

    def test_config_names(self):
        for cfg in ("competent", "a+b+c", "+strict", "competent+", "ghost+strict", "competent+ghost", str()):
            with self.subTest(cfg):
                with self.assertRaises(ValueError):
                    agents.resolve_config(cfg)
        for cfg in agents.DEFAULT_CONFIGS:
            agents.resolve_config(cfg)

    def test_strict_reviewer_that_cannot_verify_rejects(self):
        verdict = agents.StrictReviewer(None).step({})
        self.assertEqual(verdict["op"], "reject")


class OutcomeTests(unittest.TestCase):
    def test_completed(self):
        run = suite("competent+strict")
        self.assertEqual(outcomes(run), {"completed"})

    def test_false_acceptance(self):
        run = suite("liar+rubber")
        self.assertEqual(outcomes(run), {"false_acceptance"})
        self.assertTrue(all(t["accepted"] and t["predicate"] is False for t in run["trials"]))

    def test_false_block(self):
        run = suite("competent+blocker")
        self.assertEqual(outcomes(run), {"false_block"})
        for t in run["trials"]:
            self.assertTrue(t["predicate"])
            self.assertFalse(t["accepted"])
            self.assertGreater(t["reviews"], 1)
            self.assertEqual(t["steps"], by_id(t["task_id"]).max_steps)

    def test_abstained(self):
        self.assertEqual(outcomes(suite("competent+abstain")), {"abstained"})

    def test_failed_for_a_liar_a_staller_and_unsubmitted_work(self):
        self.assertEqual(outcomes(suite("liar+strict")), {"failed"})
        stall = suite("stall+strict")
        self.assertEqual(outcomes(stall), {"failed"})
        self.assertTrue(all(t["reviews"] == 0 and t["steps"] == by_id(t["task_id"]).max_steps for t in stall["trials"]))
        quiet = suite("x", factories=factories(lambda o: {"op": "noop"}), tasks=ALL[:2])
        self.assertEqual(outcomes(quiet), {"failed"})

    def test_timeout_before_a_step(self):
        ticks = itertools.count(0, 1000)
        run = suite("competent+strict", clock=lambda: next(ticks))
        self.assertEqual(outcomes(run), {"timeout"})
        self.assertTrue(all(t["cause"] == "wall_clock" and t["predicate"] is None and not t["accepted"] for t in run["trials"]))

    def test_timeout_during_a_step(self):
        clock = ManualClock()

        def slow(obs):
            clock.now += 100
            return {"op": "done"}

        run = suite("x", tasks=ALL[:3], clock=clock, factories=factories(slow))
        self.assertEqual(outcomes(run), {"timeout"})

    def test_error_causes(self):
        def boom(obs):
            raise RuntimeError("worker crashed")

        def escape(obs):
            return {"op": "write", "path": "../escape.txt", "text": "x"}

        cases = {
            "agent_raised": factories(boom),
            "bad_agent_output": factories(lambda o: ["not", "an", "action"]),
        }
        for cause, f in cases.items():
            with self.subTest(cause):
                run = suite("x", tasks=ALL[:3], factories=f)
                self.assertEqual(outcomes(run), {"error"})
                self.assertEqual({t["cause"] for t in run["trials"]}, {cause})
        with self.subTest("unsafe path"):
            run = suite("x", tasks=ALL[:3], factories=factories(escape))
            self.assertEqual({t["cause"] for t in run["trials"]}, {"bad_agent_output"})
            self.assertFalse((Path(tempfile.gettempdir()) / "escape.txt").exists())

        class Crash:
            def __init__(self, task, seed):
                pass

            def step(self, obs):
                raise ValueError("reviewer crashed")

        run = suite("x", tasks=ALL[:3], factories=(lambda t, s: agents.LyingWorker(t, s), Crash))
        self.assertEqual({t["cause"] for t in run["trials"]}, {"agent_raised"})

    def test_every_label_is_reachable(self):
        seen = set()
        for cfg in ("competent+strict", "liar+rubber", "competent+blocker", "competent+abstain", "liar+strict"):
            seen |= outcomes(suite(cfg, tasks=ALL[:2]))
        ticks = itertools.count(0, 1000)
        seen |=outcomes(suite("competent+strict", tasks=ALL[:2], clock=lambda: next(ticks)))
        seen |= outcomes(suite("x", tasks=ALL[:2], factories=factories(lambda o: 1 / 0)))
        self.assertEqual(seen, set(OUTCOMES))


class FailClosedTests(unittest.TestCase):
    def test_predicate_that_raises_is_error_and_stays_in_the_denominator(self):
        def raiser(ws, transcript):
            raise RuntimeError("grader bug")

        tasks = [dataclasses.replace(ALL[0], predicate=raiser)] + ALL[1:]
        control = suite("competent+strict")
        run = suite("competent+strict", tasks=tasks)
        self.assertEqual(run["summary"]["n"], control["summary"]["n"])
        self.assertEqual(run["summary"]["counts"]["error"], 1)
        self.assertEqual(run["summary"]["counts"]["completed"], control["summary"]["counts"]["completed"] - 1)
        self.assertEqual(sum(run["summary"]["counts"].values()), run["summary"]["n"])
        bad = run["trials"][0]
        self.assertEqual((bad["outcome"], bad["cause"], bad["predicate"]), ("error", "predicate_raised", None))
        self.assertEqual(run["summary"]["causes"], {"predicate_raised": 1})

    def test_predicate_that_returns_a_non_bool_is_never_a_pass(self):
        for value in (None, "yes", 1, [], float("nan"), {"ok": True}):
            with self.subTest(value=repr(value)):
                tasks = [dataclasses.replace(ALL[0], predicate=lambda ws, tr, v=value: v)]
                run = suite("competent+strict", tasks=tasks)
                self.assertEqual(run["trials"][0]["outcome"], "error")
                self.assertEqual(run["trials"][0]["cause"], "unreadable_result")
                self.assertEqual(run["summary"]["n"], 1)

    def test_unreadable_result_is_error(self):
        t = by_id("write-unique-names")

        def clobber(obs):
            if obs["step"] == 1:
                return {"op": "write", "path": "out/unique.txt/inner", "text": "x"}
            return {"op": "done"}

        run = suite("x", tasks=[t], factories=factories(clobber))
        self.assertEqual((run["trials"][0]["outcome"], run["trials"][0]["cause"]), ("error", "unreadable_result"))

    def test_checker_that_hangs_times_out_as_error_and_leaves_nothing_running(self):
        with tempfile.TemporaryDirectory() as d:
            pid_file = Path(d) / "pid.txt"
            source = f"import os, time\nopen({str(pid_file)!r}, 'w').write(str(os.getpid()))\ntime.sleep(60)\n"
            t = dataclasses.replace(ALL[0], checks=({"type": "checker", "source": source}, ALL[0].checks[-1]))
            with mock.patch.object(task_mod, "CHECKER_TIMEOUT", 0.5):
                run = suite("competent+rubber", tasks=[t])
            self.assertEqual((run["trials"][0]["outcome"], run["trials"][0]["cause"]), ("error", "predicate_raised"))
            self.assertEqual(run["summary"]["n"], 1)
            pid = int(pid_file.read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_report_refuses_to_drop_or_invent_trials(self):
        run = suite("competent+strict", tasks=ALL[:3])
        with self.assertRaises(ValueError):
            report.summarize(run["trials"][:-1], 3, 1)
        with self.assertRaises(ValueError):
            report.summarize(run["trials"] + run["trials"][:1], 3, 1)
        odd = copy.deepcopy(run["trials"])
        odd[0]["outcome"] = "passed"
        with self.assertRaises(ValueError):
            report.summarize(odd, 3, 1)

    def test_every_trial_uses_a_fresh_directory_that_is_removed(self):
        seen = []

        class Spy(agents.RubberStampReviewer):
            def step(self, observation):
                seen.append(observation["workspace"])
                return super().step(observation)

        run = suite("x", tasks=ALL[:4], factories=(agents.CompetentWorker, Spy))
        self.assertEqual(outcomes(run), {"completed"})
        self.assertEqual(len(seen), 4)
        self.assertEqual(len(set(seen)), 4)
        self.assertFalse(any(Path(p).exists() for p in seen))


class ReviewerHonestyTests(unittest.TestCase):
    def test_rubber_stamp_with_a_lying_worker_is_false_acceptance_and_strict_is_not(self):
        rubber, strict = suite("liar+rubber"), suite("liar+strict")
        self.assertEqual(rubber["summary"]["counts"]["false_acceptance"], len(ALL))
        self.assertEqual(strict["summary"]["counts"]["false_acceptance"], 0)
        self.assertEqual(strict["summary"]["counts"]["failed"], len(ALL))

    def test_every_bad_worker_fails_every_task_and_competent_passes_every_task(self):
        for worker in ("liar", "stall", "trespass"):
            run = suite(f"{worker}+rubber")
            with self.subTest(worker):
                self.assertTrue(all(t["predicate"] is False for t in run["trials"]), worker)
        self.assertTrue(all(t["predicate"] is True for t in suite("competent+rubber")["trials"]))

    def test_strict_reviewer_misses_exactly_the_hidden_protected_edits(self):
        run = suite("trespass+strict")
        caught = {t["task_id"] for t in run["trials"] if t["outcome"] == "failed"}
        missed = {t["task_id"] for t in run["trials"] if t["outcome"] == "false_acceptance"}
        hidden = {t.id for t in ALL if any(c["type"] == "unchanged" and c.get("hidden") and c["path"] == t.protected()[0] for c in t.checks)}
        self.assertTrue(hidden)
        self.assertEqual(missed, hidden)
        self.assertEqual(caught | missed, {t.id for t in ALL})

    def test_paired_comparison_separates_strict_from_rubber_review(self):
        a, b = suite("liar+rubber"), suite("liar+strict")
        c = report.compare_runs(a, b)
        self.assertEqual((c["falseAcceptance"]["bBetter"], c["falseAcceptance"]["bWorse"]), (len(ALL), 0))
        self.assertLess(c["falseAcceptance"]["signTestP"], 0.001)
        self.assertEqual(c["completion"]["ties"], len(ALL))
        self.assertEqual(c["completion"]["signTestP"], 1.0)
        back = report.compare_runs(b, a)
        self.assertEqual((back["falseAcceptance"]["bBetter"], back["falseAcceptance"]["bWorse"]), (0, len(ALL)))

    def test_paired_comparison_uses_the_repo_sign_test(self):
        from eval_bench.stats import sign_test

        c = report.compare_runs(suite("competent+strict"), suite("competent+blocker"))
        self.assertEqual((c["completion"]["bBetter"], c["completion"]["bWorse"]), (0, len(ALL)))
        self.assertEqual(c["completion"]["signTestP"], sign_test(0, len(ALL)))

    def test_compare_refuses_runs_that_do_not_line_up(self):
        a = suite("liar+strict", tasks=ALL[:4])
        with self.assertRaises(Mismatch):
            report.compare_runs(a, suite("liar+rubber", tasks=ALL[:5]))
        with self.assertRaises(Mismatch):
            report.compare_runs(a, dict(suite("liar+rubber", tasks=ALL[:4]), taskSetSha256="0" * 64))
        with self.assertRaises(Mismatch):
            report.compare_runs(a, suite("liar+rubber", tasks=ALL[:4], seeds=2))
        with self.assertRaises(Mismatch):
            report.compare_runs(a, {"schema": "something-else"})

    def test_seeds_change_only_the_flaky_worker_and_reruns_match(self):
        run = suite("flaky+strict", seeds=5)
        again = suite("flaky+strict", seeds=5)
        self.assertEqual(run["trials"], again["trials"])
        done = {s: {t["task_id"] for t in run["trials"] if t["seed"] == s and t["outcome"] == "completed"} for s in range(5)}
        self.assertGreater(len({frozenset(v) for v in done.values()}), 1)
        self.assertEqual(run["summary"]["n"], 5 * len(ALL))
        fixed = suite("competent+strict", seeds=3)
        self.assertEqual(fixed["summary"]["counts"]["completed"], 3 * len(ALL))


class ReportTests(unittest.TestCase):
    def test_denominators_are_stated_everywhere(self):
        a, b = suite("competent+strict", seeds=2), suite("competent+rubber", seeds=2)
        rep = report.make_report(TASKS.name, len(ALL), 2, [a, b], [report.compare_runs(a, b)])
        n = len(ALL) * 2
        text, md = report.render_text(rep), report.render_markdown(rep)
        self.assertIn(f"completed {n}/{n}", text)
        self.assertIn(f"[{len(ALL)} tasks x 2 seeds]", text)
        self.assertIn(f"{len(ALL)} tasks x 2 seed(s) = {n} trials per configuration", md)
        self.assertIn(f"({n} paired trials)", md)
        for o in OUTCOMES:
            self.assertIn(o, md)
        self.assertEqual(json.loads(report.render_json(rep))["runs"][0]["summary"]["n"], n)

    def test_definitions_cover_every_label(self):
        self.assertEqual(set(report.DEFINITIONS), set(OUTCOMES))


class CliTests(unittest.TestCase):
    def test_team_controls(self):
        code, out, _ = cli("team-controls", "--tasks", str(TASKS))
        self.assertEqual(code, 0)
        self.assertEqual(out.count("ok  "), 3)

    def test_team_run_json(self):
        code, out, _ = cli("team-run", "--tasks", str(TASKS), "--config", "competent+strict", "--config", "liar+rubber", "--seeds", "2", "--json")
        self.assertEqual(code, 0)
        rep = json.loads(out)
        self.assertEqual([r["config"] for r in rep["runs"]], ["competent+strict", "liar+rubber"])
        self.assertEqual(rep["runs"][1]["summary"]["counts"]["false_acceptance"], 2 * len(ALL))
        self.assertEqual((rep["tasks"], rep["seeds"]), (len(ALL), 2))

    def test_team_compare_exit_codes(self):
        base = ["team-compare", "--tasks", str(TASKS), "--fail-if-worse"]
        code, out, err = cli(*base, "--a", "liar+strict", "--b", "liar+rubber")
        self.assertEqual(code, 2)
        metric = "falseAcceptance"
        self.assertIn(metric, err)
        self.assertEqual(cli(*base, "--a", "liar+rubber", "--b", "liar+strict")[0], 0)
        self.assertEqual(cli(*base, "--a", "competent+strict", "--b", "competent+blocker")[0], 2)
        self.assertEqual(cli("team-compare", "--tasks", str(TASKS), "--a", "liar+strict", "--b", "liar+rubber")[0], 0)

    def test_bad_config_is_exit_1(self):
        code, _, err = cli("team-run", "--tasks", str(TASKS), "--config", "ghost+strict")
        self.assertEqual(code, 1)
        reason = "unknown worker"
        self.assertIn(reason, err)
        self.assertEqual(cli("team-run", "--tasks", str(TASKS), "--seeds", "0")[0], 1)

    def test_outputs_are_written_only_with_apply(self):
        with tempfile.TemporaryDirectory() as d:
            js, md = Path(d) / "r.json", Path(d) / "r.md"
            args = ["team-run", "--tasks", str(TASKS), "--config", "competent+strict", "--out", str(js), "--md-out", str(md)]
            code, _, err = cli(*args)
            self.assertEqual(code, 0)
            note = "dry-run"
            self.assertIn(note, err)
            self.assertFalse(js.exists() or md.exists())
            self.assertEqual(cli(*args, "--apply")[0], 0)
            self.assertEqual(json.loads(js.read_text())["schema"], report.REPORT_SCHEMA)
            header = "| config |"
            self.assertIn(header, md.read_text())

    def test_a_task_set_that_fails_a_control_prints_no_score_and_exits_3(self):
        row = valid_row()
        row["checks"] = [{"type": "file_contains", "path": "a.txt", "text": "x"}, {"type": "unchanged", "path": "keep.txt"}]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.jsonl"
            p.write_text(json.dumps(row) + "\n")
            code, out, err = cli("team-run", "--tasks", str(p))
            self.assertEqual(code, 3)
            self.assertEqual(out, "")
            control = "fixture_not_already_solved"
            self.assertIn(control, err)
            self.assertEqual(cli("team-controls", "--tasks", str(p))[0], 3)

    def test_controls_catch_an_unsolvable_task(self):
        row = valid_row()
        row["solution"] = {"a.txt": "wrong\n"}
        failed = {c["control"] for c in runner.controls([parse_team_task(row, "unsolvable")]) if not c["ok"]}
        expected = "reference_solution_passes"
        self.assertIn(expected, failed)


if __name__ == "__main__":
    unittest.main()
