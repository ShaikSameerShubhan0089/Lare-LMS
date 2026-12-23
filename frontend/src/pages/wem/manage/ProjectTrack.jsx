// Staff project track: guide and industry-mentor allocation, review
// milestones with rubric marking (guide + panel), and the showcase queue.
import { useState } from "react";
import { Link } from "react-router-dom";
import { Eye, EyeOff, Plus, Shuffle, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import {
  ErrorBox, Note, Section, Select, SmallBtn, Table, TextArea, fmtDate, fromLocalInput, toLocalInput, useAction, useLoad,
} from "../kit.jsx";

const num = (v) => (v === null || v === undefined ? "—" : v);

// ---------------------------------------------------------------- allocation
export function Allocation({ ev }) {
  const al = useLoad(() => wem.get(`/events/${ev.id}/allocation`), [ev.id]);
  const a = useAction();
  if (al.loading) return <Loading />;
  if (al.err) return <ErrorBox err={al.err} />;
  const x = al.data;
  const set = (tid, patch) => a.run(() => wem.put(`/events/${ev.id}/allocation/${tid}`, patch), { onDone: () => al.reload(true) });
  return (
    <div className="space-y-4">
      <Card className="p-5 flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-slate-600">
          <p><b>{x.guides.length}</b> faculty guides · <b>{x.industry_mentors.length}</b> industry mentors · <b>{x.teams.length}</b> teams</p>
          <p className="text-slate-500">Add guides as <i>Mentor</i> and industry experts as <i>Industry mentor</i> in Setup → Staff.</p>
        </div>
        {x.can_edit && (
          <Button disabled={a.busy || (!x.guides.length && !x.industry_mentors.length)}
            onClick={() => a.run(() => wem.post(`/events/${ev.id}/allocation/auto`), { onDone: (r) => al.setData(r), ok: "Unassigned teams were shared out by current load" })}>
            <Shuffle size={14} /> Auto-allocate
          </Button>
        )}
      </Card>
      <Note msg={a.msg} />
      <div className="grid gap-4 md:grid-cols-2">
        {[["Faculty guides", x.guides], ["Industry mentors", x.industry_mentors]].map(([title, ppl]) => (
          <Section key={title} title={title}>
            <div className="flex flex-wrap gap-2">
              {ppl.length ? ppl.map((p) => <Badge key={p.user_id} tone="slate">{p.name}: {p.teams}</Badge>) : <span className="text-sm text-slate-500">None yet</span>}
            </div>
          </Section>
        ))}
      </div>
      <Table
        head={["Team", "Project", "Members", "Faculty guide", "Industry mentor"]}
        rows={x.teams.map((t) => [
          <span key="c" className="font-semibold">{t.code}{t.name ? ` · ${t.name}` : ""}</span>,
          t.project || "—",
          t.members,
          <Select key="g" value={t.guide_id || ""} disabled={!x.can_edit || a.busy} onChange={(e) => set(t.id, { guide_id: e.target.value || null })} aria-label={`Guide for ${t.code}`}>
            <option value="">Not assigned</option>
            {x.guides.map((p) => <option key={p.user_id} value={p.user_id}>{p.name}</option>)}
          </Select>,
          <Select key="i" value={t.industry_mentor_id || ""} disabled={!x.can_edit || a.busy} onChange={(e) => set(t.id, { industry_mentor_id: e.target.value || null })} aria-label={`Industry mentor for ${t.code}`}>
            <option value="">Not assigned</option>
            {x.industry_mentors.map((p) => <option key={p.user_id} value={p.user_id}>{p.name}</option>)}
          </Select>,
        ])}
        empty="No teams yet"
      />
    </div>
  );
}

// ---------------------------------------------------------------- reviews
export function Reviews({ ev }) {
  const r = useLoad(() => wem.get(`/events/${ev.id}/reviews`), [ev.id]);
  const a = useAction();
  const [mid, setMid] = useState(null);
  const [marking, setMarking] = useState(null);
  const [editing, setEditing] = useState(null);
  if (r.loading) return <Loading />;
  if (r.err) return <ErrorBox err={r.err} />;
  const x = r.data;
  const m = x.milestones.find((y) => y.id === mid) || x.milestones[0];
  if (editing) return <MilestoneEditor ev={ev} m={editing} onDone={() => { setEditing(null); r.reload(true); }} />;
  if (marking && m) {
    return <MarkForm ev={ev} m={m} team={marking} onDone={() => { setMarking(null); r.reload(true); }} />;
  }
  return (
    <div className="space-y-4">
      {x.milestones.length === 0 ? (
        <Card className="p-6 space-y-3">
          <p className="text-slate-600">No reviews are set up for this event.</p>
          {x.can_plan && (
            <div className="flex flex-wrap gap-2">
              <Button disabled={a.busy} onClick={() => a.run(() => wem.post(`/events/${ev.id}/reviews/defaults`), { onDone: () => r.reload(true) })}>
                Use the standard four reviews
              </Button>
              <Button variant="secondary" onClick={() => setEditing({ title: "", weight: 25, rubric: [{ name: "", max: 10 }], published: false })}><Plus size={14} /> Custom review</Button>
            </div>
          )}
          <Note msg={a.msg} />
        </Card>
      ) : (
        <>
          <Card className="p-4 flex flex-wrap items-center gap-2">
            {x.milestones.map((y) => (
              <SmallBtn key={y.id} variant={m.id === y.id ? "primary" : "secondary"} onClick={() => setMid(y.id)}>
                {y.title} · {y.weight}%{y.published ? "" : " (draft)"}
              </SmallBtn>
            ))}
            {x.can_plan && <SmallBtn onClick={() => setEditing({ title: "", weight: 10, rubric: [{ name: "", max: 10 }], published: false })}><Plus size={14} /></SmallBtn>}
          </Card>
          <Card className="p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-semibold text-ink-900">{m.title}</h3>
                <p className="text-sm text-slate-500">{m.scheduled_at ? fmtDate(m.scheduled_at) : "No date"} · out of {m.max} · {m.rubric.map((c) => `${c.name} (${c.max})`).join(", ")}</p>
              </div>
              {x.can_plan && (
                <div className="flex gap-2">
                  <SmallBtn onClick={() => setEditing(m)}>Edit</SmallBtn>
                  <SmallBtn disabled={a.busy} onClick={() => a.run(() => wem.patch(`/events/${ev.id}/reviews/${m.id}`, { published: !m.published }), { onDone: () => r.reload(true), ok: m.published ? "Hidden from students" : "Published; students were notified" })}>
                    {m.published ? <><EyeOff size={14} /> Hide marks</> : <><Eye size={14} /> Publish marks</>}
                  </SmallBtn>
                </div>
              )}
            </div>
            <Note msg={a.msg} />
          </Card>
          <Table
            head={["Team", "Project", "Guide avg", "Panel avg", "Combined", "Your mark", "Overall", ""]}
            rows={x.teams.map((t) => {
              const v = t.reviews[m.id] || {};
              return [
                <span key="c" className="font-semibold">{t.code}{t.is_guide ? " ★" : ""}</span>,
                t.project || "—",
                num(v.guide), num(v.panel),
                v.combined === null || v.combined === undefined ? "—" : `${v.combined} (${v.pct}%)`,
                v.mine ? `${Object.values(v.mine.scores).reduce((s, n) => s + n, 0)} as ${v.mine.role}` : "—",
                t.overall_pct === null ? "—" : `${t.overall_pct}%`,
                <SmallBtn key="m" onClick={() => setMarking(t)}>{v.mine ? "Edit mark" : "Mark"}</SmallBtn>,
              ];
            })}
            empty="No teams to review"
          />
          <p className="text-xs text-slate-500">★ you are this team's guide; your mark counts as the guide mark. Other staff marks count as panel marks.</p>
        </>
      )}
    </div>
  );
}

function MarkForm({ ev, m, team, onDone }) {
  const mine = team.reviews[m.id]?.mine;
  const [scores, setScores] = useState(() => Object.fromEntries(m.rubric.map((c) => [c.key, mine?.scores?.[c.key] ?? ""])));
  const [remarks, setRemarks] = useState(mine?.remarks || "");
  const a = useAction();
  const total = Object.values(scores).reduce((s, v) => s + (Number(v) || 0), 0);
  const save = () => a.run(() => wem.put(`/events/${ev.id}/reviews/${m.id}/teams/${team.team_id}`, {
    scores: Object.fromEntries(Object.entries(scores).map(([k, v]) => [k, Number(v)])), remarks: remarks || null,
  }), { onDone });
  return (
    <Card className="p-5 space-y-4 max-w-2xl">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-ink-900">{m.title}: team {team.code}</h3>
        <SmallBtn onClick={onDone}>Back</SmallBtn>
      </div>
      {team.project && <p className="text-sm text-slate-500">{team.project}</p>}
      {m.rubric.map((c) => (
        <Field key={c.key} label={`${c.name} (out of ${c.max})`}>
          <Input type="number" min={0} max={c.max} step="0.5" value={scores[c.key]} onChange={(e) => setScores({ ...scores, [c.key]: e.target.value })} />
        </Field>
      ))}
      <Field label="Remarks for the team (shown when marks are published)"><TextArea rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)} maxLength={2000} /></Field>
      <div className="flex items-center gap-3">
        <Button disabled={a.busy || m.rubric.some((c) => scores[c.key] === "")} onClick={save}>Save mark</Button>
        <span className="text-sm text-slate-600">Total {total} / {m.max}</span>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

function MilestoneEditor({ ev, m, onDone }) {
  const [f, setF] = useState({ title: m.title, weight: m.weight, scheduled_at: toLocalInput(m.scheduled_at), rubric: m.rubric.map((c) => ({ ...c })) });
  const a = useAction();
  const setRub = (i, k, v) => setF({ ...f, rubric: f.rubric.map((c, j) => (j === i ? { ...c, [k]: v } : c)) });
  const body = () => {
    const rubric = f.rubric.filter((c) => c.name.trim()).map((c) => ({ key: c.key || null, name: c.name.trim(), max: Number(c.max) }));
    const same = m.id && JSON.stringify(rubric.map((c) => [c.key, c.name, c.max])) === JSON.stringify(m.rubric.map((c) => [c.key, c.name, c.max]));
    return { title: f.title.trim(), weight: Number(f.weight), scheduled_at: fromLocalInput(f.scheduled_at), ...(same ? {} : { rubric }) };
  };
  const save = () => a.run(() => (m.id ? wem.patch(`/events/${ev.id}/reviews/${m.id}`, body()) : wem.post(`/events/${ev.id}/reviews`, body())), { onDone });
  return (
    <Card className="p-5 space-y-4 max-w-2xl">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-ink-900">{m.id ? "Edit review" : "New review"}</h3>
        <SmallBtn onClick={onDone}>Back</SmallBtn>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Title"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="First review" /></Field>
        <Field label="Weight %"><Input type="number" min={0} max={100} value={f.weight} onChange={(e) => setF({ ...f, weight: e.target.value })} /></Field>
        <Field label="Date"><Input type="datetime-local" value={f.scheduled_at} onChange={(e) => setF({ ...f, scheduled_at: e.target.value })} /></Field>
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700">Rubric {m.id && <span className="font-normal text-slate-500">(locked once marks are entered)</span>}</p>
        {f.rubric.map((c, i) => (
          <div key={i} className="flex gap-2">
            <Input className="flex-1" value={c.name} onChange={(e) => setRub(i, "name", e.target.value)} placeholder="Criterion" />
            <Input className="w-24" type="number" min={1} value={c.max} onChange={(e) => setRub(i, "max", e.target.value)} aria-label="Maximum" />
            <SmallBtn onClick={() => setF({ ...f, rubric: f.rubric.filter((_, j) => j !== i) })} aria-label="Remove"><Trash2 size={14} /></SmallBtn>
          </div>
        ))}
        <SmallBtn onClick={() => setF({ ...f, rubric: [...f.rubric, { name: "", max: 10 }] })}><Plus size={14} /> Criterion</SmallBtn>
      </div>
      <div className="flex gap-2">
        <Button disabled={a.busy || !f.title.trim()} onClick={save}>Save</Button>
        {m.id && (
          <Button variant="secondary" disabled={a.busy} onClick={() => { if (window.confirm("Delete this review?")) a.run(() => wem.del(`/events/${ev.id}/reviews/${m.id}`), { onDone }); }}>
            <Trash2 size={14} /> Delete
          </Button>
        )}
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}

// ---------------------------------------------------------------- showcase queue
export function ShowcaseQueue({ ev }) {
  const q = useLoad(() => wem.get(`/events/${ev.id}/showcase`), [ev.id]);
  const a = useAction();
  if (q.loading) return <Loading />;
  if (q.err) return <ErrorBox err={q.err} />;
  const decide = (id, status) => a.run(() => wem.post(`/events/${ev.id}/showcase/${id}`, { status }), { onDone: () => q.reload(true) });
  const tone = { published: "teal", pending: "amber", hidden: "slate" };
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-500">Teams with approved projects submit here. Published entries appear on the <Link to="/showcase" target="_blank" className="text-brand-600">public showcase</Link>.</p>
      <Note msg={a.msg} />
      {q.data.length === 0 ? <Card className="p-6 text-slate-600">No submissions yet.</Card> : q.data.map((e) => (
        <Card key={e.id} className="p-5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-ink-900">{e.title}</h3>
            <Badge tone={tone[e.status]}>{e.status}</Badge>
          </div>
          <p className="text-sm text-slate-700">{e.summary}</p>
          <div className="flex flex-wrap gap-2 text-sm">
            {e.tags.map((t) => <Badge key={t} tone="slate">{t}</Badge>)}
            {e.demo_url && <a className="text-brand-600" href={e.demo_url} target="_blank" rel="noopener noreferrer">Demo</a>}
            {e.repo_url && <a className="text-brand-600" href={e.repo_url} target="_blank" rel="noopener noreferrer">Code</a>}
            {e.video_url && <a className="text-brand-600" href={e.video_url} target="_blank" rel="noopener noreferrer">Video</a>}
            <span className="text-slate-500">{e.show_names ? `Names shown: ${e.members.join(", ")}` : "Names hidden"}</span>
          </div>
          <div className="flex gap-2">
            {e.status !== "published" && <SmallBtn variant="primary" disabled={a.busy} onClick={() => decide(e.id, "published")}>Publish</SmallBtn>}
            {e.status !== "hidden" && <SmallBtn disabled={a.busy} onClick={() => decide(e.id, "hidden")}>Hide</SmallBtn>}
          </div>
        </Card>
      ))}
    </div>
  );
}
