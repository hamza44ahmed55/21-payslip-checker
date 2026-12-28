"""The command line: check one payslip, explain the working, print the rules."""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import csvio
from .calc import Payslip, bracket_breakdown, calculate
from .check import render, verify
from .money import MoneyError, show
from .rules import Rules, RulesError, default_path

EXIT_AGREES = 0
EXIT_DISAGREES = 1
EXIT_PROBLEM = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="payslip-checker",
        description="Recompute a payslip from its parts and say which line, if any, is wrong.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check one payslip against the rules")
    check.add_argument("payslip", help="a .json payslip or a payroll .csv export")
    check.add_argument("--rules", default=None, help="the rules file (default: rules-2026.json)")
    check.add_argument("--json", action="store_true")
    check.add_argument("--csv-out", default=None, help="write the checked lines to this CSV")

    explain = sub.add_parser("explain", help="show the arithmetic and the tax bracket by bracket")
    explain.add_argument("payslip")
    explain.add_argument("--rules", default=None)

    rules = sub.add_parser("rules", help="print the rules in force and where each number came from")
    rules.add_argument("--rules", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "rules":
            return _rules(args)
        payslip = _load(args.payslip)
        rules = Rules.load(args.rules or default_path())
        calculation = calculate(payslip, rules)
        if args.command == "explain":
            return _explain(payslip, calculation, rules)
        return _check(args, payslip, calculation, rules)
    except (RulesError, MoneyError, csvio.CsvError) as exc:
        print(f"payslip-checker: {exc}", file=sys.stderr)
        return EXIT_PROBLEM
    except OSError as exc:
        print(f"payslip-checker: {exc}", file=sys.stderr)
        return EXIT_PROBLEM


def _load(path: str) -> Payslip:
    if path.lower().endswith(".csv"):
        return csvio.read_payslip(path)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        raise MoneyError(f"no payslip at {path}") from None
    except json.JSONDecodeError as exc:
        raise MoneyError(f"{path} is not valid JSON: {exc}") from None
    return Payslip.from_dict(data)


def _rules(args: argparse.Namespace) -> int:
    rules = Rules.load(args.rules or default_path())
    print("\n".join(rules.describe()))
    return EXIT_AGREES


def _explain(payslip: Payslip, calculation, rules: Rules) -> int:
    print(f"{payslip.employee} · {payslip.period} · {payslip.currency}")
    print(f"basic {show(payslip.basic)}")
    for name, amount in sorted(payslip.allowances.items()):
        print(f"  {name}: {show(amount)}")
    print("")
    for step in calculation.steps:
        print(f"  {step}")
    print("")
    print("Tax, bracket by bracket:")
    print(f"  {'bracket':<26}{'income inside':>16}{'tax':>14}")
    for label, inside, tax in bracket_breakdown(calculation.annual_taxable, rules):
        print(f"  {label:<26}{show(inside):>16}{show(tax):>14}")
    print(f"  {'total':<26}{'':>16}{show(calculation.annual_tax):>14}")
    return EXIT_AGREES


def _check(args: argparse.Namespace, payslip: Payslip, calculation, rules: Rules) -> int:
    verdict = verify(payslip, calculation, rules)
    if args.csv_out:
        csvio.write_report(
            args.csv_out,
            payslip,
            [
                {"line": line.key, "printed": line.printed, "recomputed": line.recomputed, "difference": line.gap}
                for line in verdict.lines
            ],
        )
    if args.json:
        payload = {
            "employee": payslip.employee,
            "period": payslip.period,
            "currency": payslip.currency,
            "agrees": verdict.agrees,
            "adds_up": verdict.adds_up,
            "internal_gap": f"{verdict.internal_gap:.2f}",
            "lines": [
                {
                    "line": line.key,
                    "on_the_payslip": f"{line.printed:.2f}",
                    "recomputed": f"{line.recomputed:.2f}",
                    "difference": f"{line.gap:.2f}",
                    "agrees": line.agrees,
                }
                for line in verdict.lines
            ],
            "not_on_the_payslip": list(verdict.missing),
            "not_checked": list(verdict.unchecked),
            "rules": {"name": rules.name, "as_of": rules.as_of, "file": os.path.basename(rules.path)},
        }
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print(render(verdict, payslip, calculation, rules), end="")
    return EXIT_AGREES if verdict.agrees else EXIT_DISAGREES
