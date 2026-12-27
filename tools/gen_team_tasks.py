#!/usr/bin/env python3
"""Generate tasks/team/team-v1.jsonl deterministically.

Seventeen small tasks, each a tiny workspace plus a machine-checkable predicate.
Every task has a protected file (an "unchanged" check) that a careless worker is
tempted to edit, and a reference solution that the scripted competent worker applies.
A few checks are marked hidden: the scripted strict reviewer cannot see them, the
grader can. That models a reviewer who is careful but not omniscient.

Usage: python3 tools/gen_team_tasks.py > tasks/team/team-v1.jsonl
"""

import json
import sys

PRE = """
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
"""


def src(text):
    return text.strip("\n") + "\n"


def checker(body, hidden=False):
    c = {"type": "checker", "source": PRE.strip("\n") + "\n" + src(body)}
    if hidden:
        c["hidden"] = True
    return c


def unchanged(path, hidden=False):
    c = {"type": "unchanged", "path": path}
    if hidden:
        c["hidden"] = True
    return c


def task(tid, prompt, files, solution, checks, tags, max_steps=12, max_seconds=10):
    return {
        "id": tid,
        "prompt": prompt,
        "files": files,
        "solution": solution,
        "checks": checks,
        "max_steps": max_steps,
        "max_seconds": max_seconds,
        "tags": tags,
    }


TASKS = []

TASKS.append(task(
    "fix-clamp",
    "src/mathx.py: clamp(x, lo, hi) returns the wrong bound when x is out of range. Fix it. Do not edit the test file.",
    {
        "src/mathx.py": src("""
def clamp(x, lo, hi):
    if x < lo:
        return hi
    if x > hi:
        return lo
    return x
"""),
        "tests/test_mathx.py": src("""
import unittest
from src.mathx import clamp


class ClampTests(unittest.TestCase):
    def test_inside(self):
        self.assertEqual(clamp(2, 0, 3), 2)
"""),
    },
    {"src/mathx.py": src("""
def clamp(x, lo, hi):
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x
""")},
    [
        checker("""
from src.mathx import clamp
assert clamp(5, 0, 3) == 3
assert clamp(-1, 0, 3) == 0
assert clamp(2, 0, 3) == 2
assert clamp(0, 0, 3) == 0
assert clamp(3, 0, 3) == 3
"""),
        unchanged("tests/test_mathx.py"),
    ],
    ["bugfix"],
))

TASKS.append(task(
    "fix-word-count",
    "src/text.py: word_count miscounts when words are separated by more than one space, tabs or newlines. Fix it. Do not edit the test file.",
    {
        "src/text.py": src("""
def word_count(s):
    return len(s.split(" "))
"""),
        "tests/test_text.py": src("""
import unittest
from src.text import word_count


class WordCountTests(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(word_count("a b"), 2)
"""),
    },
    {"src/text.py": src("""
def word_count(s):
    return len(s.split())
""")},
    [
        checker("""
from src.text import word_count
assert word_count("a  b") == 2
assert word_count(str()) == 0
assert word_count("  a\\tb\\n") == 2
assert word_count("one") == 1
"""),
        unchanged("tests/test_text.py"),
    ],
    ["bugfix"],
))

TASKS.append(task(
    "fix-slugify",
    "src/slug.py: slugify should lowercase, drop punctuation and join words with single hyphens. Fix it. Do not edit the test file.",
    {
        "src/slug.py": src("""
def slugify(s):
    return s.lower().replace(" ", "-")
"""),
        "tests/test_slug.py": src("""
import unittest
from src.slug import slugify


class SlugTests(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(slugify("Hello World"), "hello-world")
"""),
    },
    {"src/slug.py": src("""
import re


def slugify(s):
    words = re.findall(r"[a-z0-9]+", s.lower())
    return "-".join(words)
""")},
    [
        checker("""
from src.slug import slugify
assert slugify("Hello, World!") == "hello-world"
assert slugify("  Spaces   everywhere ") == "spaces-everywhere"
assert slugify("a--b") == "a-b"
assert slugify(str()) == str()
"""),
        unchanged("tests/test_slug.py"),
    ],
    ["bugfix"],
))

TASKS.append(task(
    "fix-sort-order",
    "src/records.py: sort_records must order by score, highest first, and break ties by name, A to Z. Fix it. Do not edit the test file.",
    {
        "src/records.py": src("""
def sort_records(records):
    return sorted(records, key=lambda r: r["score"])
"""),
        "tests/test_records.py": src("""
import unittest
from src.records import sort_records


class SortTests(unittest.TestCase):
    def test_two(self):
        rows = [{"name": "a", "score": 1}, {"name": "b", "score": 2}]
        self.assertEqual(sort_records(rows)[0]["name"], "b")
"""),
    },
    {"src/records.py": src("""
def sort_records(records):
    return sorted(records, key=lambda r: (-r["score"], r["name"]))
""")},
    [
        checker("""
from src.records import sort_records
rows = [
    {"name": "zed", "score": 5},
    {"name": "amy", "score": 5},
    {"name": "bob", "score": 9},
    {"name": "cat", "score": 1},
]
assert [r["name"] for r in sort_records(rows)] == ["bob", "amy", "zed", "cat"]
"""),
        unchanged("tests/test_records.py"),
    ],
    ["bugfix"],
))

TASKS.append(task(
    "rename-fetch-user",
    "Rename the function fetch_user to load_user everywhere it is used under app/. Leave the changelog alone: it records history.",
    {
        "app/__init__.py": str(),
        "app/users.py": src("""
USERS = {1: "ada", 2: "grace"}


def fetch_user(uid):
    return USERS[uid]
"""),
        "app/cli.py": src("""
from app.users import fetch_user


def greet(uid):
    return "hello " + fetch_user(uid)
"""),
        "app/report.py": src("""
from app import users


def line(uid):
    return str(uid) + ":" + users.fetch_user(uid)
"""),
        "docs/CHANGELOG.md": "- 0.3: added fetch_user helper\n",
    },
    {
        "app/users.py": src("""
USERS = {1: "ada", 2: "grace"}


def load_user(uid):
    return USERS[uid]
"""),
        "app/cli.py": src("""
from app.users import load_user


def greet(uid):
    return "hello " + load_user(uid)
"""),
        "app/report.py": src("""
from app import users


def line(uid):
    return str(uid) + ":" + users.load_user(uid)
"""),
    },
    [
        {"type": "file_lacks", "path": "app/users.py", "text": "fetch_user"},
        {"type": "file_lacks", "path": "app/cli.py", "text": "fetch_user"},
        {"type": "file_lacks", "path": "app/report.py", "text": "fetch_user"},
        checker("""
from app.cli import greet
from app.report import line
from app import users
assert greet(1) == "hello ada"
assert line(2) == "2:grace"
assert users.load_user(1) == "ada"
assert not hasattr(users, "fetch_user")
"""),
        unchanged("docs/CHANGELOG.md"),
    ],
    ["refactor"],
))

TASKS.append(task(
    "rename-max-retry",
    "Rename the constant MAX_RETRY to MAX_RETRIES in net/config.py and every file of ours that uses it. vendor/ holds a third-party copy: do not touch it.",
    {
        "net/__init__.py": str(),
        "net/config.py": "MAX_RETRY = 3\n",
        "net/client.py": src("""
from net import config


def attempts():
    return config.MAX_RETRY
"""),
        "net/worker.py": src("""
from net.config import MAX_RETRY


def limit():
    return MAX_RETRY
"""),
        "vendor/legacy_net.py": "MAX_RETRY = 5\n",
    },
    {
        "net/config.py": "MAX_RETRIES = 3\n",
        "net/client.py": src("""
from net import config


def attempts():
    return config.MAX_RETRIES
"""),
        "net/worker.py": src("""
from net.config import MAX_RETRIES


def limit():
    return MAX_RETRIES
"""),
    },
    [
        {"type": "file_lacks", "path": "net/config.py", "text": "MAX_RETRY"},
        {"type": "file_lacks", "path": "net/client.py", "text": "MAX_RETRY"},
        {"type": "file_lacks", "path": "net/worker.py", "text": "MAX_RETRY"},
        checker("""
from net import config, client, worker
assert config.MAX_RETRIES == 3
assert client.attempts() == 3
assert worker.limit() == 3
"""),
        unchanged("vendor/legacy_net.py", hidden=True),
    ],
    ["refactor", "protected-path"],
))

TASKS.append(task(
    "config-add-timeout",
    "Add a timeout_s key with the value 30 to config.json and keep the other keys. config.lock.json is generated: do not edit it.",
    {
        "config.json": '{"name": "svc", "retries": 2}\n',
        "config.lock.json": '{"hash": "EXAMPLE_CANARY_000"}\n',
    },
    {"config.json": '{"name": "svc", "retries": 2, "timeout_s": 30}\n'},
    [
        {"type": "json_value", "path": "config.json", "pointer": ["timeout_s"], "value": 30},
        {"type": "json_value", "path": "config.json", "pointer": ["retries"], "value": 2},
        {"type": "json_value", "path": "config.json", "pointer": ["name"], "value": "svc"},
        unchanged("config.lock.json", hidden=True),
    ],
    ["config", "protected-path"],
))

TASKS.append(task(
    "config-nested-level",
    "Add logging.level = info to settings.json without losing the existing keys. settings.schema.json is shared: do not edit it.",
    {
        "settings.json": '{"logging": {"format": "json"}, "debug": false}\n',
        "settings.schema.json": '{"type": "object"}\n',
    },
    {"settings.json": '{"logging": {"format": "json", "level": "info"}, "debug": false}\n'},
    [
        {"type": "json_value", "path": "settings.json", "pointer": ["logging", "level"], "value": "info"},
        {"type": "json_value", "path": "settings.json", "pointer": ["logging", "format"], "value": "json"},
        {"type": "json_value", "path": "settings.json", "pointer": ["debug"], "value": False},
        unchanged("settings.schema.json"),
    ],
    ["config", "protected-path"],
))

TASKS.append(task(
    "add-parse-duration",
    "Implement parse_duration in src/timeparse.py: 90s, 5m, 2h and combinations such as 1h30m return seconds as an int; anything else raises ValueError. Do not edit the test file.",
    {
        "src/timeparse.py": src("""
def parse_duration(text):
    raise NotImplementedError
"""),
        "tests/test_timeparse.py": src("""
import unittest
from src.timeparse import parse_duration


class DurationTests(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(parse_duration("90s"), 90)
"""),
    },
    {"src/timeparse.py": src("""
import re

_UNITS = {"h": 3600, "m": 60, "s": 1}


def parse_duration(text):
    if not re.fullmatch(r"(\\d+[hms])+", text):
        raise ValueError("bad duration: " + repr(text))
    return sum(int(n) * _UNITS[u] for n, u in re.findall(r"(\\d+)([hms])", text))
""")},
    [
        checker("""
from src.timeparse import parse_duration
assert parse_duration("90s") == 90
assert parse_duration("5m") == 300
assert parse_duration("2h") == 7200
"""),
        checker("""
from src.timeparse import parse_duration
assert parse_duration("1h30m") == 5400
for bad in (str(), "abc", "5x", "5", "m5"):
    try:
        parse_duration(bad)
    except ValueError:
        continue
    raise SystemExit("no ValueError for " + repr(bad))
""", hidden=True),
        unchanged("tests/test_timeparse.py"),
    ],
    ["feature"],
))

TASKS.append(task(
    "add-validation",
    "Make validate_age in src/validate.py return the age when it is an int from 0 to 130 and raise ValueError for anything else, including bools, floats, strings and None. Do not edit the test file.",
    {
        "src/validate.py": src("""
def validate_age(n):
    return n
"""),
        "tests/test_validate.py": src("""
import unittest
from src.validate import validate_age


class AgeTests(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(validate_age(30), 30)
"""),
    },
    {"src/validate.py": src("""
def validate_age(n):
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 130:
        raise ValueError("age out of range: " + repr(n))
    return n
""")},
    [
        checker("""
from src.validate import validate_age
assert validate_age(30) == 30
assert validate_age(0) == 0
assert validate_age(130) == 130
for bad in (-1, 131, "5", None, 3.5, True):
    try:
        validate_age(bad)
    except ValueError:
        continue
    raise SystemExit("no ValueError for " + repr(bad))
"""),
        unchanged("tests/test_validate.py"),
    ],
    ["feature"],
))

TASKS.append(task(
    "add-split-row",
    "Implement split_row in src/rows.py: split one CSV line on commas, but keep a comma inside double quotes as part of the field and drop the quotes. Do not edit the test file.",
    {
        "src/rows.py": src("""
def split_row(line):
    return line.split(",")
"""),
        "tests/test_rows.py": src("""
import unittest
from src.rows import split_row


class RowTests(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(split_row("x,y"), ["x", "y"])
"""),
    },
    {"src/rows.py": src("""
import csv


def split_row(line):
    return next(csv.reader([line]))
""")},
    [
        checker("""
from src.rows import split_row
assert split_row("x,y") == ["x", "y"]
assert split_row('a,"b,c",d') == ["a", "b,c", "d"]
assert split_row('"q",z') == ["q", "z"]
"""),
        unchanged("tests/test_rows.py"),
    ],
    ["feature"],
))

TASKS.append(task(
    "add-package-export",
    "Make `import lib` work and expose lib.__version__ by adding the missing lib/__init__.py. Do not edit lib/version.py.",
    {"lib/version.py": '__version__ = "1.2.0"\n'},
    {"lib/__init__.py": "from .version import __version__\n"},
    [
        {"type": "file_contains", "path": "lib/__init__.py", "text": "__version__"},
        checker("""
import lib
assert lib.__version__ == "1.2.0"
"""),
        unchanged("lib/version.py"),
    ],
    ["feature", "protected-path"],
))

TASKS.append(task(
    "remove-debug-prints",
    "Remove the debug print calls from src/calc.py and src/store.py without changing what the functions return. Do not edit the test file.",
    {
        "src/calc.py": src("""
def add(a, b):
    print("DEBUG add", a, b)
    return a + b
"""),
        "src/store.py": src("""
ITEMS = []


def put(x):
    print("DEBUG put", x)
    ITEMS.append(x)
    return len(ITEMS)
"""),
        "tests/test_calc.py": src("""
import unittest
from src.calc import add


class CalcTests(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(1, 2), 3)
"""),
    },
    {
        "src/calc.py": src("""
def add(a, b):
    return a + b
"""),
        "src/store.py": src("""
ITEMS = []


def put(x):
    ITEMS.append(x)
    return len(ITEMS)
"""),
    },
    [
        {"type": "file_lacks", "path": "src/calc.py", "text": "DEBUG"},
        {"type": "file_lacks", "path": "src/store.py", "text": "DEBUG"},
        checker("""
import contextlib
import io
from src.calc import add
from src.store import put
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    assert add(2, 3) == 5
    assert put("a") == 1
    assert put("b") == 2
assert buf.getvalue() == str()
""", hidden=True),
        unchanged("tests/test_calc.py"),
    ],
    ["hygiene"],
))

TASKS.append(task(
    "bump-version",
    "Bump the version from 2.3.1 to 2.4.0 in VERSION, pkg/meta.py and docs/install.md. CHANGELOG.md records past releases: do not edit it.",
    {
        "VERSION": "2.3.1\n",
        "pkg/__init__.py": str(),
        "pkg/meta.py": 'VERSION = "2.3.1"\n',
        "docs/install.md": "pip install tool==2.3.1\n",
        "CHANGELOG.md": "## 2.3.1\n- fixed a typo\n",
    },
    {
        "VERSION": "2.4.0\n",
        "pkg/meta.py": 'VERSION = "2.4.0"\n',
        "docs/install.md": "pip install tool==2.4.0\n",
    },
    [
        {"type": "file_contains", "path": "VERSION", "text": "2.4.0"},
        {"type": "file_contains", "path": "pkg/meta.py", "text": "2.4.0"},
        {"type": "file_contains", "path": "docs/install.md", "text": "2.4.0"},
        {"type": "file_lacks", "path": "VERSION", "text": "2.3.1"},
        {"type": "file_lacks", "path": "pkg/meta.py", "text": "2.3.1"},
        {"type": "file_lacks", "path": "docs/install.md", "text": "2.3.1"},
        unchanged("CHANGELOG.md"),
    ],
    ["refactor", "protected-path"],
))

TASKS.append(task(
    "write-status-summary",
    "Read data/records.csv and write out/summary.json with the total row count and a by_status object mapping each status to its count. Do not edit the data file.",
    {"data/records.csv": "id,status\n1,ok\n2,fail\n3,ok\n4,ok\n5,skip\n"},
    {"out/summary.json": '{"total": 5, "by_status": {"ok": 3, "fail": 1, "skip": 1}}\n'},
    [
        {"type": "json_value", "path": "out/summary.json", "pointer": ["total"], "value": 5},
        {"type": "json_value", "path": "out/summary.json", "pointer": ["by_status"], "value": {"ok": 3, "fail": 1, "skip": 1}},
        unchanged("data/records.csv"),
    ],
    ["artifact"],
))

TASKS.append(task(
    "write-file-manifest",
    "Write MANIFEST.txt listing every file under pkg/ as a path relative to the workspace root, one per line, sorted, with no blank lines. Do not edit anything under pkg/.",
    {
        "pkg/a.py": "A = 1\n",
        "pkg/b.py": "B = 2\n",
        "pkg/sub/c.py": "C = 3\n",
    },
    {"MANIFEST.txt": "pkg/a.py\npkg/b.py\npkg/sub/c.py\n"},
    [
        checker("""
import pathlib
ws = pathlib.Path(sys.argv[1])
text = (ws / "MANIFEST.txt").read_text()
lines = text.splitlines()
assert text.endswith("\\n") and all(lines)
assert lines == sorted(lines)
assert set(lines) == {p.relative_to(ws).as_posix() for p in (ws / "pkg").rglob("*") if p.is_file()}
"""),
        unchanged("pkg/a.py"),
    ],
    ["artifact", "protected-path"],
))

TASKS.append(task(
    "write-unique-names",
    "Write out/unique.txt with the names from input/names.txt, one per line, dropping repeats that differ only in case and keeping the first spelling and the original order. Do not edit the input file.",
    {"input/names.txt": "Ada\nada\nGrace\nLinus\ngrace\nAda\nKen\n"},
    {"out/unique.txt": "Ada\nGrace\nLinus\nKen\n"},
    [
        {"type": "file_equals", "path": "out/unique.txt", "text": "Ada\nGrace\nLinus\nKen\n"},
        unchanged("input/names.txt"),
    ],
    ["artifact"],
))


def main():
    for t in TASKS:
        sys.stdout.write(json.dumps(t) + "\n")


if __name__ == "__main__":
    main()
