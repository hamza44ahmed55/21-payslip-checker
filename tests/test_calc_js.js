// The page does its own arithmetic so it can run without the tool, which means
// it has to agree with the tool to the piastre. These checks use the same numbers
// as tests/test_calc.py.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

let passed = 0;

function check(name, run) {
  try {
    run();
    passed += 1;
  } catch (error) {
    console.error(`FAIL ${name}`);
    console.error(error.message);
    process.exitCode = 1;
  }
}

(async () => {
  const { rules } = await import("../docs/rules.js");
  const { toPiastres, show, mulRate } = await import("../docs/money.js");
  const { calculate, printedFor, progressiveTax, withdrawn, verify } = await import("../docs/calc.js");

  const slip = { basic: toPiastres("12000.00"), allowances: { housing: toPiastres("1500.00"), transport: toPiastres("600.00") } };
  const correct = calculate(slip, rules);

  check("the worked example matches the Python side", () => {
    assert.equal(show(correct.gross), "14,100.00");
    assert.equal(show(correct.insurance), "1,320.00");
    assert.equal(show(correct.annualTaxable), "133,360.00");
    assert.equal(show(correct.annualTax), "16,422.00");
    assert.equal(show(correct.monthlyTax), "1,368.50");
    assert.equal(show(correct.net), "11,411.50");
  });

  check("an amount is read to the piastre", () => {
    assert.equal(toPiastres("1,250.05"), 125005);
    assert.equal(toPiastres("0.00"), 0);
  });

  check("an amount that is not an amount is refused", () => {
    assert.throws(() => toPiastres("about a thousand"));
    assert.throws(() => toPiastres("12.345"));
  });

  check("a rate rounds half up", () => {
    assert.equal(mulRate(5, 1, 2), 3, "2.5 piastres rounds to 3");
    assert.equal(mulRate(4, 1, 2), 2);
    assert.equal(mulRate(1, 275, 1000), 0, "0.275 piastres rounds to 0");
  });

  check("a low basic is insured at the floor", () => {
    const low = calculate({ basic: toPiastres("1000.00"), allowances: {} }, rules);
    assert.equal(show(low.insurance), "297.00");
  });

  check("a high basic is insured only up to the ceiling", () => {
    const high = calculate({ basic: toPiastres("30000.00"), allowances: {} }, rules);
    assert.equal(show(high.insuredWage), "16,700.00");
    assert.equal(show(high.insurance), "1,837.00");
  });

  check("income at the top of the zero bracket pays nothing", () => {
    assert.equal(progressiveTax(4000000, rules), 0);
    assert.equal(show(progressiveTax(5500000, rules)), "1,500.00");
  });

  check("the low brackets are withdrawn above 600,000", () => {
    assert.equal(withdrawn(60000000, rules), 0);
    assert.equal(withdrawn(60000001, rules), 1);
    assert.equal(withdrawn(121000000, rules), 5);
    assert.equal(show(progressiveTax(65000000, rules)), "141,250.00");
  });

  check("at the 1.2m ceiling four brackets are gone and above it five", () => {
    assert.equal(show(progressiveTax(120000000, rules)), "290,000.00");
    assert.equal(show(progressiveTax(121000000, rules)), "302,750.00");
  });

  check("a correct payslip agrees on every line", () => {
    const printed = {
      gross: correct.gross,
      insurance: correct.insurance,
      tax: correct.monthlyTax,
      net: correct.net,
    };
    const verdict = verify({ ...slip, printed }, correct);
    assert.equal(verdict.lines.length, 4);
    assert.ok(verdict.lines.every((line) => line.agrees));
    assert.ok(verdict.addsUp);
  });

  check("one piastre is accepted and two are not", () => {
    const printed = {
      gross: correct.gross,
      insurance: correct.insurance,
      tax: correct.monthlyTax + 1,
      net: correct.net - 1,
    };
    assert.ok(verify({ ...slip, printed }, correct).lines.every((line) => line.agrees));
    const further = {
      gross: correct.gross,
      insurance: correct.insurance,
      tax: correct.monthlyTax + 2,
      net: correct.net - 2,
    };
    assert.equal(verify({ ...slip, printed: further }, correct).lines.some((line) => !line.agrees), true);
  });

  check("a payslip that does not add up to itself is caught", () => {
    const printed = {
      gross: correct.gross,
      insurance: correct.insurance,
      tax: correct.monthlyTax,
      net: correct.net + 1000,
    };
    const verdict = verify({ ...slip, printed }, correct);
    assert.equal(verdict.addsUp, false);
    assert.equal(show(verdict.internalGap), "10.00");
  });

  check("the wrong insurance rate is the one the demo shows", () => {
    const wrongRules = { ...rules, insurance: { ...rules.insurance, rate: [9, 100] } };
    const wrong = calculate(slip, wrongRules);
    assert.equal(show(wrong.insurance), "1,080.00");
    assert.equal(show(wrong.monthlyTax), "1,416.50");
    assert.equal(show(wrong.net), "11,603.50");
  });

  check("the correct payslip variant prints the rules' own numbers", () => {
    const printed = printedFor(slip, rules, "none");
    assert.equal(show(printed.tax), "1,368.50");
    assert.equal(show(printed.net), "11,411.50");
  });

  check("the insurance variant prints a payslip worked out at 9%", () => {
    const printed = printedFor(slip, rules, "insurance");
    assert.equal(show(printed.insurance), "1,080.00");
    assert.equal(show(printed.tax), "1,416.50");
    assert.equal(show(printed.net), "11,603.50");
    assert.equal(verify({ ...slip, printed }, correct).lines.filter((line) => !line.agrees).length, 3);
  });

  check("the gross-taxed variant prints a tax that is too high, not a zero", () => {
    const printed = printedFor(slip, rules, "gross");
    assert.equal(show(printed.tax), "1,965.83", "23,590.00 over the year, divided by twelve");
    assert.equal(show(printed.net), "10,814.17");
    assert.ok(printed.tax > correct.monthlyTax, "taxing the gross overcharges");
    const verdict = verify({ ...slip, printed }, correct);
    assert.deepEqual(verdict.lines.filter((line) => !line.agrees).map((line) => line.key), ["tax", "net"]);
    assert.equal(show(verdict.lines.find((line) => line.key === "tax").gap), "597.33");
  });

  check("the net variant breaks only the sum, not the rates", () => {
    const printed = printedFor(slip, rules, "net");
    assert.equal(show(printed.tax), "1,368.50");
    assert.equal(show(printed.net), "12,000.00");
    const verdict = verify({ ...slip, printed }, correct);
    assert.equal(verdict.addsUp, false);
    assert.equal(verdict.lines.filter((line) => !line.agrees).map((line) => line.key).join(), "net");
  });

  check("no variant prints a tax of zero on a salary that owes tax", () => {
    for (const mistake of ["none", "insurance", "gross", "net"]) {
      assert.ok(printedFor(slip, rules, mistake).tax > 0, `${mistake} printed no tax`);
    }
  });

  check("the page's rules copy matches the shipped file", () => {
    const shipped = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "rules-2026.json"), "utf8"));
    assert.equal(rules.brackets.length, shipped.brackets.length);
    assert.equal(rules.brackets.at(-1).rate[0] / rules.brackets.at(-1).rate[1], Number(shipped.brackets.at(-1).rate));
    assert.equal(rules.personalExemptionAnnual, Number(shipped.personal_exemption_annual) * 100);
    assert.equal(rules.insurance.minWage, Number(shipped.insurance.min_monthly_wage) * 100);
    assert.equal(rules.insurance.maxWage, Number(shipped.insurance.max_monthly_wage) * 100);
    assert.equal(rules.withdraw.length, shipped.withdraw.length);
    assert.equal(rules.withdraw.at(-1).brackets, shipped.withdraw.at(-1).brackets);
    assert.equal(rules.withdraw.at(-1).over, Number(shipped.withdraw.at(-1).over) * 100);
  });

  if (process.exitCode) {
    console.error(`browser engine: ${passed} checks passed, some failed`);
  } else {
    console.log(`browser engine: ${passed} checks passed`);
  }
})();
