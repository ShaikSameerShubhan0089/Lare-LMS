import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Plus, Trash2, Pencil, Sparkles, CheckCircle2, XCircle, ChevronDown, ChevronUp, Users, ExternalLink } from "lucide-react";
import { Card, Button, Badge, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import {
  Tabs, Note, Select, Section, TextArea, Table, useLoad, useAction, fmtDate, toLocalInput, fromLocalInput, ErrorBox,
} from "./wem/kit.jsx";
import { COMPONENT_ORDER, CompanyStatus, companyNote } from "./Readiness.jsx";
import { scoreTone } from "../lib/speech.js";

const SHORT = { aptitude: "Apt", coding: "Code", academics: "Acad", projects: "Proj", communication: "Comm", interview: "Intv" };
const LONG = { aptitude: "Aptitude", coding: "Coding", academics: "Academics", projects: "Projects", communication: "Communication", interview: "Mock interviews" };
const ROUNDS = [["technical", "Technical"], ["hr", "HR"], ["managerial", "Managerial"], ["aptitude", "Aptitude"], ["coding", "Coding"], ["gd", "Group discussion"]];

const csvCell = (v) => {
  const s = v == null ? "" : String(v);
  return /[",\n]/.test(s) || /^[=+\-@]/.test(s) ? `"${s.replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"` : s;
};

// ------------------------------------------------------------------ readiness board
function Board() {
  const packs = useLoad(() => api.packs(), []);
  const [f, setF] = useState({ pack_id: "", year: "", q: "" });
  const [applied, setApplied] = useState(f);
  const { data, loading, err } = useLoad(() => api.readinessBoard(applied), [applied.pack_id, applied.year, applied.q]);
  const [only, setOnly] = useState("all");

  const rows = useMemo(() => {
    const all = data?.rows || [];
    if (only === "ready") return all.filter((r) => (r.company ? r.company.ready : r.ready));
    if (only === "train") return all.filter((r) => (r.company ? r.company.eligible && !r.company.ready : !r.ready));
    if (only === "ineligible") return all.filter((r) => r.company && !r.company.eligible);
    return all;
  }, [data, only]);

  function exportCsv() {
    const head = ["Roll no", "Name", "Year", "CGPA", "Overall", ...COMPONENT_ORDER.map((k) => LONG[k]), "Ready"];
    if (s.pack) head.push(`${s.pack.name} status`, `${s.pack.name} note`);
    const lines = [head, ...rows.map((r) => {
      const base = [r.roll_no, r.name, r.year_no, r.cgpa, r.overall, ...COMPONENT_ORDER.map((k) => r.components[k]), r.ready ? "yes" : "no"];
      if (r.company) base.push(!r.company.eligible ? "not eligible" : r.company.ready ? "ready" : "eligible, needs work", companyNote(r.company));
      return base;
    })].map((l) => l.map(csvCell).join(","));
    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `placement-readiness${s.pack ? `-${s.pack.name}` : ""}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const s = data?.summary;
  return (
    <div>
      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Company">
            <Select value={f.pack_id} onChange={(e) => { const n = { ...f, pack_id: e.target.value }; setF(n); setApplied(n); }}>
              <option value="">All students (no company)</option>
              {(packs.data || []).filter((p) => p.status === "published").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </Field>
          <Field label="Year">
            <Select value={f.year} onChange={(e) => { const n = { ...f, year: e.target.value }; setF(n); setApplied(n); }}>
              <option value="">All years</option>{[1, 2, 3, 4].map((y) => <option key={y} value={y}>Year {y}</option>)}
            </Select>
          </Field>
          <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); setApplied(f); }}>
            <Field label="Search"><Input placeholder="Name or roll no" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} /></Field>
            <Button type="submit" variant="secondary">Search</Button>
          </form>
          <div className="ml-auto"><Button variant="secondary" disabled={!rows.length} onClick={exportCsv}><Download size={15} /> CSV</Button></div>
        </div>
      </Card>
      {loading ? <Loading /> : err ? <ErrorBox err={err} /> : (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile label="Students" value={s.students} />
            <StatTile label="Average score" value={s.average} tone="amber" />
            <StatTile label="Placement ready" value={s.ready} tone="teal" />
            {s.pack ? <StatTile label={`Ready for ${s.pack.name}`} value={`${s.company_ready} / ${s.eligible} eligible`} tone="brand" />
              : <StatTile label="Need training" value={s.students - s.ready} tone="brand" />}
          </div>
          <Card className="mt-4 p-4">
            <div className="mb-2 text-xs font-medium text-slate-500">Average by part</div>
            <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
              {COMPONENT_ORDER.map((k) => (
                <div key={k} className="rounded-xl bg-slate-50 px-3 py-2 dark:bg-white/5"><div className="text-xs text-slate-500">{LONG[k]}</div><div className="font-display text-lg font-semibold tabular-nums text-ink-900">{Math.round(s.components[k])}</div></div>
              ))}
            </div>
          </Card>
          <div className="mt-4 mb-2 flex flex-wrap gap-2">
            {[["all", "All"], ["ready", "Ready to send"], ["train", "Needs training"], ...(s.pack ? [["ineligible", "Not eligible"]] : [])].map(([k, l]) => (
              <Button key={k} size="sm" variant={only === k ? "primary" : "ghost"} onClick={() => setOnly(k)}>{l}</Button>
            ))}
          </div>
          <Table
            empty="No students match."
            head={["Student", "CGPA", "Overall", ...COMPONENT_ORDER.map((k) => SHORT[k]), ...(s.pack ? [s.pack.name] : [])]}
            rows={rows.map((r) => [
              <div key="n" className="min-w-[140px]"><div className="font-medium text-ink-900">{r.name}</div><div className="text-xs text-slate-500">{r.roll_no}{r.year_no ? ` · Y${r.year_no}` : ""}</div></div>,
              r.cgpa ?? "–",
              <Badge key="o" tone={r.ready ? "teal" : scoreTone(r.overall)}>{Math.round(r.overall)}</Badge>,
              ...COMPONENT_ORDER.map((k) => <span key={k} className={`tabular-nums ${r.no_data.includes(k) ? "text-slate-400" : "text-ink-900"}`} title={r.no_data.includes(k) ? "No activity yet" : ""}>{Math.round(r.components[k])}</span>),
              ...(r.company ? [<div key="c" className="min-w-[160px]"><CompanyStatus c={r.company} /><div className="mt-1 text-xs text-slate-500">{companyNote(r.company)}</div></div>] : []),
            ])}
          />
        </>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ company packs
const blankPack = { name: "", about: "", roles: "", package: "", min_cgpa: "", branches: "", coding_level: "", coding_notes: "",
  process: [], aptitude_pattern: [], past_questions: [], thresholds: {}, status: "draft" };

function RowsEditor({ label, rows, blank, max, onChange, render }) {
  return (
    <div className="mt-4">
      <div className="mb-2 flex items-center justify-between"><span className="text-sm font-medium text-ink-900">{label}</span>
        <Button size="sm" variant="ghost" disabled={rows.length >= max} onClick={() => onChange([...rows, { ...blank }])}><Plus size={14} /> Add</Button></div>
      <div className="space-y-2">
        {rows.map((r, i) => (
          <div key={i} className="flex items-start gap-2">
            <div className="flex min-w-0 flex-1 flex-wrap gap-2">{render(r, (patch) => onChange(rows.map((x, j) => (j === i ? { ...x, ...patch } : x))))}</div>
            <Button size="sm" variant="ghost" aria-label={`Remove ${label} row`} onClick={() => onChange(rows.filter((_, j) => j !== i))}><Trash2 size={14} /></Button>
          </div>
        ))}
        {!rows.length && <p className="text-xs text-slate-500">None yet.</p>}
      </div>
    </div>
  );
}

function PackEditor({ pack, onClose }) {
  const [p, setP] = useState(() => pack ? {
    ...blankPack, ...pack, roles: pack.roles.join(", "), branches: pack.branches.join(", "), min_cgpa: pack.min_cgpa ?? "",
    about: pack.about || "", package: pack.package || "", coding_level: pack.coding_level || "", coding_notes: pack.coding_notes || "",
  } : blankPack);
  const { busy, msg, run } = useAction();
  const set = (patch) => setP((x) => ({ ...x, ...patch }));
  const split = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);

  async function save() {
    const th = Object.fromEntries(Object.entries(p.thresholds || {}).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, Number(v)]));
    const body = {
      name: p.name.trim(), about: p.about, roles: split(p.roles), package: p.package, branches: split(p.branches),
      min_cgpa: p.min_cgpa === "" ? null : Number(p.min_cgpa), coding_level: p.coding_level || null, coding_notes: p.coding_notes,
      process: p.process.filter((x) => x.name?.trim()), aptitude_pattern: p.aptitude_pattern.filter((x) => x.section?.trim()),
      past_questions: p.past_questions.filter((x) => x.question?.trim()), thresholds: th, status: p.status,
    };
    const r = await run(() => (pack ? api.patchPack(pack.id, body) : api.createPack(body)));
    if (r) onClose(true);
  }

  return (
    <Card className="p-5">
      <div className="flex items-center justify-between"><h3 className="font-display font-semibold text-ink-900">{pack ? `Edit ${pack.name}` : "New company pack"}</h3>
        <Button variant="ghost" size="sm" onClick={() => onClose(false)}>Close</Button></div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Company name"><Input value={p.name} maxLength={128} onChange={(e) => set({ name: e.target.value })} /></Field>
        <Field label="Package"><Input value={p.package} maxLength={64} placeholder="e.g. 3.5 - 7 LPA" onChange={(e) => set({ package: e.target.value })} /></Field>
        <Field label="Roles (comma separated)"><Input value={p.roles} onChange={(e) => set({ roles: e.target.value })} /></Field>
        <Field label="Minimum CGPA"><Input type="number" step="0.1" min="0" max="10" value={p.min_cgpa} onChange={(e) => set({ min_cgpa: e.target.value })} /></Field>
        <Field label="Branches (codes, blank = all)"><Input value={p.branches} placeholder="CSE, IT, ECE" onChange={(e) => set({ branches: e.target.value })} /></Field>
        <Field label="Coding level">
          <Select className="w-full" value={p.coding_level} onChange={(e) => set({ coding_level: e.target.value })}>
            <option value="">Not set</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
          </Select>
        </Field>
      </div>
      <Field label="About the company"><TextArea rows={3} value={p.about} onChange={(e) => set({ about: e.target.value })} /></Field>
      <RowsEditor label="Selection process" rows={p.process} blank={{ name: "", detail: "" }} max={20} onChange={(v) => set({ process: v })}
        render={(r, u) => (<>
          <div className="w-44"><Input placeholder="Round" value={r.name} onChange={(e) => u({ name: e.target.value })} /></div>
          <div className="min-w-[200px] flex-1"><Input placeholder="What happens" value={r.detail} onChange={(e) => u({ detail: e.target.value })} /></div>
        </>)} />
      <RowsEditor label="Aptitude pattern" rows={p.aptitude_pattern} blank={{ section: "", questions: "", minutes: "" }} max={12} onChange={(v) => set({ aptitude_pattern: v })}
        render={(r, u) => (<>
          <div className="min-w-[160px] flex-1"><Input placeholder="Section" value={r.section} onChange={(e) => u({ section: e.target.value })} /></div>
          <div className="w-28"><Input type="number" placeholder="Questions" value={r.questions} onChange={(e) => u({ questions: e.target.value })} /></div>
          <div className="w-28"><Input type="number" placeholder="Minutes" value={r.minutes} onChange={(e) => u({ minutes: e.target.value })} /></div>
        </>)} />
      <Field label="Coding round notes"><TextArea rows={2} value={p.coding_notes} onChange={(e) => set({ coding_notes: e.target.value })} /></Field>
      <RowsEditor label="Past questions (technical, HR and managerial ones are also used in mock interviews)" rows={p.past_questions} blank={{ round: "technical", question: "", hint: "" }} max={200} onChange={(v) => set({ past_questions: v })}
        render={(r, u) => (<>
          <Select value={r.round} onChange={(e) => u({ round: e.target.value })}>{ROUNDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
          <div className="min-w-[220px] flex-1"><Input placeholder="Question" value={r.question} onChange={(e) => u({ question: e.target.value })} /></div>
          <div className="min-w-[160px] flex-1"><Input placeholder="Hint (optional)" value={r.hint || ""} onChange={(e) => u({ hint: e.target.value })} /></div>
        </>)} />
      <div className="mt-4">
        <div className="mb-1 text-sm font-medium text-ink-900">Readiness needed to be sent (0–100, blank = no bar)</div>
        <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-7">
          {["overall", ...COMPONENT_ORDER].map((k) => (
            <Field key={k} label={k === "overall" ? "Overall" : LONG[k]}>
              <Input type="number" min="0" max="100" value={p.thresholds?.[k] ?? ""} onChange={(e) => set({ thresholds: { ...p.thresholds, [k]: e.target.value } })} />
            </Field>
          ))}
        </div>
      </div>
      <label className="mt-4 flex items-center gap-2 text-sm text-ink-800">
        <input type="checkbox" checked={p.status === "published"} onChange={(e) => set({ status: e.target.checked ? "published" : "draft" })} /> Published (students can see it)
      </label>
      <Note msg={msg} />
      <Button className="mt-3" disabled={busy || p.name.trim().length < 2} onClick={save}>Save pack</Button>
    </Card>
  );
}

function Packs() {
  const list = useLoad(() => api.packs(), []);
  const [edit, setEdit] = useState(null); // null | "new" | pack
  const { busy, msg, run } = useAction();
  async function openEdit(id) {
    const r = await run(() => api.pack(id));
    if (r) setEdit(r);
  }
  async function remove(p) {
    if (!window.confirm(`Delete the ${p.name} pack and its experiences?`)) return;
    if (await run(() => api.deletePack(p.id))) list.reload(true);
  }
  if (edit) return <PackEditor pack={edit === "new" ? null : edit} onClose={(changed) => { setEdit(null); if (changed) list.reload(true); }} />;
  return (
    <div>
      <div className="mb-3 flex justify-end"><Button onClick={() => setEdit("new")}><Plus size={15} /> New company pack</Button></div>
      <Note msg={msg} />
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : (
        <Table empty="No company packs yet."
          head={["Company", "Package", "Eligibility", "Content", "Status", ""]}
          rows={(list.data || []).map((p) => [
            <span key="n" className="font-medium text-ink-900">{p.name}{!p.college_id && <Badge tone="slate" className="ml-2">All colleges</Badge>}</span>,
            p.package || "–",
            <span key="e" className="text-xs">{p.min_cgpa != null ? `CGPA ${p.min_cgpa}+` : "Any CGPA"}{p.branches.length ? ` · ${p.branches.join(", ")}` : ""}</span>,
            <span key="c" className="text-xs">{p.rounds} rounds · {p.questions} questions{p.pending_experiences ? ` · ${p.pending_experiences} to review` : ""}</span>,
            <Badge key="s" tone={p.status === "published" ? "teal" : "amber"}>{p.status}</Badge>,
            p.can_edit ? (
              <div key="a" className="flex gap-1">
                <Button size="sm" variant="ghost" aria-label={`Edit ${p.name}`} disabled={busy} onClick={() => openEdit(p.id)}><Pencil size={14} /></Button>
                <Button size="sm" variant="ghost" aria-label={`Delete ${p.name}`} disabled={busy} onClick={() => remove(p)}><Trash2 size={14} /></Button>
              </div>
            ) : "",
          ])} />
      )}
    </div>
  );
}

// ------------------------------------------------------------------ group discussions
function ScheduleGd({ onDone }) {
  const topics = useLoad(() => api.gdTopics(), []);
  const soon = new Date(Date.now() + 24 * 3600e3); soon.setMinutes(0, 0, 0);
  const [f, setF] = useState({ topic: "", brief: "", starts_at: toLocalInput(soon.toISOString()), minutes: 20, capacity: 8, meet_link: "", venue: "" });
  const { busy, msg, run } = useAction();
  async function save() {
    const body = { ...f, starts_at: fromLocalInput(f.starts_at), minutes: Number(f.minutes), capacity: Number(f.capacity),
      meet_link: f.meet_link.trim() || null, venue: f.venue.trim() || null, brief: f.brief.trim() || null };
    if (await run(() => api.createGd(body))) onDone();
  }
  return (
    <Card className="p-5">
      <h3 className="font-display font-semibold text-ink-900">Schedule a group discussion</h3>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <Field label="Topic">
          <Input list="gd-topics" value={f.topic} maxLength={255} onChange={(e) => setF({ ...f, topic: e.target.value })} />
          <datalist id="gd-topics">{(topics.data || []).map((t) => <option key={t} value={t} />)}</datalist>
        </Field>
        <Field label="Starts at"><Input type="datetime-local" value={f.starts_at} onChange={(e) => setF({ ...f, starts_at: e.target.value })} /></Field>
        <Field label="Minutes"><Input type="number" min="5" max="60" value={f.minutes} onChange={(e) => setF({ ...f, minutes: e.target.value })} /></Field>
        <Field label="Seats (3–15)"><Input type="number" min="3" max="15" value={f.capacity} onChange={(e) => setF({ ...f, capacity: e.target.value })} /></Field>
        <Field label="Meeting link (online)"><Input value={f.meet_link} placeholder="https://" onChange={(e) => setF({ ...f, meet_link: e.target.value })} /></Field>
        <Field label="Venue (offline)"><Input value={f.venue} onChange={(e) => setF({ ...f, venue: e.target.value })} /></Field>
      </div>
      <Field label="Brief for students (optional)"><TextArea rows={2} value={f.brief} onChange={(e) => setF({ ...f, brief: e.target.value })} /></Field>
      <Note msg={msg} />
      <Button className="mt-3" disabled={busy || f.topic.trim().length < 5} onClick={save}>Schedule</Button>
    </Card>
  );
}

function ParticipantScore({ g, x, rubric, onSaved }) {
  const [sc, setSc] = useState(() => Object.fromEntries(rubric.map(([k]) => [k, x.mod_scores?.[k] ?? ""])));
  const [fb, setFb] = useState(x.mod_feedback || "");
  const [att, setAtt] = useState(x.attended !== false);
  const [open, setOpen] = useState(false);
  const { busy, msg, run } = useAction();
  const done = g.status === "done";
  async function save() {
    const scores = Object.fromEntries(Object.entries(sc).filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)]));
    if (await run(() => api.gdScore(g.id, x.id, { scores, feedback: fb.trim() || null, attended: att }), { ok: "Saved" })) onSaved();
  }
  return (
    <div className="rounded-xl border border-slate-100 p-3 dark:border-white/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0"><span className="font-medium text-ink-900">{x.name}</span> <span className="text-xs text-slate-500">{x.roll_no} · spoke {Math.round(x.speaking_sec || 0)}s</span></div>
        <div className="flex items-center gap-2">
          {x.ai_scores?.overall != null && <Badge tone={scoreTone(x.ai_scores.overall)}>AI {Math.round(x.ai_scores.overall)}</Badge>}
          {x.total != null && <Badge tone="teal">Total {Math.round(x.total)}</Badge>}
          <Button size="sm" variant="ghost" aria-label={`Toggle ${x.name}`} onClick={() => setOpen((v) => !v)}>{open ? <ChevronUp size={15} /> : <ChevronDown size={15} />}</Button>
        </div>
      </div>
      {open && (
        <div className="mt-3 space-y-3">
          <div className="rounded-lg bg-slate-50 p-2.5 text-sm text-ink-800 dark:bg-white/5">{x.transcript || <span className="text-slate-400">No transcript sent.</span>}</div>
          {x.ai_feedback && <p className="text-xs text-slate-600">AI: {x.ai_feedback}</p>}
          <div className="grid gap-2 sm:grid-cols-5">
            {rubric.map(([k, l]) => (
              <Field key={k} label={`${l} (0–10)`}>
                <Input type="number" min="0" max="10" disabled={done} value={sc[k]} onChange={(e) => setSc({ ...sc, [k]: e.target.value })} />
              </Field>
            ))}
          </div>
          <Field label="Feedback to student"><TextArea rows={2} disabled={done} value={fb} onChange={(e) => setFb(e.target.value)} /></Field>
          <label className="flex items-center gap-2 text-sm text-ink-800"><input type="checkbox" disabled={done} checked={att} onChange={(e) => setAtt(e.target.checked)} /> Attended</label>
          <Note msg={msg} />
          {!done && <Button size="sm" disabled={busy} onClick={save}>Save score</Button>}
        </div>
      )}
    </div>
  );
}

const PHASE_TONE = { upcoming: "brand", live: "rose", ended: "amber", done: "teal", cancelled: "slate" };
const PHASE_LABEL = { upcoming: "Upcoming", live: "Live", ended: "Ended, to score", done: "Scored", cancelled: "Cancelled" };

function GdCard({ g, reload }) {
  const [open, setOpen] = useState(g.phase === "live" || g.phase === "ended");
  const { busy, msg, run } = useAction();
  const manage = g.can_manage && g.status === "scheduled";
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2"><Badge tone={PHASE_TONE[g.phase]}>{PHASE_LABEL[g.phase]}</Badge><span className="text-xs text-slate-500">{fmtDate(g.starts_at)} · {g.minutes} min</span></div>
          <h3 className="mt-1.5 font-display font-semibold text-ink-900">{g.topic}</h3>
          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1"><Users size={13} /> {g.joined}/{g.capacity}</span>
            {g.venue && <span>{g.venue}</span>}
            {g.meet_link && <a href={g.meet_link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-brand-600"><ExternalLink size={12} /> Room</a>}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {manage && g.phase !== "upcoming" && <Button size="sm" variant="secondary" disabled={busy || !g.joined} onClick={() => run(() => api.gdAiScore(g.id), { ok: "AI scores updated" }).then(reload)}><Sparkles size={14} /> AI score</Button>}
          {manage && g.phase !== "upcoming" && <Button size="sm" disabled={busy || !g.joined} onClick={() => window.confirm("Finish scoring and show results to students?") && run(() => api.completeGd(g.id)).then(reload)}><CheckCircle2 size={14} /> Publish results</Button>}
          {manage && g.phase === "upcoming" && <Button size="sm" variant="ghost" disabled={busy} onClick={() => window.confirm("Cancel this GD?") && run(() => api.patchGd(g.id, { status: "cancelled" })).then(reload)}><XCircle size={14} /> Cancel</Button>}
          {g.participants.length > 0 && <Button size="sm" variant="ghost" onClick={() => setOpen((v) => !v)}>{open ? "Hide" : "Participants"}</Button>}
        </div>
      </div>
      <Note msg={msg} />
      {open && (
        <div className="mt-4 space-y-2">
          {g.participants.map((x) => <ParticipantScore key={`${x.id}-${x.total}-${x.ai_scores?.overall}`} g={g} x={x} rubric={g.rubric} onSaved={reload} />)}
          {g.phase !== "upcoming" && g.status === "scheduled" && <p className="text-xs text-slate-500">Final score = 70% moderator rubric + 30% AI score. Students marked absent get no score.</p>}
        </div>
      )}
    </Card>
  );
}

function Gds() {
  const list = useLoad(() => api.gds(), [], { poll: 30000 });
  const [adding, setAdding] = useState(false);
  return (
    <div className="space-y-3">
      <div className="flex justify-end"><Button onClick={() => setAdding((v) => !v)}><Plus size={15} /> {adding ? "Close" : "Schedule GD"}</Button></div>
      {adding && <ScheduleGd onDone={() => { setAdding(false); list.reload(true); }} />}
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : !(list.data || []).length ? (
        <EmptyState title="No group discussions yet" hint="Schedule one; students of your college can join until it starts." />
      ) : list.data.map((g) => <GdCard key={g.id} g={g} reload={() => list.reload(true)} />)}
    </div>
  );
}

// ------------------------------------------------------------------ experiences
function Experiences() {
  const list = useLoad(() => api.pendingExperiences(), []);
  const { busy, msg, run } = useAction();
  async function decide(id, d) { if (await run(() => api.decideExperience(id, d))) list.reload(true); }
  if (list.loading) return <Loading />;
  if (list.err) return <ErrorBox err={list.err} />;
  if (!list.data.length) return <EmptyState title="Nothing to review" hint="Interview experiences that students share appear here before they go live." />;
  return (
    <div className="space-y-3">
      <Note msg={msg} />
      {list.data.map((x) => (
        <Card key={x.id} className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="font-medium text-ink-900">{x.company} <span className="text-sm font-normal text-slate-500">· {x.author}{x.anonymous ? " (posts anonymously)" : ""}{x.year ? ` · ${x.year}` : ""}{x.role ? ` · ${x.role}` : ""}</span></div>
              <ul className="mt-2 space-y-1 text-sm">{x.rounds.map((r, i) => <li key={i}><span className="font-medium text-ink-900">{r.name}:</span> {r.detail}</li>)}</ul>
              {x.tips && <p className="mt-2 text-sm text-slate-600">Tips: {x.tips}</p>}
            </div>
            <div className="flex gap-2">
              <Button size="sm" disabled={busy} onClick={() => decide(x.id, "approved")}><CheckCircle2 size={14} /> Approve</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => decide(x.id, "rejected")}><XCircle size={14} /> Reject</Button>
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}

const TABS = [["board", "Readiness board"], ["packs", "Company packs"], ["gd", "Group discussions"], ["exp", "Experiences"]];

export default function PlacementPrep() {
  const [sp, setSp] = useSearchParams();
  const tab = TABS.some(([k]) => k === sp.get("tab")) ? sp.get("tab") : "board";
  return (
    <div>
      <PageHeader eyebrow="Placement cell" title="Placement Prep"
        subtitle="See who is ready, who needs training and who is eligible for each company. Manage company packs and group discussions." />
      <Tabs tabs={TABS} value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} />
      {tab === "board" && <Board />}
      {tab === "packs" && <Section title="Company packs"><Packs /></Section>}
      {tab === "gd" && <Section title="Group discussions"><Gds /></Section>}
      {tab === "exp" && <Section title="Experiences awaiting review"><Experiences /></Section>}
    </div>
  );
}
