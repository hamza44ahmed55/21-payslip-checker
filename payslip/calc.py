"""Recompute a payslip from its parts, one line at a time.

The order matters and it is the order a payroll clerk uses: gross is the basic
plus the allowances, insurance comes off the insured wage, and income tax comes
off the year, not the month, because the brackets are annual. Doing it in any
other order gives a different answer, and a payslip that disagrees with itself is
exactly what this tool exists to find.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .money import MoneyError, parse, round_money
from .rules import Rules

MONTHS = Decimal(12)


@dataclass(frozen=True)
class Payslip:
    """What the employer printed, before anything is checked."""

    employee: str
    period: str
    basic: Decimal
    allowances: dict[str, Decimal]
    printed: dict[str, Decimal] = field(default_factory=dict)
    deductions: dict[str, Decimal] = field(default_factory=dict)
    currency: str = "EGP"

    @property
    def gross(self) -> Decimal:
        return self.basic + sum(self.allowances.values(), Decimal(0))

    @property
    def deductions_total(self) -> Decimal:
        return sum(self.deductions.values(), Decimal(0))

    @classmethod
    def from_dict(cls, data: object) -> "Payslip":
        if not isinstance(data, dict):
            raise MoneyError("a payslip is a JSON object")
        employee = data.get("employee")
        if not isinstance(employee, str) or not employee.strip():
            raise MoneyError("the payslip does not name the employee")
        period = data.get("period")
        if not isinstance(period, str) or not period.strip():
            raise MoneyError("the payslip has no pay period")
        basic = parse(data.get("basic"), field="basic")
        if basic < 0:
            raise MoneyError("the basic salary is negative")
        raw_allowances = data.get("allowances", {})
        if not isinstance(raw_allowances, dict):
            raise MoneyError("the allowances are not a set of names and amounts")
        allowances: dict[str, Decimal] = {}
        for name, amount in raw_allowances.items():
            value = parse(amount, field=f"allowance {name!r}")
            if value < 0:
                raise MoneyError(f"allowance {name!r} is negative; a deduction is not an allowance")
            allowances[str(name)] = value
        raw_deductions = data.get("deductions", {})
        if not isinstance(raw_deductions, dict):
            raise MoneyError("the deductions are not a set of names and amounts")
        deductions: dict[str, Decimal] = {}
        for name, amount in raw_deductions.items():
            value = parse(amount, field=f"deduction {name!r}")
            if value < 0:
                raise MoneyError(f"deduction {name!r} is negative; write what is taken off, as a positive amount")
            deductions[str(name)] = value
        printed_raw = data.get("printed", {})
        if not isinstance(printed_raw, dict):
            raise MoneyError("the printed figures are not a set of names and amounts")
        printed = {str(name): parse(value, field=f"printed {name}") for name, value in printed_raw.items()}
        return cls(
            employee=employee.strip(),
            period=period.strip(),
            basic=basic,
            allowances=allowances,
            printed=printed,
            deductions=deductions,
            currency=str(data.get("currency", "EGP")),
        )


@dataclass(frozen=True)
class Calculation:
    gross: Decimal
    insured_wage: Decimal
    insurance: Decimal
    annual_taxable: Decimal
    annual_tax: Decimal
    monthly_tax: Decimal
    net: Decimal
    steps: tuple[str, ...] = ()

    def lines(self) -> dict[str, Decimal]:
        return {
            "gross": self.gross,
            "insurance": self.insurance,
            "tax": self.monthly_tax,
            "net": self.net,
        }


def calculate(payslip: Payslip, rules: Rules) -> Calculation:
    """Recompute the payslip from the basic, the allowances and the rules."""
    gross = round_money(payslip.gross, rounding=rules.rounding)
    insured_base = payslip.basic if rules.insurance_on == "basic" else gross
    insured_wage = min(max(insured_base, rules.min_insured_wage), rules.max_insured_wage)
    insurance = round_money(insured_wage * rules.insurance_rate, rounding=rules.rounding)
    annual_gross = gross * MONTHS
    annual_insurance = insurance * MONTHS
    annual_taxable = annual_gross - annual_insurance - rules.personal_exemption_annual
    if annual_taxable < 0:
        annual_taxable = Decimal("0.00")
    annual_tax = progressive_tax(annual_taxable, rules)
    monthly_tax = round_money(annual_tax / MONTHS, rounding=rules.rounding)
    deductions_total = round_money(payslip.deductions_total, rounding=rules.rounding)
    net = round_money(gross - insurance - monthly_tax - deductions_total, rounding=rules.rounding)
    steps = (
        f"gross = basic {payslip.basic:,.2f} + allowances {sum(payslip.allowances.values(), Decimal(0)):,.2f} "
        f"= {gross:,.2f}",
        f"insured wage = {insured_base:,.2f} held between {rules.min_insured_wage:,.2f} and "
        f"{rules.max_insured_wage:,.2f} = {insured_wage:,.2f}",
        f"insurance = {insured_wage:,.2f} x {rules.insurance_rate * 100:.2f}% = {insurance:,.2f}",
        f"annual taxable = ({gross:,.2f} x 12) - ({insurance:,.2f} x 12) - "
        f"{rules.personal_exemption_annual:,.2f} = {annual_taxable:,.2f}",
        f"annual tax = {annual_tax:,.2f} over the brackets",
        f"monthly tax = {annual_tax:,.2f} / 12 = {monthly_tax:,.2f}",
        f"net = {gross:,.2f} - {insurance:,.2f} - {monthly_tax:,.2f} - deductions {deductions_total:,.2f} "
        f"= {net:,.2f}",
    )
    return Calculation(
        gross=gross,
        insured_wage=insured_wage,
        insurance=insurance,
        annual_taxable=annual_taxable,
        annual_tax=annual_tax,
        monthly_tax=monthly_tax,
        net=net,
        steps=steps,
    )


def withdrawn(annual_taxable: Decimal, rules: Rules) -> int:
    """How many of the lowest brackets the law withdraws at this income.

    Above a high enough income the zero-rated band, and then the ones after it,
    stop applying: the same table, shifted up. Reading the table without that
    step understates the tax of exactly the people who pay the most.
    """
    skip = 0
    for over, count in rules.withdraw:
        if annual_taxable > over:
            skip = count
    return skip


def progressive_tax(annual_taxable: Decimal, rules: Rules) -> Decimal:
    """Tax the part of the income that falls in each bracket, and only that part."""
    tax = Decimal(0)
    floor = Decimal(0)
    for bracket in rules.brackets[withdrawn(annual_taxable, rules):]:
        ceiling = bracket.up_to if bracket.up_to is not None else annual_taxable
        if annual_taxable <= floor:
            break
        slice_top = min(annual_taxable, ceiling)
        if slice_top > floor:
            tax += (slice_top - floor) * bracket.rate
        floor = ceiling
    return round_money(tax, rounding=rules.rounding)


def bracket_breakdown(annual_taxable: Decimal, rules: Rules) -> list[tuple[str, Decimal, Decimal]]:
    """Each bracket, the part of the income inside it, and the tax it produced."""
    rows: list[tuple[str, Decimal, Decimal]] = []
    floor = Decimal(0)
    for bracket in rules.brackets[withdrawn(annual_taxable, rules):]:
        ceiling = bracket.up_to if bracket.up_to is not None else annual_taxable
        slice_top = min(annual_taxable, ceiling)
        inside = max(Decimal(0), slice_top - floor)
        rows.append((bracket.label(), inside, round_money(inside * bracket.rate, rounding=rules.rounding)))
        floor = ceiling
        if annual_taxable <= ceiling:
            break
    return rows
