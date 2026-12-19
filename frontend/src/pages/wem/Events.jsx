// Events list (every role) and the create form (LARE admins).
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CalendarDays, Copy, MapPin, Plus, Users } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { EmptyState, Loading, PageHeader } from "../../components/ui/states.jsx";
import { ErrorBox, Note, ROLE_LABEL, Select, StateBadge, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

const PLATFORM = ["super_admin", "company_admin"];

export default function Events() {
  const { user } = useAuth();
  const isPlatform = (user?.roles || []).some((r) => PLATFORM.includes(r));
  const { data, err, loading, reload } = useLoad(() => wem.get("/events"));
  const [creating, setCreating] = useState(false);

  return (
    <div>
      <PageHeader
        title="Workshops & events"
        subtitle="Hands-on workshops, hackathons and project events"
        right={
          <div className="flex gap-2">
            {isPlatform && <Link to="/wem/staff"><Button variant="secondary" size="sm">College staff</Button></Link>}
            {user?.roles?.includes("super_admin") && <Link to="/wem/signatures"><Button variant="secondary" size="sm">Signatures</Button></Link>}
            {isPlatform && <Button size="sm" onClick={() => setCreating((v) => !v)}><Plus size={16} /> New event</Button>}
          </div>
        }
      />
      {creating && <CreateEvent onDone={() => { setCreating(false); reload(); }} />}
      <ErrorBox err={err} />
      {loading ? <Loading /> : !data?.length ? (
        <EmptyState
          title="No events yet"
          hint={isPlatform ? "Create an event to get started." : "When your college adds you to an event it will show here. Students join with the invite link from their coordinator."}
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.map((ev) => <EventCard key={ev.id} ev={ev} />)}
        </div>
      )}
    </div>
  );
}

function EventCard({ ev }) {
  const staff = (ev.my_roles || []).some((r) => r !== "student");
  const student = (ev.my_roles || []).includes("student");
  return (
    <Card className="p-5 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-display font-semibold text-lg text-ink-900">{ev.name}</h3>
          <p className="text-sm text-slate-500">{ev.college_name || ev.college_id}</p>
        </div>
        <StateBadge state={ev.state} />
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600">
        <span className="inline-flex items-center gap-1"><CalendarDays size={14} /> {fmtDate(ev.start_date, false)} – {fmtDate(ev.end_date, false)}</span>
        {ev.venue && <span className="inline-flex items-center gap-1"><MapPin size={14} /> {ev.venue}</span>}
        {ev.counts && <span className="inline-flex items-center gap-1"><Users size={14} /> {ev.counts.enrolled}/{ev.counts.roster} joined · {ev.counts.teams} teams</span>}
      </div>
      <p className="text-xs text-slate-500">You are: {(ev.my_roles || []).map((r) => ROLE_LABEL[r] || r).join(", ")}</p>
      <div className="flex flex-wrap gap-2 mt-auto">
        {student && <Link to={`/wem/events/${ev.id}`}><Button size="sm">Open</Button></Link>}
        {staff && <Link to={`/wem/events/${ev.id}/manage`}><Button size="sm" variant={student ? "secondary" : "primary"}>Manage</Button></Link>}
        {staff && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => navigator.clipboard?.writeText(`${location.origin}/wem/join/${ev.invite_code}`)}
            title="Copy the student invite link"
          >
            <Copy size={14} /> Invite link
          </Button>
        )}
      </div>
    </Card>
  );
}

function CreateEvent({ onDone }) {
  const nav = useNavigate();
  const colleges = useLoad(() => api.colleges().catch(() => []));
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({
    college_id: "", college_name: "", name: "", type: "workshop", branches: "",
    start_date: "", end_date: "", venue: "", description: "", code_prefix: "",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const list = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];

  const submit = async (e) => {
    e.preventDefault();
    const col = list.find((c) => c.id === f.college_id);
    const ev = await run(() => wem.post("/events", {
      ...f,
      college_name: f.college_name || col?.name || null,
      branches: f.branches.split(",").map((b) => b.trim()).filter(Boolean),
      code_prefix: f.code_prefix || null,
    }));
    if (ev) { onDone(); nav(`/wem/events/${ev.id}/manage`); }
  };

  return (
    <Card className="p-5 mb-6">
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
        <Field label="College">
          {list.length ? (
            <Select value={f.college_id} onChange={set("college_id")} required className="w-full">
              <option value="">Choose…</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          ) : (
            <Input value={f.college_id} onChange={set("college_id")} placeholder="College ID" required />
          )}
        </Field>
        <Field label="Event name"><Input value={f.name} onChange={set("name")} required minLength={3} /></Field>
        <Field label="Type">
          <Select value={f.type} onChange={set("type")} className="w-full">
            {[["workshop", "Workshop"], ["hackathon", "Hackathon"], ["bootcamp", "Bootcamp"], ["internship", "Internship"], ["crt", "CRT (campus recruitment training)"], ["fdp", "FDP (faculty development)"], ["sdp", "SDP (skill development)"], ["seminar", "Seminar"]].map(([t, l]) => <option key={t} value={t}>{l}</option>)}
          </Select>
        </Field>
        <Field label="Branches" hint="Comma separated, e.g. CSE, ECE"><Input value={f.branches} onChange={set("branches")} /></Field>
        <Field label="Start date"><Input type="date" value={f.start_date} onChange={set("start_date")} required /></Field>
        <Field label="End date"><Input type="date" value={f.end_date} onChange={set("end_date")} required /></Field>
        <Field label="Venue"><Input value={f.venue} onChange={set("venue")} /></Field>
        <Field label="Certificate number prefix" hint="Letters and digits, e.g. AIW"><Input value={f.code_prefix} onChange={set("code_prefix")} /></Field>
        <div className="md:col-span-2"><Field label="Description"><TextArea value={f.description} onChange={set("description")} /></Field></div>
        <div className="md:col-span-2 flex items-center gap-3">
          <Button disabled={busy}>Create event</Button>
          <Note msg={msg} />
        </div>
      </form>
    </Card>
  );
}
