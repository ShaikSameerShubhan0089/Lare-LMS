// Academics hub: core CS subject tracks, doubt forum, AI notes and flashcards,
// live and recorded classes, academic calendar and weak-topic alerts.
import { useMemo, useState } from "react";
import {
  AlertTriangle, ArrowLeft, BookOpen, CalendarDays, Check, CheckCircle2, Download, ExternalLink, Layers, Languages,
  MessageCircleQuestion, Plus, RotateCcw, Share2, Sparkles, ThumbsUp, Trash2, Video, X,
} from "lucide-react";
import { Badge, Button, Card, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../components/ui/states.jsx";
import { api, downloadFile } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { ErrorBox, Note, Select, Table, Tabs, TextArea, fmtDate, fromLocalInput, useAction, useLoad } from "./wem/kit.jsx";

const A = (path, opts) => api.academics(path, opts);
const STAFF = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer"];
const LANGS = [["en", "English"], ["te", "తెలుగు"], ["hi", "हिन्दी"]];
const pctTone = (v) => (v === null || v === undefined ? "slate" : v >= 70 ? "teal" : v >= 50 ? "amber" : "rose");

export default function Academics() {
  const { user } = useAuth();
  const roles = user?.roles || [];
  const student = roles.includes("student");
  const staff = !student && roles.some((r) => STAFF.includes(r));
  const [tab, setTab] = useState("core");
  const tabs = [
    ["core", "Core subjects"], ["doubts", "Doubt forum"], ["notes", "Notes & flashcards"], ["classes", "Classes"],
    ["calendar", "Calendar"], ["alerts", staff ? "Weak-topic alerts" : "My alerts"],
  ];
  return (
    <div>
      <PageHeader title="Academics" subtitle="Core subjects, doubts, revision notes, classes and your academic calendar in one place." />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      <div className="mt-4">
        {tab === "core" && <Core student={student} onAsk={() => setTab("doubts")} />}
        {tab === "doubts" && <Doubts />}
        {tab === "notes" && <Notes />}
        {tab === "classes" && <Classes staff={staff} />}
        {tab === "calendar" && <Calendar student={student} />}
        {tab === "alerts" && (staff ? <MentorAlerts /> : <MyAlerts />)}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- core subjects
function Core({ student, onAsk }) {
  const t = useLoad(() => A("/core"), []);
  const [open, setOpen] = useState(null);
  if (open) return <Topic track={open[0]} topicKey={open[1]} student={student} onBack={() => { setOpen(null); t.reload(true); }} onOpen={(k) => setOpen([open[0], k])} onAsk={onAsk} />;
  if (t.loading) return <Loading />;
  if (t.err) return <ErrorBox err={t.err} />;
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {t.data.map((tr) => (
        <Card key={tr.key} className="p-5">
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-semibold text-ink-900">{tr.title}</h3>
            <Badge tone={pctTone(tr.avg_pct)}>{tr.avg_pct === null ? "Not started" : `${tr.avg_pct}%`}</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">{tr.mastered} of {tr.total} topics mastered (70%+)</p>
          <ul className="mt-3 space-y-1">
            {tr.topics.map((x) => (
              <li key={x.key}>
                <button type="button" onClick={() => setOpen([tr.key, x.key])} className="w-full flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-slate-50">
                  <span className="flex items-center gap-2">
                    {x.best_pct !== null && x.best_pct >= 70 ? <CheckCircle2 size={14} className="text-teal-600" /> : <BookOpen size={14} className="text-slate-400" />}
                    {x.title}
                  </span>
                  {x.best_pct !== null && <span className={`text-xs ${x.best_pct >= 70 ? "text-teal-700" : x.best_pct >= 50 ? "text-amber-700" : "text-rose-700"}`}>{x.best_pct}%</span>}
                </button>
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}

function Topic({ track, topicKey, student, onBack, onOpen, onAsk }) {
  const t = useLoad(() => A(`/core/${track}/${topicKey}`), [track, topicKey]);
  const [ans, setAns] = useState({});
  const [res, setRes] = useState(null);
  const a = useAction();
  if (t.loading) return <Loading />;
  if (t.err) return <ErrorBox err={t.err} />;
  const x = t.data;
  const idx = x.topics.findIndex((y) => y.key === x.key);
  const next = x.topics[idx + 1];
  const submit = async () => {
    const r = await a.run(() => A(`/core/${track}/${topicKey}/quiz`, { method: "POST", body: { answers: x.quiz.map((_, i) => ans[i]) } }));
    if (r) setRes(r);
  };
  const makeDeck = () => a.run(() => A("/decks", { method: "POST", body: { track, topic: topicKey } }), { ok: "Flashcards made. Open Notes & flashcards to review them." });
  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={14} /> {x.track_title}</Button>
      <Card className="p-6 space-y-3">
        <p className="text-xs uppercase tracking-wide text-slate-400">{x.track_title}</p>
        <h2 className="font-display text-2xl font-bold text-ink-900">{x.title}</h2>
        {x.lesson.map((p, i) => <p key={i} className="text-slate-700 leading-relaxed">{p}</p>)}
        <div className="rounded-xl bg-brand-500/5 p-4">
          <p className="text-sm font-semibold text-ink-900 mb-1">Remember</p>
          <ul className="list-disc pl-5 text-sm text-slate-700 space-y-0.5">{x.points.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" disabled={a.busy} onClick={makeDeck}><Layers size={14} /> Make flashcards</Button>
          <Button size="sm" variant="secondary" onClick={onAsk}><MessageCircleQuestion size={14} /> Ask a doubt</Button>
        </div>
      </Card>
      <Card className="p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-ink-900">Quick check</h3>
          {x.best_pct !== null && <Badge tone={pctTone(x.best_pct)}>Best {x.best_pct}% · {x.attempts} tries</Badge>}
        </div>
        {x.quiz.map((q, i) => (
          <div key={i} className="space-y-1.5">
            <p className="text-sm font-medium text-ink-900">{i + 1}. {q.q}</p>
            <div className="grid gap-1.5 sm:grid-cols-2">
              {q.options.map((o, j) => {
                const r = res?.results[i];
                const tone = r ? (j === r.answer ? "border-teal-500 bg-teal-500/10" : ans[i] === j ? "border-rose-400 bg-rose-500/10" : "border-slate-200") : ans[i] === j ? "border-brand-500 bg-brand-500/10" : "border-slate-200";
                return (
                  <button key={j} type="button" disabled={!!res || !student} onClick={() => setAns({ ...ans, [i]: j })} className={`rounded-lg border px-3 py-2 text-left text-sm ${tone}`}>{o}</button>
                );
              })}
            </div>
            {res && <p className="text-xs text-slate-500">{res.results[i].explain}</p>}
          </div>
        ))}
        {student && !res && <Button disabled={a.busy || x.quiz.some((_, i) => ans[i] === undefined)} onClick={submit}>Check answers</Button>}
        {res && (
          <div className="flex flex-wrap items-center gap-3">
            <Badge tone={pctTone(res.score_pct)}>Scored {res.score_pct}%</Badge>
            <Button size="sm" variant="secondary" onClick={() => { setRes(null); setAns({}); t.reload(true); }}><RotateCcw size={14} /> Try again</Button>
            {next && <Button size="sm" onClick={() => { setRes(null); setAns({}); onOpen(next.key); }}>Next: {next.title}</Button>}
            {res.new_alerts > 0 && <span className="text-sm text-amber-700">This topic is flagged for extra practice; your mentor can see it.</span>}
          </div>
        )}
        <Note msg={a.msg} />
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- doubt forum
function Doubts() {
  const subs = useLoad(() => A("/subjects"), []);
  const [flt, setFlt] = useState({ subject: "", status: "", q: "", mine: false });
  const qs = new URLSearchParams(Object.entries({ ...flt, mine: flt.mine ? "1" : "" }).filter(([, v]) => v)).toString();
  const list = useLoad(() => A(`/doubts${qs ? `?${qs}` : ""}`), [qs]);
  const [open, setOpen] = useState(null);
  const [asking, setAsking] = useState(false);
  if (open) return <DoubtView id={open} onBack={() => { setOpen(null); list.reload(true); }} />;
  const subjects = subs.data || [];
  return (
    <div className="space-y-4">
      <Card className="p-4 flex flex-wrap items-center gap-2">
        <Input className="flex-1 min-w-[200px]" value={flt.q} onChange={(e) => setFlt({ ...flt, q: e.target.value })} placeholder="Search doubts" aria-label="Search" />
        <Select value={flt.subject} onChange={(e) => setFlt({ ...flt, subject: e.target.value })} aria-label="Subject">
          <option value="">All subjects</option>
          {subjects.map((x) => <option key={x.key} value={x.key}>{x.title}</option>)}
        </Select>
        <Select value={flt.status} onChange={(e) => setFlt({ ...flt, status: e.target.value })} aria-label="Status">
          <option value="">Open and resolved</option><option value="open">Open</option><option value="resolved">Resolved</option>
        </Select>
        <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={flt.mine} onChange={(e) => setFlt({ ...flt, mine: e.target.checked })} /> Mine</label>
        <Button onClick={() => setAsking(true)}><Plus size={14} /> Ask a doubt</Button>
      </Card>
      {asking && <AskDoubt subjects={subjects} onDone={(d) => { setAsking(false); if (d) setOpen(d.id); }} />}
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : list.data.length === 0 ? (
        <Card className="p-6 text-slate-600">No doubts yet. Ask the first one.</Card>
      ) : (
        <div className="space-y-2">
          {list.data.map((d) => (
            <Card key={d.id} className="p-4 cursor-pointer hover:shadow-md transition" onClick={() => setOpen(d.id)}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold text-ink-900">{d.title}</p>
                  <p className="text-xs text-slate-500">{d.subject_title} · {d.author_name} · {fmtDate(d.created_at)}</p>
                </div>
                <div className="flex shrink-0 items-center gap-2 text-sm text-slate-500">
                  <span className="inline-flex items-center gap-1"><ThumbsUp size={13} /> {d.votes}</span>
                  <span>{d.answers} answers</span>
                  <Badge tone={d.status === "resolved" ? "teal" : "amber"}>{d.status}</Badge>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function AskDoubt({ subjects, onDone }) {
  const [f, setF] = useState({ subject: subjects[0]?.key || "dsa", title: "", body: "" });
  const a = useAction();
  return (
    <Card className="p-5 space-y-3">
      <div className="grid gap-3 md:grid-cols-[200px_1fr]">
        <Field label="Subject"><Select value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })}>{subjects.map((x) => <option key={x.key} value={x.key}>{x.title}</option>)}</Select></Field>
        <Field label="Your doubt in one line"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} maxLength={300} /></Field>
      </div>
      <Field label="Details (what you tried, where you are stuck)"><TextArea rows={4} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} maxLength={8000} /></Field>
      <div className="flex gap-2">
        <Button disabled={a.busy || f.title.trim().length < 8 || f.body.trim().length < 10} onClick={async () => { const r = await a.run(() => A("/doubts", { method: "POST", body: f })); if (r) onDone(r); }}>Post</Button>
        <Button variant="secondary" onClick={() => onDone(null)}>Cancel</Button>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

function DoubtView({ id, onBack }) {
  const d = useLoad(() => A(`/doubts/${id}`), [id]);
  const [body, setBody] = useState("");
  const [lang, setLang] = useState("en");
  const a = useAction();
  if (d.loading && !d.data) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  const x = d.data;
  const vote = (tid) => a.run(() => A(`/votes/${tid}`, { method: "POST" }), { onDone: () => d.reload(true) });
  const kindBadge = { faculty: ["Faculty", "brand"], ai: ["AI tutor", "slate"], student: ["Student", "slate"] };
  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={14} /> All doubts</Button>
      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs text-slate-500">{x.subject_title} · {x.author_name} · {fmtDate(x.created_at)}</p>
            <h2 className="mt-1 font-display text-xl font-bold text-ink-900">{x.title}</h2>
          </div>
          <Badge tone={x.status === "resolved" ? "teal" : "amber"}>{x.status}</Badge>
        </div>
        <p className="mt-3 whitespace-pre-wrap text-slate-700">{x.body}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {!x.mine && <Button size="sm" variant={x.voted ? "primary" : "secondary"} disabled={a.busy} onClick={() => vote(x.id)}><ThumbsUp size={14} /> {x.votes}</Button>}
          {x.can_delete && <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => { if (window.confirm("Delete this doubt?")) a.run(() => A(`/doubts/${x.id}`, { method: "DELETE" }), { onDone: onBack }); }}><Trash2 size={14} /> Delete</Button>}
        </div>
      </Card>
      {x.answer_list.map((ans) => (
        <Card key={ans.id} className={`p-4 ${ans.accepted ? "ring-2 ring-teal-500/40" : ""}`}>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Badge tone={kindBadge[ans.kind][1]}>{kindBadge[ans.kind][0]}</Badge>
            <span>{ans.author_name}</span><span>· {fmtDate(ans.created_at)}</span>
            {ans.language && ans.language !== "en" && <Badge tone="slate">{LANGS.find((l) => l[0] === ans.language)?.[1]}</Badge>}
            {ans.accepted && <Badge tone="teal"><Check size={12} /> Accepted</Badge>}
          </div>
          <p className="mt-2 whitespace-pre-wrap text-sm text-slate-800">{ans.body}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {!ans.mine && ans.kind !== "ai" && <Button size="sm" variant={ans.voted ? "primary" : "secondary"} disabled={a.busy} onClick={() => vote(ans.id)}><ThumbsUp size={13} /> {ans.votes}</Button>}
            {x.can_accept && !ans.accepted && <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => a.run(() => A(`/doubts/${x.id}/answers/${ans.id}/accept`, { method: "POST" }), { onDone: d.setData })}><Check size={13} /> Accept</Button>}
            {(ans.mine || x.can_delete) && <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => a.run(() => A(`/doubts/${x.id}/answers/${ans.id}`, { method: "DELETE" }), { onDone: () => d.reload(true) })}><Trash2 size={13} /></Button>}
          </div>
        </Card>
      ))}
      <Card className="p-5 space-y-3">
        <TextArea rows={3} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Write an answer" maxLength={8000} />
        <div className="flex flex-wrap items-center gap-2">
          <Button disabled={a.busy || body.trim().length < 5} onClick={() => a.run(() => A(`/doubts/${x.id}/answers`, { method: "POST", body: { body } }), { onDone: (r) => { d.setData(r); setBody(""); } })}>Answer</Button>
          <span className="mx-2 text-slate-300">|</span>
          <Select value={lang} onChange={(e) => setLang(e.target.value)} aria-label="AI answer language">
            {LANGS.map(([k, l]) => <option key={k} value={k} disabled={x.ai_languages.includes(k)}>{l}</option>)}
          </Select>
          <Button variant="secondary" disabled={a.busy || x.ai_languages.includes(lang)} onClick={() => a.run(() => A(`/doubts/${x.id}/ai`, { method: "POST", body: { language: lang } }), { onDone: d.setData })}><Sparkles size={14} /> Ask the AI tutor</Button>
        </div>
        <Note msg={a.msg} />
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- notes and flashcards
function Notes() {
  const list = useLoad(() => A("/decks"), []);
  const [open, setOpen] = useState(null);
  const [f, setF] = useState({ title: "", text: "", language: "en" });
  const a = useAction();
  if (open) return <DeckView id={open} onBack={() => { setOpen(null); list.reload(true); }} />;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
      <div className="space-y-4">
        <Card className="p-5 space-y-3">
          <h3 className="font-semibold text-ink-900">Make notes and flashcards</h3>
          <p className="text-sm text-slate-500">Paste a chapter, your class notes, text copied from a PDF, or a lecture video's transcript.</p>
          <Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Title (optional)" />
          <TextArea rows={8} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} maxLength={60000} />
          <div className="flex flex-wrap items-center gap-2">
            <Select value={f.language} onChange={(e) => setF({ ...f, language: e.target.value })} aria-label="Language">{LANGS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
            <Button disabled={a.busy || f.text.trim().split(/\s+/).length < 40} onClick={async () => { const r = await a.run(() => A("/decks", { method: "POST", body: { ...f, title: f.title || null } })); if (r) setOpen(r.id); }}>
              <Sparkles size={14} /> Make
            </Button>
            <span className="text-xs text-slate-400">{f.text.trim() ? f.text.trim().split(/\s+/).length : 0} words (40+)</span>
          </div>
          <Note msg={a.msg} />
        </Card>
        <Explain />
      </div>
      <div className="space-y-2">
        <h3 className="font-semibold text-ink-900">My decks</h3>
        {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : list.data.length === 0 ? <p className="text-sm text-slate-500">No decks yet. Make one here or from any core-subject lesson.</p> : list.data.map((d) => (
          <Card key={d.id} className="p-4 cursor-pointer hover:shadow-md transition" onClick={() => setOpen(d.id)}>
            <div className="flex items-center justify-between gap-2">
              <b className="text-ink-900 truncate">{d.title}</b>
              {d.due > 0 && <Badge tone="amber">{d.due} due</Badge>}
            </div>
            <p className="text-xs text-slate-500">{d.cards} cards · {d.mastered} mastered · {d.source}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

function Explain() {
  const [text, setText] = useState("");
  const [lang, setLang] = useState("te");
  const [res, setRes] = useState(null);
  const a = useAction();
  return (
    <Card className="p-5 space-y-3">
      <h3 className="font-semibold text-ink-900 flex items-center gap-2"><Languages size={16} /> Explain in my language</h3>
      <TextArea rows={2} value={text} onChange={(e) => setText(e.target.value)} placeholder="A concept or question, e.g. What is normalisation?" maxLength={4000} />
      <div className="flex gap-2">
        <Select value={lang} onChange={(e) => setLang(e.target.value)} aria-label="Language">{LANGS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Button variant="secondary" disabled={a.busy || text.trim().length < 3} onClick={async () => { const r = await a.run(() => A("/explain", { method: "POST", body: { text, language: lang } })); if (r) setRes(r); }}>Explain</Button>
      </div>
      <Note msg={a.msg} />
      {res && (
        <div className="rounded-xl bg-slate-50 p-4 text-sm text-slate-800 space-y-2">
          <p className="whitespace-pre-wrap">{res.explanation}</p>
          {res.example && <p className="whitespace-pre-wrap text-slate-600"><b>Example:</b> {res.example}</p>}
        </div>
      )}
    </Card>
  );
}

function DeckView({ id, onBack }) {
  const d = useLoad(() => A(`/decks/${id}`), [id]);
  const [mode, setMode] = useState("notes");
  const [i, setI] = useState(0);
  const [flip, setFlip] = useState(false);
  const [qa, setQa] = useState({});
  const a = useAction();
  const today = new Date().toISOString().slice(0, 10);
  const due = useMemo(() => (d.data?.card_list || []).map((c, k) => ({ ...c, k })).filter((c) => (c.due || today) <= today), [d.data, today]);
  if (d.loading && !d.data) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  const x = d.data;
  const card = due[i % Math.max(due.length, 1)];
  const review = (knew) => a.run(() => A(`/decks/${x.id}/review`, { method: "POST", body: { index: card.k, knew } }), { onDone: (r) => { d.setData(r); setFlip(false); setI(0); } });
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={14} /> All decks</Button>
        <div className="flex items-center gap-2">
          <Badge tone="slate">{x.by_ai ? "AI notes" : "Key sentences"}</Badge>
          <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => { if (window.confirm("Delete this deck?")) a.run(() => A(`/decks/${x.id}`, { method: "DELETE" }), { onDone: onBack }); }}><Trash2 size={14} /></Button>
        </div>
      </div>
      <h2 className="font-display text-xl font-bold text-ink-900">{x.title}</h2>
      <Tabs tabs={[["notes", "Notes"], ["cards", `Flashcards (${x.due} due)`], ["quiz", `Quiz (${x.quiz.length})`]]} value={mode} onChange={setMode} />
      {mode === "notes" && <Card className="p-5"><ul className="list-disc pl-5 space-y-1.5 text-slate-800">{x.notes.map((n, k) => <li key={k}>{n}</li>)}</ul></Card>}
      {mode === "cards" && (due.length === 0 ? <Card className="p-6 text-slate-600">No cards due today. Come back tomorrow.</Card> : (
        <Card className="p-6 space-y-4 text-center">
          <p className="text-xs text-slate-400">{due.length} due · box {card.box}</p>
          <button type="button" onClick={() => setFlip(!flip)} className="w-full min-h-[140px] rounded-xl border border-slate-200 p-6 text-lg text-ink-900 hover:bg-slate-50">
            {flip ? card.a : card.q}
          </button>
          {flip ? (
            <div className="flex justify-center gap-2">
              <Button variant="secondary" disabled={a.busy} onClick={() => review(false)}><X size={14} /> Didn't know</Button>
              <Button disabled={a.busy} onClick={() => review(true)}><Check size={14} /> Knew it</Button>
            </div>
          ) : <p className="text-sm text-slate-500">Tap the card to see the answer</p>}
        </Card>
      ))}
      {mode === "quiz" && (
        <Card className="p-5 space-y-4">
          {x.quiz.length === 0 && <p className="text-sm text-slate-500">No quiz questions for this deck.</p>}
          {x.quiz.map((q, k) => (
            <div key={k} className="space-y-1.5">
              <p className="text-sm font-medium text-ink-900">{k + 1}. {q.q}</p>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {q.options.map((o, j) => {
                  const picked = qa[k];
                  const tone = picked === undefined ? "border-slate-200" : j === q.answer ? "border-teal-500 bg-teal-500/10" : picked === j ? "border-rose-400 bg-rose-500/10" : "border-slate-200";
                  return <button key={j} type="button" disabled={picked !== undefined} onClick={() => setQa({ ...qa, [k]: j })} className={`rounded-lg border px-3 py-2 text-left text-sm ${tone}`}>{o}</button>;
                })}
              </div>
            </div>
          ))}
        </Card>
      )}
      <Note msg={a.msg} />
    </div>
  );
}

// ---------------------------------------------------------------- classes
function Classes({ staff }) {
  const list = useLoad(() => A("/classes"), []);
  const [form, setForm] = useState(false);
  const [room, setRoom] = useState(null);
  const [att, setAtt] = useState(null);
  const a = useAction();
  if (room) return <Room r={room} onClose={() => setRoom(null)} />;
  const join = async (c) => {
    const r = await a.run(() => A(`/classes/${c.id}/join`, { method: "POST" }));
    if (!r) return;
    if (r.built_in) setRoom({ ...r, title: c.title });
    else window.open(r.url, "_blank", "noopener");
  };
  const stateTone = { live: "rose", upcoming: "brand", ended: "slate", cancelled: "slate" };
  return (
    <div className="space-y-4">
      {staff && (form ? <ClassForm onDone={() => { setForm(false); list.reload(true); }} /> : <Button onClick={() => setForm(true)}><Plus size={14} /> Schedule a class</Button>)}
      <Note msg={a.msg} />
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : list.data.length === 0 ? <Card className="p-6 text-slate-600">No classes scheduled.</Card> : (
        <div className="space-y-2">
          {list.data.map((c) => (
            <Card key={c.id} className="p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold text-ink-900">{c.title}</p>
                  <p className="text-xs text-slate-500">{fmtDate(c.starts_at)} · {c.minutes} min · {c.teacher_name}{c.subject_title ? ` · ${c.subject_title}` : ""}{c.audience ? ` · ${c.audience}` : ""}{c.joins !== undefined ? ` · ${c.joins} joined` : ""}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={stateTone[c.state]}>{c.state}</Badge>
                  {c.state === "live" && <Button size="sm" disabled={a.busy} onClick={() => join(c)}><Video size={14} /> Join</Button>}
                  {c.state === "ended" && c.recording_url && <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => join(c)}><Video size={14} /> Recording</Button>}
                  {c.can_edit && <Button size="sm" variant="secondary" onClick={async () => setAtt({ c, rows: await A(`/classes/${c.id}/attendance`) })}>Attendance</Button>}
                  {c.can_edit && c.state === "ended" && (
                    <Button size="sm" variant="ghost" onClick={() => { const u = window.prompt("Recording link (https)", c.recording_url || ""); if (u !== null) a.run(() => A(`/classes/${c.id}`, { method: "PATCH", body: { recording_url: u || null } }), { onDone: () => list.reload(true), ok: "Recording saved" }); }}>Attach recording</Button>
                  )}
                  {c.can_edit && c.state === "upcoming" && (
                    <Button size="sm" variant="ghost" onClick={() => { if (window.confirm("Cancel this class?")) a.run(() => A(`/classes/${c.id}`, { method: "PATCH", body: { cancelled: true } }), { onDone: () => list.reload(true) }); }}>Cancel</Button>
                  )}
                </div>
              </div>
              {att?.c.id === c.id && (
                <div className="mt-3">
                  <Table head={["Name", "Roll no", "How", "When"]} rows={att.rows.map((r) => [r.name || "—", r.roll_no || "—", r.kind, fmtDate(r.joined_at)])} empty="No one has joined yet" />
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function ClassForm({ onDone }) {
  const [f, setF] = useState({ title: "", subject: "", audience: "", year_no: "", starts_at: "", minutes: 60, built_in_room: true, meeting_url: "", teacher_name: "" });
  const a = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const save = () => a.run(() => A("/classes", {
    method: "POST",
    body: {
      ...f, starts_at: fromLocalInput(f.starts_at), year_no: f.year_no ? Number(f.year_no) : null, minutes: Number(f.minutes),
      subject: f.subject || null, audience: f.audience || null, meeting_url: f.built_in_room ? null : f.meeting_url || null, teacher_name: f.teacher_name || null,
    },
  }), { onDone });
  return (
    <Card className="p-5 space-y-3">
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Title"><Input value={f.title} onChange={set("title")} /></Field>
        <Field label="Starts"><Input type="datetime-local" value={f.starts_at} onChange={set("starts_at")} /></Field>
        <Field label="Minutes"><Input type="number" min={10} max={300} value={f.minutes} onChange={set("minutes")} /></Field>
        <Field label="Your name as shown"><Input value={f.teacher_name} onChange={set("teacher_name")} placeholder="Dr. Rao" /></Field>
        <Field label="Audience"><Input value={f.audience} onChange={set("audience")} placeholder="CSE 3rd year A" /></Field>
        <Field label="Year (optional)">
          <Select value={f.year_no} onChange={set("year_no")}><option value="">All years</option>{[1, 2, 3, 4].map((y) => <option key={y} value={y}>Year {y}</option>)}</Select>
        </Field>
      </div>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.built_in_room} onChange={set("built_in_room")} /> Use the built-in video room</label>
      {!f.built_in_room && <Field label="Meeting link (Google Meet, Zoom, Teams; https)"><Input value={f.meeting_url} onChange={set("meeting_url")} placeholder="https://" /></Field>}
      <div className="flex gap-2">
        <Button disabled={a.busy || f.title.trim().length < 3 || !f.starts_at} onClick={save}>Schedule</Button>
        <Button variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

function Room({ r, onClose }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-xl font-bold text-ink-900">{r.title}</h2>
        <div className="flex gap-2">
          <a href={r.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm text-brand-600">Open in a new tab <ExternalLink size={12} /></a>
          <Button size="sm" variant="secondary" onClick={onClose}>Leave</Button>
        </div>
      </div>
      <iframe title="Live class" src={r.url} allow="camera; microphone; fullscreen; display-capture; autoplay" className="h-[70vh] w-full rounded-xl border border-slate-200 bg-black" />
    </div>
  );
}

// ---------------------------------------------------------------- calendar
const KIND_TONE = { exam: "rose", holiday: "teal", assignment: "amber", class: "brand", program: "brand", event: "brand", personal: "slate", other: "slate" };

function Calendar({ student }) {
  const cal = useLoad(() => A("/calendar"), []);
  const asg = useLoad(() => (student ? api.myAssignments().catch(() => []) : Promise.resolve([])), [student]);
  const [form, setForm] = useState(false);
  const a = useAction();
  if (cal.loading) return <Loading />;
  if (cal.err) return <ErrorBox err={cal.err} />;
  const x = cal.data;
  const asgItems = (asg.data || []).filter((y) => y.due_at && (!y.my_submission || y.my_submission.status === "returned")).map((y) => ({
    id: `asg-${y.id}`, source: "assignment", kind: "assignment", title: `Due: ${y.title}`, starts_on: y.due_at.slice(0, 10), at_time: new Date(y.due_at).toTimeString().slice(0, 5), can_delete: false,
  }));
  const items = [...x.items, ...asgItems.filter((y) => y.starts_on >= x.from && y.starts_on <= x.to)].sort((p, q) => (p.starts_on + (p.at_time || "")).localeCompare(q.starts_on + (q.at_time || "")));
  const today = new Date().toISOString().slice(0, 10);
  const soon = new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10);
  const reminders = items.filter((y) => (y.starts_on >= today && y.starts_on <= soon) || (y.ends_on && y.starts_on <= today && today <= y.ends_on));
  const byMonth = items.reduce((m, y) => { const k = y.starts_on.slice(0, 7); (m[k] = m[k] || []).push(y); return m; }, {});
  return (
    <div className="space-y-4">
      {reminders.length > 0 && (
        <Card className="p-4 border-amber-300 bg-amber-50/50">
          <p className="font-semibold text-ink-900 flex items-center gap-2"><AlertTriangle size={16} className="text-amber-600" /> Next three days</p>
          <ul className="mt-2 space-y-1 text-sm">{reminders.map((y) => <li key={y.id}><b>{fmtDate(y.starts_on, false)}{y.at_time ? ` ${y.at_time}` : ""}</b> · {y.title}</li>)}</ul>
        </Card>
      )}
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => setForm(!form)}><Plus size={14} /> Add {x.can_add_college ? "an entry" : "a reminder"}</Button>
        <Button variant="secondary" onClick={() => downloadFile("/lms/v1/academics/calendar.ics", "lare-calendar.ics").catch((e) => a.setMsg({ ok: false, text: e.message }))}><Download size={14} /> Add to phone calendar (.ics)</Button>
      </div>
      {form && <CalForm canCollege={x.can_add_college} onDone={() => { setForm(false); cal.reload(true); }} />}
      <Note msg={a.msg} />
      {Object.keys(byMonth).length === 0 ? <Card className="p-6 text-slate-600">Nothing on the calendar.</Card> : Object.entries(byMonth).map(([m, ys]) => (
        <Card key={m} className="p-5">
          <h3 className="font-semibold text-ink-900 mb-2 flex items-center gap-2"><CalendarDays size={16} /> {new Date(`${m}-01T00:00:00`).toLocaleDateString(undefined, { month: "long", year: "numeric" })}</h3>
          <ul className="divide-y divide-slate-100">
            {ys.map((y) => (
              <li key={y.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                <span className="flex items-center gap-3">
                  <span className="w-28 shrink-0 text-slate-500">{fmtDate(y.starts_on, false)}{y.ends_on && y.ends_on !== y.starts_on ? ` – ${fmtDate(y.ends_on, false)}` : ""}</span>
                  <Badge tone={KIND_TONE[y.kind] || "slate"}>{y.kind}</Badge>
                  <span className="text-ink-900">{y.title}{y.at_time ? <span className="text-slate-500"> · {y.at_time}</span> : null}</span>
                </span>
                {y.can_delete && <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => a.run(() => A(`/calendar/${y.id}`, { method: "DELETE" }), { onDone: () => cal.reload(true) })}><Trash2 size={13} /></Button>}
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}

function CalForm({ canCollege, onDone }) {
  const [f, setF] = useState({ kind: canCollege ? "exam" : "personal", title: "", starts_on: "", ends_on: "", at_time: "", year_no: "", personal: !canCollege });
  const a = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  return (
    <Card className="p-5 space-y-3">
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Title"><Input value={f.title} onChange={set("title")} /></Field>
        <Field label="Type">
          <Select value={f.kind} onChange={set("kind")}>
            {(canCollege ? ["exam", "holiday", "assignment", "program", "event", "class", "other"] : ["personal", "exam", "assignment"]).map((k) => <option key={k} value={k}>{k}</option>)}
          </Select>
        </Field>
        <Field label="Time (optional)"><Input type="time" value={f.at_time} onChange={set("at_time")} /></Field>
        <Field label="From"><Input type="date" value={f.starts_on} onChange={set("starts_on")} /></Field>
        <Field label="To (optional)"><Input type="date" value={f.ends_on} onChange={set("ends_on")} /></Field>
        {canCollege && (
          <Field label="Year (optional)"><Select value={f.year_no} onChange={set("year_no")}><option value="">All years</option>{[1, 2, 3, 4].map((y) => <option key={y} value={y}>Year {y}</option>)}</Select></Field>
        )}
      </div>
      {canCollege && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.personal} onChange={set("personal")} /> Only for me (not the whole college)</label>}
      <div className="flex gap-2">
        <Button disabled={a.busy || f.title.trim().length < 2 || !f.starts_on} onClick={() => a.run(() => A("/calendar", {
          method: "POST", body: { ...f, ends_on: f.ends_on || null, at_time: f.at_time || null, year_no: f.year_no ? Number(f.year_no) : null },
        }), { onDone })}>Save</Button>
        <Button variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

// ---------------------------------------------------------------- alerts
function MyAlerts() {
  const al = useLoad(() => A("/alerts/me"), []);
  if (al.loading) return <Loading />;
  if (al.err) return <ErrorBox err={al.err} />;
  if (al.data.length === 0) return <Card className="p-6 text-slate-600">No alerts. Keep taking the core-subject quizzes to stay on track.</Card>;
  return (
    <div className="space-y-2">
      {al.data.map((x) => (
        <Card key={x.id} className="p-4 flex items-start gap-3">
          <AlertTriangle size={18} className={x.resolved ? "text-slate-300" : x.level === "high" ? "text-rose-600" : "text-amber-600"} />
          <div>
            <p className="font-semibold text-ink-900">{x.topic_title ? `${x.topic_title} · ` : ""}{x.subject_title} {x.resolved && <Badge tone="teal">Cleared</Badge>}</p>
            <p className="text-sm text-slate-600">{x.message}</p>
            <p className="text-xs text-slate-400">{fmtDate(x.created_at)}</p>
          </div>
        </Card>
      ))}
    </div>
  );
}

function MentorAlerts() {
  const [all, setAll] = useState(false);
  const al = useLoad(() => A(`/alerts${all ? "?all=1" : ""}`), [all]);
  const a = useAction();
  if (al.loading) return <Loading />;
  if (al.err) return <ErrorBox err={al.err} />;
  const students = new Set(al.data.map((x) => x.student?.user_id)).size;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <StatTile icon={AlertTriangle} label="Open alerts" value={al.data.filter((x) => !x.resolved).length} tone="amber" />
        <StatTile icon={BookOpen} label="Students" value={students} />
        <StatTile icon={AlertTriangle} label="Subject-level (high)" value={al.data.filter((x) => x.level === "high" && !x.resolved).length} tone="rose" />
      </div>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> Show cleared alerts too</label>
      <Note msg={a.msg} />
      <Table
        head={["Student", "Subject", "Issue", "Raised", ""]}
        rows={al.data.map((x) => [
          <span key="s"><b>{x.student?.name || "—"}</b><br /><span className="text-xs text-slate-500">{x.student?.roll_no}{x.student?.year_no ? ` · year ${x.student.year_no}` : ""}</span></span>,
          <span key="t">{x.subject_title}{x.topic_title ? <><br /><span className="text-xs text-slate-500">{x.topic_title}</span></> : null}</span>,
          <span key="m" className="text-sm">{x.level === "high" && <Badge tone="rose">high</Badge>} {x.message}</span>,
          fmtDate(x.created_at, false),
          <span key="a" className="flex flex-wrap gap-1">
            {x.parent_share_url && <a href={x.parent_share_url} target="_blank" rel="noopener noreferrer"><Button size="sm" variant="secondary"><Share2 size={13} /> Parent</Button></a>}
            {!x.resolved && <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => a.run(() => A(`/alerts/${x.id}`, { method: "PATCH", body: { resolved: true } }), { onDone: () => al.reload(true) })}>Clear</Button>}
          </span>,
        ])}
        empty="No alerts for your students"
      />
      <p className="text-xs text-slate-500">"Parent" opens WhatsApp with a plain-language note you can send to the parent. Alerts clear on their own when the student scores 70% or more.</p>
    </div>
  );
}
