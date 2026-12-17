// CSV → exam questions for the recruiter Exam Builder.
//
// One row per multiple-choice question. Headers are case-insensitive:
//   section              optional — groups rows into paper sections
//   question | stem      required
//   option_a … option_f  2–6 options (also accepted: a…f, option1…option6,
//                        or a single "options" column separated by "|")
//   correct | answer     the right option: a letter (A–F), a number (1–6) or
//                        the exact option text
//   weight | marks       optional, default 1
//
// Rows that cannot be used are skipped and reported with their line number,
// so a recruiter can fix the sheet and upload again.

export const MAX_OPTIONS = 6;
const LETTERS = "abcdef";

export const CSV_TEMPLATE =
  "section,question,option_a,option_b,option_c,option_d,correct,weight\n" +
  "Aptitude,What is 12 x 8?,84,96,108,112,B,1\n" +
  'Aptitude,"Next in the series: 2, 6, 12, 20, ?",28,30,32,36,B,1\n' +
  "Technical,Which data structure is FIFO?,Stack,Queue,Tree,Graph,Queue,1\n" +
  "Verbal,Choose the synonym of RAPID,Slow,Quick,Weak,Calm,2,1\n";

// RFC 4180 parser: quoted fields, escaped quotes (""), commas and newlines
// inside quotes. Detects ";" separators (common in Excel exports).
export function parseCsv(text) {
  const src = String(text || "").replace(/^\uFEFF/, "");
  const firstLine = src.split(/\r?\n/, 1)[0] || "";
  const sep = (firstLine.match(/;/g) || []).length > (firstLine.match(/,/g) || []).length ? ";" : ",";
  const rows = [];
  let row = [], field = "", inQ = false;
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (inQ) {
      if (c === '"') {
        if (src[i + 1] === '"') { field += '"'; i++; } else inQ = false;
      } else field += c;
    } else if (c === '"') inQ = true;
    else if (c === sep) { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && src[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = "";
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); rows.push(row); }
  return rows.filter((r) => r.some((v) => v.trim() !== ""));
}

const norm = (h) => h.trim().toLowerCase().replace(/[\s-]+/g, "_");

function optionColumns(headers) {
  const idx = (names) => headers.findIndex((h) => names.includes(h));
  const cols = [];
  for (let k = 0; k < MAX_OPTIONS; k++) {
    const L = LETTERS[k];
    const i = idx([`option_${L}`, `opt_${L}`, L, `option${k + 1}`, `option_${k + 1}`, `opt${k + 1}`]);
    if (i >= 0) cols.push(i);
  }
  return cols;
}

function resolveCorrect(raw, options) {
  const v = String(raw || "").trim();
  if (!v) return null;
  const low = v.toLowerCase().replace(/^option[\s_]*/, "");
  if (low.length === 1 && LETTERS.includes(low)) {
    const k = LETTERS.indexOf(low);
    return k < options.length ? options[k].id : null;
  }
  if (/^\d+$/.test(low)) {
    // Numeric options ("12", "3", …): an exact text match wins over position.
    const exact = options.find((o) => o.text.trim() === v);
    if (exact) return exact.id;
    const k = Number(low) - 1;
    return k >= 0 && k < options.length ? options[k].id : null;
  }
  const byText = options.find((o) => o.text.trim().toLowerCase() === v.toLowerCase());
  return byText ? byText.id : null;
}

// Returns { sections: [{ title, questions }], count, errors: [string] }.
// `fallbackSection` names the section for rows with no "section" value.
export function questionsFromCsv(text, fallbackSection = "Section 1") {
  const rows = parseCsv(text);
  if (rows.length < 2) return { sections: [], count: 0, errors: ["The file has no question rows under the header."] };
  const headers = rows[0].map(norm);
  const col = (...names) => headers.findIndex((h) => names.includes(h));
  const cSection = col("section", "section_name", "category");
  const cStem = col("question", "stem", "question_text");
  const cCorrect = col("correct", "answer", "correct_answer", "correct_option", "key");
  const cWeight = col("weight", "marks", "mark", "points");
  const cOptions = col("options");
  const optCols = optionColumns(headers);

  const errors = [];
  if (cStem < 0) errors.push('Missing a "question" column.');
  if (cCorrect < 0) errors.push('Missing a "correct" column.');
  if (optCols.length < 2 && cOptions < 0) errors.push('Missing option columns (option_a, option_b, …).');
  if (errors.length) return { sections: [], count: 0, errors };

  const order = [];
  const bySection = new Map();
  let count = 0;
  rows.slice(1).forEach((r, n) => {
    const line = n + 2;
    const get = (i) => (i >= 0 ? (r[i] ?? "").trim() : "");
    const stem = get(cStem);
    const texts = cOptions >= 0 && optCols.length < 2
      ? get(cOptions).split("|").map((t) => t.trim())
      : optCols.map(get);
    const filled = texts.filter(Boolean).slice(0, MAX_OPTIONS);
    const options = filled.map((t, k) => ({ id: LETTERS[k], text: t }));
    if (!stem) { errors.push(`Line ${line}: question text is empty.`); return; }
    if (options.length < 2) { errors.push(`Line ${line}: needs at least 2 options.`); return; }
    const dup = new Set(options.map((o) => o.text.toLowerCase())).size !== options.length;
    if (dup) { errors.push(`Line ${line}: two options have the same text.`); return; }
    const correct = resolveCorrect(get(cCorrect), options);
    if (!correct) { errors.push(`Line ${line}: correct answer "${get(cCorrect)}" doesn't match any option.`); return; }
    const w = Number(get(cWeight));
    const title = get(cSection) || fallbackSection;
    const key = title.toLowerCase();
    if (!bySection.has(key)) { bySection.set(key, { title, questions: [] }); order.push(key); }
    bySection.get(key).questions.push({ type: "mcq", stem, options, correct, weight: w > 0 ? w : 1 });
    count++;
  });
  return { sections: order.map((k) => bySection.get(k)), count, errors };
}

export function downloadCsvTemplate() {
  const blob = new Blob([CSV_TEMPLATE], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "question-paper-template.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}
