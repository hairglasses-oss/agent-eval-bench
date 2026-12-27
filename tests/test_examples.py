"""Tests for the scripts in examples/. Each one is run the way the README says to run it.

Run: python3 -m unittest discover -s tests
"""

import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

from eval_bench.team.task import load_team_tasks  # noqa: E402

TASKS = ROOT / "tasks" / "team" / "team-v1.jsonl"
N_TASKS = len(TASKS.read_text(encoding="utf-8").splitlines())


def run_cli(args, worker_cmd, cwd=ROOT, timeout=240):
    """Run ./bin/eval-bench in its own process group and kill the group when it ends."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("EVAL_BENCH_")}
    env["EVAL_BENCH_TEAM_WORKER_CMD"] = worker_cmd
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "bin" / "eval-bench"), *args],
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()
    return proc.returncode, out, err


def counts(out):
    return json.loads(out)["runs"][0]["summary"]["counts"]


TEAM_RUN = ["team-run", "--tasks", str(TASKS), "--config", "command+strict", "--seeds", "1", "--json"]


class MyWorkerTests(unittest.TestCase):
    def test_readme_form_with_a_relative_script_path_runs_every_task(self):
        # Documented form: python3 examples/my_worker.py, started from the repository root.
        code, out, err = run_cli(TEAM_RUN, "python3 examples/my_worker.py")
        self.assertEqual(code, 0, err)
        got = counts(out)
        self.assertEqual(got["error"], 0, got)
        self.assertEqual(got["failed"], N_TASKS, got)

    def test_relative_path_from_another_directory(self):
        code, out, err = run_cli(TEAM_RUN, "python3 ../examples/my_worker.py", cwd=ROOT / "tests")
        self.assertEqual(code, 0, err)
        self.assertEqual(counts(out)["error"], 0)

    def test_missing_script_is_still_graded_error(self):
        code, out, _ = run_cli(TEAM_RUN, "python3 examples/does_not_exist.py")
        self.assertEqual(code, 0)
        self.assertEqual(counts(out)["error"], N_TASKS)

    def test_rubber_stamp_reviewer_accepts_the_do_nothing_worker(self):
        args = [a if a != "command+strict" else "command+rubber" for a in TEAM_RUN]
        code, out, err = run_cli(args, "python3 examples/my_worker.py")
        self.assertEqual(code, 0, err)
        got = counts(out)
        self.assertEqual(got["false_acceptance"], N_TASKS, got)


def load_example(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "examples" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RealAgentAdapterTests(unittest.TestCase):
    def test_default_stub_runs_end_to_end_and_does_no_work(self):
        code, out, err = run_cli(TEAM_RUN, "python3 examples/real_agent_worker.py")
        self.assertEqual(code, 0, err)
        got = counts(out)
        self.assertEqual(got["error"], 0, got)
        self.assertEqual(got["failed"], N_TASKS, got)

    def test_stub_makes_no_network_or_process_call(self):
        mod = load_example("real_agent_worker")
        self.assertTrue(mod.STUB)
        with mock.patch("socket.socket", side_effect=AssertionError("network used")), mock.patch(
            "subprocess.Popen", side_effect=AssertionError("process started")
        ):
            action = mod.decide({"prompt": "p", "files": {"a.txt": "x\n"}, "step": 1, "feedback": None})
        self.assertEqual(action["op"], "done")
        self.assertIn("stub", action["claim"])

    def test_adapter_writes_each_differing_file_then_says_done(self):
        mod = load_example("real_agent_worker")
        task = load_team_tasks(TASKS)[0]
        files = dict(task.files)
        steps = []
        with mock.patch.object(mod, "ask_agent", return_value=dict(task.solution)):
            for _ in range(len(task.solution) + 2):
                action = mod.decide({"prompt": task.prompt, "files": files, "step": len(steps) + 1, "feedback": None})
                steps.append(action["op"])
                if action["op"] != "write":
                    break
                files[action["path"]] = action["text"]
        self.assertEqual(steps, ["write"] * len(task.solution) + ["done"])
        for path, text in task.solution.items():
            self.assertEqual(files[path], text)

    def test_an_adapter_that_returns_the_solution_scores_completed(self):
        # Stands in for a real agent: the same adapter, with ask_agent returning the reference solution.
        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "solved_worker.py"
            script.write_text(
                "import json, sys\n"
                f"sys.path.insert(0, {str(ROOT / 'lib')!r})\n"
                f"sys.path.insert(0, {str(ROOT / 'examples')!r})\n"
                "import real_agent_worker as w\n"
                "from eval_bench.team.task import load_team_tasks\n"
                "obs = json.load(sys.stdin)\n"
                f"task = {{t.id: t for t in load_team_tasks({str(TASKS)!r})}}[obs['task_id']]\n"
                "w.ask_agent = lambda prompt, files, feedback: dict(task.solution)\n"
                "print(json.dumps(w.decide(obs)))\n",
                encoding="utf-8",
            )
            code, out, err = run_cli(TEAM_RUN, f"python3 {script}")
        self.assertEqual(code, 0, err)
        got = counts(out)
        self.assertEqual(got["completed"], N_TASKS, got)


if __name__ == "__main__":
    unittest.main()
