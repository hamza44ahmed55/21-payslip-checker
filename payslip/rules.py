"""The rules a payslip is checked against, kept in a file rather than in the code.

Tax brackets and insurance rates are not facts about arithmetic, they are facts
about a law in a particular year. Putting them in the code would make the tool
quietly wrong the day the law changes, and would leave nothing to check against.
So they live in a JSON file that names where each number came from and when it
was read, and the tool refuses a rules file it cannot make sense of.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from decimal import Decimal

from .money import MoneyError, parse


class RulesError(ValueError):
    """A rules file that cannot be used, with a sentence saying why."""


@dataclass(frozen=True)
class Bracket:
    up_to: Decimal | None  # annual income ceiling for this bracket, None = no ceiling
    rate: Decimal

    def label(self) -> str:
        ceiling = "and above" if self.up_to is None else f"up to {self.up_to:,.2f}"
        return f"{self.rate * 100:.2f}% {ceiling}"


@dataclass(frozen=True)
class Rules:
    name: str
    as_of: str
    currency: str
    rounding: str
    personal_exemption_annual: Decimal
    insurance_rate: Decimal
    insurance_on: str
    min_insured_wage: Decimal
    max_insured_wage: Decimal
    brackets: tuple[Bracket, ...]
    withdraw: tuple[tuple[Decimal, int], ...] = field(default_factory=tuple)
    sources: tuple[dict, ...] = field(default_factory=tuple)
    path: str = ""

    @classmethod
    def load(cls, path: str) -> "Rules":
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle, parse_float=Decimal)
        except FileNotFoundError:
            raise RulesError(f"no rules file at {path}") from None
        except json.JSONDecodeError as exc:
            raise RulesError(f"{path} is not valid JSON: {exc}") from None
        return cls.from_dict(data, path=path)

    @classmethod
    def from_dict(cls, data: object, *, path: str = "") -> "Rules":
        if not isinstance(data, dict):
            raise RulesError("a rules file is a JSON object")
        for key in ("name", "as_of", "currency", "brackets", "insurance", "personal_exemption_annual"):
            if key not in data:
                raise RulesError(f"the rules file has no {key!r}")
        try:
            insurance = data["insurance"]
            if not isinstance(insurance, dict):
                raise RulesError("the insurance section is not an object")
            brackets = []
            previous = Decimal("-1")
            for position, raw in enumerate(data["brackets"], start=1):
                if not isinstance(raw, dict) or "rate" not in raw:
                    raise RulesError(f"bracket {position} has no rate")
                up_to = raw.get("up_to")
                ceiling = None if up_to is None else parse(up_to, field=f"bracket {position} ceiling")
                if ceiling is not None and ceiling <= previous:
                    raise RulesError(f"bracket {position} does not end above the bracket before it")
                rate = parse(raw["rate"], field=f"bracket {position} rate")
                if rate < 0 or rate > 1:
                    raise RulesError(f"bracket {position} has a rate outside 0 to 1")
                brackets.append(Bracket(up_to=ceiling, rate=rate))
                previous = ceiling if ceiling is not None else previous
            if not brackets:
                raise RulesError("the rules file has no tax brackets")
            if brackets[-1].up_to is not None:
                raise RulesError("the last bracket has no ceiling, so the top rate would never apply")
            withdraw: list[tuple[Decimal, int]] = []
            for position, raw in enumerate(data.get("withdraw", []), start=1):
                if not isinstance(raw, dict) or "over" not in raw or "brackets" not in raw:
                    raise RulesError(f"withdrawal rule {position} needs 'over' and 'brackets'")
                over = parse(raw["over"], field=f"withdrawal {position} threshold")
                count = raw["brackets"]
                if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                    raise RulesError(f"withdrawal {position} does not say how many brackets are withdrawn")
                if count >= len(brackets):
                    raise RulesError(f"withdrawal {position} withdraws every bracket")
                if withdraw and over <= withdraw[-1][0]:
                    raise RulesError(f"withdrawal {position} does not sit above the one before it")
                withdraw.append((over, count))
            minimum = parse(insurance.get("min_monthly_wage"), field="minimum insured wage")
            maximum = parse(insurance.get("max_monthly_wage"), field="maximum insured wage")
            if minimum > maximum:
                raise RulesError("the minimum insured wage is above the maximum")
            rate = parse(insurance.get("employee_rate"), field="employee insurance rate")
            if rate < 0 or rate > 1:
                raise RulesError("the employee insurance rate is outside 0 to 1")
            on = insurance.get("on", "basic")
            if on not in ("basic", "gross"):
                raise RulesError("insurance is taken on 'basic' or 'gross', nothing else")
            rounding = data.get("rounding", "half_up")
            if rounding not in ("half_up", "half_even"):
                raise RulesError(f"unknown rounding rule: {rounding!r}")
            exemption = parse(data["personal_exemption_annual"], field="personal exemption")
            if exemption < 0:
                raise RulesError("the personal exemption is negative")
        except MoneyError as exc:
            raise RulesError(str(exc)) from None
        sources = data.get("sources", [])
        if not isinstance(sources, list):
            raise RulesError("the sources section is not a list")
        return cls(
            name=str(data["name"]),
            as_of=str(data["as_of"]),
            currency=str(data["currency"]),
            rounding=rounding,
            personal_exemption_annual=exemption,
            insurance_rate=rate,
            insurance_on=on,
            min_insured_wage=minimum,
            max_insured_wage=maximum,
            brackets=tuple(brackets),
            withdraw=tuple(withdraw),
            sources=tuple(sources),
            path=path,
        )

    def describe(self) -> list[str]:
        lines = [
            f"{self.name} (as of {self.as_of}, {self.currency})",
            f"personal exemption: {self.personal_exemption_annual:,.2f} a year",
            f"employee insurance: {self.insurance_rate * 100:.2f}% of {self.insurance_on}, "
            f"insured wage between {self.min_insured_wage:,.2f} and {self.max_insured_wage:,.2f} a month",
            "income tax on annual taxable income:",
        ]
        lines.extend(f"  {bracket.label()}" for bracket in self.brackets)
        for over, count in self.withdraw:
            lines.append(f"  above {over:,.2f} a year, the lowest {count} bracket(s) are withdrawn")
        for source in self.sources:
            lines.append(f"source: {source.get('what', '')} — {source.get('source', '')} ({source.get('read', '')})")
        return lines


def default_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "rules-2026.json")
