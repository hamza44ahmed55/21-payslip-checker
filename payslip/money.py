"""Money as Decimal, because a payslip that is off by a piastre is a payslip
somebody has to explain.

Every amount in this tool is a Decimal parsed from a string, never a float.
0.1 + 0.2 is 0.30000000000000004 in binary floating point, and a payroll that
adds a dozen allowances that way ends up a piastre away from the sum a person
works out on paper.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_HALF_EVEN

CENT = Decimal("0.01")


class MoneyError(ValueError):
    """An amount that is not an amount."""


def parse(value: object, *, field: str = "amount") -> Decimal:
    """Read an amount from a string, an int or a Decimal. Never from a float."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise MoneyError(f"{field} is a true/false value, not an amount")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        raise MoneyError(f"{field} came in as a float; send the amount as a string so no digit is lost")
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise MoneyError(f"{field} is empty")
        if "," in text and not re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", text):
            raise MoneyError(f"{field} has a comma that is not a thousands separator: {value!r}")
        text = text.replace(",", "")
        try:
            amount = Decimal(text)
        except InvalidOperation:
            raise MoneyError(f"{field} is not an amount: {value!r}") from None
        if not amount.is_finite():
            raise MoneyError(f"{field} is not a number: {value!r}")
        return amount
    raise MoneyError(f"{field} is not an amount: {value!r}")


def round_money(amount: Decimal, *, rounding: str = "half_up") -> Decimal:
    """Round to the piastre, the way the rules file says to."""
    mode = {"half_up": ROUND_HALF_UP, "half_even": ROUND_HALF_EVEN}.get(rounding)
    if mode is None:
        raise MoneyError(f"unknown rounding rule: {rounding!r}")
    if not amount.is_finite():
        raise MoneyError(f"not a number, so it cannot be rounded: {amount}")
    try:
        return amount.quantize(CENT, rounding=mode)
    except InvalidOperation:
        raise MoneyError(f"too many digits to round to a piastre: {amount}") from None


def show(amount: Decimal) -> str:
    """Two decimals and thousands separators, for a person reading it."""
    rounded = round_money(amount)
    sign = "-" if rounded < 0 else ""
    whole, _, cents = f"{abs(rounded):.2f}".partition(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return f"{sign}{','.join(groups)}.{cents}"


def difference(on_payslip: Decimal, recomputed: Decimal) -> Decimal:
    return round_money(on_payslip - recomputed)
