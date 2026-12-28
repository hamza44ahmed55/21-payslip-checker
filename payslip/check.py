"""Compare what the payslip says with what the rules say, line by line.

A wrong payslip is rarely wrong everywhere. One line is off, usually because a
rate was applied to the wrong base or a bracket was read from the month instead
of the year, and the rest of the page is right. So the check does not say "wrong":
it names the line, prints what the payslip says, what the rules give, and the gap
between them, and it says whether the payslip at least adds up on its own terms.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .calc import Calculation, Payslip, withdrawn
from .money import difference, round_money, show
from .rules import Rules

TOLERANCE = Decimal("0.01")

LINE_NAMES = {
    "gross": ("gross", "الإجمالي"),
    "insurance": ("insurance", "التأمينات"),
    "tax": ("tax", "الضريبة"),
    "net": ("net", "الصافي"),
}


@dataclass(frozen=True)
class Line:
    key: str
    printed: Decimal
    recomputed: Decimal

    @property
    def gap(self) -> Decimal:
        return difference(self.printed, self.recomputed)

    @property
    def agrees(self) -> bool:
        return abs(self.gap) <= TOLERANCE


@dataclass(frozen=True)
class Verdict:
    lines: tuple[Line, ...]
    missing: tuple[str, ...]
    unchecked: tuple[str, ...]
    adds_up: bool
    internal_gap: Decimal

    @property
    def agrees(self) -> bool:
        return self.adds_up and not self.missing and all(line.agrees for line in self.lines)

    def first_wrong(self) -> Line | None:
        for line in self.lines:
            if not line.agrees:
                return line
        return None


def verify(payslip: Payslip, calculation: Calculation, rules: Rules) -> Verdict:
    recomputed = calculation.lines()
    lines: list[Line] = []
    missing: list[str] = []
    for key, amount in recomputed.items():
        printed = payslip.printed.get(key)
        if printed is None:
            missing.append(key)
            continue
        lines.append(Line(key=key, printed=round_money(printed), recomputed=amount))
    unchecked = tuple(sorted(set(payslip.printed) - set(recomputed)))
    internal_gap = Decimal("0.00")
    adds_up = True
    if {"gross", "insurance", "tax", "net"} <= set(payslip.printed):
        expected_net = (
            payslip.printed["gross"]
            - payslip.printed["insurance"]
            - payslip.printed["tax"]
            - payslip.deductions_total
        )
        internal_gap = difference(payslip.printed["net"], round_money(expected_net))
        adds_up = abs(internal_gap) <= TOLERANCE
    return Verdict(
        lines=tuple(lines),
        missing=tuple(missing),
        unchecked=unchecked,
        adds_up=adds_up,
        internal_gap=internal_gap,
    )


def render(verdict: Verdict, payslip: Payslip, calculation: Calculation, rules: Rules) -> str:
    out = [f"{payslip.employee} · {payslip.period} · {payslip.currency}", ""]
    out.append(f"{'line':<10}{'on the payslip':>16}{'recomputed':>16}{'difference':>14}")
    for line in verdict.lines:
        name = LINE_NAMES.get(line.key, (line.key, ""))[0]
        mark = "" if line.agrees else "  <- does not agree"
        out.append(f"{name:<10}{show(line.printed):>16}{show(line.recomputed):>16}{show(line.gap):>14}{mark}")
    out.append("")
    if verdict.missing:
        out.append(f"not on the payslip at all: {', '.join(verdict.missing)}")
    if verdict.unchecked:
        out.append(f"on the payslip and not checked by this tool: {', '.join(verdict.unchecked)}")
    if not verdict.adds_up:
        adds_to = round_money(
            payslip.printed["gross"]
            - payslip.printed["insurance"]
            - payslip.printed["tax"]
            - payslip.deductions_total
        )
        out.append(
            "the payslip does not add up on its own terms: gross - insurance - tax is "
            f"{show(adds_to)}, and it prints a net {show(verdict.internal_gap)} away from that."
        )
    out.append("")
    if verdict.agrees:
        out.append("Every line agrees with the rules, to the piastre.")
    else:
        wrong = verdict.first_wrong()
        if wrong is not None:
            name = LINE_NAMES.get(wrong.key, (wrong.key, ""))[0]
            out.append(
                f"The {name} does not agree: the payslip says {show(wrong.printed)} and the rules give "
                f"{show(wrong.recomputed)}, a gap of {show(wrong.gap)}."
            )
            if wrong.key == "insurance":
                base = "the basic salary" if rules.insurance_on == "basic" else "the gross"
                out.append(
                    f"Insurance is {rules.insurance_rate * 100:.2f}% of the insured wage, which is {base} "
                    f"held between {show(rules.min_insured_wage)} and {show(rules.max_insured_wage)}."
                )
            if wrong.key == "tax":
                out.append("Tax is worked out on the year and then divided by twelve, not on the month.")
                skipped = rules.brackets[: withdrawn(calculation.annual_taxable, rules)]
                if skipped:
                    out.append(
                        "At this income the lowest bracket"
                        + ("s are" if len(skipped) > 1 else " is")
                        + " withdrawn: "
                        + ", ".join(bracket.label() for bracket in skipped)
                        + "."
                    )
        if verdict.missing:
            out.append("A line that is not on the payslip cannot be checked.")
    out.append("")
    out.append("How the rules get there:")
    out.extend(f"  {step}" for step in calculation.steps)
    return "\n".join(out).rstrip() + "\n"
