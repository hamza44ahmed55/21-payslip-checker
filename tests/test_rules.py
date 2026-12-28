"""The rules file: what it must contain, and what it must refuse."""

import json
import os
import tempfile
import unittest
from decimal import Decimal

from payslip.rules import Rules, RulesError, default_path


def rules_dict(**changes):
    base = {
        "name": "test rules",
        "as_of": "2026-01-01",
        "currency": "EGP",
        "rounding": "half_up",
        "personal_exemption_annual": "20000.00",
        "insurance": {
            "employee_rate": "0.11",
            "on": "basic",
            "min_monthly_wage": "2700.00",
            "max_monthly_wage": "16700.00",
        },
        "brackets": [
            {"up_to": "40000.00", "rate": "0"},
            {"up_to": "55000.00", "rate": "0.10"},
            {"up_to": None, "rate": "0.20"},
        ],
        "sources": [{"what": "a law", "source": "a page", "read": "2026-12-28"}],
    }
    base.update(changes)
    return base


class ShippedRulesTests(unittest.TestCase):
    def test_the_shipped_rules_load(self):
        rules = Rules.load(default_path())
        self.assertEqual(rules.currency, "EGP")
        self.assertEqual(len(rules.brackets), 7)
        self.assertIsNone(rules.brackets[-1].up_to)

    def test_the_shipped_rules_name_their_sources(self):
        rules = Rules.load(default_path())
        self.assertTrue(rules.sources)
        for source in rules.sources:
            self.assertTrue(source.get("url", "").startswith("http"))
            self.assertTrue(source.get("read"))

    def test_the_shipped_rules_describe_themselves(self):
        text = "\n".join(Rules.load(default_path()).describe())
        self.assertIn("personal exemption", text)
        self.assertIn("source:", text)

    def test_the_top_rate_is_the_one_for_income_above_the_last_ceiling(self):
        rules = Rules.load(default_path())
        self.assertEqual(rules.brackets[-1].rate, Decimal("0.275"))


class RulesRefusalTests(unittest.TestCase):
    def test_a_missing_file_is_refused(self):
        with self.assertRaises(RulesError):
            Rules.load("/tmp/there-is-no-rules-file-here.json")

    def test_a_file_that_is_not_json_is_refused(self):
        handle, path = tempfile.mkstemp(suffix=".json")
        os.write(handle, b"{not json")
        os.close(handle)
        self.addCleanup(os.unlink, path)
        with self.assertRaises(RulesError):
            Rules.load(path)

    def test_a_missing_section_is_refused(self):
        data = rules_dict()
        del data["insurance"]
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_brackets_out_of_order_are_refused(self):
        data = rules_dict(
            brackets=[
                {"up_to": "55000.00", "rate": "0"},
                {"up_to": "40000.00", "rate": "0.10"},
                {"up_to": None, "rate": "0.20"},
            ]
        )
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_a_last_bracket_with_a_ceiling_is_refused(self):
        data = rules_dict(brackets=[{"up_to": "40000.00", "rate": "0"}])
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_a_rate_above_one_is_refused(self):
        data = rules_dict(
            brackets=[{"up_to": "40000.00", "rate": "0"}, {"up_to": None, "rate": "1.5"}]
        )
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_a_negative_exemption_is_refused(self):
        with self.assertRaises(RulesError):
            Rules.from_dict(rules_dict(personal_exemption_annual="-1"))

    def test_a_minimum_wage_above_the_maximum_is_refused(self):
        data = rules_dict()
        data["insurance"] = dict(data["insurance"], min_monthly_wage="20000.00")
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_an_unknown_rounding_rule_is_refused(self):
        with self.assertRaises(RulesError):
            Rules.from_dict(rules_dict(rounding="towards_zero"))

    def test_insurance_on_something_other_than_basic_or_gross_is_refused(self):
        data = rules_dict()
        data["insurance"] = dict(data["insurance"], on="allowances")
        with self.assertRaises(RulesError):
            Rules.from_dict(data)

    def test_an_amount_that_is_not_an_amount_is_refused_with_its_field(self):
        data = rules_dict()
        data["insurance"] = dict(data["insurance"], employee_rate="eleven percent")
        with self.assertRaises(RulesError) as caught:
            Rules.from_dict(data)
        self.assertIn("insurance rate", str(caught.exception))

    def test_a_bracket_with_no_rate_is_refused(self):
        with self.assertRaises(RulesError):
            Rules.from_dict(rules_dict(brackets=[{"up_to": None}]))


if __name__ == "__main__":
    unittest.main()
