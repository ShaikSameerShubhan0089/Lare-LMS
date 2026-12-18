import { useEffect, useState } from "react";
import {
  Plus, ArrowLeft, CalendarClock, Trash2, Loader2, Lock, Unlock, Paperclip, Link2, RotateCcw, CheckCircle2,
} from "lucide-react";
import { Card, Badge, Button, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";
import { KIND, fmtDate, openFile } from "../lib/assignments.js";

const selectCls = "w-full h-11 px-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";
const areaCls = "w-full px-4 py-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";

export default function AssignmentStudio() {
  const [view, setView] = useState({ name: "list" });
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.listAssignments(), [tick]);
  const back = () => { setView({ name: "list" }); setTick((t) => t + 1); };

  if (view.name === "new") return <NewAssignment onDone={back} />;
  if (view.name === "subs") return <Submissions assignment={view.a} onBack={back} />;
  if (loaded.loading) return <Loading />;
  const rows = loaded.data || [];

  async function toggle(a) {
    try {
      await api.patchAssignment(a.id, { status: a.status === "open" ? "closed" : "open" });
      setTick((t) => t + 1);
    } catch (e) {
      alert(e.message);
    }
  }

  return (
    <div>
      <PageHeader title="Assignments" subtitle="Set assignments, lab records and projects; grade against a rubric"
        right={<Button onClick={() => setView({ name: "new" })}><Plus size={16} /> New assignment</Button>} />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      {rows.length === 0 ? (
        <EmptyState title="No assignments yet" hint="Create one and it appears for the students it targets." />
      ) : (
        <div className="space-y-3">
          {rows.map((a) => {
            const k = KIND[a.kind] || KIND.assignment;
            const pending = (a.submissions || 0) - (a.graded || 0);
            return (
              <Card key={a.id} className="p-5">
                <div className="flex items-start gap-4 flex-wrap">
                  <span className="grid place-items-center h-10 w-10 rounded-xl bg-brand-500/10 text-brand-600 shrink-0">
                    <k.icon size={20} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge tone={k.tone}>{k.label}</Badge>
                      <Badge tone={a.status === "open" ? "teal" : "slate"}>{a.status}</Badge>
                      {a.year_no && <Badge tone="slate">Year {a.year_no}</Badge>}
                    </div>
                    <h3 className="mt-2 font-display font-semibold text-ink-900 break-words">{a.title}</h3>
                    <p className="text-sm text-slate-500 mt-1 flex items-center gap-1.5 flex-wrap">
                      <CalendarClock size={14} /> {fmtDate(a.due_at)} · {a.max_marks} marks
                      {a.subject && <span>· {a.subject}</span>}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Button size="sm" onClick={() => setView({ name: "subs", a })}>
                      Submissions {a.submissions || 0}{pending > 0 ? ` · ${pending} to grade` : ""}
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => toggle(a)}>
                      {a.status === "open" ? <><Lock size={14} /> Close</> : <><Unlock size={14} /> Reopen</>}
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

// Lists are optional: roles without institution read access (faculty, HoD) get
// the setter's own college by default and target by year only.
function useTargets(collegeId) {
  const [colleges, setColleges] = useState([]);
  const [branches, setBranches] = useState([]);
  const [cohorts, setCohorts] = useState([]);
  useEffect(() => { api.colleges().then((c) => setColleges(c || [])).catch(() => {}); }, []);
  useEffect(() => {
    if (!collegeId) return;
    api.collegeBranches(collegeId).then((b) => setBranches(b || [])).catch(() => setBranches([]));
    api.collegeCohorts(collegeId).then((c) => setCohorts(c || [])).catch(() => setCohorts([]));
  }, [collegeId]);
  return { colleges, branches, cohorts };
}

function NewAssignment({ onDone }) {
  const { user } = useAuth();
  const [f, setF] = useState({
    title: "", kind: "assignment", subject: "", instructions: "", due: "", max_marks: 10,
    allow_late: true, college_id: user?.college_ids?.[0] || "", branch_id: "", cohort_id: "", year_no: "",
  });
  const [rubric, setRubric] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const { colleges, branches, cohorts } = useTargets(f.college_id);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  const rubricTotal = rubric.reduce((n, r) => n + (Number(r.max) || 0), 0);

  async function save() {
    setBusy(true);
    setErr(null);
    try {
      await api.createAssignment({
        title: f.title.trim(), kind: f.kind, subject: f.subject.trim() || null, instructions: f.instructions,
        due_at: f.due ? new Date(f.due).toISOString() : null,
        max_marks: rubric.length ? rubricTotal : Number(f.max_marks),
        rubric: rubric.filter((r) => r.criterion.trim()).map((r) => ({ criterion: r.criterion.trim(), max: Number(r.max) })),
        allow_late: f.allow_late, college_id: f.college_id || null, branch_id: f.branch_id || null,
        cohort_id: f.cohort_id || null, year_no: f.year_no ? Number(f.year_no) : null,
      });
      onDone();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <Button variant="ghost" size="sm" onClick={onDone}><ArrowLeft size={16} /> Back</Button>
      <Card className="p-6 mt-3 space-y-4">
        <h1 className="font-display text-xl font-semibold text-ink-900">New assignment</h1>
        <Field label="Title"><Input value={f.title} onChange={set("title")} maxLength={255} /></Field>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Type">
            <select className={selectCls} value={f.kind} onChange={set("kind")}>
              {Object.entries(KIND).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
            </select>
          </Field>
          <Field label="Subject"><Input value={f.subject} onChange={set("subject")} maxLength={128} placeholder="e.g. Data Structures" /></Field>
        </div>
        <Field label="Instructions">
          <textarea className={areaCls} rows={6} value={f.instructions} onChange={set("instructions")} maxLength={8000} />
        </Field>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Due"><Input type="datetime-local" value={f.due} onChange={set("due")} /></Field>
          <Field label="Max marks" hint={rubric.length ? "Set by the rubric total" : undefined}>
            <Input type="number" min={1} value={rubric.length ? rubricTotal : f.max_marks} onChange={set("max_marks")} disabled={rubric.length > 0} />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={f.allow_late} onChange={set("allow_late")} /> Accept late submissions (marked late)
        </label>

        <div>
          <h2 className="text-sm font-semibold text-ink-900">Who gets it</h2>
          <p className="text-sm text-slate-500">Leave blank to set it for everyone in your college.</p>
          <div className="grid sm:grid-cols-2 gap-4 mt-2">
            {colleges.length > 1 && (
              <Field label="College">
                <select className={selectCls} value={f.college_id} onChange={(e) => setF((s) => ({ ...s, college_id: e.target.value, branch_id: "", cohort_id: "" }))}>
                  <option value="">My college</option>
                  {colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
            )}
            {branches.length > 0 && (
              <Field label="Branch">
                <select className={selectCls} value={f.branch_id} onChange={set("branch_id")}>
                  <option value="">All branches</option>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.code || b.name}</option>)}
                </select>
              </Field>
            )}
            {cohorts.length > 0 && (
              <Field label="Cohort">
                <select className={selectCls} value={f.cohort_id} onChange={set("cohort_id")}>
                  <option value="">All cohorts</option>
                  {cohorts.map((c) => <option key={c.id} value={c.id}>Year {c.year_no}{c.section ? ` · ${c.section}` : ""}</option>)}
                </select>
              </Field>
            )}
            <Field label="Year">
              <select className={selectCls} value={f.year_no} onChange={set("year_no")}>
                <option value="">All years</option>
                {[1, 2, 3, 4].map((y) => <option key={y} value={y}>Year {y}</option>)}
              </select>
            </Field>
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink-900">Rubric (optional)</h2>
            <Button size="sm" variant="secondary" onClick={() => setRubric((r) => [...r, { criterion: "", max: 5 }])} disabled={rubric.length >= 12}>
              <Plus size={14} /> Add criterion
            </Button>
          </div>
          {rubric.map((r, i) => (
            <div key={i} className="flex gap-2 mt-2">
              <Input value={r.criterion} placeholder="e.g. Correct output" maxLength={200}
                onChange={(e) => setRubric((rs) => rs.map((x, j) => (j === i ? { ...x, criterion: e.target.value } : x)))} />
              <Input type="number" min={0} className="!w-24" value={r.max}
                onChange={(e) => setRubric((rs) => rs.map((x, j) => (j === i ? { ...x, max: e.target.value } : x)))} />
              <Button variant="ghost" size="sm" aria-label="Remove criterion" onClick={() => setRubric((rs) => rs.filter((_, j) => j !== i))}>
                <Trash2 size={16} />
              </Button>
            </div>
          ))}
        </div>

        {err && <p className="text-sm text-rose-600">{err}</p>}
        <Button onClick={save} disabled={busy || f.title.trim().length < 2}>
          {busy && <Loader2 size={16} className="animate-spin" />} Create
        </Button>
      </Card>
    </div>
  );
}

function Submissions({ assignment, onBack }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.assignmentSubmissions(assignment.id), [assignment.id, tick]);
  const [openId, setOpenId] = useState(null);

  if (loaded.loading) return <Loading />;
  const a = loaded.data?.assignment || assignment;
  const subs = loaded.data?.submissions || [];

  return (
    <div className="max-w-4xl">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All assignments</Button>
      <PageHeader title={a.title} subtitle={`${subs.length} submission${subs.length === 1 ? "" : "s"} · ${a.max_marks} marks`} />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      {subs.length === 0 ? (
        <EmptyState title="No submissions yet" />
      ) : (
        <div className="space-y-3">
          {subs.map((x) => (
            <Card key={x.id} className="p-5">
              <button className="w-full text-left flex items-center gap-3 flex-wrap" onClick={() => setOpenId(openId === x.id ? null : x.id)}>
                <span className="font-semibold text-ink-900 break-words min-w-0">{x.learner_name || x.learner_id}</span>
                <Badge tone={x.status === "graded" ? "teal" : x.status === "returned" ? "rose" : "amber"}>
                  {x.status === "graded" ? `${x.marks}/${a.max_marks}` : x.status}
                </Badge>
                {x.late && <Badge tone="rose">late</Badge>}
                <span className="text-sm text-slate-500 ml-auto">{fmtDate(x.submitted_at)}</span>
              </button>
              {openId === x.id && <GradePanel a={a} x={x} onSaved={() => { setOpenId(null); setTick((t) => t + 1); }} />}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function GradePanel({ a, x, onSaved }) {
  const rubric = a.rubric || [];
  const [scores, setScores] = useState(() =>
    Object.fromEntries(rubric.map((r) => [r.criterion, x.rubric_scores?.find((s) => s.criterion === r.criterion)?.score ?? ""])));
  const [marks, setMarks] = useState(x.marks ?? "");
  const [feedback, setFeedback] = useState(x.feedback || "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const total = rubric.reduce((n, r) => n + (Number(scores[r.criterion]) || 0), 0);

  async function send(rework) {
    setBusy(true);
    setErr(null);
    try {
      await api.gradeSubmission(x.id, rework
        ? { return_for_rework: true, feedback }
        : rubric.length
          ? { rubric_scores: rubric.map((r) => ({ criterion: r.criterion, score: Number(scores[r.criterion]) })), feedback }
          : { marks: Number(marks), feedback });
      onSaved();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  const rubricDone = rubric.every((r) => scores[r.criterion] !== "");
  return (
    <div className="mt-4 border-t border-slate-100 pt-4 space-y-4">
      {x.answer_text && <p className="text-sm whitespace-pre-wrap break-words bg-slate-50 dark:bg-white/5 rounded-xl p-3">{x.answer_text}</p>}
      <div className="flex gap-4 flex-wrap text-sm">
        {x.link_url && (
          <a href={/^https?:\/\//i.test(x.link_url) ? x.link_url : `https://${x.link_url}`} target="_blank" rel="noopener noreferrer"
            className="text-brand-600 underline flex items-center gap-1 break-all"><Link2 size={14} /> {x.link_url}</a>
        )}
        {x.file_id && (
          <button type="button" className="text-brand-600 underline flex items-center gap-1" onClick={() => openFile(x.file_id)}>
            <Paperclip size={14} /> Attached file
          </button>
        )}
      </div>
      {rubric.length > 0 ? (
        <div className="space-y-2">
          {rubric.map((r) => (
            <div key={r.criterion} className="flex items-center gap-3">
              <span className="text-sm flex-1 min-w-0 break-words">{r.criterion}</span>
              <Input type="number" min={0} max={r.max} step="0.5" className="!w-24" value={scores[r.criterion]}
                onChange={(e) => setScores((s) => ({ ...s, [r.criterion]: e.target.value }))} />
              <span className="text-sm text-slate-500 w-10">/ {r.max}</span>
            </div>
          ))}
          <p className="text-sm font-semibold text-right">Total {total} / {a.max_marks}</p>
        </div>
      ) : (
        <Field label={`Marks (out of ${a.max_marks})`}>
          <Input type="number" min={0} max={a.max_marks} step="0.5" className="!w-32" value={marks} onChange={(e) => setMarks(e.target.value)} />
        </Field>
      )}
      <Field label="Feedback">
        <textarea className={areaCls} rows={3} value={feedback} onChange={(e) => setFeedback(e.target.value)} maxLength={4000} />
      </Field>
      {err && <p className="text-sm text-rose-600">{err}</p>}
      <div className="flex gap-2 flex-wrap">
        <Button size="sm" onClick={() => send(false)} disabled={busy || (rubric.length ? !rubricDone : marks === "")}>
          {busy ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />} Save grade
        </Button>
        <Button size="sm" variant="secondary" onClick={() => send(true)} disabled={busy || x.status === "graded"}>
          <RotateCcw size={14} /> Return for rework
        </Button>
      </div>
    </div>
  );
}
