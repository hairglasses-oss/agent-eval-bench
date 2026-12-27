"""The console script declared in pyproject.toml must reach the same entry point as bin/eval-bench.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib
import io
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))


def declared_script(text, name="eval-bench"):
    """Return the 'module:function' target of one [project.scripts] entry, or None. No TOML parser: Python 3.10 has none."""
    section = re.search(r"^\[project\.scripts\]\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
    if not section:
        return None
    row = re.search(r'^' + re.escape(name) + r'\s*=\s*"([^"]+)"\s*$', section.group(1), re.M)
    return row.group(1) if row else None


def resolve(target):
    module, _, attr = target.partition(":")
    return getattr(importlib.import_module(module), attr)


class PyprojectTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    def test_console_script_maps_to_the_function_bin_eval_bench_calls(self):
        target = declared_script(self.text)
        self.assertEqual(target, "eval_bench.cli:main")
        wrapper = (ROOT / "bin" / "eval-bench").read_text(encoding="utf-8")
        self.assertIn("from eval_bench.cli import main", wrapper)
        self.assertIs(resolve(target), importlib.import_module("eval_bench.cli").main)

    def test_entry_point_prints_help_like_the_bin_script(self):
        main = resolve(declared_script(self.text))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as raised:
            main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("usage: eval-bench", buf.getvalue())
        proc = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "eval-bench"), "--help"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, buf.getvalue())

    def test_version_matches_the_package(self):
        version = re.search(r'^version\s*=\s*"([^"]+)"', self.text, re.M).group(1)
        self.assertEqual(version, importlib.import_module("eval_bench").__version__)

    def test_no_runtime_dependencies(self):
        self.assertRegex(self.text, r"(?m)^dependencies\s*=\s*\[\s*\]\s*$")

    def test_parser_helper_refuses_missing_or_other_entries(self):
        self.assertIsNone(declared_script("[project]\nname = 'x'\n"))
        self.assertIsNone(declared_script('[project.scripts]\nother = "a:b"\n'))
        self.assertIsNone(declared_script('[tool.x]\neval-bench = "a:b"\n'))


if __name__ == "__main__":
    unittest.main()
