"""The arithmetic: the worked example, the caps, the boundaries and the refusals."""

import unittest
from decimal import Decimal

from payslip.calc import Payslip, bracket_breakdown, calculate, progressive_tax
from payslip.money import MoneyError
from payslip.rules import Rules, default_path


def payslip(basic="12000.00", allowances=None, printed=None):
    return Payslip.from_dict(
        {
            "employee": "Synthetic Employee",
            "period": "2026-03",
            "basic": basic,
            "allowances": allowances or {},
            "printed": printed or {},
        }
    )


class WorkedExampleTests(unittest.TestCase):
    def setUp(self):
        self.rules = Rules.load(default_path())

    def test_the_whole_payslip_of_a_middle_salary(self):
        result = calculate(payslip(allowances={"housing": "1500.00", "transport": "600.00"}), self.rules)
        self.assertEqual(result.gross, Decimal("14100.00"))
        self.assertEqual(result.insurance, Decimal("1320.00"))
        self.assertEqual(result.annual_taxable, Decimal("133360.00"))
        self.assertEqual(result.annual_tax, Decimal("16422.00"))
        self.assertEqual(result.monthly_tax, Decimal("1368.50"))
        self.assertEqual(result.net, Decimal("11411.50"))

    def test_the_steps_add_up_to_the_answer(self):
        result = calculate(payslip(allowances={"housing": "1500.00"}), self.rules)
        self.assertEqual(len(result.steps), 7)
        self.assertIn("1,320.00", "\n".join(result.steps))

    def test_allowances_are_added_to_the_gross_and_the_insurance_ignores_them(self):
        with_allowance = calculate(payslip(allowances={"housing": "3000.00"}), self.rules)
        without = calculate(payslip(), self.rules)
        self.assertEqual(with_allowance.gross - without.gross, Decimal("3000.00"))
        self.assertEqual(with_allowance.insurance, without.insurance, "insurance is on the basic")


class InsuranceCapTests(unittest.TestCase):
    def setUp(self):
        self.rules = Rules.load(default_path())

    def test_a_low_basic_is_insured_at_the_floor(self):
        result = calculate(payslip(basic="1000.00"), self.rules)
        self.assertEqual(result.insured_wage, Decimal("2700.00"))
        self.assertEqual(result.insurance, Decimal("297.00"))

    def test_a_high_basic_is_insured_only_up_to_the_ceiling(self):
        result = calculate(payslip(basic="30000.00"), self.rules)
        self.assertEqual(result.insured_wage, Decimal("16700.00"))
        self.assertEqual(result.insurance, Decimal("1837.00"))

    def test_a_basic_inside_the_limits_is_insured_as_it_is(self):
        result = calculate(payslip(basic="9000.00"), self.rules)
        self.assertEqual(result.insured_wage, Decimal("9000.00"))

    def test_insurance_can_be_asked_for_on_the_gross_instead(self):
        data = {
            "name": "on gross",
            "as_of": "2026-01-01",
            "currency": "EGP",
            "personal_exemption_annual": "20000.00",
            "insurance": {
                "employee_rate": "0.11",
                "on": "gross",
                "min_monthly_wage": "0",
                "max_monthly_wage": "100000",
            },
            "brackets": [{"up_to": None, "rate": "0"}],
        }
        rules = Rules.from_dict(data)
        result = calculate(payslip(allowances={"housing": "1000.00"}), rules)
        self.assertEqual(result.insured_wage, Decimal("13000.00"))
        self.assertEqual(result.insurance, Decimal("1430.00"))


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.rules = Rules.load(default_path())

    def test_income_at_the_top_of_the_zero_bracket_pays_nothing(self):
        self.assertEqual(progressive_tax(Decimal("40000.00"), self.rules), Decimal("0.00"))

    def test_income_one_piastre_over_still_rounds_to_nothing(self):
        self.assertEqual(progressive_tax(Decimal("40000.01"), self.rules), Decimal("0.00"))

    def test_the_first_bracket_ends_where_the_second_starts(self):
        self.assertEqual(progressive_tax(Decimal("55000.00"), self.rules), Decimal("1500.00"))

    def test_the_low_brackets_are_withdrawn_above_600000(self):
        from payslip.calc import withdrawn

        self.assertEqual(withdrawn(Decimal("600000.00"), self.rules), 0)
        self.assertEqual(withdrawn(Decimal("600000.01"), self.rules), 1)
        self.assertEqual(withdrawn(Decimal("1210000.00"), self.rules), 5)
        self.assertEqual(progressive_tax(Decimal("650000.00"), self.rules), Decimal("141250.00"))

    def test_at_the_ceiling_four_brackets_are_gone_and_above_it_five(self):
        self.assertEqual(progressive_tax(Decimal("1200000.00"), self.rules), Decimal("290000.00"))
        self.assertEqual(progressive_tax(Decimal("1210000.00"), self.rules), Decimal("302750.00"))

    def test_a_salary_that_lands_in_the_zero_bracket_pays_no_tax(self):
        result = calculate(payslip(basic="2700.00"), self.rules)
        self.assertEqual(result.annual_taxable, Decimal("8836.00"), "what is left after the exemption")
        self.assertEqual(result.monthly_tax, Decimal("0.00"), "and all of it sits in the 0% bracket")
        self.assertEqual(result.net, Decimal("2403.00"))

    def test_other_deductions_come_off_the_net_and_are_not_allowances(self):
        slip = Payslip.from_dict(
            {
                "employee": "Synthetic Employee",
                "period": "2026-03",
                "basic": "12000.00",
                "allowances": {"housing": "1500.00", "transport": "600.00"},
                "deductions": {"loan": "500.00"},
            }
        )
        result = calculate(slip, self.rules)
        self.assertEqual(result.gross, Decimal("14100.00"))
        self.assertEqual(result.net, Decimal("10911.50"), "11,411.50 less the 500 loan")

    def test_a_negative_deduction_is_refused(self):
        with self.assertRaises(MoneyError) as caught:
            Payslip.from_dict(
                {"employee": "A", "period": "2026-03", "basic": "1000", "deductions": {"loan": "-500"}}
            )
        self.assertIn("positive amount", str(caught.exception))

    def test_a_salary_of_nothing_is_a_payslip_of_nothing(self):
        result = calculate(payslip(basic="0.00"), self.rules)
        self.assertEqual(result.gross, Decimal("0.00"))
        self.assertEqual(result.insurance, Decimal("297.00"), "the floor still applies")
        self.assertEqual(result.monthly_tax, Decimal("0.00"))

    def test_the_bracket_breakdown_sums_to_the_annual_tax(self):
        result = calculate(payslip(basic="45000.00", allowances={"housing": "5000.00"}), self.rules)
        rows = bracket_breakdown(result.annual_taxable, self.rules)
        self.assertEqual(sum(row[2] for row in rows), result.annual_tax)

    def test_the_breakdown_covers_every_bracket_the_income_reaches(self):
        rows = bracket_breakdown(Decimal("133360.00"), self.rules)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][1], Decimal("40000.00"))


class PayslipRefusalTests(unittest.TestCase):
    def test_a_payslip_with_no_employee_is_refused(self):
        with self.assertRaises(MoneyError):
            Payslip.from_dict({"period": "2026-03", "basic": "1000"})

    def test_a_payslip_with_no_period_is_refused(self):
        with self.assertRaises(MoneyError):
            Payslip.from_dict({"employee": "A", "basic": "1000"})

    def test_a_negative_basic_is_refused(self):
        with self.assertRaises(MoneyError):
            Payslip.from_dict({"employee": "A", "period": "2026-03", "basic": "-1000"})

    def test_a_negative_allowance_is_refused_with_a_sentence_that_explains_why(self):
        with self.assertRaises(MoneyError) as caught:
            Payslip.from_dict(
                {"employee": "A", "period": "2026-03", "basic": "1000", "allowances": {"loan": "-200"}}
            )
        self.assertIn("deduction is not an allowance", str(caught.exception))

    def test_allowances_that_are_not_a_set_are_refused(self):
        with self.assertRaises(MoneyError):
            Payslip.from_dict(
                {"employee": "A", "period": "2026-03", "basic": "1000", "allowances": ["housing"]}
            )

    def test_a_printed_figure_that_is_not_a_number_is_refused(self):
        with self.assertRaises(MoneyError):
            Payslip.from_dict(
                {"employee": "A", "period": "2026-03", "basic": "1000", "printed": {"net": "see attached"}}
            )


if __name__ == "__main__":
    unittest.main()
