"""Money: the parsing, the rounding, and the formatting a person reads."""

import unittest
from decimal import Decimal

from payslip.money import MoneyError, difference, parse, round_money, show


class ParseTests(unittest.TestCase):
    def test_a_string_amount_is_read_exactly(self):
        self.assertEqual(parse("14100.05"), Decimal("14100.05"))

    def test_thousands_separators_are_accepted(self):
        self.assertEqual(parse("1,250.00"), Decimal("1250.00"))

    def test_an_integer_is_an_amount(self):
        self.assertEqual(parse(1200), Decimal("1200"))

    def test_a_float_is_refused_because_it_loses_digits(self):
        with self.assertRaises(MoneyError):
            parse(0.1 + 0.2)

    def test_a_true_false_value_is_refused(self):
        with self.assertRaises(MoneyError):
            parse(True)

    def test_an_empty_string_is_refused(self):
        with self.assertRaises(MoneyError):
            parse("   ")

    def test_words_are_refused(self):
        with self.assertRaises(MoneyError):
            parse("about twelve thousand")

    def test_nothing_at_all_is_refused(self):
        with self.assertRaises(MoneyError):
            parse(None)

    def test_not_a_number_is_refused_rather_than_carried_into_the_sums(self):
        for text in ("NaN", "sNaN", "Infinity", "-Infinity"):
            with self.assertRaises(MoneyError):
                parse(text, field="net")

    def test_a_rounded_not_a_number_is_refused(self):
        with self.assertRaises(MoneyError):
            round_money(Decimal("NaN"))

    def test_scientific_notation_is_read_as_the_amount_it_is(self):
        self.assertEqual(parse("1e5"), Decimal("100000"))

    def test_a_comma_that_is_not_a_thousands_separator_is_refused(self):
        with self.assertRaises(MoneyError):
            parse("1.234,56")

    def test_thousands_separators_are_still_accepted(self):
        self.assertEqual(parse("1,234,567.89"), Decimal("1234567.89"))

    def test_an_amount_too_big_to_round_is_refused_with_a_sentence(self):
        with self.assertRaises(MoneyError):
            round_money(Decimal("1e40"))

    def test_the_error_names_the_field(self):
        with self.assertRaises(MoneyError) as caught:
            parse("x", field="basic")
        self.assertIn("basic", str(caught.exception))


class RoundTests(unittest.TestCase):
    def test_half_up_rounds_a_half_piastre_up(self):
        self.assertEqual(round_money(Decimal("0.005")), Decimal("0.01"))

    def test_half_even_rounds_a_half_piastre_to_the_even_piastre(self):
        self.assertEqual(round_money(Decimal("0.005"), rounding="half_even"), Decimal("0.00"))
        self.assertEqual(round_money(Decimal("0.015"), rounding="half_even"), Decimal("0.02"))

    def test_an_unknown_rounding_rule_is_refused(self):
        with self.assertRaises(MoneyError):
            round_money(Decimal("1.00"), rounding="banker's")

    def test_a_negative_amount_rounds_away_from_zero_the_same_way(self):
        self.assertEqual(round_money(Decimal("-0.005")), Decimal("-0.01"))


class ShowTests(unittest.TestCase):
    def test_zero_is_two_decimals(self):
        self.assertEqual(show(Decimal("0")), "0.00")

    def test_thousands_are_grouped(self):
        self.assertEqual(show(Decimal("1234567.891")), "1,234,567.89")

    def test_a_negative_amount_keeps_its_sign(self):
        self.assertEqual(show(Decimal("-250.5")), "-250.50")

    def test_a_small_amount_has_no_separator(self):
        self.assertEqual(show(Decimal("999.99")), "999.99")

    def test_the_difference_is_signed_and_rounded(self):
        self.assertEqual(difference(Decimal("1080.00"), Decimal("1320.00")), Decimal("-240.00"))


if __name__ == "__main__":
    unittest.main()
