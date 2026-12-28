import { rules } from "./rules.js";
import { mulRate, toPiastres, show } from "./money.js";
import { calculate, printedFor as variantOf, verify } from "./calc.js";

const state = { lang: location.hash === "#en" ? "en" : "ar", mistake: "none" };

const slip = {
  basic: toPiastres("12000.00"),
  allowances: { housing: toPiastres("1500.00"), transport: toPiastres("600.00") },
};

const words = {
  ar: {
    title: "مدقق الإيصالات",
    subtitle: "افحص إيصال المرتب سطر سطر: الأرقام اللي المفروض تطلع من القواعد، والفرق بالقِرش.",
    langButton: "EN",
    langLabel: "English",
    slipHeading: "إيصال افتراضي",
    slipCaption: "الأرقام هنا مخترعة بالكامل، مفيش مرتب حقيقي ولا اسم حقيقي.",
    basic: "الأساسي",
    housing: "بدل سكن",
    transport: "بدل مواصلات",
    gross: "الإجمالي",
    insurance: "التأمينات",
    tax: "الضريبة",
    net: "الصافي",
    checkHeading: "نتيجة الفحص",
    thLine: "السطر",
    thPrinted: "على الإيصال",
    thRecomputed: "حسب القواعد",
    thGap: "الفرق",
    thBracket: "الشريحة",
    thRate: "النسبة",
    rulesHeading: "القواعد اللي بيتحسب عليها",
    rulesCap: (asOf) => `القواعد دي سارية من ${asOf}، ومكتوبة في ملف rules-2026.json مع مصدر كل رقم وتاريخ قراءته.`,
    notesHeading: "ليه الفحص بيتقاس بالقِرش",
    notes: [
      ["الضريبة على السنة، وبعد التأمينات والإعفاء.", "الشرائح سنوية، فبتتحسب على الدخل السنوي بعد خصم التأمينات والإعفاء، وبعدين بتتقسم على ١٢. اللي بيحسبها على الإجمالي من غير الخصمين بيطلع ضريبة أكبر."],
      ["التأمينات على الأساسي وبسقف.", "١١٪ من الأجر الأساسي، والأجر التأميني محصور بين حد أدنى وحد أقصى، فالزيادة فوق السقف مش بتزوّد التأمينات."],
      ["الإيصال لازم يجمع مع نفسه.", "قبل أي حساب: الإجمالي ناقص التأمينات والضريبة لازم يساوي الصافي. لو مش بيساوي، الفحص بيقول كده على طول."],
      ["الفرق بالقِرش.", "الفحص بيقبل فرق قرش واحد، وأكتر من كده بيعتبره خطأ ويقول اسم السطر والفرق بالظبط."],
    ],
    verdictAgrees: "كل سطر مطابق للقواعد، لحد القرش.",
    verdictWrong: (line, printed, recomputed, gap) =>
      `سطر ${line} مش مطابق: الإيصال بيقول ${printed} والقواعد بتقول ${recomputed}، فرق ${gap}.`,
    internalOk: "والإيصال بيجمع مع نفسه.",
    internalBad: (gap) => `والإيصال مش بيجمع مع نفسه: الصافي المطبوع بعيد ${gap} عن إجمالي ناقص التأمينات والضريبة.`,
    ok: "مطابق",
    no: "مش مطابق",
    runHeading: "شغّله",
    runNote: "بايثون بس، من غير أي مكتبة برّه. الملفات الحقيقية تفضل على جهازك.",
    footer: "المشروع 21 من 100",
    mistakes: {
      insurance: "تأمينات ٩٪ بدل ١١٪",
      gross: "ضريبة على الإجمالي من غير إعفاء",
      net: "صافي مش بيجمع",
      none: "إيصال سليم",
    },
    sourceLead: "تاريخ القراءة:",
  },
  en: {
    title: "Payslip checker",
    subtitle: "Check a payslip line by line: what the rules give, and the gap in piastres.",
    langButton: "العربية",
    langLabel: "Arabic",
    slipHeading: "A made-up payslip",
    slipCaption: "Every number here is invented. No real salary, no real name.",
    basic: "Basic",
    housing: "Housing",
    transport: "Transport",
    gross: "Gross",
    insurance: "Insurance",
    tax: "Tax",
    net: "Net",
    checkHeading: "What the check found",
    thLine: "Line",
    thPrinted: "On the payslip",
    thRecomputed: "From the rules",
    thGap: "Gap",
    thBracket: "Bracket",
    thRate: "Rate",
    rulesHeading: "The rules it is checked against",
    rulesCap: (asOf) => `These rules apply from ${asOf}, and live in rules-2026.json with the source of every number and the date it was read.`,
    notesHeading: "Why the check is measured in piastres",
    notes: [
      ["Tax is worked out on the year, after insurance and the exemption.", "The brackets are annual, so the tax is worked out on the year after the insurance and the exemption come off, then divided by twelve. A payroll that taxes the gross instead lands far too high."],
      ["Insurance is on the basic, and capped.", "11% of the basic salary, with the insured wage held between a floor and a ceiling, so a raise above the ceiling does not raise the insurance."],
      ["A payslip has to add up to itself.", "Before any rules: gross minus insurance minus tax must equal net. When it does not, the check says so first."],
      ["The gap is in piastres.", "One piastre is accepted; more than that is an error, and the check names the line and the exact gap."],
    ],
    verdictAgrees: "Every line agrees with the rules, to the piastre.",
    verdictWrong: (line, printed, recomputed, gap) =>
      `The ${line} line does not agree: the payslip says ${printed} and the rules give ${recomputed}, a gap of ${gap}.`,
    internalOk: "And the payslip adds up to itself.",
    internalBad: (gap) => `And the payslip does not add up to itself: the printed net is ${gap} away from gross minus insurance minus tax.`,
    ok: "agrees",
    no: "does not agree",
    runHeading: "Run it",
    runNote: "Python only, no outside packages. Real files stay on your device.",
    footer: "Project 21 of 100",
    mistakes: {
      insurance: "9% insurance instead of 11%",
      gross: "Tax on the gross, no reliefs",
      net: "A net that does not add up",
      none: "A correct payslip",
    },
    sourceLead: "Read on:",
  },
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function render() {
  const t = words[state.lang];
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
  document.title = `${t.title} · ${state.lang === "ar" ? "Payslip checker" : "مدقق الإيصالات"}`;
  document.getElementById("title").textContent = t.title;
  document.getElementById("subtitle").textContent = t.subtitle;
  const lang = document.getElementById("lang");
  lang.textContent = t.langButton;
  lang.setAttribute("aria-label", t.langLabel);
  document.getElementById("slip-heading").textContent = t.slipHeading;
  document.getElementById("slip-caption").textContent = t.slipCaption;
  document.getElementById("check-heading").textContent = t.checkHeading;
  document.getElementById("th-line").textContent = t.thLine;
  document.getElementById("th-printed").textContent = t.thPrinted;
  document.getElementById("th-recomputed").textContent = t.thRecomputed;
  document.getElementById("th-gap").textContent = t.thGap;
  document.getElementById("th-bracket").textContent = t.thBracket;
  document.getElementById("th-rate").textContent = t.thRate;
  document.getElementById("rules-heading").textContent = t.rulesHeading;
  document.getElementById("rules-cap").textContent = t.rulesCap(rules.asOf);
  document.getElementById("notes-heading").textContent = t.notesHeading;
  document.getElementById("run-heading").textContent = t.runHeading;
  document.getElementById("run-note").textContent = t.runNote;
  document.getElementById("badge").textContent = t.footer;
  for (const key of Object.keys(t.mistakes)) {
    const button = document.getElementById(`mistake-${key}`);
    button.textContent = t.mistakes[key];
    button.setAttribute("aria-pressed", String(state.mistake === key));
  }

  const printed = variantOf(slip, rules, state.mistake);
  const calculation = calculate(slip, rules);
  const payslip = { ...slip, printed };

  const slipBox = document.getElementById("slip");
  slipBox.textContent = "";
  const rows = [
    [t.basic, slip.basic],
    [t.housing, slip.allowances.housing],
    [t.transport, slip.allowances.transport],
    [t.gross, printed.gross],
    [t.insurance, printed.insurance],
    [t.tax, printed.tax],
    [t.net, printed.net],
  ];
  for (const [label, amount] of rows) {
    const row = el("div", "row");
    row.append(el("span", "", label), el("span", "num", show(amount)));
    slipBox.append(row);
  }

  const verdict = verify(payslip, calculation);
  const body = document.getElementById("lines");
  body.textContent = "";
  for (const line of verdict.lines) {
    const row = el("tr");
    row.append(el("td", "", t[line.key] || line.key));
    row.append(el("td", "n", show(line.printed)));
    row.append(el("td", "n", show(line.recomputed)));
    const gapCell = el("td", "n");
    gapCell.append(el("span", "num", show(line.gap)));
    gapCell.append(document.createTextNode(" "));
    gapCell.append(el("span", line.agrees ? "chip ok" : "chip", line.agrees ? t.ok : t.no));
    row.append(gapCell);
    body.append(row);
  }

  const verdictNode = document.getElementById("verdict");
  const internal = document.getElementById("internal");
  if (verdict.addsUp) {
    internal.textContent = t.internalOk;
    internal.className = "";
  } else {
    internal.textContent = t.internalBad(show(verdict.internalGap));
    internal.className = "bad";
  }
  const wrong = verdict.lines.find((line) => !line.agrees);
  if (!wrong && verdict.addsUp) {
    verdictNode.textContent = t.verdictAgrees;
    verdictNode.className = "ok";
  } else if (wrong) {
    verdictNode.textContent = t.verdictWrong(t[wrong.key] || wrong.key, show(wrong.printed), show(wrong.recomputed), show(wrong.gap));
    verdictNode.className = "bad";
  } else {
    verdictNode.textContent = "";
    verdictNode.className = "";
  }

  const brackets = document.getElementById("brackets");
  brackets.textContent = "";
  for (const bracket of rules.brackets) {
    const row = el("tr");
    const ceiling = bracket.upTo === null ? "∞" : show(bracket.upTo);
    row.append(el("td", "num", `≤ ${ceiling}`));
    const percent = (bracket.rate[0] * 100) / bracket.rate[1];
    row.append(el("td", "n", `${Number(percent.toFixed(2))}%`));
    brackets.append(row);
  }

  const sources = document.getElementById("sources");
  sources.textContent = "";
  for (const source of rules.sources) {
    const item = el("li", "", source);
    item.dir = "ltr";
    item.style.textAlign = "start";
    sources.append(item);
  }
  sources.append(el("li", "", `${t.sourceLead} ${rules.read}`));

  const notes = document.getElementById("notes");
  notes.textContent = "";
  for (const [head, body] of t.notes) {
    const item = el("li");
    item.append(el("b", "", head), document.createTextNode(` ${body}`));
    notes.append(item);
  }
}

for (const key of Object.keys(words.ar.mistakes)) {
  const button = document.getElementById(`mistake-${key}`);
  button.addEventListener("click", () => {
    state.mistake = key;
    render();
  });
}

document.getElementById("lang").addEventListener("click", () => {
  state.lang = state.lang === "ar" ? "en" : "ar";
  history.replaceState(null, "", state.lang === "en" ? "#en" : "#");
  render();
  document.getElementById("lang").focus();
});

const requested = new URLSearchParams(location.search).get("mistake");
if (requested && words.ar.mistakes[requested]) state.mistake = requested;

render();
