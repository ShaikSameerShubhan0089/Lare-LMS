// Offline program tools for event staff: planner (rooms, batches, trainers,
// publish), trainer tools (material, polls, feedback) and the impact report.
import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, BarChart3, CalendarCheck, Download, MonitorSmartphone, Star, Users } from "lucide-react";
import { downloadFile, wem } from "../../../lib/api.js";
import { Badge, Button, Card, Field, Input, StatTile } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Section, Select, SmallBtn, Table, fmtDate, useAction, useLoad } from "../kit.jsx";

const fmt = (v, suffix = "") => (v === null || v === undefined ? "—" : `${v}${suffix}`);

// ---------------------------------------------------------------- planner
export function Planner({ ev }) {
  const p = useLoad(() => wem.get(`/events/${ev.id}/plan`), [ev.id]);
  const a = useAction();
  const [names, setNames] = useState(null);
  const [roster, setRoster] = useState(null);
  if (p.loading) return <Loading />;
  if (!p.data) return <Note msg={{ ok: false, text: p.err?.message }} />;
  const x = p.data;
  const batchText = names ?? x.batches.map((b) => b.name).join(", ");
  const clashIds = new Set(x.clashes.flatMap((c) => c.sessions));
  const setSession = (sid, patch) => a.run(() => wem.patch(`/events/${ev.id}/plan/sessions/${sid}`, patch), { onDone: p.reload });
  const saveBatches = (split) => a.run(() => wem.put(`/events/${ev.id}/plan/batches`, {
    names: batchText.split(",").map((s) => s.trim()).filter(Boolean), split,
  }), { onDone: () => { setNames(null); p.reload(); setRoster(null); }, ok: split ? "Batches saved and students split" : "Batches saved" });
  const loadRoster = async () => setRoster(await wem.get(`/events/${ev.id}/plan/batches`));
  const move = (sid, batch) => a.run(() => wem.put(`/events/${ev.id}/plan/batches`, {
    names: x.batches.map((b) => b.name), assign: { [sid]: batch || null },
  }), { onDone: () => { p.reload(); loadRoster(); } });
  const sname = (id) => { const s = x.sessions.find((y) => y.id === id); return s ? `Day ${s.day_no} ${s.code}` : id; };

  return (
    <div className="space-y-6">
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display font-semibold text-ink-900">Schedule</h2>
            <p className="text-sm text-slate-500">{x.published ? "Published: students see their own batch's sessions." : "Not published: students cannot see the schedule yet."}</p>
          </div>
          {x.can_edit && (
            <Button size="sm" variant={x.published ? "secondary" : "primary"} disabled={a.busy}
              onClick={() => a.run(() => wem.post(`/events/${ev.id}/plan/publish`, { published: !x.published }), { onDone: p.reload, ok: x.published ? "Schedule hidden" : "Schedule published and students notified" })}>
              <CalendarCheck size={14} /> {x.published ? "Unpublish" : "Publish schedule"}
            </Button>
          )}
        </div>
        <Note msg={a.msg} />
        {a.msg?.details?.clashes && <p className="text-sm text-rose-600">{a.msg.details.clashes.map((c) => `${c.detail}: ${c.sessions.map(sname).join(" and ")}`).join("; ")}</p>}
      </Card>

      <Section title="Batches">
        <Card className="p-5 space-y-3">
          <Field label="Batch names, separated by commas" hint={`${x.unbatched} students are not in a batch.`}>
            <Input value={batchText} onChange={(e) => setNames(e.target.value)} placeholder="A, B, C" disabled={!x.can_edit} />
          </Field>
          <div className="flex flex-wrap gap-2">
            {x.batches.map((b) => <Badge key={b.name} tone="slate">{b.name}: {b.students}</Badge>)}
          </div>
          {x.can_edit && (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => saveBatches(false)}>Save names</Button>
              <Button size="sm" disabled={a.busy} onClick={() => { if (window.confirm("Split every student evenly across these batches, by branch and roll number?")) saveBatches(true); }}><Users size={14} /> Save and split students</Button>
              <Button size="sm" variant="ghost" onClick={roster ? () => setRoster(null) : loadRoster}>{roster ? "Hide students" : "Move students"}</Button>
            </div>
          )}
          {roster && (
            <Table head={["Roll no", "Name", "Branch", "Batch"]} rows={roster.map((r) => [r.roll_no, r.name, r.branch || "—",
              <Select key={r.student_id} value={r.batch || ""} onChange={(e) => move(r.student_id, e.target.value)} aria-label={`Batch for ${r.roll_no}`}>
                <option value="">None</option>
                {x.batches.map((b) => <option key={b.name} value={b.name}>{b.name}</option>)}
              </Select>])} />
          )}
        </Card>
      </Section>

      <Section title="Sessions" right={x.clashes.length ? <Badge tone="amber"><AlertTriangle size={12} className="inline" /> {x.clashes.length} clash{x.clashes.length > 1 ? "es" : ""}</Badge> : <Badge tone="teal">No clashes</Badge>}>
        {x.clashes.length > 0 && (
          <ul className="mb-3 text-sm text-amber-700 list-disc pl-5">
            {x.clashes.map((c, i) => <li key={i}>{c.detail}: {c.sessions.map(sname).join(" and ")}{c.kind === "batch" ? " (students would need to be in both)" : ""}</li>)}
          </ul>
        )}
        <Table empty="Add sessions in Setup first." head={["Session", "When", "Room", "Batch", "Trainer"]} rows={x.sessions.map((s) => [
          <div key="n" className={clashIds.has(s.id) ? "text-amber-700" : ""}><div className="font-medium">Day {s.day_no} · {s.code}</div><div className="text-xs text-slate-500">{s.name}{s.status === "cancelled" ? " (cancelled)" : ""}</div></div>,
          <span key="w" className="whitespace-nowrap">{fmtDate(s.starts_at)}</span>,
          <Input key={`r${s.room}`} defaultValue={s.room || ""} placeholder="Room" disabled={!x.can_edit} className="min-w-[7rem]"
            aria-label={`Room for ${s.code}`}
            onBlur={(e) => { if ((e.target.value || "") !== (s.room || "")) setSession(s.id, { room: e.target.value }); }} />,
          <Select key="b" value={s.batch || ""} disabled={!x.can_edit} aria-label={`Batch for ${s.code}`} onChange={(e) => setSession(s.id, { batch: e.target.value || null })}>
            <option value="">All students</option>
            {x.batches.map((b) => <option key={b.name} value={b.name}>{b.name}</option>)}
          </Select>,
          <Select key="t" value={s.trainer_id || ""} disabled={!x.can_edit} aria-label={`Trainer for ${s.code}`} onChange={(e) => setSession(s.id, { trainer_id: e.target.value || null })}>
            <option value="">No trainer</option>
            {x.trainers.map((t) => <option key={t.user_id} value={t.user_id}>{t.name}</option>)}
          </Select>,
        ])} />
        {!x.trainers.length && <p className="mt-2 text-sm text-slate-500">Add trainers under Setup, Roles, to assign them here.</p>}
      </Section>
    </div>
  );
}

// ---------------------------------------------------------------- trainer tools
export function TrainerTools({ ev }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/trainer`), [ev.id]);
  const [sid, setSid] = useState(null);
  if (list.loading) return <Loading />;
  if (!list.data) return <Note msg={{ ok: false, text: list.err?.message }} />;
  if (sid) return <SessionTools ev={ev} sid={sid} onBack={() => { setSid(null); list.reload(); }} />;
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-500">Your sessions. Open one to show the QR code, share material, run a poll and read feedback. This page works on a phone.</p>
      {list.data.map((s) => (
        <Card key={s.id} className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="font-medium text-ink-900">Day {s.day_no} · {s.code} {s.name ? `· ${s.name}` : ""}</div>
            <div className="text-xs text-slate-500">{fmtDate(s.starts_at)} · {s.room || "room not set"} · {s.batch ? `batch ${s.batch}` : "all students"}</div>
            <div className="text-xs text-slate-500">{s.present} present · {s.feedback_count} ratings{s.feedback_avg ? ` · ${s.feedback_avg}/5` : ""}</div>
          </div>
          <Button size="sm" onClick={() => setSid(s.id)}>Open</Button>
        </Card>
      ))}
      {!list.data.length && <Card className="p-6 text-slate-500">No sessions are assigned to you in this event.</Card>}
    </div>
  );
}

function SessionTools({ ev, sid, onBack }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/trainer/sessions/${sid}`), [sid], { poll: 15000 });
  const a = useAction();
  const [mat, setMat] = useState({ title: "", url: "" });
  const [poll, setPoll] = useState({ question: "", options: "", correct: "" });
  if (d.loading) return <Loading />;
  if (!d.data) return <Note msg={{ ok: false, text: d.err?.message }} />;
  const { session: s, materials, polls, feedback: f } = d.data;
  const addMat = () => a.run(() => wem.post(`/events/${ev.id}/sessions/${sid}/materials`, mat), { onDone: () => { setMat({ title: "", url: "" }); d.reload(); }, ok: "Material shared" });
  const addPoll = () => {
    const options = poll.options.split("\n").map((o) => o.trim()).filter(Boolean);
    const correct = poll.correct === "" ? null : Number(poll.correct) - 1;
    return a.run(() => wem.post(`/events/${ev.id}/sessions/${sid}/polls`, { question: poll.question, options, correct }), { onDone: () => { setPoll({ question: "", options: "", correct: "" }); d.reload(); }, ok: "Poll is live" });
  };
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <SmallBtn onClick={onBack}>← All sessions</SmallBtn>
          <h2 className="mt-1 font-display font-semibold text-ink-900">Day {s.day_no} · {s.code} {s.name ? `· ${s.name}` : ""}</h2>
          <p className="text-xs text-slate-500">{fmtDate(s.starts_at)} · {s.room || "room not set"} · {s.status}</p>
        </div>
        <Button as={Link} to={`/wem/sessions/${sid}/screen`} size="sm" variant="secondary"><MonitorSmartphone size={14} /> QR attendance</Button>
      </div>
      <Note msg={a.msg} />

      <Section title="Material">
        <Card className="p-4 space-y-3">
          {materials.map((m) => (
            <div key={m.id} className="flex items-center justify-between gap-2 text-sm">
              <a href={m.url} target="_blank" rel="noreferrer noopener" className="text-brand-600 underline break-all">{m.title}</a>
              <SmallBtn onClick={() => a.run(() => wem.del(`/events/${ev.id}/materials/${m.id}`), { onDone: d.reload })}>Remove</SmallBtn>
            </div>
          ))}
          {!materials.length && <p className="text-sm text-slate-500">Nothing shared yet.</p>}
          <div className="grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
            <Input placeholder="Title" value={mat.title} onChange={(e) => setMat({ ...mat, title: e.target.value })} aria-label="Material title" />
            <Input placeholder="https://…" value={mat.url} onChange={(e) => setMat({ ...mat, url: e.target.value })} aria-label="Material link" />
            <Button size="sm" disabled={a.busy || !mat.title || !mat.url} onClick={addMat}>Share</Button>
          </div>
        </Card>
      </Section>

      <Section title="Quick polls">
        <Card className="p-4 space-y-4">
          {polls.map((p) => (
            <div key={p.id} className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <div className="font-medium text-sm">{p.question} <span className="text-xs text-slate-500">({p.votes} answers)</span></div>
                <SmallBtn onClick={() => a.run(() => wem.patch(`/events/${ev.id}/polls/${p.id}`, { status: p.status === "open" ? "closed" : "open" }), { onDone: d.reload })}>{p.status === "open" ? "Close" : "Reopen"}</SmallBtn>
              </div>
              {p.options.map((o, i) => {
                const pct = p.votes ? Math.round((100 * p.counts[i]) / p.votes) : 0;
                return (
                  <div key={i} className="flex items-center gap-2 text-sm">
                    <span className={`w-32 shrink-0 truncate ${p.correct === i ? "font-semibold text-teal-700" : ""}`}>{o}</span>
                    <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden"><div className="h-full bg-brand-500" style={{ width: `${pct}%` }} /></div>
                    <span className="w-14 text-right tabular-nums">{p.counts[i]} ({pct}%)</span>
                  </div>
                );
              })}
            </div>
          ))}
          <div className="grid gap-2 border-t border-slate-100 pt-3">
            <Input placeholder="Question" value={poll.question} onChange={(e) => setPoll({ ...poll, question: e.target.value })} aria-label="Poll question" />
            <textarea className="rounded-xl border border-slate-200 bg-surface px-3 py-2 text-sm" rows={3} placeholder={"One option per line (2 to 6)"} value={poll.options} onChange={(e) => setPoll({ ...poll, options: e.target.value })} aria-label="Poll options" />
            <div className="flex flex-wrap items-center gap-2">
              <Input className="w-40" type="number" min={1} max={6} placeholder="Correct option no." value={poll.correct} onChange={(e) => setPoll({ ...poll, correct: e.target.value })} aria-label="Correct option number" />
              <Button size="sm" disabled={a.busy || !poll.question || poll.options.split("\n").filter((o) => o.trim()).length < 2} onClick={addPoll}>Start poll</Button>
            </div>
          </div>
        </Card>
      </Section>

      <Section title="Feedback">
        <Card className="p-4 space-y-2 text-sm">
          <div className="flex flex-wrap gap-4">
            <span><Star size={14} className="inline text-amber-500" /> Session {fmt(f.session_avg, "/5")}</span>
            <span>Trainer {fmt(f.trainer_avg, "/5")}</span>
            <span>{f.count} ratings</span>
          </div>
          {f.comments.map((c, i) => <p key={i} className="rounded-lg bg-slate-50 px-3 py-2">“{c.text}” <span className="text-xs text-slate-500">{c.rating}/5</span></p>)}
          {!f.count && <p className="text-slate-500">Students who attended can rate this session from their schedule.</p>}
        </Card>
      </Section>
    </div>
  );
}

// ---------------------------------------------------------------- impact report
export function Impact({ ev }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/impact`), [ev.id]);
  const a = useAction();
  if (d.loading) return <Loading />;
  if (!d.data) return <Note msg={{ ok: false, text: d.err?.message }} />;
  const x = d.data;
  const t = x.tests;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-500">For college management: what the program delivered and what changed.</p>
        <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => a.run(() => downloadFile(`/lms/v1/wem/events/${ev.id}/impact/export`, "impact.xlsx"))}><Download size={14} /> Download workbook</Button>
      </div>
      <Note msg={a.msg} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile icon={Users} label="Attendance" value={fmt(x.attendance_pct, "%")} sub={`${x.met_attendance} of ${x.enrolled} met ${x.min_attendance_pct}% · ${x.sessions_held}/${x.sessions_planned} sessions held`} />
        <StatTile icon={BarChart3} label="Improvement" value={t.avg_gain === null ? "—" : `${t.avg_gain > 0 ? "+" : ""}${t.avg_gain}`} sub={`Pre ${fmt(t.avg_pre, "%")} → post ${fmt(t.avg_post, "%")} · ${t.improved} of ${t.took_both} improved`} tone="teal" />
        <StatTile icon={CalendarCheck} label="Certificates" value={x.certificates_total} sub={Object.entries(x.certificates).map(([k, v]) => `${v} ${k}`).join(" · ") || "none issued yet"} tone="amber" />
        <StatTile icon={Star} label="Feedback" value={fmt(x.feedback.session_avg, "/5")} sub={`${x.feedback.count} ratings · trainer ${fmt(x.feedback.trainer_avg, "/5")} · ${x.feedback.low} low`} />
      </div>
      <Section title="Sessions">
        <Table head={["Session", "Batch", "Trainer", "Present", "Attendance", "Rating"]} rows={x.sessions.map((s) => [
          <div key="s"><div className="font-medium">Day {s.day_no} · {s.code}</div><div className="text-xs text-slate-500">{s.name}</div></div>,
          s.batch || "All", s.trainer || "—", `${s.present}/${s.expected}`,
          s.held ? fmt(s.attendance_pct, "%") : <Badge tone="slate">upcoming</Badge>,
          s.feedback_count ? <span className={s.session_avg <= 2.5 ? "text-rose-600 font-medium" : ""}>{s.session_avg}/5 ({s.feedback_count})</span> : "—",
        ])} />
      </Section>
      <Section title="Trainers">
        <Table empty="No trainer ratings yet." head={["Trainer", "Ratings", "Average"]} rows={x.trainers.map((r) => [r.name, r.ratings, `${r.avg}/5`])} />
      </Section>
      {t.took_both > 0 && (
        <Section title="Score bands">
          <Table head={["Band", "Pre-test", "Post-test"]} rows={Object.keys(t.bands.pre).map((b) => [b, t.bands.pre[b], t.bands.post[b]])} />
        </Section>
      )}
    </div>
  );
}
