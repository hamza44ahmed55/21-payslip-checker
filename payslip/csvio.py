"""Reading a payslip export, and writing the check back out.

Two things matter here. A text field that came out of somebody else's file must
not become a spreadsheet formula when the report is opened in Excel or Sheets,
so any text that starts with =, +, -, @ or a control character is written with a
leading apostrophe, which both spreadsheets treat as "this is text". And a real
amount must stay a number: a deduction of -250.00 is written as -250.00, not as
text with an apostrophe in front of it, because a number that turns into text is
a number somebody cannot add up.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal

from .calc import Payslip
from .money import MoneyError, parse, round_money

PRINTED = ("gross", "insurance", "tax", "net")
DANGEROUS_START = ("=", "+", "-", "@", "\t", "\r", "\n")


class CsvError(ValueError):
    """A payslip export this tool will not guess its way through."""


def neutralise(text: str) -> str:
    """Make a text cell safe to open in a spreadsheet without changing its meaning."""
    if text.startswith(DANGEROUS_START):
        return "'" + text
    return text


def read_payslip(path: str) -> Payslip:
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    except FileNotFoundError:
        raise CsvError(f"no payslip at {path}") from None
    except UnicodeDecodeError:
        raise CsvError(f"{path} is not text this tool can read") from None
    if not rows:
        raise CsvError(f"{path} has a header and no payslip in it")
    if len(rows) > 1:
        raise CsvError(f"{path} holds {len(rows)} payslips; check one at a time so a wrong line has one owner")
    if any(key is None for key in rows[0]):
        raise CsvError("a row has more cells than the header has columns, so the columns cannot be trusted")
    row = {str(key).strip(): (value or "").strip() for key, value in rows[0].items() if key}
    for required in ("employee", "period", "basic"):
        if required not in row:
            raise CsvError(f"the export has no {required!r} column")
    allowances: dict[str, Decimal] = {}
    deductions: dict[str, Decimal] = {}
    printed: dict[str, Decimal] = {}
    for name, value in row.items():
        if name in ("employee", "period", "currency", "basic"):
            continue
        if value == "":
            continue
        if name in PRINTED:
            bucket, label = printed, name
        elif name.startswith("allowance_"):
            bucket, label = allowances, name[len("allowance_"):]
        elif name.startswith("deduction_"):
            bucket, label = deductions, name[len("deduction_"):]
        else:
            raise CsvError(
                f"column {name!r} is not a line this tool knows: use gross, insurance, tax, net, "
                "allowance_<name> or deduction_<name>"
            )
        try:
            amount = parse(value, field=name)
        except MoneyError as exc:
            raise CsvError(str(exc)) from None
        if amount < 0 and bucket is not printed:
            raise CsvError(f"{name!r} is negative; a deduction goes in a deduction_ column as a positive amount")
        bucket[label] = amount
    return Payslip.from_dict(
        {
            "employee": row["employee"],
            "period": row["period"],
            "currency": row.get("currency") or "EGP",
            "basic": row["basic"],
            "allowances": {name: str(amount) for name, amount in allowances.items()},
            "deductions": {name: str(amount) for name, amount in deductions.items()},
            "printed": {name: str(amount) for name, amount in printed.items()},
        }
    )


def write_report(path: str, payslip: Payslip, lines: list[dict]) -> None:
    """Write the checked lines as CSV, with text made safe and amounts left as numbers."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["employee", "period", "line", "on_the_payslip", "recomputed", "difference"])
    for line in lines:
        writer.writerow(
            [
                neutralise(payslip.employee),
                neutralise(payslip.period),
                line["line"],
                _amount(line["printed"]),
                _amount(line["recomputed"]),
                _amount(line["difference"]),
            ]
        )
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(buffer.getvalue())


def _amount(value: Decimal) -> str:
    """A number stays a number, including when it is negative."""
    return f"{round_money(value):.2f}"
