# مدقق الإيصالات · Payslip checker

A payslip arrives as a page of numbers and one line at the bottom that matters:
what actually reaches your account. If the insurance was taken at the wrong rate,
or the tax was worked out on the month instead of the year, the page still looks
like a payslip. It adds up. It has a stamp. And nobody can tell by reading it
whether the number at the bottom is the right one.

**The idea:** a payslip is a sum, so it can be recomputed from its parts and
compared line by line, and the gap in piastres is the evidence. The same shape of
check is what a payroll test suite does for a whole company, and what an auditor
does by hand with a calculator and a copy of the law.

Live page: https://hamza44ahmed55.github.io/21-payslip-checker/

## What it does

```bash
# check one payslip against the rules, line by line
python3 run_payslip_check.py check examples/payslip-synthetic.json

# show the arithmetic and the tax bracket by bracket
python3 run_payslip_check.py explain examples/payslip-synthetic.json

# print the rules in force, and where every number in them came from
python3 run_payslip_check.py rules
```

The report names the line that is wrong instead of saying "wrong":

```
Synthetic Employee A · 2026-03 · EGP

line        on the payslip      recomputed    difference
gross            14,100.00       14,100.00          0.00
insurance         1,080.00        1,320.00       -240.00  <- does not agree
tax               1,416.50        1,368.50         48.00  <- does not agree
net              11,603.50       11,411.50        192.00  <- does not agree

The insurance does not agree: the payslip says 1,080.00 and the rules give
1,320.00, a gap of -240.00.
Insurance is 11.00% of the insured wage, which is the basic held between
2,700.00 and 16,700.00.
```

One wrong rate moves three lines, and the check shows all three rather than
stopping at the first.

Exit codes, so a script can fail loudly: `0` every line agrees, `1` a line does
not, `2` the payslip or the rules could not be read.

## The rules are a file, not an opinion in the code

Tax brackets and insurance rates are facts about a law in a particular year.
Baked into the code they would be quietly wrong the day the law changes, so they
live in `rules-2026.json`, and each number carries the source it was read from
and the date:

- income tax brackets and the raised zero-rated band: Law No. 7 of 2024, as
  summarised by Deloitte Middle East
- annual personal exemption of 20,000: the same amendment
- employee insurance at 11% of the insured wage: PwC Worldwide Tax Summaries
- insured wage from 2,700 to 16,700 a month from 1 January 2026: BDO Global, on
  the National Social Insurance Authority announcement
- the low brackets withdrawn in steps above 600,000 a year: the same Deloitte
  table, which is why a high salary is not taxed by reading the seven rows
  naively

`run_payslip_check.py rules` prints them with those sources. The tool refuses a
rules file it cannot make sense of: brackets out of order, a last bracket with a
ceiling, a rate above 1, a minimum wage above the maximum, an unknown rounding
rule, or an amount that is not an amount, each with a sentence naming the field.

## What it refuses to guess

- **Money is Decimal, never a float.** A rate applied to a float and rounded is
  how a payroll ends a piastre away from the sum on paper. An amount that arrives
  as a float is refused, and the error says to send it as a string.
- **One piastre is accepted, two is not.** The tolerance is written down in the
  code as a piastre, because that is the smallest unit a payslip can be wrong by.
- **A payslip that does not add up to itself is caught first.** Before any rules:
  gross minus insurance minus tax must equal net. A page that fails that is
  broken whatever the rates are.
- **A line the payslip does not print is reported as missing**, and a line the
  tool does not know is reported as unchecked. Silence is not agreement.
- **Other deductions are taken off the net, not treated as allowances.** A loan
  repayment is money the employer took, so it lowers the net and the check
  expects that; writing it as a negative allowance is refused.
- **A CSV column the tool does not recognise is refused, not guessed at.** A
  column called `days_worked` would otherwise be added to the gross as if it were
  money. The only columns read are `employee`, `period`, `currency`, `basic`,
  `gross`, `insurance`, `tax`, `net`, `allowance_<name>` and `deduction_<name>`,
  and a row with more cells than the header is refused because a stray comma
  would shift every column after it.
- **A text field from somebody else's file cannot become a formula.** A name or a
  period that starts with `=`, `+`, `-` or `@` is written into the CSV report
  with a leading apostrophe, so Excel and Sheets read it as text. A real amount,
  including a negative one, is written as a number, because a number turned into
  text is a number nobody can add up.
- **Real payslips stay on the device.** The tool reads the file you point it at,
  writes the report you ask for, and sends nothing anywhere. There is no upload,
  no telemetry and no network code at all. Every example in this repository is
  invented: `Synthetic Employee A` and `Synthetic Employee B` are not people, and
  the amounts are made up to show a wrong line, not taken from anybody's pay.

## What makes a test worth keeping

This project is about unit tests, so the tests are the point. Each one here
exists because it would fail if a specific piece of behaviour broke, and it
names that behaviour in its name:

- `test_a_low_basic_is_insured_at_the_floor` fails the moment the floor is
  dropped from the clamp.
- `test_income_one_piastre_over_still_rounds_to_nothing` fails if the brackets
  stop being applied to the slice instead of the whole income.
- `test_a_negative_allowance_is_refused_with_a_sentence_that_explains_why` fails
  if a deduction starts being accepted as an allowance.
- `test_a_real_negative_amount_in_the_report_stays_a_number` fails if the formula
  guard is applied to every cell instead of to text only.
- `test_a_payslip_that_does_not_add_up_is_caught_even_when_each_line_looks_plausible`
  fails if the internal check is skipped once the rates agree.

A test that would pass whatever the code did is worse than no test, because it
looks like proof. The way to know is to break the behaviour on purpose and watch
the test fail; that was done for this project before it was published.

## The tests

```bash
python3 -m unittest discover -s tests -t .     # 104 tests
node tests/test_calc_js.js                     # 19 checks on the page's own arithmetic
```

The page does its own arithmetic so it can run without the tool, and its checks
use the same numbers as the Python tests, so the two cannot drift apart silently.

## What this is not

It does not know your contract, your allowances, or your employer's rounding
policy. It checks a payslip against one published set of rules and says where the
two disagree; the answer to "is my payslip right" is still a person's to make.

MIT licensed.
