"""The command line: what it prints and what it says through the exit code."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from payslip import cli
from payslip.rules import default_path

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="payslip-cli-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.folder, ignore_errors=True))

    def payslip(self, **printed):
        path = os.path.join(self.folder, "payslip.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "employee": "Synthetic Employee A",
                    "period": "2026-03",
                    "basic": "12000.00",
                    "allowances": {"housing": "1500.00", "transport": "600.00"},
                    "printed": printed,
                },
                handle,
            )
        return path

    def test_a_payslip_that_agrees_exits_zero(self):
        path = self.payslip(gross="14100.00", insurance="1320.00", tax="1368.50", net="11411.50")
        code, out, err = run("check", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("Every line agrees", out)

    def test_a_payslip_that_disagrees_exits_one_and_names_the_line(self):
        code, out, err = run("check", os.path.join(EXAMPLES, "payslip-synthetic.json"))
        self.assertEqual(code, 1)
        self.assertIn("insurance", out)
        self.assertIn("-240.00", out)

    def test_the_json_form_carries_the_lines_and_the_verdict(self):
        code, out, err = run("check", os.path.join(EXAMPLES, "payslip-synthetic.json"), "--json")
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertFalse(payload["agrees"])
        self.assertEqual([line["line"] for line in payload["lines"]], ["gross", "insurance", "tax", "net"])
        self.assertEqual(payload["lines"][1]["difference"], "-240.00")
        self.assertEqual(payload["rules"]["file"], "rules-2026.json")

    def test_a_csv_export_is_read_and_a_report_written(self):
        out_path = os.path.join(self.folder, "report.csv")
        code, out, err = run("check", os.path.join(EXAMPLES, "payslip-synthetic.csv"), "--csv-out", out_path)
        self.assertEqual(code, 1)
        self.assertTrue(os.path.exists(out_path))
        with open(out_path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("on_the_payslip", text)
        self.assertIn("Synthetic Employee B", text)

    def test_explain_shows_the_brackets(self):
        code, out, err = run("explain", os.path.join(EXAMPLES, "payslip-synthetic.json"))
        self.assertEqual(code, 0, err)
        self.assertIn("bracket by bracket", out)
        self.assertIn("20.00% up to 200,000.00", out)

    def test_rules_names_its_sources(self):
        code, out, err = run("rules")
        self.assertEqual(code, 0, err)
        self.assertIn("source:", out)
        self.assertIn("Deloitte", out)

    def test_a_payslip_that_is_not_there_exits_two(self):
        code, out, err = run("check", os.path.join(self.folder, "nothing.json"))
        self.assertEqual(code, 2)
        self.assertIn("no payslip at", err)

    def test_a_rules_file_that_makes_no_sense_exits_two(self):
        bad = os.path.join(self.folder, "rules.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump({"name": "half a file"}, handle)
        code, out, err = run("check", os.path.join(EXAMPLES, "payslip-synthetic.json"), "--rules", bad)
        self.assertEqual(code, 2)
        self.assertIn("rules file has no", err)

    def test_a_csv_cell_that_is_not_a_number_exits_two_without_a_traceback(self):
        path = os.path.join(self.folder, "bad.csv")
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write("employee,period,basic,net\nSynthetic C,2026-03,9000.00,NaN\n")
        code, out, err = run("check", path)
        self.assertEqual(code, 2)
        self.assertIn("not a number", err)
        self.assertNotIn("Traceback", err)

    def test_the_shipped_rules_are_the_default(self):
        self.assertTrue(os.path.exists(default_path()))


if __name__ == "__main__":
    unittest.main()
