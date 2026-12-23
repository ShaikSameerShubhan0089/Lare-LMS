// Aptitude practice: speed trainer, company-pattern mocks, weekly test with
// leaderboards, error log, concept notes and writing practice.
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Clock, Gauge, PenLine, RotateCcw, Timer, Trophy, XCircle, Zap } from "lucide-react";
import { Badge, Button, Card, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { ErrorBox, Note, Select, Table, Tabs, TextArea, useAction, useLoad } from "./wem/kit.jsx";

const SECTION = { quant: "Quantitative", logical: "Logical", verbal: "Verbal" };
const fmtTime = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const post = (path, body = {}) => api.apx(path, { method: "POST", body });

// ---------------------------------------------------------------- test runner
export function TestRunner({ test, onDone, title }) {
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState({});
  const [left, setLeft] = useState(test.seconds_left);
  const spent = useRef({});
  const shownAt = useRef(Date.now());
  const sent = useRef(false);
  const a = useAction();
  const q = test.questions[i];

  const bank = () => {
    const id = test.questions[i]?.id;
    if (id) spent.current[id] = (spent.current[id] || 0) + (Date.now() - shownAt.current);
    shownAt.current = Date.now();
  };
  const go = (n) => { bank(); setI(n); };
  const finish = async () => {
    if (sent.current) return;
    sent.current = true;
    bank();
    const body = {};
    test.questions.forEach((x) => { body[x.id] = { option: answers[x.id] ?? null, ms: Math.round(spent.current[x.id] || 0) }; });
    const r = await a.run(() => post(`/tests/${test.id}/submit`, { answers: body }));
    if (r) onDone(r); else sent.current = false;
  };
  const finishRef = useRef(finish);
  finishRef.current = finish;

  useEffect(() => {
    const end = Date.now() + test.seconds_left * 1000;
    const t = setInterval(() => {
      const s = Math.max(0, Math.round((end - Date.now()) / 1000));
      setLeft(s);
      if (s === 0) { clearInterval(t); finishRef.current(); }
    }, 1000);
    return () => clearInterval(t);
  }, [test.id, test.seconds_left]);

  const answered = Object.keys(answers).length;
  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="font-display font-semibold text-ink-900">{title}</div>
        <div className="flex items-center gap-3 text-sm">
          <span className="text-slate-500">{answered}/{test.questions.length} answered</span>
          <Badge tone={left < 60 ? "rose" : "brand"}><Clock size={12} className="inline" /> {fmtTime(left)}</Badge>
        </div>
      </div>
      <div className="mb-4 flex flex-wrap gap-1.5" aria-label="Questions">
        {test.questions.map((x, n) => (
          <button key={x.id} type="button" onClick={() => go(n)} aria-label={`Question ${n + 1}`}
            className={`h-8 w-8 rounded-lg text-xs font-medium ${n === i ? "bg-brand-600 text-white" : answers[x.id] ? "bg-teal-500/15 text-teal-700" : "bg-slate-100 text-slate-600"}`}>{n + 1}</button>
        ))}
      </div>
      <div className="mb-1 text-xs text-slate-500">{SECTION[q.section] || q.section}{q.target_s ? ` · aim for ${q.target_s}s` : ""}</div>
      <p className="mb-4 whitespace-pre-wrap text-ink-900">{q.prompt}</p>
      <div className="grid gap-2">
        {q.options.map((o) => (
          <button key={o.id} type="button" onClick={() => setAnswers({ ...answers, [q.id]: o.id })}
            className={`rounded-xl border px-4 py-2.5 text-left text-sm transition ${answers[q.id] === o.id ? "border-brand-500 bg-brand-500/10" : "border-slate-200 hover:border-brand-300"}`}>
            <span className="mr-2 font-mono text-xs uppercase text-slate-400">{o.id}</span>{o.text}
          </button>
        ))}
      </div>
      <Note msg={a.msg} />
      <div className="mt-4 flex flex-wrap justify-between gap-2">
        <Button variant="secondary" size="sm" disabled={i === 0} onClick={() => go(i - 1)}>Previous</Button>
        <div className="flex gap-2">
          {i < test.questions.length - 1 && <Button size="sm" variant="secondary" onClick={() => go(i + 1)}>Next</Button>}
          <Button size="sm" disabled={a.busy} onClick={() => { if (answered === test.questions.length || window.confirm(`${test.questions.length - answered} questions are unanswered. Submit anyway?`)) finish(); }}>Submit</Button>
        </div>
      </div>
    </Card>
  );
}

export function Result({ r, onBack }) {
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <StatTile icon={CheckCircle2} label="Score" value={`${r.score_pct}%`} sub={`${r.correct} of ${r.total} correct${r.cutoff ? ` · cut-off ${r.cutoff}%` : ""}`} tone={r.cleared === false ? "amber" : "teal"} />
        <StatTile icon={Timer} label="Seconds per question" value={r.avg_seconds ?? "—"} sub={`${r.fast_and_right} right within the target time`} />
        <StatTile icon={Clock} label="Time taken" value={fmtTime(r.seconds || 0)} sub={Object.entries(r.sections).map(([k, v]) => `${SECTION[k] || k} ${v.pct}%`).join(" · ")} tone="amber" />
      </div>
      {r.cleared !== undefined && <Note msg={{ ok: r.cleared, text: r.cleared ? "You cleared this pattern's cut-off." : "Below the cut-off. Wrong answers are in your error log for practice." }} />}
      <div className="space-y-2">
        {r.questions.map((q, n) => (
          <Card key={q.id} className="p-4">
            <div className="flex items-start gap-2">
              {q.correct ? <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-teal-600" /> : <XCircle size={18} className="mt-0.5 shrink-0 text-rose-600" />}
              <div className="min-w-0 flex-1">
                <p className="text-sm text-ink-900"><b>{n + 1}.</b> {q.prompt}</p>
                <p className="mt-1 text-xs text-slate-600">
                  Answer: {q.options.find((o) => o.id === q.answer)?.text}
                  {!q.correct && ` · yours: ${q.options.find((o) => o.id === q.my_option)?.text || "skipped"}`}
                  {q.seconds !== null && ` · ${q.seconds}s${q.target_s ? ` of ${q.target_s}s` : ""}`}
                </p>
                {q.explain && <p className="mt-1 text-xs text-slate-500">{q.explain}</p>}
              </div>
            </div>
          </Card>
        ))}
      </div>
      <Button variant="secondary" onClick={onBack}>Back</Button>
    </div>
  );
}

function useRun() {
  const [test, setTest] = useState(null);
  const [result, setResult] = useState(null);
  const a = useAction();
  const start = (fn) => a.run(fn, { onDone: (t) => { setResult(null); setTest(t); } });
  const reset = () => { setTest(null); setResult(null); };
  return { test, result, setResult: (r) => { setTest(null); setResult(r); }, start, reset, a };
}

// ---------------------------------------------------------------- tabs
function Speed({ cat }) {
  const run = useRun();
  const [topic, setTopic] = useState("percentages");
  const [count, setCount] = useState(10);
  const [diff, setDiff] = useState("medium");
  if (run.test) return <TestRunner test={run.test} title="Speed trainer" onDone={run.setResult} />;
  if (run.result) return <Result r={run.result} onBack={run.reset} />;
  return (
    <Card className="p-5 space-y-4">
      <p className="text-sm text-slate-600">A timed set from one topic. Each question shows a target time; the result shows how many seconds you took on each.</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Topic">
          <Select value={topic} onChange={(e) => setTopic(e.target.value)}>
            {cat.sections.map((s) => <optgroup key={s.key} label={s.label}>{s.topics.map((t) => <option key={t.key} value={t.key}>{t.name}</option>)}</optgroup>)}
          </Select>
        </Field>
        <Field label="Questions"><Select value={count} onChange={(e) => setCount(Number(e.target.value))}>{[5, 10, 15, 20].map((n) => <option key={n} value={n}>{n}</option>)}</Select></Field>
        <Field label="Difficulty"><Select value={diff} onChange={(e) => setDiff(e.target.value)}>{["easy", "medium", "hard"].map((d) => <option key={d} value={d}>{d}</option>)}</Select></Field>
      </div>
      <Note msg={run.a.msg} />
      <Button disabled={run.a.busy} onClick={() => run.start(() => post("/speed", { topic, count, difficulty: diff }))}><Zap size={16} /> Start</Button>
    </Card>
  );
}

function Mocks() {
  const run = useRun();
  const cr = useLoad(() => api.apx("/companies"), []);
  if (run.test) return <TestRunner test={run.test} title="Company-pattern mock" onDone={(r) => { run.setResult(r); cr.reload(); }} />;
  if (run.result) return <Result r={run.result} onBack={run.reset} />;
  if (cr.loading) return <Loading />;
  if (cr.err) return <ErrorBox err={cr.err} />;
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">Section counts, time and cut-offs follow publicly reported campus test patterns. Check the company pack for the latest details.</p>
      <Note msg={run.a.msg} />
      <div className="grid gap-3 md:grid-cols-2">
        {cr.data.map((p) => (
          <Card key={p.pattern} className="p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-medium text-ink-900">{p.name}</div>
                <div className="text-xs text-slate-500">{p.questions} questions · {p.minutes} min · cut-off {p.cutoff}%</div>
                <div className="text-xs text-slate-500">{Object.entries(p.sections).map(([k, v]) => `${SECTION[k]} ${v}`).join(" · ")}</div>
              </div>
              {p.best === null ? <Badge tone="slate">Not taken</Badge> : <Badge tone={p.cleared ? "teal" : "amber"}>Best {p.best}%</Badge>}
            </div>
            {p.best !== null && !p.cleared && <p className="mt-2 text-xs text-amber-700">{p.gap} points below the cut-off · weakest: {SECTION[p.weakest_section]}</p>}
            <Button className="mt-3" size="sm" disabled={run.a.busy} onClick={() => run.start(() => post(`/mocks/${p.pattern}`))}>{p.best === null ? "Take mock" : "Try again"}</Button>
          </Card>
        ))}
      </div>
    </div>
  );
}

function Weekly({ cat }) {
  const run = useRun();
  const [scope, setScope] = useState("national");
  const lb = useLoad(() => api.apx(`/leaderboard?scope=${scope}`), [scope]);
  if (run.test) return <TestRunner test={run.test} title={`Weekly test ${cat.weekly.week}`} onDone={(r) => { run.setResult(r); lb.reload(); }} />;
  if (run.result) return <Result r={run.result} onBack={run.reset} />;
  const d = lb.data;
  return (
    <div className="space-y-4">
      <Card className="p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="font-display font-semibold text-ink-900">This week: {cat.weekly.week}</div>
          <p className="text-sm text-slate-500">{cat.weekly.count} questions in {cat.weekly.minutes} minutes. Everyone gets the same questions; you get one attempt. Ranked by score, then time.</p>
        </div>
        {d?.me ? <Badge tone="teal">You are #{d.me.rank} of {d.participants}</Badge> : (
          <Button disabled={run.a.busy} onClick={() => run.start(() => post("/weekly"))}><Trophy size={16} /> Take this week&apos;s test</Button>
        )}
      </Card>
      <Note msg={run.a.msg} />
      <Tabs tabs={[["national", "National"], ["college", "My college"]]} value={scope} onChange={setScope} />
      {lb.loading ? <Loading /> : lb.err ? <ErrorBox err={lb.err} /> : (
        <Table empty="No one has taken this week's test yet." head={["Rank", "Student", "Score", "Time"]}
          rows={d.rows.map((r) => [r.rank, r.me ? <b key="n">{r.name} (you)</b> : r.name, `${r.score_pct}%`, fmtTime(r.seconds || 0)])} />
      )}
    </div>
  );
}

function Errors() {
  const run = useRun();
  const el = useLoad(() => api.apx("/errors"), []);
  if (run.test) return <TestRunner test={run.test} title="Error log retry" onDone={(r) => { run.setResult(r); el.reload(); }} />;
  if (run.result) return <Result r={run.result} onBack={run.reset} />;
  if (el.loading) return <Loading />;
  if (el.err) return <ErrorBox err={el.err} />;
  const d = el.data;
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <StatTile icon={RotateCcw} label="Still to solve" value={d.open} sub="Wrong answers come back until you get them right" tone="amber" />
        <StatTile icon={CheckCircle2} label="Solved" value={d.solved} tone="teal" />
      </div>
      <Note msg={run.a.msg} />
      {d.open > 0 && <Button disabled={run.a.busy} onClick={() => run.start(() => post("/errors/retry"))}><RotateCcw size={16} /> Retry up to 10</Button>}
      {d.by_topic.length > 0 && (
        <Table head={["Topic", "Open", ""]} rows={d.by_topic.map((t) => [t.name, t.open,
          <Button key="r" size="sm" variant="secondary" disabled={run.a.busy} onClick={() => run.start(() => post("/errors/retry", { topic: t.topic }))}>Retry topic</Button>])} />
      )}
      {!d.open && <Card className="p-6 text-slate-600">Your error log is clear. Questions you get wrong in any practice test appear here.</Card>}
    </div>
  );
}

function Concepts({ cat, staff }) {
  const [key, setKey] = useState(cat.sections[0].topics[0].key);
  const c = useLoad(() => api.apx(`/topics/${key}`), [key]);
  const [v, setV] = useState({ title: "", url: "" });
  const a = useAction();
  return (
    <div className="grid gap-4 lg:grid-cols-[16rem_1fr]">
      <Card className="max-h-[32rem] overflow-y-auto p-2">
        {cat.sections.map((s) => (
          <div key={s.key} className="mb-2">
            <div className="px-2 py-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{s.label}</div>
            {s.topics.map((t) => (
              <button key={t.key} type="button" onClick={() => setKey(t.key)}
                className={`block w-full rounded-lg px-2 py-1.5 text-left text-sm ${key === t.key ? "bg-brand-500/10 text-brand-700" : "hover:bg-slate-50"}`}>{t.name}</button>
            ))}
          </div>
        ))}
      </Card>
      <div>
        {c.loading ? <Loading /> : c.err ? <ErrorBox err={c.err} /> : (
          <Card className="p-5 space-y-4">
            <h2 className="font-display text-lg font-semibold text-ink-900">{c.data.name}</h2>
            {c.data.summary ? <p className="text-sm text-slate-700">{c.data.summary}</p> : <p className="text-sm text-slate-500">Practise this topic in the ladder and the speed trainer; concept notes for it are coming.</p>}
            {c.data.shortcuts.length > 0 && (
              <div><div className="mb-1 text-sm font-medium">Shortcuts</div><ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{c.data.shortcuts.map((s) => <li key={s}>{s}</li>)}</ul></div>
            )}
            {c.data.example && (
              <details className="rounded-xl bg-slate-50 p-3 text-sm">
                <summary className="cursor-pointer font-medium">Worked example</summary>
                <p className="mt-2">{c.data.example.question}</p>
                <p className="mt-1 text-slate-600">Answer: {c.data.example.options.find((o) => o.id === c.data.example.answer)?.text}. {c.data.example.explain}</p>
              </details>
            )}
            <div>
              <div className="mb-1 text-sm font-medium">Videos</div>
              {c.data.videos.map((x) => (
                <div key={x.id} className="flex items-center justify-between gap-2 text-sm">
                  <a href={x.url} target="_blank" rel="noreferrer noopener" className="text-brand-600 underline">{x.title}</a>
                  {staff && <Button size="sm" variant="ghost" onClick={() => a.run(() => api.apx(`/videos/${x.id}`, { method: "DELETE" }), { onDone: c.reload })}>Remove</Button>}
                </div>
              ))}
              {!c.data.videos.length && <p className="text-sm text-slate-500">No videos yet.</p>}
              {staff && (
                <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
                  <Input placeholder="Title" value={v.title} onChange={(e) => setV({ ...v, title: e.target.value })} aria-label="Video title" />
                  <Input placeholder="https://…" value={v.url} onChange={(e) => setV({ ...v, url: e.target.value })} aria-label="Video link" />
                  <Button size="sm" disabled={a.busy || !v.title || !v.url} onClick={() => a.run(() => post(`/topics/${key}/videos`, v), { onDone: () => { setV({ title: "", url: "" }); c.reload(); } })}>Add</Button>
                </div>
              )}
              <Note msg={a.msg} />
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}

function Writing({ cat }) {
  const [task, setTask] = useState(cat.writing[0].key);
  const [text, setText] = useState("");
  const [fb, setFb] = useState(null);
  const a = useAction();
  const t = cat.writing.find((x) => x.key === task);
  const words = (text.match(/[A-Za-z']+/g) || []).length;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="p-5 space-y-3">
        <Field label="Task">
          <Select value={task} onChange={(e) => { setTask(e.target.value); setFb(null); }}>
            {cat.writing.map((w) => <option key={w.key} value={w.key}>{w.title}</option>)}
          </Select>
        </Field>
        <p className="text-xs text-slate-500">{t.min_words} to {t.max_words} words. Cover: {t.points.join(", ")}.</p>
        <TextArea rows={12} value={text} onChange={(e) => setText(e.target.value)} placeholder={t.kind === "email" ? "Subject: …\n\nDear …," : "Write your paragraph here"} aria-label="Your writing" />
        <div className="flex items-center justify-between">
          <span className="text-xs text-slate-500">{words} words</span>
          <Button disabled={a.busy || words < 5} onClick={() => a.run(() => post("/writing", { task, text }), { onDone: setFb })}><PenLine size={16} /> Get feedback</Button>
        </div>
        <Note msg={a.msg} />
      </Card>
      <Card className="p-5">
        {!fb ? <p className="text-sm text-slate-500">Feedback appears here: a score, what works, and what to fix.</p> : (
          <div className="space-y-3 text-sm">
            <div className="flex items-center gap-3"><span className="font-display text-3xl font-semibold">{fb.score}</span><span className="text-slate-500">/ 100 · {fb.graded_by === "ai" ? "AI feedback" : "rule-based feedback"}</span></div>
            {fb.good.length > 0 && <div><div className="font-medium text-teal-700">What works</div><ul className="list-disc pl-5">{fb.good.map((g) => <li key={g}>{g}</li>)}</ul></div>}
            {fb.issues.length > 0 && <div><div className="font-medium text-amber-700">To fix</div><ul className="list-disc pl-5">{fb.issues.map((g) => <li key={g}>{g}</li>)}</ul></div>}
            {fb.rewrite && <div><div className="font-medium">A cleaner version</div><p className="whitespace-pre-wrap rounded-xl bg-slate-50 p-3">{fb.rewrite}</p></div>}
          </div>
        )}
      </Card>
    </div>
  );
}

const TABS = [["speed", "Speed trainer"], ["mocks", "Company mocks"], ["weekly", "Weekly test"], ["errors", "Error log"], ["concepts", "Concepts"], ["writing", "Writing"]];

export default function AptitudePractice() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const cat = useLoad(() => api.apx(""), []);
  const student = (user?.roles || []).includes("student");
  const tabs = student ? TABS : [["concepts", "Concepts"], ["weekly", "Leaderboard"]];
  const tab = tabs.some(([k]) => k === params.get("tab")) ? params.get("tab") : tabs[0][0];
  if (cat.loading) return <Loading />;
  if (cat.err) return <ErrorBox err={cat.err} />;
  return (
    <div>
      <PageHeader title="Aptitude practice" subtitle="Timed sets, company-pattern mocks, a weekly ranked test, and an error log that brings back what you got wrong." />
      <Tabs tabs={tabs} value={tab} onChange={(t) => setParams({ tab: t })} />
      {tab === "speed" && <Speed cat={cat.data} />}
      {tab === "mocks" && <Mocks />}
      {tab === "weekly" && (student ? <Weekly cat={cat.data} /> : <StaffBoard />)}
      {tab === "errors" && <Errors />}
      {tab === "concepts" && <Concepts cat={cat.data} staff={!student} />}
      {tab === "writing" && <Writing cat={cat.data} />}
      <p className="mt-8 flex items-center gap-1.5 text-xs text-slate-400"><Gauge size={12} /> Questions are written by trainers or generated with computed answers.</p>
    </div>
  );
}

function StaffBoard() {
  const lb = useLoad(() => api.apx("/leaderboard?scope=college"), []);
  if (lb.loading) return <Loading />;
  if (lb.err) return <ErrorBox err={lb.err} />;
  return (
    <Table empty="No students from your college have taken this week's test yet." head={["Rank", "Student", "Score", "Time"]}
      rows={lb.data.rows.map((r) => [r.rank, r.name, `${r.score_pct}%`, fmtTime(r.seconds || 0)])} />
  );
}
