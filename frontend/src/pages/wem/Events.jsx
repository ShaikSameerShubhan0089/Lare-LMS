// Events list (every role) and the create form. LARE admins create for any
// college; at a college the Principal, Dean and college admin create any
// activity, an HOD creates for their department and a cell chairperson
// creates their cell's activities (these wait for the Principal's approval).
// LARE outreach staff create for colleges without an MOU (/outreach); the
// outreach page opens this form with ?new=<college id>.
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { CalendarDays, ClipboardCheck, Copy, MapPin, Plus, Users } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { EmptyState, Loading, PageHeader } from "../../components/ui/states.jsx";
import { ACTIVITY_GROUPS, ErrorBox, Note, ROLE_LABEL, Select, StateBadge, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

const PLATFORM = ["super_admin", "company_admin"];

export default function Events() {
  const { user } = useAuth();
  const isPlatform = (user?.roles || []).some((r) => PLATFORM.includes(r));
  const { data, err, loading, reload } = useLoad(() => wem.get("/events"));
  const cr = useLoad(() => wem.get("/me/creatable").catch(() => null));
  const [params, setParams] = useSearchParams();
  const preset = params.get("new") || "";
  const [creating, setCreating] = useState(!!preset);
  const mine = cr.data?.colleges || [];
  const canCreate = isPlatform || mine.some((c) => c.types.length);
  const isHead = mine.some((c) => c.head);
  const isIqac = mine.some((c) => c.iqac);
  const isHod = !isHead && mine.some((c) => c.hod);

  return (
    <div>
      <PageHeader
        title="Workshops & events"
        subtitle="Hands-on workshops, hackathons and project events"
        right={
          <div className="flex gap-2">
            {(isHead || isIqac || isPlatform) && <Link to="/wem/iqac"><Button variant="secondary" size="sm"><ClipboardCheck size={14} /> {isHead || isPlatform ? "Approvals & IQAC files" : "IQAC files"}</Button></Link>}
            {(isPlatform || isHead || isHod) && <Link to="/wem/staff"><Button variant="secondary" size="sm">{isHod && !isPlatform ? "Department staff" : "College staff"}</Button></Link>}
            {user?.roles?.includes("super_admin") && <Link to="/wem/signatures"><Button variant="secondary" size="sm">Signatures</Button></Link>}
            {canCreate && <Button size="sm" onClick={() => setCreating((v) => !v)}><Plus size={16} /> New activity</Button>}
          </div>
        }
      />
      {creating && !cr.loading && <CreateEvent cr={cr.data} preset={preset} isPlatform={isPlatform}
                                              onDone={() => { setCreating(false); if (preset) setParams({}); reload(); }} />}
      <ErrorBox err={err} />
      {loading ? <Loading /> : !data?.length ? (
        <EmptyState
          title="No events yet"
          hint={canCreate ? "Create an activity to get started." : "When your college adds you to an event it will show here. Students join with the invite link from their coordinator."}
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
        <div className="flex flex-col items-end gap-1">
          <StateBadge state={ev.state} />
          <ApprovalBadge a={ev.approval} />
        </div>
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

export function ApprovalBadge({ a }) {
  if (!a || a.status === "approved") return null;
  const tone = a.status === "pending" ? "bg-amber-500/15 text-amber-700" : "bg-rose-500/15 text-rose-700";
  return <span className={`text-xs font-semibold rounded-full px-2 py-0.5 ${tone}`}>{a.status === "pending" ? "Waiting for approval" : "Sent back"}</span>;
}

function CreateEvent({ cr, onDone, preset = "", isPlatform = false }) {
  const nav = useNavigate();
  const colleges = useLoad(() => api.colleges().catch(() => []));
  // LARE admins also run the colleges without an MOU; those are not in the institution records.
  const outreach = useLoad(() => (isPlatform ? wem.get("/outreach/colleges").catch(() => []) : Promise.resolve([])), [isPlatform]);
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({
    college_id: preset, college_name: "", name: "", type: "workshop", branches: "",
    start_date: "", end_date: "", venue: "", description: "", code_prefix: "",
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const partners = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];
  const noMou = (outreach.data || []).filter((c) => c.status === "outreach").map((c) => ({ id: c.id, name: `${c.name} (no MOU)` }));
  const all = [...partners, ...noMou];
  const anyCollege = !cr || cr.any_college;
  const mine = (cr?.colleges || []).filter((c) => c.types.length);
  const list = anyCollege ? all : mine.map((c) => ({
    id: c.college_id, name: c.outreach ? `${c.name} (no MOU)` : all.find((x) => x.id === c.college_id)?.name || c.name || c.college_id,
  }));
  const collegeId = f.college_id || (!anyCollege && mine.length === 1 ? mine[0].college_id : "");
  const rule = anyCollege ? null : mine.find((c) => c.college_id === collegeId) || null;
  const allowed = rule ? new Set(rule.types) : null;
  const groups = ACTIVITY_GROUPS.map(([g, l]) => [g, allowed ? l.filter(([t]) => allowed.has(t)) : l]).filter(([, l]) => l.length);
  const type = allowed && !allowed.has(f.type) ? groups[0]?.[1][0][0] || f.type : f.type;

  const submit = async (e) => {
    e.preventDefault();
    const col = list.find((c) => c.id === collegeId);
    const ev = await run(() => wem.post("/events", {
      ...f, college_id: collegeId, type,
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
            <Select value={collegeId} onChange={set("college_id")} required className="w-full">
              <option value="">Choose…</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          ) : (
            <Input value={f.college_id} onChange={set("college_id")} placeholder="College ID" required />
          )}
        </Field>
        <Field label="Event name"><Input value={f.name} onChange={set("name")} required minLength={3} /></Field>
        <Field label="Type">
          <Select value={type} onChange={set("type")} className="w-full">
            {groups.map(([g, l]) => (
              <optgroup key={g} label={g}>{l.map(([t, lb]) => <option key={t} value={t}>{lb}</option>)}</optgroup>
            ))}
          </Select>
        </Field>
        {rule?.branches ? (
          <Field label="Department" hint="An HOD creates activities for their own department."><Input value={rule.branches.join(", ")} disabled /></Field>
        ) : (
          <Field label="Branches" hint="Comma separated, e.g. CSE, ECE. Leave empty for the whole college."><Input value={f.branches} onChange={set("branches")} /></Field>
        )}
        <Field label="Start date"><Input type="date" value={f.start_date} onChange={set("start_date")} required /></Field>
        <Field label="End date"><Input type="date" value={f.end_date} onChange={set("end_date")} required /></Field>
        <Field label="Venue"><Input value={f.venue} onChange={set("venue")} /></Field>
        <Field label="Certificate number prefix" hint="Letters and digits, e.g. AIW"><Input value={f.code_prefix} onChange={set("code_prefix")} /></Field>
        <div className="md:col-span-2"><Field label="Description"><TextArea value={f.description} onChange={set("description")} /></Field></div>
        {rule?.needs_approval && (
          <p className="md:col-span-2 text-sm rounded-xl bg-amber-500/10 text-amber-800 px-3.5 py-2.5">
            You are creating this as {rule.as === "hod" ? "the HOD" : "a cell chairperson"}. It stays in Draft until the Principal (or Dean)
            approves it. The approval is recorded as the permission from the management in the activity file.
          </p>
        )}
        <div className="md:col-span-2 flex items-center gap-3">
          <Button disabled={busy}>Create activity</Button>
          <Note msg={msg} />
        </div>
      </form>
    </Card>
  );
}
