import { X } from "lucide-react";
// Copy and AI-text indicators from the originality check (saved text only).
export default function CheckResult({ r, onClose }) {
  const tone = { low: "text-teal-700", medium: "text-amber-700", high: "text-rose-700", too_short: "text-slate-500" };
  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm space-y-2">
      <div className="flex items-center justify-between">
        <b className="text-ink-900">Originality check · {r.words} words</b>
        {onClose && <button type="button" aria-label="Close" onClick={onClose} className="text-slate-400 hover:text-slate-700"><X size={16} /></button>}
      </div>
      <p>
        Overlap with other documents: <b className={r.copied.max_pct >= 20 ? "text-rose-700" : r.copied.max_pct >= 8 ? "text-amber-700" : "text-teal-700"}>{r.copied.max_pct}%</b>
      </p>
      {r.copied.matches.length > 0 && (
        <ul className="list-disc pl-5 text-slate-600">
          {r.copied.matches.slice(0, 5).map((m, i) => <li key={i}>{m.source}: {m.pct}% (e.g. "{m.sample}")</li>)}
        </ul>
      )}
      <p>
        AI-written likelihood: <b className={tone[r.ai.level] || ""}>{r.ai.level === "too_short" ? "not enough text" : r.ai.level}</b>
        {r.ai.score !== null && r.ai.score !== undefined ? ` (${r.ai.score}/100)` : ""}
      </p>
      {r.ai.signals?.length > 0 && <ul className="list-disc pl-5 text-slate-600">{r.ai.signals.map((x, i) => <li key={i}>{x}</li>)}</ul>}
      <p className="text-xs text-slate-500">{r.note}</p>
    </div>
  );
}
