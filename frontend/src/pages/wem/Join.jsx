// Public invite page (/wem/join/:code): event details, roll-number claim with an
// emailed code (FR-ONB-1/2), and "I am not listed" (FR-ONB-4). When the event
// takes walk-ins (workshops at colleges without an MOU), a student who is not
// on the roster registers here and proves their email with a code.
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CalendarDays, MapPin, ShieldCheck } from "lucide-react";
import { tokens, wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, Note, StateBadge, fmtDate, useAction, useLoad } from "./kit.jsx";

export default function Join() {
  const { code } = useParams();
  const nav = useNavigate();
  const { user, reload } = useAuth();
  const page = useLoad(() => wem.get(`/public/events/${code}`), [code]);
  const status = useLoad(() => (user ? wem.get(`/invite/${code}/status`) : Promise.resolve(null)), [code, user?.id]);
  const [step, setStep] = useState("roll");
  const [roll, setRoll] = useState("");
  const [otp, setOtp] = useState("");
  const [sent, setSent] = useState(null);
  const [notListed, setNotListed] = useState(false);
  const { busy, msg, run } = useAction();
  const ev = page.data;

  useEffect(() => {
    if (status.data?.enrolled) nav(`/wem/events/${status.data.event_id}`, { replace: true });
  }, [status.data, nav]);

  const start = (e) => {
    e.preventDefault();
    run(async () => {
      const r = await wem.post(`/public/events/${code}/claim/start`, { roll_no: roll });
      setSent(r);
      setStep("code");
      return r;
    });
  };

  const verify = (e) => {
    e.preventDefault();
    run(async () => {
      const r = await wem.post(`/public/events/${code}/claim/verify`, { roll_no: roll, code: otp });
      if (r.tokens?.access_token) tokens.set(r.tokens);
      await reload();
      nav(`/wem/events/${r.event_id}`);
      return r;
    });
  };

  if (page.loading) return <Shell><Loading /></Shell>;
  if (page.err) return <Shell><ErrorBox err={page.err} /></Shell>;

  return (
    <Shell>
      <Card className="p-6 mb-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm text-slate-500">{ev.college_name}</p>
            <h1 className="text-2xl font-display font-bold text-ink-900">{ev.name}</h1>
          </div>
          <StateBadge state={ev.state} />
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600 mt-2">
          <span className="inline-flex items-center gap-1"><CalendarDays size={14} /> {fmtDate(ev.start_date, false)} – {fmtDate(ev.end_date, false)}</span>
          {ev.venue && <span className="inline-flex items-center gap-1"><MapPin size={14} /> {ev.venue}</span>}
        </div>
        {ev.description && <p className="mt-3 text-slate-700 whitespace-pre-line">{ev.description}</p>}
        <p className="mt-3 text-sm text-slate-500">
          Teams of {ev.rules.team_min}–{ev.rules.team_max}. Attendance of at least {ev.rules.min_attendance_pct}% is needed for a certificate.
        </p>
      </Card>

      {status.data?.request && (
        <Note msg={{ ok: status.data.request.status !== "rejected", text: `Your request to be added (${status.data.request.roll_no}) is ${status.data.request.status}${status.data.request.reason ? `: ${status.data.request.reason}` : ""}.` }} />
      )}

      {!notListed ? (
        <Card className="p-6 mb-5">
          <h2 className="font-display font-semibold text-lg mb-1">Join this event</h2>
          <p className="text-sm text-slate-500 mb-4">Enter your roll number. We email a code to the address your college gave.</p>
          {step === "roll" ? (
            <form onSubmit={start} className="space-y-3">
              <Field label="Roll number"><Input value={roll} onChange={(e) => setRoll(e.target.value.toUpperCase())} required autoFocus /></Field>
              <Button disabled={busy || !roll} className="w-full">Send code</Button>
            </form>
          ) : (
            <form onSubmit={verify} className="space-y-3">
              <p className="text-sm text-slate-600">We sent a 6-digit code to <b>{sent?.sent_to}</b>.</p>
              {sent?.dev_code && <p className="text-xs text-amber-700">Dev code: {sent.dev_code}</p>}
              <Field label="Code"><Input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} required autoFocus /></Field>
              <Button disabled={busy || otp.length !== 6} className="w-full"><ShieldCheck size={16} /> Verify and join</Button>
              <button type="button" className="text-sm text-slate-500 w-full" onClick={() => { setStep("roll"); setOtp(""); }}>Use a different roll number</button>
            </form>
          )}
          <Note msg={msg} />
          {msg && !msg.ok && ["ROLL_NOT_FOUND", "STUDENT_NOT_FOUND", "NOT_IN_ROSTER"].includes(msg.code) && (
            <p className="text-sm mt-2">Not on the list? <button type="button" className="text-brand-600 font-semibold" onClick={() => setNotListed(true)}>Ask to be added</button></p>
          )}
          {ev.walkin ? (
            <p className="text-sm text-slate-500 mt-4">
              Not on the list?{" "}
              <button type="button" className="text-brand-600 font-semibold" onClick={() => setNotListed(true)}>Register for this event</button>
            </p>
          ) : (
            <p className="text-sm text-slate-500 mt-4">
              Roll number not found or no access to that email?{" "}
              <button type="button" className="text-brand-600 font-semibold" onClick={() => setNotListed(true)}>I am not listed</button>
            </p>
          )}
        </Card>
      ) : (
        ev.walkin ? (
          <WalkIn code={code} ev={ev} user={user} onBack={() => setNotListed(false)}
                  onRoster={(r, rollNo) => { setRoll(rollNo); setSent(r); setStep("code"); setNotListed(false); }}
                  onJoined={async (r) => { if (r.tokens?.access_token) tokens.set(r.tokens); await reload(); nav(`/wem/events/${r.event_id}`); }} />
        ) : (
          <NotListed code={code} user={user} onBack={() => setNotListed(false)} onSent={() => status.reload()} />
        )
      )}

      {ev.schedule?.length > 0 && (
        <Card className="p-6 mb-5">
          <h2 className="font-display font-semibold mb-2">Schedule</h2>
          <ul className="text-sm divide-y divide-slate-100">
            {ev.schedule.map((s, i) => (
              <li key={i} className="py-1.5 flex justify-between gap-3">
                <span>Day {s.day_no} · {s.name || s.code}{s.is_demo ? " · Demo" : ""}</span>
                <span className="text-slate-500">{fmtDate(s.starts_at)}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {ev.announcements?.length > 0 && (
        <Card className="p-6">
          <h2 className="font-display font-semibold mb-2">Announcements</h2>
          {ev.announcements.map((a, i) => (
            <div key={i} className="py-2 border-t border-slate-100 first:border-0">
              <p className="whitespace-pre-line">{a.body}</p>
              {a.body_te && <p className="whitespace-pre-line text-slate-600 mt-1">{a.body_te}</p>}
              <p className="text-xs text-slate-500 mt-1">{a.by} · {fmtDate(a.at)}</p>
            </div>
          ))}
        </Card>
      )}
    </Shell>
  );
}

function WalkIn({ code, ev, user, onBack, onRoster, onJoined }) {
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({ roll_no: "", full_name: user?.full_name || "", branch: "", year: "", section: "", email: user?.email || "", phone: "" });
  const [sent, setSent] = useState(null);
  const [otp, setOtp] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const start = (e) => {
    e.preventDefault();
    run(async () => {
      const body = { ...f, roll_no: f.roll_no.trim().toUpperCase(), year: f.year ? Number(f.year) : null,
                     branch: f.branch || null, section: f.section || null };
      const r = await wem.post(`/public/events/${code}/walkin/start`, body);
      if (r.on_roster) onRoster(r, body.roll_no);   // already listed: the code went to the roster email
      else setSent(r);
      return r;
    });
  };
  const verify = (e) => {
    e.preventDefault();
    run(async () => {
      const r = await wem.post(`/public/events/${code}/walkin/verify`, { email: f.email.trim(), code: otp });
      await onJoined(r);
      return r;
    });
  };
  if (sent) {
    return (
      <Card className="p-6 mb-5">
        <h2 className="font-display font-semibold text-lg mb-1">Check your email</h2>
        <form onSubmit={verify} className="space-y-3">
          <p className="text-sm text-slate-600">We sent a 6-digit code to <b>{sent.sent_to}</b>. You are added to the event once you enter it.</p>
          {sent.dev_code && <p className="text-xs text-amber-700">Dev code: {sent.dev_code}</p>}
          <Field label="Code"><Input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} required autoFocus /></Field>
          <Button disabled={busy || otp.length !== 6} className="w-full"><ShieldCheck size={16} /> Verify and join</Button>
          <button type="button" className="text-sm text-slate-500 w-full" onClick={() => { setSent(null); setOtp(""); }}>Change my details</button>
        </form>
        <Note msg={msg} />
      </Card>
    );
  }
  return (
    <Card className="p-6 mb-5">
      <h2 className="font-display font-semibold text-lg mb-1">Register for this event</h2>
      <p className="text-sm text-slate-500 mb-4">Use your own email: the code and your certificate go there.</p>
      <form onSubmit={start} className="grid gap-3 md:grid-cols-2">
        <Field label="Roll number"><Input value={f.roll_no} onChange={set("roll_no")} required autoFocus /></Field>
        <Field label="Full name (as on ID card)"><Input value={f.full_name} onChange={set("full_name")} required minLength={2} /></Field>
        <Field label="Department">
          {ev.departments?.length ? (
            <select value={f.branch} onChange={set("branch")} required
                    className="w-full rounded-xl border border-slate-200 bg-surface px-3 py-2 text-sm">
              <option value="">Choose…</option>
              {ev.departments.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          ) : <Input value={f.branch} onChange={set("branch")} placeholder="e.g. CSE" />}
        </Field>
        <Field label="Year"><Input type="number" min={1} max={6} value={f.year} onChange={set("year")} required /></Field>
        <Field label="Section"><Input value={f.section} onChange={set("section")} /></Field>
        <Field label="Email"><Input type="email" value={f.email} onChange={set("email")} required /></Field>
        <Field label="Mobile number"><Input type="tel" inputMode="tel" autoComplete="tel" placeholder="10-digit mobile" value={f.phone} onChange={set("phone")} required pattern="[+]?[0-9 -]{10,16}" title="Enter a 10-digit mobile number" /></Field>
        <div className="md:col-span-2 flex gap-2 items-center">
          <Button disabled={busy}>Send code</Button>
          <Button type="button" variant="ghost" onClick={onBack}>Back</Button>
        </div>
      </form>
      <Note msg={msg} />
    </Card>
  );
}

function NotListed({ code, user, onBack, onSent }) {
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({ roll_no: "", full_name: user?.full_name || "", branch: "", year: "", section: "", email: user?.email || "", phone: "", note: "" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  if (!user) {
    return (
      <Card className="p-6 mb-5">
        <h2 className="font-display font-semibold text-lg mb-2">I am not listed</h2>
        <p className="text-sm text-slate-600 mb-4">Sign in or create a LARE Learn account first, then send your details to the event admin.</p>
        <div className="flex gap-2">
          <Link to={`/learn/login?next=/wem/join/${code}`}><Button>Sign in</Button></Link>
          <Link to={`/learn/register?next=/wem/join/${code}`}><Button variant="secondary">Create account</Button></Link>
          <Button variant="ghost" onClick={onBack}>Back</Button>
        </div>
      </Card>
    );
  }
  const submit = (e) => {
    e.preventDefault();
    run(() => wem.post(`/invite/${code}/not-listed`, { ...f, year: f.year ? Number(f.year) : null }),
      { ok: "Sent. The event admin will review your request.", onDone: onSent });
  };
  return (
    <Card className="p-6 mb-5">
      <h2 className="font-display font-semibold text-lg mb-3">I am not listed</h2>
      <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
        <Field label="Roll number"><Input value={f.roll_no} onChange={set("roll_no")} required /></Field>
        <Field label="Full name (as on ID card)"><Input value={f.full_name} onChange={set("full_name")} required /></Field>
        <Field label="Branch"><Input value={f.branch} onChange={set("branch")} /></Field>
        <Field label="Year"><Input type="number" min={1} max={6} value={f.year} onChange={set("year")} /></Field>
        <Field label="Section"><Input value={f.section} onChange={set("section")} /></Field>
        <Field label="College email"><Input type="email" value={f.email} onChange={set("email")} required /></Field>
        <Field label="Phone"><Input value={f.phone} onChange={set("phone")} required /></Field>
        <Field label="Note"><Input value={f.note} onChange={set("note")} /></Field>
        <div className="md:col-span-2 flex gap-2 items-center">
          <Button disabled={busy}>Send request</Button>
          <Button type="button" variant="ghost" onClick={onBack}>Back</Button>
        </div>
      </form>
      <Note msg={msg} />
    </Card>
  );
}

function Shell({ children }) {
  return (
    <div className="min-h-screen bg-brand-canvas">
      <div className="max-w-2xl mx-auto px-4 py-8">
        <Link to="/" className="font-display font-bold text-brand-600">LARE</Link>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  );
}
