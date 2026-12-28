// The same arithmetic as payslip/calc.py, in piastres.
import { mulRate } from "./money.js";

export function withdrawn(taxable, rules) {
  let skip = 0;
  for (const rule of rules.withdraw || []) {
    if (taxable > rule.over) skip = rule.brackets;
  }
  return skip;
}

export function progressiveTax(taxable, rules) {
  let tax = 0;
  let floor = 0;
  for (const bracket of rules.brackets.slice(withdrawn(taxable, rules))) {
    if (taxable <= floor) break;
    const ceiling = bracket.upTo === null ? taxable : bracket.upTo;
    const top = Math.min(taxable, ceiling);
    if (top > floor) tax += mulRate(top - floor, bracket.rate[0], bracket.rate[1]);
    floor = ceiling;
  }
  return tax;
}

export function calculate(payslip, rules) {
  const allowances = Object.values(payslip.allowances).reduce((sum, value) => sum + value, 0);
  const gross = payslip.basic + allowances;
  const insuredBase = rules.insurance.on === "basic" ? payslip.basic : gross;
  const insuredWage = Math.min(Math.max(insuredBase, rules.insurance.minWage), rules.insurance.maxWage);
  const insurance = mulRate(insuredWage, rules.insurance.rate[0], rules.insurance.rate[1]);
  const annualTaxable = Math.max(0, gross * 12 - insurance * 12 - rules.personalExemptionAnnual);
  const annualTax = progressiveTax(annualTaxable, rules);
  const monthlyTax = mulRate(annualTax, 1, 12);
  const net = gross - insurance - monthlyTax;
  return { gross, insuredWage, insurance, annualTaxable, annualTax, monthlyTax, net };
}

export function verify(payslip, calculation) {
  const lines = ["gross", "insurance", "tax", "net"].map((key) => {
    const recomputed = key === "tax" ? calculation.monthlyTax : calculation[key];
    const printed = payslip.printed[key];
    return { key, printed, recomputed, gap: printed - recomputed, agrees: Math.abs(printed - recomputed) <= 1 };
  });
  const expectedNet = payslip.printed.gross - payslip.printed.insurance - payslip.printed.tax;
  const internalGap = payslip.printed.net - expectedNet;
  return { lines, addsUp: Math.abs(internalGap) <= 1, internalGap };
}

// The three classic payroll mistakes, each a payslip a person could actually be
// handed. They live here rather than in the page so a test can hold them to
// their numbers: a variant that quietly prints a plausible-looking zero would
// teach the wrong lesson.
export function printedFor(slip, rules, mistake) {
  const correct = calculate(slip, rules);
  if (mistake === "insurance") {
    const wrongRules = { ...rules, insurance: { ...rules.insurance, rate: [9, 100] } };
    const wrong = calculate(slip, wrongRules);
    return { gross: wrong.gross, insurance: wrong.insurance, tax: wrong.monthlyTax, net: wrong.net };
  }
  if (mistake === "gross") {
    const annualTax = progressiveTax(correct.gross * 12, rules);
    const tax = mulRate(annualTax, 1, 12);
    return { gross: correct.gross, insurance: correct.insurance, tax, net: correct.gross - correct.insurance - tax };
  }
  if (mistake === "net") {
    return {
      gross: correct.gross,
      insurance: correct.insurance,
      tax: correct.monthlyTax,
      net: correct.net + 58850,
    };
  }
  return {
    gross: correct.gross,
    insurance: correct.insurance,
    tax: correct.monthlyTax,
    net: correct.net,
  };
}
