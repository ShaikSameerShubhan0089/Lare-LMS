// Offers and onboarding, soft-skills modules and LinkedIn review (students);
// offer verification, placement numbers and soft-skills progress (staff).
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Award, BadgeCheck, Briefcase, CheckCircle2, Download, IndianRupee, Plus, Trash2, Users, XCircle } from "lucide-react";
import { Badge, Button, Card, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../components/ui/states.jsx";
import { api, downloadFile } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { ErrorBox, Note, Select, Table, Tabs, TextArea, fmtDate, useAction, useLoad } from "./wem/kit.jsx";

const J = (path, opts) => api.jobs(path, opts);
const STATUS_TONE = { received: "brand", accepted: "teal", joined: "teal", declined: "slate", revoked: "rose" };
const TYPE = { full_time: "Full-time", internship: "Internship", ppo: "Pre-placement offer" };
const STAFF = ["super_admin", "company_admin", "college_admin", "tpo", "principal", "dean", "hod"];
const pay = (o) => (o.offer_type === "internship" ? (o.stipend_month ? `₹${o.stipend_month.toLocaleString("en-IN")}/month` : "—") : o.ctc_lpa ? `${o.ctc_lpa} LPA` : "—");

// ---------------------------------------------------------------- student: offers
function OfferForm({ onDone, onCancel }) {
  const [f, setF] = useState({ company: "", role: "", offer_type: "full_time", ctc_lpa: "", stipend_month: "", location: "", offer_date: "", joining_date: "", letter_url: "" });
  const a = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const body = () => {
    const b = { ...f };
    ["ctc_lpa", "stipend_month"].forEach((k) => { b[k] = b[k] === "" ? null : Number(b[k]); });
    ["location", "offer_date", "joining_date", "letter_url"].forEach((k) => { if (!b[k]) b[k] = null; });
    return b;
  };
  return (
    <Card className="p-5 space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Company"><Input value={f.company} onChange={set("company")} /></Field>
        <Field label="Role"><Input value={f.role} onChange={set("role")} /></Field>
        <Field label="Type"><Select value={f.offer_type} onChange={set("offer_type")}>{Object.entries(TYPE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field>
        {f.offer_type === "internship"
          ? <Field label="Stipend per month (₹)"><Input type="number" min={0} value={f.stipend_month} onChange={set("stipend_month")} /></Field>
          : <Field label="CTC (lakhs a year)"><Input type="number" min={0} step="0.1" value={f.ctc_lpa} onChange={set("ctc_lpa")} /></Field>}
        <Field label="Location"><Input value={f.location} onChange={set("location")} /></Field>
        <Field label="Offer letter link (https)"><Input value={f.letter_url} onChange={set("letter_url")} placeholder="https://drive…" /></Field>
        <Field label="Offer date"><Input type="date" value={f.offer_date} onChange={set("offer_date")} /></Field>
        <Field label="Joining date"><Input type="date" value={f.joining_date} onChange={set("joining_date")} /></Field>
      </div>
      <Note msg={a.msg} />
      <div className="flex gap-2">
        <Button size="sm" disabled={a.busy || !f.company || !f.role} onClick={() => a.run(() => J("/offers", { method: "POST", body: body() }), { onDone })}>Save offer</Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </Card>
  );
}

function OfferCard({ o, reload }) {
  const a = useAction();
  const [task, setTask] = useState({ title: "", due: "" });
  const status = (s) => a.run(() => J(`/offers/${o.id}`, { method: "PATCH", body: { status: s } }), { onDone: reload });
  return (
    <Card className="p-5 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="font-display font-semibold text-ink-900">{o.company} · {o.role}</div>
          <div className="text-sm text-slate-500">{TYPE[o.offer_type]} · {pay(o)}{o.location ? ` · ${o.location}` : ""}{o.joining_date ? ` · joins ${fmtDate(o.joining_date, false)}` : ""}</div>
          {o.staff_note && <div className="mt-1 text-xs text-slate-600">Placement cell: {o.staff_note}</div>}
        </div>
        <div className="flex gap-1.5">
          <Badge tone={STATUS_TONE[o.status]}>{o.status}</Badge>
          {o.verified ? <Badge tone="teal"><BadgeCheck size={12} className="inline" /> verified</Badge> : <Badge tone="amber">awaiting verification</Badge>}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        {o.status === "received" && <><Button size="sm" onClick={() => status("accepted")}>Accept</Button><Button size="sm" variant="secondary" onClick={() => status("declined")}>Decline</Button></>}
        {o.status === "accepted" && <><Button size="sm" onClick={() => status("joined")}>Mark joined</Button><Button size="sm" variant="secondary" onClick={() => status("declined")}>Decline</Button></>}
        {o.letter_url && <Button as="a" href={o.letter_url} target="_blank" rel="noreferrer noopener" size="sm" variant="ghost">Offer letter</Button>}
        {!o.verified && <Button size="sm" variant="ghost" onClick={() => { if (window.confirm("Delete this offer?")) a.run(() => J(`/offers/${o.id}`, { method: "DELETE" }), { onDone: reload }); }}><Trash2 size={14} /> Delete</Button>}
      </div>
      <div>
        <div className="mb-1 text-sm font-medium">Pre-joining tasks</div>
        {o.tasks.map((t) => (
          <label key={t.id} className="flex items-center gap-2 py-0.5 text-sm">
            <input type="checkbox" checked={t.done} onChange={(e) => a.run(() => J(`/offers/${o.id}/tasks/${t.id}`, { method: "PATCH", body: { done: e.target.checked } }), { onDone: reload })} />
            <span className={t.done ? "text-slate-400 line-through" : ""}>{t.title}</span>
            {t.due && <span className="text-xs text-slate-500">due {fmtDate(t.due, false)}</span>}
            {t.link && <a href={t.link} target="_blank" rel="noreferrer noopener" className="text-xs text-brand-600 underline">open</a>}
            {t.added_by === "staff" && <Badge tone="slate">from placement cell</Badge>}
          </label>
        ))}
        {!["declined", "revoked"].includes(o.status) && (
          <div className="mt-2 flex flex-wrap gap-2">
            <Input className="min-w-[12rem] flex-1" placeholder="Add a task, e.g. submit documents" value={task.title} onChange={(e) => setTask({ ...task, title: e.target.value })} aria-label="New task" />
            <Input className="w-40" type="date" value={task.due} onChange={(e) => setTask({ ...task, due: e.target.value })} aria-label="Due date" />
            <Button size="sm" variant="secondary" disabled={a.busy || task.title.length < 3} onClick={() => a.run(() => J(`/offers/${o.id}/tasks`, { method: "POST", body: { title: task.title, due: task.due || null } }), { onDone: () => { setTask({ title: "", due: "" }); reload(); } })}>Add</Button>
          </div>
        )}
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

function MyOffers() {
  const d = useLoad(() => J("/offers/me"), []);
  const [adding, setAdding] = useState(false);
  if (d.loading) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  return (
    <div className="space-y-4">
      {adding ? <OfferForm onCancel={() => setAdding(false)} onDone={() => { setAdding(false); d.reload(); }} /> : <Button onClick={() => setAdding(true)}><Plus size={16} /> Record an offer</Button>}
      <p className="text-sm text-slate-500">Record every offer you receive. The placement cell verifies it, and the college reports it in its placement numbers.</p>
      {d.data.map((o) => <OfferCard key={o.id} o={o} reload={d.reload} />)}
      {!d.data.length && !adding && <Card className="p-6 text-slate-500">No offers recorded yet.</Card>}
    </div>
  );
}

// ---------------------------------------------------------------- soft skills
function Module({ k, onBack }) {
  const m = useLoad(() => J(`/soft-skills/${k}`), [k]);
  const [ans, setAns] = useState({});
  const [res, setRes] = useState(null);
  const a = useAction();
  if (m.loading) return <Loading />;
  if (m.err) return <ErrorBox err={m.err} />;
  const x = m.data;
  return (
    <div className="space-y-4">
      <Button size="sm" variant="ghost" onClick={onBack}>← All modules</Button>
      <Card className="p-5 space-y-4">
        <h2 className="font-display text-lg font-semibold text-ink-900">{x.title}</h2>
        {x.lessons.map((l) => (
          <div key={l.title}><div className="font-medium">{l.title}</div><ul className="list-disc pl-5 text-sm text-slate-700">{l.points.map((p) => <li key={p}>{p}</li>)}</ul></div>
        ))}
      </Card>
      <Card className="p-5 space-y-4">
        <div className="font-display font-semibold">Quiz · pass at {x.pass_pct}%</div>
        {x.quiz.map((q, i) => (
          <div key={q.q}>
            <div className="text-sm font-medium">{i + 1}. {q.q}</div>
            <div className="mt-1 grid gap-1">
              {q.options.map((o, j) => {
                const r = res?.results[i];
                const tone = r ? (j === r.answer ? "border-teal-500 bg-teal-500/10" : ans[i] === j ? "border-rose-400 bg-rose-500/10" : "border-slate-200") : ans[i] === j ? "border-brand-500 bg-brand-500/10" : "border-slate-200";
                return <button key={o} type="button" disabled={!!res} onClick={() => setAns({ ...ans, [i]: j })} className={`rounded-lg border px-3 py-1.5 text-left text-sm ${tone}`}>{o}</button>;
              })}
            </div>
            {res && <p className="mt-1 text-xs text-slate-500">{res.results[i].why}</p>}
          </div>
        ))}
        <Note msg={a.msg} />
        {res ? (
          <div className="flex items-center gap-3">
            <Badge tone={res.passed ? "teal" : "amber"}>{res.score}% · {res.passed ? "passed" : "not yet"}</Badge>
            <Button size="sm" variant="secondary" onClick={() => { setRes(null); setAns({}); }}>Try again</Button>
          </div>
        ) : (
          <Button disabled={a.busy || Object.keys(ans).length !== x.quiz.length} onClick={() => a.run(() => J(`/soft-skills/${k}/quiz`, { method: "POST", body: { answers: x.quiz.map((_, i) => ans[i]) } }), { onDone: setRes })}>Submit answers</Button>
        )}
      </Card>
    </div>
  );
}

function SoftSkills() {
  const d = useLoad(() => J("/soft-skills"), []);
  const [open, setOpen] = useState(null);
  if (open) return <Module k={open} onBack={() => { setOpen(null); d.reload(); }} />;
  if (d.loading) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {d.data.map((m) => (
        <button key={m.key} type="button" onClick={() => setOpen(m.key)} className="rounded-xl border border-slate-200 bg-surface p-4 text-left hover:border-brand-300">
          <div className="flex items-start justify-between gap-2">
            <span className="font-medium text-ink-900">{m.title}</span>
            {m.passed ? <CheckCircle2 size={18} className="text-teal-600" aria-label="Passed" /> : null}
          </div>
          <div className="text-xs text-slate-500">{m.lessons} lessons · about {m.minutes} min{m.best !== null ? ` · best ${m.best}%` : ""}</div>
        </button>
      ))}
    </div>
  );
}

function Linkedin() {
  const [f, setF] = useState({ headline: "", about: "" });
  const [r, setR] = useState(null);
  const a = useAction();
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="p-5 space-y-3">
        <Field label="Headline"><Input value={f.headline} onChange={(e) => setF({ ...f, headline: e.target.value })} maxLength={300} placeholder="Final-year CSE | Python, React | Built …" /></Field>
        <Field label="About"><TextArea rows={10} value={f.about} onChange={(e) => setF({ ...f, about: e.target.value })} maxLength={3000} /></Field>
        <Note msg={a.msg} />
        <Button disabled={a.busy || (!f.headline && !f.about)} onClick={() => a.run(() => J("/linkedin-review", { method: "POST", body: f }), { onDone: setR })}>Review my profile</Button>
      </Card>
      <Card className="p-5 text-sm">
        {!r ? <p className="text-slate-500">Paste your headline and About section to get a score and specific fixes.</p> : (
          <div className="space-y-3">
            <div className="flex items-center gap-3"><span className="font-display text-3xl font-semibold">{r.score}</span><span className="text-slate-500">/ 100</span></div>
            {r.good.length > 0 && <div><div className="font-medium text-teal-700">What works</div><ul className="list-disc pl-5">{r.good.map((g) => <li key={g}>{g}</li>)}</ul></div>}
            {r.issues.length > 0 && <div><div className="font-medium text-amber-700">To improve</div><ul className="list-disc pl-5">{r.issues.map((g) => <li key={g}>{g}</li>)}</ul></div>}
            {r.suggested_headline && <div><div className="font-medium">Suggested headline</div><p className="rounded-lg bg-slate-50 p-2">{r.suggested_headline}</p></div>}
            {r.suggested_about && <div><div className="font-medium">Suggested About</div><p className="whitespace-pre-wrap rounded-lg bg-slate-50 p-2">{r.suggested_about}</p></div>}
          </div>
        )}
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- staff
function StaffOffers() {
  const [filter, setFilter] = useState({ verified: "no", status: "" });
  const list = useLoad(() => J(`/offers?verified=${filter.verified}&status=${filter.status}`), [filter.verified, filter.status]);
  const sm = useLoad(() => J("/placements"), []);
  const a = useAction();
  const [bulk, setBulk] = useState({ company: "", title: "", due: "", link: "" });
  const verify = (o, verified, revoke = false) => {
    const note = revoke ? window.prompt("Reason for revoking (shown to the student):") : null;
    if (revoke && !note) return;
    a.run(() => J(`/offers/${o.id}/verify`, { method: "POST", body: { verified, revoke, note } }), { onDone: () => { list.reload(); sm.reload(); } });
  };
  const s = sm.data;
  return (
    <div className="space-y-6">
      {s && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile icon={Users} label="Students placed" value={s.students_placed} sub={s.placement_pct !== null ? `${s.placement_pct}% of ${s.final_year_students} final-year students` : `${s.multiple_offers} with more than one offer`} />
          <StatTile icon={IndianRupee} label="Highest CTC" value={s.highest_ctc ? `${s.highest_ctc} LPA` : "—"} sub={`Median ${s.median_ctc ?? "—"} · average ${s.average_ctc ?? "—"} LPA`} tone="teal" />
          <StatTile icon={Briefcase} label="Verified offers" value={s.verified} sub={`${s.pending} waiting · ${s.internships} internships · ${s.joined} joined`} tone="amber" />
          <StatTile icon={Award} label="Companies" value={s.companies.length} sub={s.companies.slice(0, 3).map((c) => c.company).join(", ") || "none yet"} />
        </div>
      )}
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Verification"><Select value={filter.verified} onChange={(e) => setFilter({ ...filter, verified: e.target.value })}><option value="no">Waiting</option><option value="yes">Verified</option><option value="">All</option></Select></Field>
        <Field label="Status"><Select value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}><option value="">Any</option>{Object.keys(STATUS_TONE).map((k) => <option key={k} value={k}>{k}</option>)}</Select></Field>
        <Button size="sm" variant="secondary" onClick={() => a.run(() => downloadFile("/lms/v1/jobs/placements/export", "placements.xlsx"))}><Download size={14} /> Placement workbook</Button>
      </div>
      <Note msg={a.msg} />
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : (
        <Table empty="No offers here." head={["Student", "Company and role", "Pay", "Status", "Letter", ""]} rows={list.data.map((o) => [
          <div key="s"><div className="font-medium">{o.student?.name || "—"}</div><div className="text-xs text-slate-500">{o.student?.roll_no}</div></div>,
          <div key="c"><div>{o.company}</div><div className="text-xs text-slate-500">{o.role} · {TYPE[o.offer_type]}</div></div>,
          pay(o), <Badge key="b" tone={STATUS_TONE[o.status]}>{o.status}</Badge>,
          o.letter_url ? <a key="l" href={o.letter_url} target="_blank" rel="noreferrer noopener" className="text-brand-600 underline">open</a> : "—",
          <div key="a" className="flex gap-1">
            {o.verified
              ? <Button size="sm" variant="ghost" onClick={() => verify(o, false)}>Unverify</Button>
              : <Button size="sm" onClick={() => verify(o, true)}><BadgeCheck size={14} /> Verify</Button>}
            {o.status !== "revoked" && <Button size="sm" variant="ghost" onClick={() => verify(o, false, true)} aria-label="Revoke"><XCircle size={14} /></Button>}
          </div>,
        ])} />
      )}
      <Card className="p-5 space-y-3">
        <div className="font-display font-semibold">Pre-joining task for every offer from a company</div>
        <div className="grid gap-2 sm:grid-cols-4">
          <Input placeholder="Company" value={bulk.company} onChange={(e) => setBulk({ ...bulk, company: e.target.value })} aria-label="Company" />
          <Input placeholder="Task" value={bulk.title} onChange={(e) => setBulk({ ...bulk, title: e.target.value })} aria-label="Task" />
          <Input type="date" value={bulk.due} onChange={(e) => setBulk({ ...bulk, due: e.target.value })} aria-label="Due date" />
          <Input placeholder="https:// link (optional)" value={bulk.link} onChange={(e) => setBulk({ ...bulk, link: e.target.value })} aria-label="Link" />
        </div>
        <Button size="sm" disabled={a.busy || !bulk.company || bulk.title.length < 3} onClick={() => a.run(() => J("/offers/bulk-task", { method: "POST", body: { ...bulk, due: bulk.due || null, link: bulk.link || null } }), { onDone: (r) => { a.setMsg({ ok: true, text: `Added to ${r.offers_updated} offers` }); setBulk({ company: "", title: "", due: "", link: "" }); } })}>Add task</Button>
      </Card>
    </div>
  );
}

function StaffSoft() {
  const d = useLoad(() => J("/soft-skills/summary"), []);
  if (d.loading) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  return <Table head={["Module", "Started", "Passed", "Average best"]} rows={d.data.modules.map((m) => [m.title, m.started, m.passed, m.average_best === null ? "—" : `${m.average_best}%`])} />;
}

export default function Careers() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const roles = user?.roles || [];
  const staff = roles.some((r) => STAFF.includes(r)) && !roles.includes("student");
  const tabs = staff ? [["offers", "Offers"], ["soft", "Soft skills progress"]] : [["offers", "My offers"], ["soft", "Soft skills"], ["linkedin", "LinkedIn review"]];
  const tab = tabs.some(([k]) => k === params.get("tab")) ? params.get("tab") : tabs[0][0];
  return (
    <div>
      <PageHeader title={staff ? "Offers and placements" : "Offers and workplace skills"}
        subtitle={staff ? "Verify offers, see placement numbers and set pre-joining tasks." : "Track your offers and joining, and get ready for the workplace."} />
      <Tabs tabs={tabs} value={tab} onChange={(t) => setParams({ tab: t })} />
      {tab === "offers" && (staff ? <StaffOffers /> : <MyOffers />)}
      {tab === "soft" && (staff ? <StaffSoft /> : <SoftSkills />)}
      {tab === "linkedin" && <Linkedin />}
    </div>
  );
}
