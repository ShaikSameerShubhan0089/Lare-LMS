import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, Building2, Plus, Trash2, Mic } from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import { useLoad, useAction, Note, ErrorBox, Section, Select, TextArea, Table } from "./wem/kit.jsx";
import { CompanyStatus, companyNote } from "./Readiness.jsx";

const LEVEL = { easy: "Easy", medium: "Medium", hard: "Hard" };
const ROUND = { aptitude: "Aptitude", coding: "Coding", technical: "Technical", hr: "HR", managerial: "Managerial", gd: "Group discussion" };
const RESULT_TONE = { selected: "teal", rejected: "rose", waiting: "amber" };

function ShareExperience({ pack, onDone }) {
  const blank = { year: new Date().getFullYear(), role: "", result: "selected", tips: "", anonymous: false, rounds: [{ name: "", detail: "" }] };
  const [f, setF] = useState(blank);
  const { busy, msg, run } = useAction();
  const setRound = (i, patch) => setF({ ...f, rounds: f.rounds.map((r, j) => (j === i ? { ...r, ...patch } : r)) });
  async function save() {
    const body = { ...f, year: Number(f.year) || null, role: f.role.trim() || null, tips: f.tips.trim() || null,
      rounds: f.rounds.filter((r) => r.name.trim()) };
    const r = await run(() => api.addExperience(pack.id, body), { ok: "Thanks. It will show here after the placement cell approves it." });
    if (r) { setF(blank); onDone(); }
  }
  return (
    <Card className="p-5">
      <h3 className="font-display font-semibold text-ink-900">Share your interview experience</h3>
      <p className="mt-1 text-sm text-slate-500">Help juniors: what each round asked and what you would do differently.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Field label="Year"><Input type="number" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></Field>
        <Field label="Role"><Input value={f.role} maxLength={128} onChange={(e) => setF({ ...f, role: e.target.value })} /></Field>
        <Field label="Result">
          <Select className="w-full" value={f.result} onChange={(e) => setF({ ...f, result: e.target.value })}>
            <option value="selected">Selected</option><option value="rejected">Not selected</option><option value="waiting">Waiting</option>
          </Select>
        </Field>
      </div>
      <div className="mt-3 space-y-2">
        {f.rounds.map((r, i) => (
          <div key={i} className="flex gap-2 items-start">
            <div className="w-40 shrink-0"><Input placeholder="Round" value={r.name} maxLength={80} onChange={(e) => setRound(i, { name: e.target.value })} /></div>
            <TextArea className="!min-h-[44px]" rows={2} placeholder="What was asked" value={r.detail} onChange={(e) => setRound(i, { detail: e.target.value })} />
            <Button size="sm" variant="ghost" aria-label="Remove round" onClick={() => setF({ ...f, rounds: f.rounds.filter((_, j) => j !== i) })}><Trash2 size={14} /></Button>
          </div>
        ))}
        <Button size="sm" variant="ghost" disabled={f.rounds.length >= 12} onClick={() => setF({ ...f, rounds: [...f.rounds, { name: "", detail: "" }] })}><Plus size={14} /> Add round</Button>
      </div>
      <Field label="Tips"><TextArea rows={3} value={f.tips} onChange={(e) => setF({ ...f, tips: e.target.value })} /></Field>
      <label className="mt-2 flex items-center gap-2 text-sm text-ink-800">
        <input type="checkbox" checked={f.anonymous} onChange={(e) => setF({ ...f, anonymous: e.target.checked })} /> Post without my name
      </label>
      <Note msg={msg} />
      <Button className="mt-3" disabled={busy || !f.rounds.some((r) => r.name.trim())} onClick={save}>Submit for review</Button>
    </Card>
  );
}

function PackDetail({ id, onBack }) {
  const { data: p, loading, err, reload } = useLoad(() => api.pack(id), [id]);
  if (loading) return <Loading />;
  if (err) return <><Button variant="ghost" onClick={onBack}><ArrowLeft size={15} /> All companies</Button><ErrorBox err={err} /></>;
  const ex = p.experiences || [];
  return (
    <div>
      <Button variant="ghost" onClick={onBack}><ArrowLeft size={15} /> All companies</Button>
      <Card className="mt-3 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="font-display text-xl font-semibold text-ink-900">{p.name}</h2>
            <div className="mt-1 flex flex-wrap gap-2 text-sm text-slate-500">
              {p.package && <span>{p.package}</span>}
              {p.roles.length > 0 && <span>· {p.roles.join(", ")}</span>}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {p.min_cgpa != null && <Badge tone="slate">CGPA {p.min_cgpa}+</Badge>}
              {p.branches.length > 0 && <Badge tone="slate">{p.branches.join(", ")}</Badge>}
              {p.coding_level && <Badge tone="slate">Coding: {LEVEL[p.coding_level]}</Badge>}
            </div>
          </div>
          {p.me && <div className="text-right"><CompanyStatus c={p.me} /><p className="mt-1 max-w-xs text-xs text-slate-600">{companyNote(p.me)}</p></div>}
        </div>
        {p.about && <p className="mt-4 whitespace-pre-line text-sm text-ink-800">{p.about}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button size="sm" as={Link} to={`/lms/interview-prep?tab=mock&pack=${p.id}`}><Mic size={14} /> Mock interview for {p.name}</Button>
          <Button size="sm" variant="secondary" as={Link} to="/lms/readiness">My readiness</Button>
        </div>
      </Card>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Section title="Selection process">
          {p.process.length === 0 ? <p className="text-sm text-slate-500">Not added yet.</p> : (
            <ol className="space-y-2">
              {p.process.map((s, i) => (
                <li key={i} className="flex gap-3 rounded-xl border border-slate-100 bg-surface p-3 dark:border-white/5">
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand-500/10 text-xs font-bold text-brand-600">{i + 1}</span>
                  <div className="min-w-0"><div className="font-medium text-ink-900">{s.name}</div>{s.detail && <div className="text-sm text-slate-600">{s.detail}</div>}</div>
                </li>
              ))}
            </ol>
          )}
        </Section>
        <Section title="Aptitude pattern">
          {p.aptitude_pattern.length === 0 ? <p className="text-sm text-slate-500">Not added yet.</p> : (
            <Table head={["Section", "Questions", "Minutes"]} rows={p.aptitude_pattern.map((a) => [a.section, a.questions || "–", a.minutes || "–"])} />
          )}
          {p.coding_notes && <p className="mt-3 whitespace-pre-line text-sm text-ink-800"><span className="font-medium">Coding round: </span>{p.coding_notes}</p>}
        </Section>
      </div>

      <Section title={`Past questions (${p.past_questions.length})`}>
        {p.past_questions.length === 0 ? <p className="text-sm text-slate-500">Not added yet.</p> : (
          <div className="space-y-2">
            {p.past_questions.map((q, i) => (
              <Card key={i} className="p-3.5">
                <div className="flex items-start gap-2">
                  {q.round && <Badge tone="slate">{ROUND[q.round] || q.round}</Badge>}
                  <div className="min-w-0 text-sm"><div className="text-ink-900">{q.question}</div>{q.hint && <div className="mt-1 text-xs text-slate-500">Hint: {q.hint}</div>}</div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </Section>

      <Section title={`Interview experiences from seniors (${ex.filter((x) => x.status === "approved").length})`}>
        <div className="space-y-3">
          {ex.length === 0 && <p className="text-sm text-slate-500">No experiences shared yet.</p>}
          {ex.map((x) => (
            <Card key={x.id} className="p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium text-ink-900">{x.author || "Anonymous"}</span>
                {x.year && <span className="text-xs text-slate-500">{x.year}</span>}
                {x.role && <span className="text-xs text-slate-500">· {x.role}</span>}
                <Badge tone={RESULT_TONE[x.result]}>{x.result === "rejected" ? "Not selected" : x.result}</Badge>
                {x.status !== "approved" && <Badge tone="amber">Awaiting review</Badge>}
              </div>
              <ul className="mt-2 space-y-1 text-sm">
                {x.rounds.map((r, i) => <li key={i}><span className="font-medium text-ink-900">{r.name}:</span> <span className="text-ink-800">{r.detail}</span></li>)}
              </ul>
              {x.tips && <p className="mt-2 text-sm text-slate-600"><span className="font-medium">Tips:</span> {x.tips}</p>}
            </Card>
          ))}
          <ShareExperience pack={p} onDone={() => reload(true)} />
        </div>
      </Section>
    </div>
  );
}

export default function CompanyPrep() {
  const [sp, setSp] = useSearchParams();
  const open = sp.get("pack");
  const { data, loading, err } = useLoad(() => api.packs(), []);
  const setOpen = (id) => setSp(id ? { pack: id } : {}, { replace: false });
  return (
    <div>
      <PageHeader eyebrow="Placement" title="Company Prep" subtitle="Selection process, past questions, aptitude pattern and seniors' experiences for each company." />
      {open ? <PackDetail id={open} onBack={() => setOpen(null)} /> : loading ? <Loading /> : err ? <ErrorBox err={err} /> : !data.length ? (
        <EmptyState title="No company packs yet" hint="Your placement cell will add companies that visit your campus." />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data.map((p) => (
            <button key={p.id} type="button" onClick={() => setOpen(p.id)} className="text-left">
              <Card className="h-full p-4 transition hover:-translate-y-0.5 hover:shadow-lg">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-500/10 text-brand-600"><Building2 size={18} /></span>
                    <div className="min-w-0"><div className="truncate font-medium text-ink-900">{p.name}</div><div className="truncate text-xs text-slate-500">{p.package || p.roles.join(", ") || "—"}</div></div>
                  </div>
                  {p.me && <CompanyStatus c={p.me} />}
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                  <Badge tone="slate">{p.rounds} rounds</Badge>
                  <Badge tone="slate">{p.questions} past questions</Badge>
                  {p.coding_level && <Badge tone="slate">Coding: {LEVEL[p.coding_level]}</Badge>}
                </div>
                {p.me && <p className="mt-2 text-xs text-slate-600">{companyNote(p.me)}</p>}
              </Card>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
