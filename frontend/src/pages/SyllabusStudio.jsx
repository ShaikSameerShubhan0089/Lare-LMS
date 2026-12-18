import { useEffect, useState } from "react";
import { ArrowLeft, Plus, Trash2, Loader2, CheckCircle2, Circle, BookOpen, X, Search } from "lucide-react";
import { Card, Badge, Button, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

const selectCls = "w-full h-11 px-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";
const areaCls = "w-full px-4 py-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";

// "Stacks and queues: Stack ADT, Queues" -> { title, topics }
function parseUnits(text) {
  return text.split("\n").map((l) => l.trim().replace(/^unit\s*[\dIVX]+\s*[-.:)]?\s*/i, "")).filter(Boolean).slice(0, 20).map((line, i) => {
    const at = line.indexOf(":");
    const title = (at > 0 ? line.slice(0, at) : line).trim() || `Unit ${i + 1}`;
    const topics = at > 0 ? line.slice(at + 1).split(/[,;]/).map((t) => t.trim()).filter(Boolean) : [];
    return { unit_no: i + 1, title: title.slice(0, 255), topics };
  });
}

export default function SyllabusStudio() {
  const [view, setView] = useState({ name: "list" });
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.syllabi(), [tick]);
  const back = () => { setView({ name: "list" }); setTick((t) => t + 1); };

  if (view.name === "new") return <NewSyllabus onDone={(id) => (id ? setView({ name: "edit", id }) : back())} />;
  if (view.name === "edit") return <EditSyllabus id={view.id} onBack={back} />;
  if (loaded.loading) return <Loading />;
  const rows = Array.isArray(loaded.data) ? loaded.data : [];

  return (
    <div>
      <PageHeader title="Syllabus & Exam Prep" subtitle="Map the university syllabus to lessons, track what has been taught, and add important and previous-paper questions"
        right={<Button onClick={() => setView({ name: "new" })}><Plus size={16} /> Add syllabus</Button>} />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      {rows.length === 0 ? (
        <EmptyState title="No syllabus yet" hint="Add a subject's syllabus and its units; students of that semester see it under Exam Prep." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-slate-500">
              <tr className="border-b border-slate-100">
                <th className="px-4 py-3 font-medium">Subject</th>
                <th className="px-4 py-3 font-medium">Sem</th>
                <th className="px-4 py-3 font-medium">University</th>
                <th className="px-4 py-3 font-medium text-right">Taught</th>
                <th className="px-4 py-3 font-medium text-right">Questions</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {rows.map((x) => (
                <tr key={x.id} className="border-b border-slate-50 last:border-0">
                  <td className="px-4 py-3">
                    <span className="font-medium text-ink-900">{x.subject_name}</span>
                    {x.subject_code && <span className="text-slate-500"> · {x.subject_code}</span>}
                    {!x.college_id && <Badge tone="slate" className="ml-2">Shared</Badge>}
                  </td>
                  <td className="px-4 py-3">{x.semester}</td>
                  <td className="px-4 py-3 text-slate-500">{x.university}{x.regulation ? ` ${x.regulation}` : ""}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{x.units_covered}/{x.units_total}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{x.questions}</td>
                  <td className="px-4 py-3 text-right">
                    <Button size="sm" variant="secondary" onClick={() => setView({ name: "edit", id: x.id })}>{x.can_edit ? "Open" : "View"}</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

function NewSyllabus({ onDone }) {
  const { user } = useAuth();
  const [f, setF] = useState({ university: "", regulation: "", program: "", semester: "1", subject_code: "", subject_name: "", credits: "", branch_id: "", units: "" });
  const [branches, setBranches] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  const college = user?.college_ids?.[0];
  useEffect(() => {
    if (college) api.collegeBranches(college).then((b) => setBranches(b || [])).catch(() => {});
  }, [college]);
  const units = parseUnits(f.units);

  async function save() {
    setBusy(true); setErr(null);
    try {
      const d = await api.createSyllabus({
        university: f.university.trim(), regulation: f.regulation.trim() || null, program: f.program.trim() || null,
        semester: Number(f.semester), subject_code: f.subject_code.trim() || null, subject_name: f.subject_name.trim(),
        credits: f.credits ? Number(f.credits) : null, branch_id: f.branch_id || null, units,
      });
      onDone(d.id);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <Button variant="ghost" size="sm" onClick={() => onDone(null)}><ArrowLeft size={16} /> Back</Button>
      <Card className="p-6 mt-3 space-y-4">
        <h1 className="font-display text-xl font-semibold text-ink-900">Add syllabus</h1>
        <div className="grid sm:grid-cols-3 gap-4">
          <Field label="University"><Input value={f.university} onChange={set("university")} placeholder="e.g. JNTUH" maxLength={128} /></Field>
          <Field label="Regulation"><Input value={f.regulation} onChange={set("regulation")} placeholder="e.g. R22" maxLength={32} /></Field>
          <Field label="Programme"><Input value={f.program} onChange={set("program")} placeholder="e.g. B.Tech CSE" maxLength={64} /></Field>
        </div>
        <div className="grid sm:grid-cols-[1fr_2fr] gap-4">
          <Field label="Subject code"><Input value={f.subject_code} onChange={set("subject_code")} maxLength={32} /></Field>
          <Field label="Subject name"><Input value={f.subject_name} onChange={set("subject_name")} maxLength={255} /></Field>
        </div>
        <div className="grid sm:grid-cols-3 gap-4">
          <Field label="Semester">
            <select className={selectCls} value={f.semester} onChange={set("semester")}>
              {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </Field>
          <Field label="Credits"><Input type="number" min={0} step="0.5" value={f.credits} onChange={set("credits")} /></Field>
          {branches.length > 0 && (
            <Field label="Branch">
              <select className={selectCls} value={f.branch_id} onChange={set("branch_id")}>
                <option value="">All branches</option>
                {branches.map((b) => <option key={b.id} value={b.id}>{b.code || b.name}</option>)}
              </select>
            </Field>
          )}
        </div>
        <Field label="Units" hint={`One unit per line, as "Unit title: topic, topic, topic". ${units.length} unit${units.length === 1 ? "" : "s"} found.`}>
          <textarea className={areaCls} rows={7} value={f.units} onChange={set("units")}
            placeholder={"Stacks and queues: Stack ADT, infix to postfix, circular queue\nLinked lists: singly, doubly, circular"} />
        </Field>
        {err && <p className="text-sm text-rose-600">{err}</p>}
        <Button onClick={save} disabled={busy || f.university.trim().length < 2 || f.subject_name.trim().length < 2}>
          {busy && <Loader2 size={16} className="animate-spin" />} Create
        </Button>
      </Card>
    </div>
  );
}

function EditSyllabus({ id, onBack }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.syllabus(id), [id, tick]);
  const [err, setErr] = useState(null);
  const [mapFor, setMapFor] = useState(null);
  const refresh = () => setTick((t) => t + 1);

  if (loaded.loading && !loaded.data) return <Loading />;
  if (loaded.error) {
    return (
      <div>
        <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All syllabi</Button>
        <p className="mt-4 text-sm text-rose-600">{loaded.error.message}</p>
      </div>
    );
  }
  const d = loaded.data;
  const edit = d.can_edit;

  async function act(fn) {
    setErr(null);
    try { await fn(); refresh(); } catch (e) { setErr(e.message); }
  }

  async function remove() {
    if (!confirm(`Delete ${d.subject_name} with all its units and questions?`)) return;
    try { await api.deleteSyllabus(d.id); onBack(); } catch (e) { setErr(e.message); }
  }

  return (
    <div className="max-w-4xl">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All syllabi</Button>
      <Card className="p-6 mt-3">
        <div className="flex items-start gap-3 flex-wrap">
          <div className="flex-1 min-w-0">
            <p className="text-xs text-slate-500">{d.university}{d.regulation ? ` ${d.regulation}` : ""}{d.program ? ` · ${d.program}` : ""} · Semester {d.semester}</p>
            <h1 className="mt-1 font-display text-xl font-semibold text-ink-900 break-words">{d.subject_name}{d.subject_code ? ` (${d.subject_code})` : ""}</h1>
            <p className="text-sm text-slate-500 mt-1">{d.units_covered} of {d.units_total} units taught · {d.questions.length} questions</p>
          </div>
          {edit && <Button size="sm" variant="ghost" onClick={remove}><Trash2 size={14} /> Delete</Button>}
        </div>
      </Card>
      {err && <p className="mt-3 text-sm text-rose-600">{err}</p>}

      <h2 className="mt-6 mb-2 font-semibold text-ink-900">Units</h2>
      <div className="space-y-3">
        {d.units.map((u) => (
          <Card key={u.id} className="p-4">
            <div className="flex items-start gap-3 flex-wrap">
              <button disabled={!edit} onClick={() => act(() => api.patchSyllabusUnit(u.id, { covered: !u.covered }))}
                className="mt-0.5 shrink-0 disabled:cursor-default" aria-label={u.covered ? "Mark as not taught" : "Mark as taught"}>
                {u.covered ? <CheckCircle2 size={20} className="text-teal-600" /> : <Circle size={20} className="text-slate-400" />}
              </button>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-ink-900 break-words">Unit {u.unit_no}: {u.title}</p>
                {u.topics.length > 0 && <p className="text-sm text-slate-500 break-words">{u.topics.join(" · ")}</p>}
                <div className="mt-2 flex flex-wrap gap-2">
                  {u.lessons.map((l) => (
                    <span key={l.id} className="inline-flex items-center gap-1 text-xs bg-brand-500/10 text-brand-600 rounded-full pl-2.5 pr-1.5 py-1">
                      <BookOpen size={12} /> {l.title}
                      {edit && (
                        <button aria-label={`Unmap ${l.title}`} onClick={() => act(() => api.patchSyllabusUnit(u.id, { lesson_ids: u.lesson_ids.filter((x) => x !== l.id) }))}>
                          <X size={12} />
                        </button>
                      )}
                    </span>
                  ))}
                  {edit && (
                    <button className="text-xs text-brand-600 underline" onClick={() => setMapFor(mapFor === u.id ? null : u.id)}>
                      {mapFor === u.id ? "Done" : "Map lessons"}
                    </button>
                  )}
                </div>
                {mapFor === u.id && (
                  <LessonPicker exclude={u.lesson_ids}
                    onPick={(lid) => act(() => api.patchSyllabusUnit(u.id, { lesson_ids: [...u.lesson_ids, lid] }))} />
                )}
              </div>
              {edit && (
                <Button size="sm" variant="ghost" aria-label={`Delete unit ${u.unit_no}`}
                  onClick={() => confirm(`Delete unit ${u.unit_no}? Its questions are kept.`) && act(() => api.deleteSyllabusUnit(u.id))}>
                  <Trash2 size={14} />
                </Button>
              )}
            </div>
          </Card>
        ))}
        {edit && <AddUnit next={Math.max(0, ...d.units.map((u) => u.unit_no)) + 1} onAdd={(body) => act(() => api.addSyllabusUnit(d.id, body))} />}
      </div>

      <h2 className="mt-8 mb-2 font-semibold text-ink-900">Exam questions</h2>
      {edit && <AddQuestions units={d.units} onAdd={(qs) => act(() => api.addExamQuestions(d.id, qs))} />}
      <Card className="mt-3">
        {d.questions.length === 0 ? (
          <p className="p-5 text-sm text-slate-500">No questions yet.</p>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-white/5">
            {d.questions.map((q) => {
              const u = d.units.find((x) => x.id === q.unit_id);
              return (
                <li key={q.id} className="p-4 flex items-start gap-3">
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-ink-900 whitespace-pre-wrap break-words">{q.question}</p>
                    <div className="mt-1 flex gap-2 flex-wrap text-xs text-slate-500">
                      <Badge tone={q.kind === "previous" ? "slate" : "amber"}>{q.kind === "previous" ? "Previous paper" : "Important"}</Badge>
                      {u && <span>Unit {u.unit_no}</span>}
                      {q.marks != null && <span>{q.marks} marks</span>}
                      {q.exam_session && <span>{q.exam_session}</span>}
                    </div>
                  </div>
                  {edit && (
                    <Button size="sm" variant="ghost" aria-label="Delete question" onClick={() => act(() => api.deleteExamQuestion(q.id))}>
                      <Trash2 size={14} />
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}

function LessonPicker({ exclude, onPick }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState([]);
  useEffect(() => {
    const t = setTimeout(() => api.searchLessons(q).then((r) => setRows(r || [])).catch(() => setRows([])), 250);
    return () => clearTimeout(t);
  }, [q]);
  const list = rows.filter((r) => !exclude.includes(r.id));
  return (
    <div className="mt-3 rounded-xl border border-slate-200 p-3">
      <div className="relative">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} className="pl-9 h-10" placeholder="Search lessons by title" />
      </div>
      <ul className="mt-2 max-h-56 overflow-y-auto">
        {list.map((r) => (
          <li key={r.id}>
            <button className="w-full text-left text-sm px-2 py-1.5 rounded-lg hover:bg-slate-50 dark:hover:bg-white/5" onClick={() => onPick(r.id)}>
              {r.title} <span className="text-slate-400">· {r.module}</span>
            </button>
          </li>
        ))}
        {list.length === 0 && <li className="text-sm text-slate-500 px-2 py-1.5">No lessons found.</li>}
      </ul>
    </div>
  );
}

function AddUnit({ next, onAdd }) {
  const [line, setLine] = useState("");
  const parsed = parseUnits(line)[0];
  return (
    <div className="flex gap-2">
      <Input value={line} onChange={(e) => setLine(e.target.value)} placeholder={`Unit ${next} title: topic, topic`} />
      <Button variant="secondary" className="shrink-0 whitespace-nowrap" disabled={!parsed} onClick={async () => { await onAdd({ ...parsed, unit_no: next }); setLine(""); }}>
        <Plus size={16} /> Add unit
      </Button>
    </div>
  );
}

function AddQuestions({ units, onAdd }) {
  const [f, setF] = useState({ text: "", unit_id: "", kind: "important", marks: "", exam_session: "" });
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  const lines = f.text.split("\n").map((l) => l.trim()).filter((l) => l.length >= 3);

  async function add() {
    await onAdd(lines.slice(0, 200).map((question) => ({
      question, unit_id: f.unit_id || null, kind: f.kind,
      marks: f.marks ? Number(f.marks) : null, exam_session: f.kind === "previous" ? f.exam_session || null : null,
    })));
    setF((s) => ({ ...s, text: "" }));
  }

  return (
    <Card className="p-4 space-y-3">
      <Field label="Questions" hint={`One question per line. ${lines.length} question${lines.length === 1 ? "" : "s"} found.`}>
        <textarea className={areaCls} rows={4} value={f.text} onChange={set("text")} placeholder="Explain the stack ADT with an example." />
      </Field>
      <div className="grid sm:grid-cols-4 gap-3">
        <Field label="Unit">
          <select className={selectCls} value={f.unit_id} onChange={set("unit_id")}>
            <option value="">No unit</option>
            {units.map((u) => <option key={u.id} value={u.id}>Unit {u.unit_no}</option>)}
          </select>
        </Field>
        <Field label="Type">
          <select className={selectCls} value={f.kind} onChange={set("kind")}>
            <option value="important">Important</option>
            <option value="previous">Previous paper</option>
          </select>
        </Field>
        <Field label="Marks"><Input type="number" min={0} value={f.marks} onChange={set("marks")} /></Field>
        {f.kind === "previous" && <Field label="Exam"><Input value={f.exam_session} onChange={set("exam_session")} placeholder="Nov 2023" maxLength={32} /></Field>}
      </div>
      <Button size="sm" disabled={lines.length === 0} onClick={add}><Plus size={14} /> Add {lines.length || ""} question{lines.length === 1 ? "" : "s"}</Button>
    </Card>
  );
}
