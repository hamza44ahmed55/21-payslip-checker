// The rules the page checks against, copied from rules-2026.json. The file in the
// repository is the one that counts; this copy exists so the page can run without
// reading anything from the visitor's device.
export const rules = {
  name: "Egypt payroll rules for a private-sector employee",
  asOf: "2026-01-01",
  currency: "EGP",
  personalExemptionAnnual: 2000000, // piastres: 20,000.00
  insurance: { rate: [11, 100], on: "basic", minWage: 270000, maxWage: 1670000 },
  brackets: [
    { upTo: 4000000, rate: [0, 100] },
    { upTo: 5500000, rate: [10, 100] },
    { upTo: 7000000, rate: [15, 100] },
    { upTo: 20000000, rate: [20, 100] },
    { upTo: 40000000, rate: [225, 1000] },
    { upTo: 120000000, rate: [25, 100] },
    { upTo: null, rate: [275, 1000] },
  ],
  withdraw: [
    { over: 60000000, brackets: 1 },
    { over: 70000000, brackets: 2 },
    { over: 80000000, brackets: 3 },
    { over: 90000000, brackets: 4 },
    { over: 120000000, brackets: 5 },
  ],
  sources: [
    "income tax brackets and the 20,000 personal exemption: Law No. 7 of 2024, as summarised by Deloitte Middle East",
    "employee insurance at 11% of the insured wage: PwC Worldwide Tax Summaries, Egypt",
    "insured wage from 2,700 to 16,700 a month from 1 January 2026: BDO Global, on the National Social Insurance Authority",
    "the low brackets withdrawn in steps above 600,000 a year: the same Deloitte table of Law No. 7 of 2024",
  ],
  read: "2026-12-28",
};
