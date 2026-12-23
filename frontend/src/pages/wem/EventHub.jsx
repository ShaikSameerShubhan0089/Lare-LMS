// Student view of one event: consent + name gate, then tabs for overview, team,
// workspace, attendance, quiz, results and certificate.
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Award, CalendarCheck, Crown, Download, MessageSquare, QrCode, Settings2, UserMinus } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import {
  ErrorBox, Note, Pct, Section, StateBadge, Table, Tabs, fmtDate, useAction, useLoad,
} from "./kit.jsx";
import Workspace from "./Workspace.jsx";
import SprintBoard from "./SprintBoard.jsx";
import ProjectDocs from "./ProjectDocs.jsx";
import Schedule from "./Schedule.jsx";
import ProjectTrack from "./ProjectTrack.jsx";

export default function EventHub() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") || "overview";
  const ev = useLoad(() => wem.get(`/events/${id}`), [id]);
  // Only students in this event have a /me record; staff would just get a 403.
  const enrolled = Boolean(ev.data?.my_enrollment);
  const me = useLoad(() => (enrolled ? wem.get(`/events/${id}/me`).catch(() => null) : Promise.resolve(null)), [id, enrolled]);

  if (ev.loading) return <Loading />;
  if (ev.err) return <ErrorBox err={ev.err} />;
  const e = ev.data;
  const staff = (e.my_roles || []).some((r) => r !== "student");
  if (!e.my_enrollment) {
    return (
      <div>
        <PageHeader title={e.name} />
        <Card className="p-6">
          <p className="text-slate-600">You are not a student in this event.</p>
          {staff && <Link to={`/wem/events/${id}/manage`}><Button className="mt-3">Open the manage console</Button></Link>}
        </Card>
      </div>
    );
  }
  if (!e.my_enrollment.consent) return <Consent ev={e} onDone={() => { ev.reload(); me.reload(); }} />;
  if (!e.my_enrollment.name_confirmed && me.data && !me.data.pending_name_change) {
    return <ConfirmName ev={e} me={me.data} onDone={() => { ev.reload(); me.reload(); }} />;
  }
  const teamId = me.data?.team_id;
  const tabs = [
    ["overview", "Overview"], ["team", "Team"], ["workspace", "Project & workspace"], ["board", "Sprint board"], ["reports", "Documents"], ["track", "Reviews & showcase"], ["schedule", "Schedule"], ["attendance", "Attendance"],
    ...(e.pre_assessment_id || e.post_assessment_id ? [["tests", "Pre/post tests"]] : []),
    ["quiz", "Quiz"], ["results", "Results"], ["certificate", "Certificate"],
  ];
  return (
    <div>
      <PageHeader
        title={e.name}
        subtitle={`${e.college_name || ""} · ${fmtDate(e.start_date, false)} – ${fmtDate(e.end_date, false)}`}
        right={
          <div className="flex gap-2 items-center">
            <StateBadge state={e.state} />
            <Link to={`/wem/messages?event=${id}`}><Button size="sm" variant="secondary"><MessageSquare size={14} /> Messages</Button></Link>
            {staff && <Link to={`/wem/events/${id}/manage`}><Button size="sm" variant="secondary"><Settings2 size={14} /> Manage</Button></Link>}
          </div>
        }
      />
      <Tabs tabs={tabs} value={tab} onChange={(t) => setParams({ tab: t })} />
      {tab === "overview" && <Overview ev={e} me={me.data} />}
      {tab === "team" && <TeamTab ev={e} teamId={teamId} onChange={me.reload} />}
      {tab === "workspace" && (teamId ? <Workspace eventId={id} teamId={teamId} ev={e} /> : <Card className="p-6 text-slate-600">Join or create a team first.</Card>)}
      {tab === "board" && (teamId ? <SprintBoard eventId={id} teamId={teamId} /> : <Card className="p-6 text-slate-600">Join or create a team first.</Card>)}
      {tab === "reports" && (teamId ? <ProjectDocs teamId={teamId} eventId={id} /> : <Card className="p-6 text-slate-600">Join or create a team first.</Card>)}
      {tab === "track" && (teamId ? <ProjectTrack ev={e} teamId={teamId} /> : <Card className="p-6 text-slate-600">Join or create a team first.</Card>)}
      {tab === "schedule" && <Schedule ev={e} />}
      {tab === "attendance" && <AttendanceTab ev={e} />}
      {tab === "tests" && <TestsTab ev={e} />}
      {tab === "quiz" && <QuizTab ev={e} />}
      {tab === "results" && <ResultsTab ev={e} />}
      {tab === "certificate" && <CertTab ev={e} />}
    </div>
  );
}

function Consent({ ev, onDone }) {
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-6 max-w-2xl">
      <h1 className="text-xl font-display font-bold mb-2">Before you start: your data in {ev.name}</h1>
      <ul className="list-disc pl-5 text-slate-700 space-y-1 text-sm">
        <li>We keep your name, roll number, branch, email and phone from your college roster.</li>
        <li>We record your attendance, team, project work, marks and messages for this event.</li>
        <li>Your team, trainers, mentors, judges and your college see what they need for the event. Other students see only your name and roll number.</li>
        <li>Certificates show your name, the event and dates; anyone with the number can verify them.</li>
        <li>Data is kept for {ev.rules?.retention_years || 3} years after the event and then deleted or anonymised. You can download a copy of your data at any time.</li>
      </ul>
      <Button className="mt-4" disabled={busy} onClick={() => run(() => wem.post(`/events/${ev.id}/me/consent`), { onDone })}>I agree</Button>
      <Note msg={msg} />
    </Card>
  );
}

function ConfirmName({ ev, me, onDone }) {
  const { busy, msg, run } = useAction();
  const [change, setChange] = useState(false);
  const [name, setName] = useState(me.student?.full_name || "");
  return (
    <Card className="p-6 max-w-xl">
      <h1 className="text-xl font-display font-bold mb-2">Is this your name as it should appear on your certificate?</h1>
      <p className="text-2xl font-display my-4">{me.student?.full_name}</p>
      {!change ? (
        <div className="flex gap-2">
          <Button disabled={busy} onClick={() => run(() => wem.post(`/events/${ev.id}/me/name`, { confirm: true }), { onDone })}>Yes, this is correct</Button>
          <Button variant="secondary" onClick={() => setChange(true)}>No, ask for a change</Button>
        </div>
      ) : (
        <div className="space-y-3">
          <Field label="Name as on your college ID card"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Button disabled={busy || name.trim().length < 2} onClick={() => run(() => wem.post(`/events/${ev.id}/me/name`, { confirm: false, requested_name: name }), { onDone })}>Send to the admin</Button>
        </div>
      )}
      <Note msg={msg} />
    </Card>
  );
}

function Overview({ ev, me }) {
  const today = useLoad(() => wem.get(`/events/${ev.id}/today`), [ev.id], { poll: 30000 });
  const att = useLoad(() => wem.get(`/events/${ev.id}/me/attendance`), [ev.id]);
  const r = ev.rules || {};
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <Card className="p-5 lg:col-span-2">
        <Section title="Today">
          {today.loading ? <Loading /> : !today.data?.length ? <p className="text-sm text-slate-500">No sessions today.</p> : (
            <ul className="divide-y divide-slate-100">
              {today.data.map((s) => (
                <li key={s.id} className="py-2 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">{s.name || s.code} {s.is_demo && <Badge tone="amber">Demo</Badge>}</p>
                    <p className="text-sm text-slate-500">{fmtDate(s.starts_at)} – {fmtDate(s.ends_at)}</p>
                  </div>
                  {s.status === "open"
                    ? <Link to={`/wem/checkin?s=${s.id}`}><Button size="sm"><QrCode size={14} /> Check in</Button></Link>
                    : <Badge tone="slate">{s.status}</Badge>}
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Key dates">
          <ul className="text-sm text-slate-700 space-y-1">
            <li>Team lock: {fmtDate(r.team_lock_at)}</li>
            <li>Project lock: {fmtDate(r.project_lock_at)}</li>
            <li>Submissions open: {fmtDate(r.submission_open_at)}</li>
            <li>Submission deadline: {fmtDate(r.submission_deadline)}</li>
          </ul>
        </Section>
      </Card>
      <Card className="p-5">
        <Section title="My attendance">
          {att.data ? (
            <div>
              <p className="text-3xl"><Pct value={att.data.pct} min={att.data.minimum} /></p>
              <p className="text-sm text-slate-500">{att.data.present} of {att.data.held} sessions · minimum {att.data.minimum}%</p>
              {att.data.below_minimum && <Note msg={{ ok: false, text: "Below the minimum for a certificate." }} />}
            </div>
          ) : <Loading />}
        </Section>
        <p className="text-sm text-slate-500">Roll number: <b>{me?.student?.roll_no}</b></p>
        {me?.pending_name_change && <p className="text-sm text-amber-700 mt-1">Name change requested: {me.pending_name_change}</p>}
        <a className="text-sm text-brand-600 mt-3 inline-block" href="#" onClick={async (e) => { e.preventDefault(); const d = await wem.get("/me/data"); const b = new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }); const u = URL.createObjectURL(b); const a = document.createElement("a"); a.href = u; a.download = "my-event-data.json"; a.click(); URL.revokeObjectURL(u); }}>Download my data</a>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- team
function TeamTab({ ev, teamId, onChange }) {
  const team = useLoad(() => (teamId ? wem.get(`/teams/${teamId}`) : Promise.resolve(null)), [teamId]);
  const invites = useLoad(() => wem.get(`/events/${ev.id}/invites`), [ev.id]);
  const { busy, msg, run } = useAction();
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const refresh = () => { onChange(); team.reload(); invites.reload(); };

  if (!teamId) {
    return (
      <div className="grid gap-5 md:grid-cols-2">
        <Card className="p-5">
          <Section title="Create a team">
            <p className="text-sm text-slate-500 mb-3">You become the Team Leader. Teams have {ev.rules.team_min}–{ev.rules.team_max} members.</p>
            <Field label="Team name (optional)"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <Button className="mt-3" disabled={busy} onClick={() => run(() => wem.post(`/events/${ev.id}/teams`, { name: name || null }), { onDone: refresh })}>Create team</Button>
          </Section>
          <Section title="Join with a team code">
            <div className="flex gap-2">
              <Input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="Code from your leader" />
              <Button disabled={busy || code.length < 4} onClick={() => run(() => wem.post(`/events/${ev.id}/teams/join`, { join_code: code }), { onDone: refresh })}>Join</Button>
            </div>
          </Section>
          <Note msg={msg} />
        </Card>
        <Card className="p-5">
          <Section title="Invites for you">
            {!invites.data?.length ? <p className="text-sm text-slate-500">No invites yet.</p> : invites.data.map((i) => (
              <div key={i.id} className="flex items-center justify-between gap-2 py-2 border-t border-slate-100 first:border-0">
                <div><p className="font-semibold">{i.team_code} {i.team_name && `· ${i.team_name}`}</p><p className="text-sm text-slate-500">Leader {i.leader} · {i.size} members</p></div>
                <div className="flex gap-1">
                  <Button size="sm" disabled={busy} onClick={() => run(() => wem.post(`/invites/${i.id}/accept`), { onDone: refresh })}>Accept</Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => run(() => wem.post(`/invites/${i.id}/decline`), { onDone: refresh })}>Decline</Button>
                </div>
              </div>
            ))}
          </Section>
        </Card>
      </div>
    );
  }
  if (team.loading) return <Loading />;
  if (team.err) return <ErrorBox err={team.err} />;
  return <TeamCard ev={ev} t={team.data} reload={refresh} />;
}

function TeamCard({ ev, t, reload }) {
  const { busy, msg, run } = useAction();
  const leader = t.leader_student_id === ev.my_student_id;
  const [q, setQ] = useState("");
  const [found, setFound] = useState([]);
  const [newName, setNewName] = useState(t.name || "");
  const roles = ["Team Lead", "AI/Prompt Engineer", "Backend and Database", "Frontend and Documentation", "Testing"];
  useEffect(() => {
    if (!leader || q.trim().length < 2) { setFound([]); return undefined; }
    const h = setTimeout(() => wem.get(`/events/${ev.id}/students/search?q=${encodeURIComponent(q)}`).then(setFound).catch(() => setFound([])), 250);
    return () => clearTimeout(h);
  }, [q, leader, ev.id]);
  const forming = t.status === "forming";
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <Card className="p-5 lg:col-span-2">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="font-display font-bold text-xl">{t.code}{t.name ? ` · ${t.name}` : ""}</h2>
            <p className="text-sm text-slate-500">{t.size}/{t.max} members · minimum {t.min} · mentor {t.mentor_name || "not assigned"}</p>
          </div>
          <Badge tone={forming ? "amber" : "teal"}>{t.status}</Badge>
        </div>
        <Table
          head={["Name", "Roll", "Role", ""]}
          rows={(t.members || []).map((m) => [
            <span key="n" className="inline-flex items-center gap-1">{m.is_leader && <Crown size={14} className="text-amber-500" />}{m.name}</span>,
            m.roll_no,
            leader ? (
              <select key="r" className="border border-slate-200 rounded px-2 py-1" value={m.role || ""} onChange={(e) => run(() => wem.put(`/teams/${t.id}/members/${m.student_id}/role`, { role: e.target.value }), { onDone: reload })}>
                <option value="">—</option>
                {roles.map((r) => <option key={r}>{r}</option>)}
              </select>
            ) : (m.role || "—"),
            leader && !m.is_leader && forming ? (
              <span key="a" className="flex gap-1">
                <Button size="sm" variant="ghost" title="Make leader" onClick={() => window.confirm(`Make ${m.name} the leader?`) && run(() => wem.post(`/teams/${t.id}/leader`, { student_id: m.student_id }), { onDone: reload })}><Crown size={14} /></Button>
                <Button size="sm" variant="ghost" title="Remove" onClick={() => window.confirm(`Remove ${m.name}?`) && run(() => wem.del(`/teams/${t.id}/members/${m.student_id}`, {}), { onDone: reload })}><UserMinus size={14} /></Button>
              </span>
            ) : "",
          ])}
        />
        <Note msg={msg} />
        {leader && forming && (
          <div className="flex flex-wrap gap-2 mt-4">
            <Button size="sm" disabled={busy || t.size < t.min} onClick={() => window.confirm("Lock the team? Only an admin can change it after this.") && run(() => wem.post(`/teams/${t.id}/lock`, {}), { onDone: reload, ok: "Team locked" })}>Lock team</Button>
            <Input className="max-w-xs h-9" value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Team name" />
            <Button size="sm" variant="secondary" onClick={() => run(() => wem.patch(`/teams/${t.id}`, { name: newName }), { onDone: reload })}>Rename</Button>
          </div>
        )}
        {!leader && forming && (
          <Button size="sm" variant="ghost" className="mt-3" onClick={() => window.confirm("Leave this team?") && run(() => wem.del(`/teams/${t.id}/members/${ev.my_student_id}`, {}), { onDone: reload })}>Leave team</Button>
        )}
      </Card>
      {leader && forming && (
        <Card className="p-5">
          <Section title="Add members">
            <p className="text-sm text-slate-500 mb-2">Share the team code <b className="font-mono">{t.join_code}</b>, or invite by name or roll number.</p>
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search classmates" />
            <ul className="mt-2">
              {found.map((s) => (
                <li key={s.id} className="flex justify-between items-center py-1.5 text-sm">
                  <span>{s.name} · {s.roll_no}{s.team ? ` · in ${s.team}` : ""}</span>
                  <Button size="sm" variant="secondary" disabled={!!s.team || busy} onClick={() => run(() => wem.post(`/teams/${t.id}/invites`, { student_id: s.id }), { onDone: reload, ok: "Invite sent" })}>Invite</Button>
                </li>
              ))}
            </ul>
          </Section>
          {t.invites?.length > 0 && (
            <Section title="Pending invites">
              {t.invites.map((i) => (
                <div key={i.id} className="flex justify-between text-sm py-1">
                  <span>{i.name}</span>
                  <button type="button" className="text-rose-600" onClick={() => run(() => wem.post(`/invites/${i.id}/cancel`), { onDone: reload })}>Cancel</button>
                </div>
              ))}
            </Section>
          )}
        </Card>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- attendance
function AttendanceTab({ ev }) {
  const a = useLoad(() => wem.get(`/events/${ev.id}/me/attendance`), [ev.id]);
  const { msg, run } = useAction();
  if (a.loading) return <Loading />;
  if (a.err) return <ErrorBox err={a.err} />;
  const d = a.data;
  return (
    <Card className="p-5">
      <div className="flex items-center gap-4 mb-4">
        <CalendarCheck className="text-brand-500" />
        <p><span className="text-2xl"><Pct value={d.pct} min={d.minimum} /></span> <span className="text-slate-500 text-sm">{d.present}/{d.held} sessions (minimum {d.minimum}%)</span></p>
      </div>
      <Note msg={msg} />
      <Table
        head={["Session", "When", "Status", ""]}
        rows={d.sessions.map((s) => [
          `${s.code}${s.is_demo ? " (demo)" : ""}`,
          fmtDate(s.starts_at),
          s.status === "cancelled" ? <Badge tone="slate">cancelled</Badge>
            : s.my_status ? <Badge tone={s.my_status === "present" ? "teal" : "rose"}>{s.my_status}</Badge>
              : s.status === "open" ? <Link to={`/wem/checkin?s=${s.id}`} className="text-brand-600 font-semibold">Check in</Link> : "—",
          s.correction ? `Correction ${s.correction.status}${s.correction.reason ? `: ${s.correction.reason}` : ""}`
            : s.can_request_correction ? (
              <button type="button" className="text-brand-600 text-sm" onClick={() => { const reason = window.prompt("Why should this be corrected? (e.g. I was present but my phone failed)"); if (reason) run(() => wem.post(`/sessions/${s.id}/corrections`, { reason }), { onDone: a.reload, ok: "Request sent" }); }}>Ask for correction</button>
            ) : "",
        ])}
      />
    </Card>
  );
}

// ---------------------------------------------------------------- quiz
function QuizTab({ ev }) {
  const st = useLoad(() => wem.get(`/events/${ev.id}/quiz`), [ev.id]);
  const [attempt, setAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const { busy, msg, run } = useAction();
  if (st.loading) return <Loading />;
  if (st.err) return <ErrorBox err={st.err} />;
  const s = st.data;
  if (!s.configured) return <Card className="p-6 text-slate-600">This event has no quiz.</Card>;
  if (s.attempt?.submitted) return <Card className="p-6">Quiz submitted. Your score: <b>{Math.round(s.attempt.percentage ?? 0)}%</b></Card>;
  if (!attempt) {
    return (
      <Card className="p-6">
        <p className="mb-3 text-slate-600">{s.open ? "The quiz is open. You can take it once." : "The quiz is not open yet."}</p>
        <Button disabled={!s.open || busy} onClick={() => run(async () => { const r = await wem.post(`/events/${ev.id}/quiz/start`); setAttempt(r); return r; })}>Start quiz</Button>
        <Note msg={msg} />
      </Card>
    );
  }
  const opt = (o, i) => (typeof o === "string" ? { id: String.fromCharCode(97 + i), text: o } : { id: o.id ?? o.key ?? String(i), text: o.text ?? o.label ?? String(o.id) });
  return (
    <Card className="p-6 space-y-5">
      {attempt.time_limit_min && <p className="text-sm text-amber-700">Time limit: {attempt.time_limit_min} minutes</p>}
      {(attempt.items || []).map((it, n) => (
        <div key={it.id}>
          <p className="font-semibold mb-2">{n + 1}. {it.prompt}</p>
          {(it.options || []).length ? (it.options.map(opt).map((o) => (
            <label key={o.id} className="flex items-center gap-2 py-1 text-sm">
              <input type="radio" name={it.id} checked={answers[it.id]?.option === o.id} onChange={() => setAnswers({ ...answers, [it.id]: { option: o.id } })} />
              {o.text}
            </label>
          ))) : (
            <Input value={answers[it.id]?.text || ""} onChange={(e) => setAnswers({ ...answers, [it.id]: { text: e.target.value } })} />
          )}
        </div>
      ))}
      <Button disabled={busy} onClick={() => window.confirm("Submit your answers? You cannot change them later.") && run(() => wem.post(`/events/${ev.id}/quiz/submit`, { answers }), { onDone: () => { setAttempt(null); st.reload(); } })}>Submit</Button>
      <Note msg={msg} />
    </Card>
  );
}

// ---------------------------------------------------------------- pre/post tests
function TestsTab({ ev }) {
  const st = useLoad(() => wem.get(`/events/${ev.id}/tests`), [ev.id]);
  const [run1, setRun1] = useState(null); // { kind, attempt }
  const [answers, setAnswers] = useState({});
  const { busy, msg, run } = useAction();
  if (st.loading) return <Loading />;
  if (st.err) return <ErrorBox err={st.err} />;
  const s = st.data;
  const opt = (o, i) => (typeof o === "string" ? { id: String.fromCharCode(97 + i), text: o } : { id: o.id ?? o.key ?? String(i), text: o.text ?? o.label ?? String(o.id) });
  if (run1) {
    return (
      <Card className="p-6 space-y-5">
        <p className="font-semibold">{run1.kind === "pre" ? "Pre-test" : "Post-test"}</p>
        {run1.attempt.time_limit_min && <p className="text-sm text-amber-700">Time limit: {run1.attempt.time_limit_min} minutes</p>}
        {(run1.attempt.items || []).map((it, n) => (
          <div key={it.id}>
            <p className="font-semibold mb-2">{n + 1}. {it.prompt}</p>
            {(it.options || []).length ? (it.options.map(opt).map((o) => (
              <label key={o.id} className="flex items-center gap-2 py-1 text-sm">
                <input type="radio" name={it.id} checked={answers[it.id]?.option === o.id} onChange={() => setAnswers({ ...answers, [it.id]: { option: o.id } })} />
                {o.text}
              </label>
            ))) : (
              <Input value={answers[it.id]?.text || ""} onChange={(e) => setAnswers({ ...answers, [it.id]: { text: e.target.value } })} />
            )}
          </div>
        ))}
        <Button disabled={busy} onClick={() => window.confirm("Submit your answers? You cannot change them later.") && run(() => wem.post(`/events/${ev.id}/tests/${run1.kind}/submit`, { answers }), { onDone: () => { setRun1(null); setAnswers({}); st.reload(); } })}>Submit</Button>
        <Note msg={msg} />
      </Card>
    );
  }
  const card = (kind, label, hint) => {
    const t = s[kind];
    if (!t.configured) return null;
    return (
      <Card className="p-5">
        <p className="font-semibold">{label}</p>
        <p className="text-sm text-slate-500 mt-1">{hint}</p>
        {t.submitted ? (
          <p className="mt-3">Your score: <b>{Math.round(t.percentage ?? 0)}%</b></p>
        ) : (
          <>
            <p className="mt-3 text-sm text-slate-600">{t.open ? "Open now. You can take it once." : "Not open yet."}</p>
            <Button className="mt-3" disabled={!t.open || busy} onClick={() => run(async () => { const r = await wem.post(`/events/${ev.id}/tests/${kind}/start`); setRun1({ kind, attempt: r }); return r; })}>Start</Button>
          </>
        )}
      </Card>
    );
  };
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2">
        {card("pre", "Pre-test", "Taken before the training starts, to see where you begin.")}
        {card("post", "Post-test", "Taken after the training, to see how far you have come.")}
      </div>
      {s.gain != null && (
        <Card className="p-5">
          <p>Improvement: <b className={s.gain >= 0 ? "text-teal-600" : "text-rose-600"}>{s.gain > 0 ? "+" : ""}{s.gain} points</b> ({Math.round(s.pre.percentage)}% → {Math.round(s.post.percentage)}%)</p>
        </Card>
      )}
      <Note msg={msg} />
    </div>
  );
}

// ---------------------------------------------------------------- results
function ResultsTab({ ev }) {
  const mine = useLoad(() => wem.get(`/events/${ev.id}/me/marks`), [ev.id]);
  const lb = useLoad(() => wem.get(`/events/${ev.id}/leaderboard`), [ev.id]);
  if (mine.loading) return <Loading />;
  if (mine.err) return <Card className="p-6 text-slate-600">{mine.err.code === "RESULTS_NOT_PUBLISHED" ? "Results are not published yet." : mine.err.message}</Card>;
  const m = mine.data;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card className="p-5">
        <Section title="My marks">
          {m.team && <p className="mb-2">Team {m.team.team_code} · rank <b>{m.team.rank}</b> · {m.team.team_total} marks</p>}
          <Table
            head={["Criterion", "Marks", "Out of"]}
            rows={m.rubric.map((c) => {
              const v = c.scope === "individual" ? m.me?.individual?.[c.id] : m.team?.criteria?.[c.id];
              return [c.name, v == null ? "—" : Math.round(v * 10) / 10, c.max_marks];
            })}
          />
          {m.me && <p className="mt-2 font-semibold">Total: {Math.round((m.me.total ?? 0) * 10) / 10} / {m.max_total}</p>}
        </Section>
      </Card>
      <Card className="p-5">
        <Section title="Leaderboard">
          {lb.data?.leaderboard ? (
            <Table head={["Rank", "Team", "Name", "Score"]} rows={lb.data.leaderboard.slice(0, 20).map((t) => [t.rank, t.team_code, t.name || "—", Math.round(t.rank_score * 10) / 10])} />
          ) : <ErrorBox err={lb.err} />}
        </Section>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- certificate
function CertTab({ ev }) {
  const c = useLoad(() => wem.get(`/events/${ev.id}/me/certificates`), [ev.id]);
  const { msg, run } = useAction();
  if (c.loading) return <Loading />;
  if (!c.data?.length) return <Card className="p-6 text-slate-600">No certificate yet. Certificates are issued after results are published, to students who meet the attendance, submission and demo rules.</Card>;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {c.data.map((x) => (
        <Card key={x.id} className="p-5">
          <Award className="text-amber-500 mb-2" />
          <h3 className="font-display font-semibold">{x.title}</h3>
          <p className="text-sm text-slate-500">No. {x.certificate_no} · {fmtDate(x.issued_at, false)}</p>
          {x.revoked_at ? <Badge tone="rose">Revoked</Badge> : (
            <div className="flex gap-2 mt-3">
              <Button size="sm" onClick={() => run(() => wem.download(`/certificates/${x.id}/pdf`, `${x.certificate_no}.pdf`))}><Download size={14} /> PDF</Button>
              <Link to={`/wem/verify/${x.certificate_no}`}><Button size="sm" variant="secondary">Verify page</Button></Link>
            </div>
          )}
        </Card>
      ))}
      <Note msg={msg} />
    </div>
  );
}
