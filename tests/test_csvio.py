"""Reading somebody else's export, and writing one that is safe to open."""

import csv
import os
import tempfile
import unittest
from decimal import Decimal

from payslip.csvio import CsvError, neutralise, read_payslip, write_report

HEADER = "employee,period,currency,basic,allowance_housing,allowance_transport,gross,insurance,tax,net\n"


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="payslip-csv-")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.folder, ignore_errors=True))

    def write(self, text, name="payslip.csv"):
        path = os.path.join(self.folder, name)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        return path

    def test_a_row_becomes_a_payslip(self):
        path = self.write(HEADER + "Synthetic A,2026-03,EGP,9000.00,1200.00,500.00,10700.00,990.00,562.50,9147.50\n")
        slip = read_payslip(path)
        self.assertEqual(slip.employee, "Synthetic A")
        self.assertEqual(slip.basic, Decimal("9000.00"))
        self.assertEqual(slip.allowances, {"housing": Decimal("1200.00"), "transport": Decimal("500.00")})
        self.assertEqual(slip.printed["net"], Decimal("9147.50"))

    def test_an_empty_allowance_column_is_not_an_allowance(self):
        path = self.write(HEADER + "Synthetic A,2026-03,EGP,9000.00,,,\n")
        slip = read_payslip(path)
        self.assertEqual(slip.allowances, {})

    def test_two_payslips_in_one_file_are_refused(self):
        row = "Synthetic A,2026-03,EGP,9000.00,,,,,,\n"
        path = self.write(HEADER + row + row)
        with self.assertRaises(CsvError) as caught:
            read_payslip(path)
        self.assertIn("one at a time", str(caught.exception))

    def test_a_header_and_nothing_else_is_refused(self):
        path = self.write(HEADER)
        with self.assertRaises(CsvError):
            read_payslip(path)

    def test_a_missing_column_is_refused(self):
        path = self.write("employee,period\nSynthetic A,2026-03\n")
        with self.assertRaises(CsvError) as caught:
            read_payslip(path)
        self.assertIn("basic", str(caught.exception))

    def test_a_cell_that_is_not_an_amount_is_refused_with_its_column_name(self):
        path = self.write(HEADER + "Synthetic A,2026-03,EGP,9000.00,about a thousand,,,,\n")
        with self.assertRaises(CsvError) as caught:
            read_payslip(path)
        self.assertIn("housing", str(caught.exception))

    def test_a_column_the_tool_does_not_know_is_refused_instead_of_becoming_an_allowance(self):
        path = self.write("employee,period,basic,days_worked,gross\nSynthetic A,2026-03,9000.00,22,9000.00\n")
        with self.assertRaises(CsvError) as caught:
            read_payslip(path)
        self.assertIn("days_worked", str(caught.exception))
        self.assertIn("allowance_", str(caught.exception))

    def test_a_row_with_more_cells_than_the_header_is_refused(self):
        path = self.write(HEADER + "Synthetic A,2026-03,EGP,9000.00,0.00,0.00,9000.00,990.00,562.50,8447.50,extra\n")
        with self.assertRaises(CsvError) as caught:
            read_payslip(path)
        self.assertIn("more cells", str(caught.exception))

    def test_a_deduction_column_is_taken_off_the_net(self):
        path = self.write(HEADER.replace("net\n", "net,deduction_loan\n") + "Synthetic A,2026-03,EGP,9000.00,0.00,0.00,9000.00,990.00,562.50,8447.50,100.00\n")
        slip = read_payslip(path)
        self.assertEqual(slip.deductions, {"loan": Decimal("100.00")})
        self.assertEqual(slip.deductions_total, Decimal("100.00"))

    def test_a_negative_allowance_is_refused(self):
        path = self.write(HEADER + "Synthetic A,2026-03,EGP,9000.00,-1200.00,,,,\n")
        with self.assertRaises(CsvError):
            read_payslip(path)

    def test_a_missing_file_is_refused(self):
        with self.assertRaises(CsvError):
            read_payslip(os.path.join(self.folder, "nothing.csv"))


class FormulaSafetyTests(unittest.TestCase):
    def test_a_text_cell_that_looks_like_a_formula_is_defused(self):
        self.assertEqual(neutralise("=SUM(A1:A9)"), "'=SUM(A1:A9)")

    def test_a_text_cell_starting_with_a_plus_or_at_is_defused(self):
        self.assertEqual(neutralise("+1 555 0100"), "'+1 555 0100")
        self.assertEqual(neutralise("@here"), "'@here")

    def test_a_text_cell_that_looks_like_a_negative_number_is_defused_too(self):
        self.assertEqual(neutralise("-250.00"), "'-250.00")

    def test_ordinary_text_is_left_alone(self):
        self.assertEqual(neutralise("Synthetic Employee A"), "Synthetic Employee A")

    def test_a_real_negative_amount_in_the_report_stays_a_number(self):
        folder = tempfile.mkdtemp(prefix="payslip-out-")
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        path = os.path.join(folder, "report.csv")
        from payslip.calc import Payslip

        slip = Payslip.from_dict(
            {"employee": "=cmd()", "period": "2026-03", "basic": "1000", "printed": {"net": "1"}}
        )
        write_report(
            path,
            slip,
            [{"line": "net", "printed": Decimal("9147.50"), "recomputed": Decimal("8955.50"), "difference": Decimal("-192.00")}],
        )
        with open(path, encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["employee"], "'=cmd()", "a name from the file cannot become a formula")
        self.assertEqual(rows[0]["difference"], "-192.00", "a real amount stays a number")
        self.assertEqual(Decimal(rows[0]["difference"]), Decimal("-192.00"))


if __name__ == "__main__":
    unittest.main()
