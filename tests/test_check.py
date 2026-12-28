"""The verdict: which line is wrong, by how much, and whether the page adds up."""

import unittest
from decimal import Decimal

from payslip.calc import Payslip, calculate
from payslip.check import render, verify
from payslip.rules import Rules, default_path

BASE = {
    "employee": "Synthetic Employee A",
    "period": "2026-03",
    "basic": "12000.00",
    "allowances": {"housing": "1500.00", "transport": "600.00"},
}
CORRECT = {"gross": "14100.00", "insurance": "1320.00", "tax": "1368.50", "net": "11411.50"}


def check(printed, **changes):
    rules = Rules.load(default_path())
    data = dict(BASE, printed=printed, **changes)
    slip = Payslip.from_dict(data)
    calculation = calculate(slip, rules)
    return slip, calculation, rules, verify(slip, calculation, rules)


class AgreementTests(unittest.TestCase):
    def test_a_payslip_that_matches_the_rules_agrees(self):
        _, _, _, verdict = check(CORRECT)
        self.assertTrue(verdict.agrees)
        self.assertTrue(verdict.adds_up)
        self.assertEqual(len(verdict.lines), 4)

    def test_one_piastre_is_within_tolerance(self):
        printed = dict(CORRECT, tax="1368.51", net="11411.49")
        _, _, _, verdict = check(printed)
        self.assertTrue(verdict.agrees, "a payslip is checked to the piastre")

    def test_two_piastres_is_not(self):
        printed = dict(CORRECT, tax="1368.52", net="11411.48")
        _, _, _, verdict = check(printed)
        self.assertFalse(verdict.agrees)
        self.assertEqual(verdict.first_wrong().key, "tax")
        self.assertEqual(verdict.first_wrong().gap, Decimal("0.02"))

    def test_the_first_wrong_line_is_named_in_payslip_order(self):
        printed = dict(CORRECT, insurance="1080.00", tax="1416.50", net="11603.50")
        _, _, _, verdict = check(printed)
        self.assertEqual(verdict.first_wrong().key, "insurance")

    def test_a_wrong_rate_moves_several_lines_and_all_of_them_are_listed(self):
        printed = dict(CORRECT, insurance="1080.00", tax="1416.50", net="11603.50")
        _, _, _, verdict = check(printed)
        wrong = [line.key for line in verdict.lines if not line.agrees]
        self.assertEqual(wrong, ["insurance", "tax", "net"])
        self.assertEqual(verdict.lines[0].key, "gross")
        self.assertTrue(verdict.lines[0].agrees)


class MissingAndUncheckedTests(unittest.TestCase):
    def test_a_line_the_payslip_does_not_print_is_reported_as_missing(self):
        printed = {"gross": "14100.00", "insurance": "1320.00", "net": "11411.50"}
        _, _, _, verdict = check(printed)
        self.assertEqual(verdict.missing, ("tax",))
        self.assertFalse(verdict.agrees)

    def test_a_line_the_tool_does_not_know_is_reported_as_unchecked(self):
        printed = dict(CORRECT, bonus="500.00")
        _, _, _, verdict = check(printed)
        self.assertEqual(verdict.unchecked, ("bonus",))
        self.assertTrue(verdict.agrees, "an unknown line does not make the known ones wrong")

    def test_a_payslip_that_does_not_add_up_is_caught_even_when_each_line_looks_plausible(self):
        printed = dict(CORRECT, net="12000.00")
        _, _, _, verdict = check(printed)
        self.assertFalse(verdict.adds_up)
        self.assertFalse(verdict.agrees)
        self.assertEqual(verdict.internal_gap, Decimal("588.50"))


class RenderTests(unittest.TestCase):
    def test_the_report_names_the_line_and_the_gap(self):
        slip, calculation, rules, verdict = check(dict(CORRECT, insurance="1080.00", tax="1416.50", net="11603.50"))
        text = render(verdict, slip, calculation, rules)
        self.assertIn("insurance", text)
        self.assertIn("-240.00", text)
        self.assertIn("does not agree", text)

    def test_the_report_explains_the_insurance_rule_when_insurance_is_wrong(self):
        slip, calculation, rules, verdict = check(dict(CORRECT, insurance="1080.00", tax="1416.50", net="11603.50"))
        text = render(verdict, slip, calculation, rules)
        self.assertIn("11.00% of the insured wage", text)

    def test_the_report_explains_the_year_when_the_tax_is_wrong(self):
        slip, calculation, rules, verdict = check(dict(CORRECT, tax="1900.00", net="10880.00"))
        text = render(verdict, slip, calculation, rules)
        self.assertIn("worked out on the year", text)

    def test_a_clean_payslip_says_so_in_one_line(self):
        slip, calculation, rules, verdict = check(CORRECT)
        text = render(verdict, slip, calculation, rules)
        self.assertIn("Every line agrees with the rules, to the piastre.", text)

    def test_the_report_shows_the_working_even_when_it_agrees(self):
        slip, calculation, rules, verdict = check(CORRECT)
        text = render(verdict, slip, calculation, rules)
        self.assertIn("How the rules get there:", text)
        self.assertIn("annual taxable", text)

    def test_a_payslip_that_does_not_add_up_is_said_plainly(self):
        slip, calculation, rules, verdict = check(dict(CORRECT, net="12000.00"))
        text = render(verdict, slip, calculation, rules)
        self.assertIn("does not add up on its own terms", text)


if __name__ == "__main__":
    unittest.main()
