// A student's own schedule for an offline program: their batch's sessions with
// room and trainer, shared material, live polls, and a rating once they attended.
import { useState } from "react";
import { Star } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, Note, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

function Stars({ value, onChange, label }) {
  return (
    <div className="flex items-center gap-1" role="radiogroup" aria-label={label}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${n} of 5`}
          onClick={() => onChange(n)} className="p-0.5">
          <Star size={22} className={n <= value ? "fill-amber-400 text-amber-500" : "text-slate-300"} />
        </button>
      ))}
    </div>
  );
}

function Feedback({ ev, s, onDone }) {
  const [f, setF] = useState({ session_rating: 0, trainer_rating: 0, comment: "" });
  const a = useAction();
  return (
    <div className="mt-3 rounded-xl bg-slate-50 p-3 space-y-2">
      <div className="text-sm font-medium">Rate this session</div>
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
        <div><div className="text-xs text-slate-500">Session</div><Stars label="Session rating" value={f.session_rating} onChange={(v) => setF({ ...f, session_rating: v })} /></div>
        {s.trainer_id && <div><div className="text-xs text-slate-500">Trainer</div><Stars label="Trainer rating" value={f.trainer_rating} onChange={(v) => setF({ ...f, trainer_rating: v })} /></div>}
      </div>
      <TextArea rows={2} placeholder="What worked, what to change (optional, your name is not shown)" value={f.comment} onChange={(e) => setF({ ...f, comment: e.target.value })} aria-label="Comment" />
      <Note msg={a.msg} />
      <Button size="sm" disabled={a.busy || !f.session_rating || (s.trainer_id && !f.trainer_rating)}
        onClick={() => a.run(() => wem.post(`/events/${ev.id}/sessions/${s.id}/feedback`, {
          ...f, trainer_rating: f.trainer_rating || f.session_rating,
        }), { onDone })}>Send rating</Button>
    </div>
  );
}

function Poll({ ev, p, onDone }) {
  const a = useAction();
  return (
    <div className="mt-3 rounded-xl border border-brand-500/20 p-3">
      <div className="text-sm font-medium">{p.question}</div>
      <div className="mt-2 flex flex-wrap gap-2">
        {p.options.map((o, i) => (
          <Button key={i} size="sm" variant={p.my_vote === i ? "primary" : "secondary"} disabled={a.busy || p.my_vote !== undefined && p.my_vote !== null}
            onClick={() => a.run(() => wem.post(`/events/${ev.id}/polls/${p.id}/vote`, { option: i }), { onDone })}>{o}</Button>
        ))}
      </div>
      {p.my_vote !== undefined && p.my_vote !== null && <p className="mt-1 text-xs text-slate-500">Answer sent.</p>}
      <Note msg={a.msg} />
    </div>
  );
}

export default function Schedule({ ev }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/me/schedule`), [ev.id], { poll: 30000 });
  if (d.loading) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  const x = d.data;
  if (!x.published) return <Card className="p-6 text-slate-600">The schedule has not been published yet. You will get a notification when it is.</Card>;
  return (
    <div className="space-y-3">
      {x.batch && <p className="text-sm text-slate-500">You are in batch <b>{x.batch}</b>.</p>}
      {x.sessions.map((s) => (
        <Card key={s.id} className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="font-medium text-ink-900">Day {s.day_no} · {s.code}{s.name ? ` · ${s.name}` : ""}</div>
              <div className="text-xs text-slate-500">{fmtDate(s.starts_at)} to {fmtDate(s.ends_at)} · {s.room || "room to be announced"}{s.trainer_name ? ` · ${s.trainer_name}` : ""}</div>
            </div>
            <div className="flex gap-1.5">
              {s.status === "cancelled" && <Badge tone="rose">Cancelled</Badge>}
              {s.attended && <Badge tone="teal">Attended</Badge>}
              {s.feedback_given && <Badge tone="slate">Rated</Badge>}
            </div>
          </div>
          {s.materials.length > 0 && (
            <ul className="mt-2 space-y-1 text-sm">
              {s.materials.map((m) => <li key={m.id}><a href={m.url} target="_blank" rel="noreferrer noopener" className="text-brand-600 underline break-all">{m.title}</a></li>)}
            </ul>
          )}
          {s.polls.map((p) => <Poll key={p.id} ev={ev} p={p} onDone={d.reload} />)}
          {s.can_feedback && <Feedback ev={ev} s={s} onDone={d.reload} />}
        </Card>
      ))}
      {!x.sessions.length && <Card className="p-6 text-slate-600">No sessions for your batch yet.</Card>}
    </div>
  );
}
