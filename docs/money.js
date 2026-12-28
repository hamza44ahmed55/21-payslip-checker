// Money in piastres, as integers. A payslip is not a place for floating point:
// 0.1 + 0.2 is not 0.3 in binary, and a payroll that adds twelve lines that way
// ends a piastre away from the number a person works out on paper.

export function toPiastres(text) {
  const clean = String(text).replace(/,/g, "").trim();
  if (!/^-?\d+(\.\d{1,2})?$/.test(clean)) throw new Error(`not an amount: ${text}`);
  const negative = clean.startsWith("-");
  const [whole, fraction = ""] = (negative ? clean.slice(1) : clean).split(".");
  const piastres = Number(whole) * 100 + Number((fraction + "00").slice(0, 2));
  return negative ? -piastres : piastres;
}

export function show(piastres) {
  const negative = piastres < 0;
  const value = Math.abs(piastres);
  const whole = Math.floor(value / 100).toLocaleString("en-US");
  const cents = String(value % 100).padStart(2, "0");
  return `${negative ? "-" : ""}${whole}.${cents}`;
}

// Round half up on integers: (a * numerator) / denominator, with the remainder deciding.
export function mulRate(piastres, numerator, denominator) {
  const product = piastres * numerator;
  const sign = product < 0 ? -1 : 1;
  const absolute = Math.abs(product);
  const whole = Math.floor(absolute / denominator);
  const remainder = absolute % denominator;
  const rounded = remainder * 2 >= denominator ? whole + 1 : whole;
  return sign * rounded;
}
