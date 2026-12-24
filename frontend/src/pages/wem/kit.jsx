// Shared pieces for the Workshop & Event Management pages.
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { Badge, Button } from "../../components/ui/primitives.jsx";

export const STATES = [
  ["draft", "Draft"], ["registration_open", "Registration open"], ["teams_locked", "Teams locked"],
  ["projects_open", "Projects open"], ["in_progress", "In progress"], ["submission_open", "Submissions open"],
  ["judging", "Judging"], ["results_published", "Results published"], ["closed", "Closed"],
];
export const stateLabel = (s) => (STATES.find(([k]) => k === s) || [s, s])[1];
export const STAFF_ROLES = ["admin", "hod", "event_coordinator", "trainer", "mentor", "judge"];
export const ROLE_LABEL = {
  admin: "Admin", hod: "HOD", event_coordinator: "Coordinator", trainer: "Trainer", mentor: "Mentor",
  judge: "Judge", industry_mentor: "Industry mentor", student: "Student", super_admin: "Super admin",
  head: "Principal / Dean", iqac: "IQAC coordinator", cell_chair: "Cell chairperson", super: "LARE admin",
};

// sessionStorage key: an adopted idea that pre-fills the project proposal.
// Activity types, grouped as colleges report them. Each one has its own
// IQAC activity file (backend: event/app/activity_types.py).
export const ACTIVITY_GROUPS = [
  ["Training and academic", [["workshop", "Workshop"], ["bootcamp", "Bootcamp"], ["sdp", "SDP (skill development)"], ["crt", "CRT (campus recruitment training)"], ["fdp", "FDP (faculty development)"], ["internship", "Internship"]]],
  ["Talks and lectures", [["seminar", "Seminar"], ["guest_lecture", "Guest lecture / expert talk"], ["career_guidance", "Career guidance / competitive exams"], ["entrepreneurship", "Entrepreneurship / IPR / research talk"], ["alumni", "Alumni interaction"], ["conference", "Conference"]]],
  ["Visits", [["industrial_visit", "Industrial / field visit"]]],
  ["Technical and cultural", [["hackathon", "Hackathon"], ["technical", "Technical event / symposium"], ["non_technical", "Non-technical event (quiz, debate, games)"], ["cultural", "Cultural programme / fest"], ["sports", "Sports and games"]]],
  ["Extension and outreach", [["nss", "NSS activity / special camp"], ["ncc", "NCC activity / camp"], ["extension", "Outreach / social service"], ["awareness", "Awareness programme (gender, environment, health)"], ["celebration", "National / international day"]]],
];

export const IDEA_DRAFT_KEY = "wem.ideaDraft";

export function fmtDate(v, withTime = true) {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return v;
  return withTime
    ? d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

// datetime-local <-> ISO helpers (the browser's local time zone)
export function toLocalInput(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
export const fromLocalInput = (v) => (v ? new Date(v).toISOString() : null);

export function useLoad(fn, deps = [], { poll } = {}) {
  const [state, setState] = useState({ data: null, err: null, loading: true });
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const reload = useCallback(async (quiet) => {
    if (!quiet) setState((s) => ({ ...s, loading: true }));
    try {
      const data = await fnRef.current();
      setState({ data, err: null, loading: false });
    } catch (e) {
      setState((s) => ({ data: quiet ? s.data : null, err: e, loading: false }));
    }
  }, []);
  useEffect(() => {
    reload();
    if (!poll) return undefined;
    const id = setInterval(() => { if (!document.hidden) reload(true); }, poll);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { ...state, reload, setData: (d) => setState((s) => ({ ...s, data: d })) };
}

// Runs an action; when the server asks to confirm a bulk change (10+ records,
// §5.3) or asks for a reason, prompts and retries once.
export async function act(fn, { onDone, reasonPrompt } = {}) {
  let extra = {};
  for (let i = 0; i < 3; i += 1) {
    try {
      const r = await fn(extra);
      onDone?.(r);
      return r;
    } catch (e) {
      if (e.code === "CONFIRM_REQUIRED") {
        const n = e.details?.count;
        if (!window.confirm(`This will change ${n} records. Continue?`)) return null;
        extra = { ...extra, confirm: n };
        continue;
      }
      if (e.code === "REASON_REQUIRED") {
        const reason = window.prompt(reasonPrompt || "Give a reason for this change (it is kept in the audit log):");
        if (!reason) return null;
        extra = { ...extra, reason };
        continue;
      }
      throw e;
    }
  }
  return null;
}

export function useAction() {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const run = useCallback(async (fn, opts = {}) => {
    setBusy(true);
    setMsg(null);
    try {
      const r = await act(fn, opts);
      if (r !== null && opts.ok) setMsg({ ok: true, text: opts.ok });
      return r;
    } catch (e) {
      setMsg({ ok: false, text: e.message, details: e.details, code: e.code });
      return null;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, msg, setMsg, run };
}

export function Note({ msg }) {
  if (!msg) return null;
  return (
    <div className={`flex items-start gap-2 rounded-xl px-3.5 py-2.5 text-sm my-2 ring-1 ring-inset ${msg.ok ? "bg-teal-500/10 text-teal-600 ring-teal-500/20" : "bg-rose-500/10 text-rose-600 ring-rose-500/20"}`}>
      {msg.ok ? <CheckCircle2 size={16} className="mt-0.5 shrink-0" /> : <AlertTriangle size={16} className="mt-0.5 shrink-0" />}
      <span>{msg.text}</span>
    </div>
  );
}

export function ErrorBox({ err }) {
  if (!err) return null;
  return <Note msg={{ ok: false, text: err.message || String(err) }} />;
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="mb-5 flex w-full max-w-full gap-1 overflow-x-auto rounded-full border border-slate-200/70 bg-surface p-1 shadow-card sm:w-fit">
      {tabs.map(([k, label]) => (
        <button
          key={k}
          type="button"
          onClick={() => onChange(k)}
          className={`h-9 rounded-full px-4 text-sm font-semibold whitespace-nowrap transition-all ${value === k ? "bg-gradient-to-b from-navy-600 to-navy-900 text-white shadow-navy ring-1 ring-inset ring-amber-400/40" : "text-slate-500 hover:bg-slate-100 hover:text-ink-900"}`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

export function Table({ head, rows, empty = "Nothing here yet" }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200/70 bg-surface shadow-card dark:border-white/5">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-left font-mono text-[10.5px] uppercase tracking-[0.14em] text-slate-500">
          <tr>{head.map((h, j) => <th key={j} className="px-4 py-3 font-medium whitespace-nowrap">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr><td colSpan={head.length} className="px-3 py-6 text-center text-slate-500">{empty}</td></tr>
          )}
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-slate-100 align-top transition-colors hover:bg-brand-50/50">
              {r.map((c, j) => <td key={j} className="px-4 py-2.5">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function StateBadge({ state }) {
  const tone = state === "closed" ? "slate" : state === "draft" ? "amber" : state === "results_published" ? "teal" : "brand";
  return <Badge tone={tone}>{stateLabel(state)}</Badge>;
}

export function Section({ title, right, children }) {
  return (
    <section className="mb-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <h2 className="flex items-center gap-2.5 font-display font-semibold text-ink-900"><span className="h-4 w-1 rounded-full bg-gradient-to-b from-amber-400 to-amber-600" />{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

export const TextArea = (p) => (
  <textarea
    {...p}
    className={`w-full min-h-[90px] px-4 py-2.5 rounded-xl border border-slate-200 bg-surface text-ink-900 placeholder:text-slate-400 hover:border-slate-300 ${p.className || ""}`}
  />
);

export const Select = ({ children, className, ...p }) => (
  <select
    {...p}
    className={`h-11 px-3.5 rounded-xl border border-slate-200 bg-surface text-ink-900 hover:border-slate-300 ${className || ""}`}
  >
    {children}
  </select>
);

export function SmallBtn(props) {
  return <Button size="sm" variant="secondary" {...props} />;
}

// Reads a file chosen in an <input type=file> as base64 or text.
export function readFile(file, as = "base64") {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.onerror = reject;
    if (as === "text") r.readAsText(file);
    else r.readAsDataURL(file);
  });
}

export function Pct({ value, min }) {
  const v = Math.round(value ?? 0);
  const bad = min != null && v < min;
  return <span className={`tabular-nums font-semibold ${bad ? "text-rose-600" : "text-ink-900"}`}>{v}%</span>;
}
