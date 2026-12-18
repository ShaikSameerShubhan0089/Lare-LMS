import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, BookOpen, CheckCircle2, Circle, CircleDot, ScrollText, Star } from "lucide-react";
import { Card, Badge, Button } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../lib/api.js";

function Bar({ pct, tone = "bg-teal-500" }) {
  return (
    <div className="h-2 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
      <div className={`h-full rounded-full ${tone}`} style={{ width: `${Math.min(100, pct || 0)}%` }} />
    </div>
  );
}

export default function ExamPrep() {
  const [all, setAll] = useState(false);
  const [openId, setOpenId] = useState(null);
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.syllabi(all), [all, tick]);

  if (openId) return <SubjectPrep id={openId} onBack={() => { setOpenId(null); setTick((t) => t + 1); }} />;
  if (loaded.loading) return <Loading />;
  const rows = loaded.data?.syllabi || [];

  return (
    <div>
      <PageHeader title="Exam Prep" subtitle="Your university syllabus, unit by unit: what has been taught, the lessons for it, and the questions to prepare" />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      <div className="flex gap-2 mb-4">
        <Button size="sm" variant={all ? "secondary" : "primary"} onClick={() => setAll(false)}>This year</Button>
        <Button size="sm" variant={all ? "primary" : "secondary"} onClick={() => setAll(true)}>All semesters</Button>
      </div>
      {rows.length === 0 ? (
        <EmptyState title="No syllabus yet" hint="Your faculty adds each subject's syllabus here." />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {rows.map((x) => (
            <button key={x.id} className="text-left" onClick={() => setOpenId(x.id)}>
              <Card className="p-5 h-full hover:border-brand-300 hover:shadow-lift transition">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge tone="slate">Sem {x.semester}</Badge>
                  {x.subject_code && <Badge tone="brand">{x.subject_code}</Badge>}
                  <span className="text-xs text-slate-500">{x.university}{x.regulation ? ` ${x.regulation}` : ""}</span>
                </div>
                <h3 className="mt-2 font-display font-semibold text-ink-900 break-words">{x.subject_name}</h3>
                <div className="mt-4 space-y-2 text-sm">
                  <div className="flex justify-between text-slate-500"><span>Taught</span><span>{x.units_covered}/{x.units_total} units</span></div>
                  <Bar pct={x.coverage_pct} tone="bg-brand-500" />
                  <div className="flex justify-between text-slate-500 pt-1"><span>Exam ready</span><span>{x.confident}/{x.questions} questions</span></div>
                  <Bar pct={x.ready_pct} />
                </div>
              </Card>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

const MARKS = [
  { status: "practised", label: "Practised", icon: CircleDot, on: "bg-amber-500/15 text-amber-700 ring-amber-500/30" },
  { status: "confident", label: "Confident", icon: CheckCircle2, on: "bg-teal-500/15 text-teal-700 ring-teal-500/30" },
];

function SubjectPrep({ id, onBack }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.syllabus(id), [id, tick]);
  const [kind, setKind] = useState("all");
  const [local, setLocal] = useState({});
  const [err, setErr] = useState(null);

  if (loaded.loading && !loaded.data) return <Loading />;
  if (loaded.error) {
    return (
      <div>
        <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All subjects</Button>
        <p className="mt-4 text-sm text-rose-600">{loaded.error.message}</p>
      </div>
    );
  }
  const d = loaded.data;
  const statusOf = (q) => (q.id in local ? local[q.id] : q.my_status);

  async function setMark(q, status) {
    const next = statusOf(q) === status ? "none" : status;
    setErr(null);
    setLocal((m) => ({ ...m, [q.id]: next === "none" ? null : next }));
    try {
      await api.markExamQuestion(q.id, next);
      setTick((t) => t + 1);
    } catch (e) {
      setErr(e.message);
      setLocal((m) => { const c = { ...m }; delete c[q.id]; return c; });
    }
  }

  const qs = d.questions.filter((q) => kind === "all" || q.kind === kind);
  const groups = [...d.units.map((u) => ({ key: u.id, unit: u })), { key: null, unit: null }]
    .map((g) => ({ ...g, qs: qs.filter((q) => (q.unit_id || null) === g.key) }));

  return (
    <div className="max-w-4xl">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All subjects</Button>
      <Card className="p-6 mt-3">
        <div className="flex items-center gap-2 flex-wrap">
          <Badge tone="slate">Sem {d.semester}</Badge>
          {d.subject_code && <Badge tone="brand">{d.subject_code}</Badge>}
          <span className="text-xs text-slate-500">{d.university}{d.regulation ? ` ${d.regulation}` : ""}{d.program ? ` · ${d.program}` : ""}</span>
        </div>
        <h1 className="mt-2 font-display text-xl font-semibold text-ink-900 break-words">{d.subject_name}</h1>
        <div className="grid sm:grid-cols-2 gap-4 mt-4 text-sm">
          <div className="space-y-1.5">
            <div className="flex justify-between text-slate-500"><span>Taught in class</span><span>{d.coverage_pct}%</span></div>
            <Bar pct={d.coverage_pct} tone="bg-brand-500" />
          </div>
          <div className="space-y-1.5">
            <div className="flex justify-between text-slate-500"><span>Questions you are confident on</span><span>{d.prep.confident}/{d.prep.total}</span></div>
            <Bar pct={d.prep.ready_pct} />
          </div>
        </div>
      </Card>

      <div className="flex gap-2 mt-5 mb-3 flex-wrap">
        {[["all", "All questions"], ["important", "Important"], ["previous", "Previous papers"]].map(([k, l]) => (
          <Button key={k} size="sm" variant={kind === k ? "primary" : "secondary"} onClick={() => setKind(k)}>{l}</Button>
        ))}
      </div>
      {err && <p className="mb-3 text-sm text-rose-600">{err}</p>}

      <div className="space-y-4">
        {groups.filter((g) => g.unit || g.qs.length).map(({ key, unit, qs: list }) => (
          <Card key={key || "none"} className="p-5">
            {unit ? (
              <>
                <div className="flex items-start gap-3 flex-wrap">
                  <h2 className="font-semibold text-ink-900 flex-1 min-w-0 break-words">Unit {unit.unit_no}: {unit.title}</h2>
                  <Badge tone={unit.covered ? "teal" : "slate"}>{unit.covered ? "Taught" : "Not yet taught"}</Badge>
                  {unit.questions > 0 && <Badge tone="amber">{unit.ready}/{unit.questions} ready</Badge>}
                </div>
                {unit.topics.length > 0 && <p className="mt-2 text-sm text-slate-500 break-words">{unit.topics.join(" · ")}</p>}
                {unit.lessons.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {unit.lessons.map((l) => (
                      <Link key={l.id} to={`/lms/lesson/${l.id}`}
                        className="inline-flex items-center gap-1.5 text-sm text-brand-600 bg-brand-500/10 rounded-full px-3 py-1 hover:bg-brand-500/15">
                        <BookOpen size={14} /> {l.title}
                      </Link>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <h2 className="font-semibold text-ink-900">Other questions</h2>
            )}
            {list.length > 0 && (
              <ul className="mt-4 divide-y divide-slate-100 dark:divide-white/5">
                {list.map((q) => (
                  <li key={q.id} className="py-3">
                    <div className="flex items-start gap-2">
                      {q.kind === "previous" ? <ScrollText size={16} className="text-slate-400 mt-0.5 shrink-0" /> : <Star size={16} className="text-amber-500 mt-0.5 shrink-0" />}
                      <p className="text-sm text-ink-900 flex-1 min-w-0 whitespace-pre-wrap break-words">{q.question}</p>
                    </div>
                    <div className="mt-2 ml-6 flex items-center gap-2 flex-wrap">
                      {q.marks != null && <span className="text-xs text-slate-500">{q.marks} marks</span>}
                      {q.exam_session && <span className="text-xs text-slate-500">· {q.exam_session}</span>}
                      <span className="flex-1" />
                      {MARKS.map((m) => {
                        const on = statusOf(q) === m.status;
                        const Icon = on ? m.icon : Circle;
                        return (
                          <button key={m.status} onClick={() => setMark(q, m.status)} aria-pressed={on}
                            className={`inline-flex items-center gap-1 text-xs rounded-full px-2.5 py-1 ring-1 ring-inset transition ${on ? m.on : "ring-slate-200 text-slate-500 hover:ring-slate-300"}`}>
                            <Icon size={13} /> {m.label}
                          </button>
                        );
                      })}
                    </div>
                    {q.answer_hint && (
                      <details className="mt-2 ml-6 text-sm">
                        <summary className="cursor-pointer text-brand-600">Answer pointers</summary>
                        <p className="mt-1 text-slate-600 whitespace-pre-wrap break-words">{q.answer_hint}</p>
                      </details>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
