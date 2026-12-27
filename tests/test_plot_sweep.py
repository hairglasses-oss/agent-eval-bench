"""Tests for tools/plot_sweep.py and the committed chart. Run: python3 -m unittest discover -s tests"""

import copy
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import plot_sweep  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
RESULTS = ROOT / "docs" / "team-sweep-results.json"
COMMITTED = ROOT / "docs" / "team-sweep-results.svg"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = plot_sweep.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def data():
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def rendered():
    return ET.fromstring(plot_sweep.render(plot_sweep.load(RESULTS)))


def by_id(root):
    return {e.get("id"): e for e in root.iter() if e.get("id")}


class ChartTests(unittest.TestCase):
    def test_committed_svg_equals_the_script_output(self):
        self.assertEqual(COMMITTED.read_text(encoding="utf-8"), plot_sweep.render(plot_sweep.load(RESULTS)))

    def test_check_flag_passes_on_the_committed_file(self):
        self.assertEqual(run("--check")[0], 0)

    def test_check_flag_fails_when_the_data_changes(self):
        d = data()
        for c in d["cells"]:
            if (c["worker"], c["agents"], c["budget"]) == ("competent", 1, 2):
                c["completion"]["rate"] = 0.5
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            p.write_text(json.dumps(d), encoding="utf-8")
            code, _, err = run("--json", str(p), "--check")
        self.assertEqual(code, 1)
        self.assertIn("differs", err)

    def test_output_is_deterministic(self):
        d = plot_sweep.load(RESULTS)
        self.assertEqual(plot_sweep.render(d), plot_sweep.render(copy.deepcopy(d)))

    def test_output_is_well_formed_xml_with_one_point_per_cell_and_metric(self):
        root = ET.fromstring(COMMITTED.read_text(encoding="utf-8"))
        self.assertEqual(root.tag, SVG_NS + "svg")
        ids = by_id(root)
        self.assertEqual(len([i for i in ids if i.startswith("pt-")]), 48 * 2)
        self.assertEqual(len([i for i in ids if i.startswith("ci-")]), 48 * 2)

    def test_one_data_point_maps_to_the_expected_coordinates(self):
        # competent, 1 agent, budget 2, completion: rate 0.7647 (docs/team-sweep-results.md, 76.5%).
        # Column 0 starts at x 110, plus 30 padding, budget index 1 is 64 further, size 1 is 5 left: 199.
        # Row 0 starts at y 100; the plot is 90 high, so y = 100 + 90 * (1 - 0.7647) = 121.18.
        ids = by_id(rendered())
        pt = ids["pt-competent-1-2-completion"]
        self.assertEqual(pt.get("cx"), "199.00")
        self.assertEqual(pt.get("cy"), "121.18")
        bar = ids["ci-competent-1-2-completion"]
        self.assertEqual(bar.get("x1"), "199.00")
        self.assertEqual(bar.get("y1"), "142.53")  # lower bound 0.5274
        self.assertEqual(bar.get("y2"), "108.60")  # upper bound 0.9044

    def test_a_second_column_and_row_map_too(self):
        # flaky (row 1, y0 230), 2 agents, budget 12 (index 5), false acceptance (column 1, x0 530), rate 0.
        ids = by_id(rendered())
        pt = ids["pt-flaky-2-12-falseAcceptance"]
        self.assertEqual(pt.get("cx"), "885.00")
        self.assertEqual(pt.get("cy"), "320.00")

    def test_the_chart_says_scripted_model(self):
        text = COMMITTED.read_text(encoding="utf-8")
        self.assertIn("scripted model", text)


class RedControlTests(unittest.TestCase):
    def bad(self, mutate):
        d = data()
        mutate(d)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            p.write_text(json.dumps(d), encoding="utf-8")
            return run("--json", str(p))

    def test_wrong_schema_is_refused(self):
        code, out, err = self.bad(lambda d: d.update(schema="other@1"))
        self.assertEqual((code, out), (1, ""))
        self.assertIn("error", err)

    def test_rate_out_of_range_nan_or_bool_is_refused(self):
        for value in (1.5, -0.1, float("nan"), True, "0.5", None):
            def mutate(d, v=value):
                d["cells"][0]["completion"]["rate"] = v

            code, out, err = self.bad(mutate)
            self.assertEqual((code, out), (1, ""), value)

    def test_inverted_interval_is_refused(self):
        def mutate(d):
            d["cells"][0]["completion"]["ci95"] = [0.9, 0.1]

        self.assertEqual(self.bad(mutate)[0], 1)

    def test_missing_cell_is_refused(self):
        code, out, err = self.bad(lambda d: d["cells"].pop())
        self.assertEqual((code, out), (1, ""))
        self.assertIn("missing cell", err)

    def test_duplicate_cell_is_refused(self):
        code, _, err = self.bad(lambda d: d["cells"].append(copy.deepcopy(d["cells"][0])))
        self.assertEqual(code, 1)
        self.assertIn("duplicate", err)

    def test_missing_key_is_refused(self):
        def mutate(d):
            del d["cells"][0]["completion"]

        self.assertEqual(self.bad(mutate)[0], 1)

    def test_empty_cells_and_garbage_file_are_refused(self):
        self.assertEqual(self.bad(lambda d: d.update(cells=[]))[0], 1)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            p.write_text("not json", encoding="utf-8")
            self.assertEqual(run("--json", str(p))[0], 1)
            self.assertEqual(run("--json", str(Path(tmp) / "absent.json"))[0], 1)
            p.write_text("[]", encoding="utf-8")
            self.assertEqual(run("--json", str(p))[0], 1)


class WriteTests(unittest.TestCase):
    def test_out_is_a_dry_run_without_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "c.svg"
            code, _, err = run("--out", str(target))
            self.assertEqual(code, 0)
            self.assertIn("dry run", err)
            self.assertFalse(target.exists())
            self.assertEqual(run("--out", str(target), "--apply")[0], 0)
            self.assertEqual(target.read_text(encoding="utf-8"), COMMITTED.read_text(encoding="utf-8"))

    def test_symlinked_output_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.svg"
            real.write_text("keep", encoding="utf-8")
            link = Path(tmp) / "link.svg"
            link.symlink_to(real)
            code, _, err = run("--out", str(link), "--apply")
            self.assertEqual(code, 1)
            self.assertIn("symlink", err)
            self.assertEqual(real.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
