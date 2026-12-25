// Event setup: details, lifecycle state, rules and dates, sessions, rubric, staff roles.
import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import {
  Note, ROLE_LABEL, STATES, Section, Select, Table, TextArea, fmtDate, fromLocalInput, stateLabel, toLocalInput,
  useAction, useLoad,
} from "../kit.jsx";

export default function Setup({ ev, reloadEvent, has }) {
  const admin = has("admin");
  return (
    <div className="space-y-6">
      <StateCard ev={ev} reload={reloadEvent} admin={admin} />
      <DetailsCard ev={ev} reload={reloadEvent} admin={admin} />
      <SessionsCard ev={ev} admin={admin} />
      <RubricCard ev={ev} admin={admin} />
      <RolesCard ev={ev} admin={admin} />
      {admin && <CloneCard ev={ev} />}
    </div>
  );
}

function StateCard({ ev, reload, admin }) {
  const { busy, msg, run } = useAction();
  const idx = ev.state_index;
  const move = (target) => {
    const back = STATES.findIndex(([k]) => k === target) < idx;
    let reason = null;
    if (back) { reason = window.prompt("Moving back a step needs a reason:"); if (!reason) return; }
    else if (!window.confirm(`Move the event to "${stateLabel(target)}"?`)) return;
    run(() => wem.patch(`/events/${ev.id}`, { state: target, reason }), { onDone: reload });
  };
  return (
    <Card className="p-5">
      <Section title="Event stage">
        <ol className="flex flex-wrap gap-1 mb-3">
          {STATES.map(([k, l], i) => (
            <li key={k} className={`px-2.5 py-1 rounded text-xs font-semibold ${i === idx ? "bg-brand-500 text-white" : i < idx ? "bg-teal-500/10 text-teal-700" : "bg-slate-100 text-slate-600"}`}>{l}</li>
          ))}
        </ol>
        <p className="text-sm text-slate-500 mb-3">The stage also moves on its own when a configured date passes (team lock, project lock, submission open, deadline).</p>
        {admin && (
          <div className="flex flex-wrap gap-2">
            {idx > 0 && <Button size="sm" variant="secondary" disabled={busy} onClick={() => move(STATES[idx - 1][0])}>Back to {STATES[idx - 1][1]}</Button>}
            {idx < STATES.length - 1 && <Button size="sm" disabled={busy} onClick={() => move(STATES[idx + 1][0])}>Move to {STATES[idx + 1][1]}</Button>}
            {ev.state === "draft" && <Button size="sm" variant="danger" disabled={busy} onClick={() => window.confirm("Delete this draft event?") && run(() => wem.del(`/events/${ev.id}`, {}), { onDone: () => window.location.assign("/wem") })}>Delete draft</Button>}
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

const DATE_RULES = [
  ["registration_close", "Registration closes"], ["team_lock_at", "Team lock"], ["project_lock_at", "Project lock"],
  ["submission_open_at", "Submissions open"], ["submission_deadline", "Submission deadline"],
];

function DetailsCard({ ev, reload, admin }) {
  const r = ev.rules || {};
  const [f, setF] = useState({
    name: ev.name, venue: ev.venue || "", description: ev.description || "", start_date: ev.start_date, end_date: ev.end_date,
    branches: (ev.branches || []).join(", "), quiz_assessment_id: ev.quiz_assessment_id || "", keep_data: !!ev.keep_data,
    pre_assessment_id: ev.pre_assessment_id || "", post_assessment_id: ev.post_assessment_id || "",
  });
  const [rules, setRules] = useState({
    team_min: r.team_min, team_max: r.team_max, min_attendance_pct: r.min_attendance_pct, checkin_window_min: r.checkin_window_min,
    similarity_threshold: r.similarity_threshold, max_teams_per_idea: r.max_teams_per_idea || "", retention_years: r.retention_years,
    ...Object.fromEntries(DATE_RULES.map(([k]) => [k, toLocalInput(r[k])])),
    geo_lat: r.geo?.lat ?? "", geo_lng: r.geo?.lng ?? "", geo_radius: r.geo?.radius_m ?? "",
  });
  const [settings, setSettings] = useState({ student_dm: ev.settings?.student_dm !== false, require_roster_approval: !!ev.settings?.require_roster_approval, quiz_open: !!ev.settings?.quiz_open,
    pre_test_open: !!ev.settings?.pre_test_open, post_test_open: !!ev.settings?.post_test_open, post_needs_pre: ev.settings?.post_needs_pre !== false,
    walkin: !!ev.settings?.walkin });
  const { busy, msg, run } = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const setR = (k) => (e) => setRules({ ...rules, [k]: e.target.value });
  const save = () => {
    const num = (v) => (v === "" || v == null ? null : Number(v));
    const outRules = {
      team_min: num(rules.team_min), team_max: num(rules.team_max), min_attendance_pct: num(rules.min_attendance_pct),
      checkin_window_min: num(rules.checkin_window_min), similarity_threshold: num(rules.similarity_threshold),
      max_teams_per_idea: num(rules.max_teams_per_idea), retention_years: num(rules.retention_years),
      ...Object.fromEntries(DATE_RULES.map(([k]) => [k, fromLocalInput(rules[k])])),
      geo: rules.geo_lat !== "" && rules.geo_lng !== "" ? { lat: Number(rules.geo_lat), lng: Number(rules.geo_lng), radius_m: Number(rules.geo_radius || 200) } : null,
    };
    return run(() => wem.patch(`/events/${ev.id}`, {
      ...f, branches: f.branches.split(",").map((b) => b.trim()).filter(Boolean),
      quiz_assessment_id: f.quiz_assessment_id || null, rules: outRules, settings,
    }), { onDone: reload, ok: "Saved" });
  };
  return (
    <Card className="p-5">
      <Section title="Details and rules">
        <fieldset disabled={!admin} className="grid gap-3 md:grid-cols-3">
          <Field label="Name"><Input value={f.name} onChange={set("name")} /></Field>
          <Field label="Start date"><Input type="date" value={f.start_date} onChange={set("start_date")} /></Field>
          <Field label="End date"><Input type="date" value={f.end_date} onChange={set("end_date")} /></Field>
          <Field label="Venue"><Input value={f.venue} onChange={set("venue")} /></Field>
          <Field label="Branches"><Input value={f.branches} onChange={set("branches")} /></Field>
          <Field label="Quiz assessment ID" hint="An LMS assessment used as the event quiz"><Input value={f.quiz_assessment_id} onChange={set("quiz_assessment_id")} /></Field>
          <Field label="Pre-test assessment ID" hint="Taken before the training (CRT, workshop, FDP)"><Input value={f.pre_assessment_id} onChange={set("pre_assessment_id")} /></Field>
          <Field label="Post-test assessment ID" hint="Taken after; the report shows each student's gain"><Input value={f.post_assessment_id} onChange={set("post_assessment_id")} /></Field>
          <div className="md:col-span-3"><Field label="Description"><TextArea value={f.description} onChange={set("description")} /></Field></div>
          <Field label="Team size: minimum"><Input type="number" min={1} value={rules.team_min} onChange={setR("team_min")} /></Field>
          <Field label="Team size: maximum"><Input type="number" min={1} value={rules.team_max} onChange={setR("team_max")} /></Field>
          <Field label="Minimum attendance %"><Input type="number" min={0} max={100} value={rules.min_attendance_pct} onChange={setR("min_attendance_pct")} /></Field>
          <Field label="Check-in window (minutes)"><Input type="number" min={1} value={rules.checkin_window_min} onChange={setR("checkin_window_min")} /></Field>
          <Field label="Similar-project threshold (0–1)"><Input type="number" step="0.05" min={0.1} max={1} value={rules.similarity_threshold} onChange={setR("similarity_threshold")} /></Field>
          <Field label="Max teams per idea (blank = no limit)"><Input type="number" min={1} value={rules.max_teams_per_idea} onChange={setR("max_teams_per_idea")} /></Field>
          {DATE_RULES.map(([k, l]) => <Field key={k} label={l}><Input type="datetime-local" value={rules[k]} onChange={setR(k)} /></Field>)}
          <Field label="Data retention (years)"><Input type="number" min={1} max={10} value={rules.retention_years} onChange={setR("retention_years")} /></Field>
          <Field label="Venue latitude (optional)"><Input value={rules.geo_lat} onChange={setR("geo_lat")} /></Field>
          <Field label="Venue longitude"><Input value={rules.geo_lng} onChange={setR("geo_lng")} /></Field>
          <Field label="Check-in radius (m)"><Input value={rules.geo_radius} onChange={setR("geo_radius")} /></Field>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.student_dm} onChange={(e) => setSettings({ ...settings, student_dm: e.target.checked })} /> Students may message each other directly</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.walkin} onChange={(e) => setSettings({ ...settings, walkin: e.target.checked })} /> Students not on the roster may register themselves with the invite link (walk-in)</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.require_roster_approval} onChange={(e) => setSettings({ ...settings, require_roster_approval: e.target.checked })} /> HOD must approve the roster before registration</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.quiz_open} onChange={(e) => setSettings({ ...settings, quiz_open: e.target.checked })} /> Quiz open now</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.pre_test_open} onChange={(e) => setSettings({ ...settings, pre_test_open: e.target.checked })} /> Pre-test open now</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.post_test_open} onChange={(e) => setSettings({ ...settings, post_test_open: e.target.checked })} /> Post-test open now</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={settings.post_needs_pre} onChange={(e) => setSettings({ ...settings, post_needs_pre: e.target.checked })} /> Post-test only after the pre-test</label>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={f.keep_data} onChange={set("keep_data")} /> Keep data past the retention period</label>
        </fieldset>
        {admin && <Button className="mt-4" disabled={busy} onClick={save}>Save</Button>}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function SessionsCard({ ev, admin }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/sessions`), [ev.id]);
  const { busy, msg, run } = useAction();
  const [tpl, setTpl] = useState({ days: 3, slots: [{ code: "AM", start: "09:30", end: "12:30" }, { code: "PM", start: "13:30", end: "16:30" }], demo_last_day: true });
  const [one, setOne] = useState({ day_no: 1, code: "", starts_at: "", ends_at: "", is_demo: false });
  const tz = -new Date().getTimezoneOffset();
  return (
    <Card className="p-5">
      <Section title="Sessions">
        {list.loading ? <Loading /> : (
          <Table head={["Day", "Code", "Starts", "Ends", "Status", ""]} rows={(list.data || []).map((s) => [
            s.day_no, `${s.code}${s.is_demo ? " · demo" : ""}`, fmtDate(s.starts_at), fmtDate(s.ends_at), s.status,
            admin && s.status === "planned" ? (
              <span key="a" className="flex gap-2">
                <button type="button" className="text-amber-700 text-sm" onClick={() => { const reason = window.prompt("Reason for cancelling:"); if (reason) run(() => wem.patch(`/sessions/${s.id}`, { status: "cancelled", reason }), { onDone: list.reload }); }}>Cancel</button>
                <button type="button" className="text-rose-600" aria-label="Delete session" onClick={() => window.confirm("Delete this session?") && run(() => wem.del(`/sessions/${s.id}`), { onDone: list.reload })}><Trash2 size={14} /></button>
              </span>
            ) : "",
          ])} />
        )}
        {admin && (
          <div className="grid gap-4 md:grid-cols-2 mt-4">
            <div className="rounded-md border border-slate-100 p-3">
              <p className="font-semibold text-sm mb-2">Generate from a template</p>
              <Field label="Days"><Input type="number" min={1} max={60} value={tpl.days} onChange={(e) => setTpl({ ...tpl, days: Number(e.target.value) })} /></Field>
              {tpl.slots.map((sl, i) => (
                <div key={i} className="flex gap-2 mt-2">
                  <Input className="h-9" value={sl.code} onChange={(e) => setTpl({ ...tpl, slots: tpl.slots.map((x, j) => (j === i ? { ...x, code: e.target.value } : x)) })} placeholder="Code" aria-label={`Slot ${i + 1} code`} />
                  <Input className="h-9" type="time" aria-label={`Slot ${i + 1} start`} value={sl.start} onChange={(e) => setTpl({ ...tpl, slots: tpl.slots.map((x, j) => (j === i ? { ...x, start: e.target.value } : x)) })} />
                  <Input className="h-9" type="time" aria-label={`Slot ${i + 1} end`} value={sl.end} onChange={(e) => setTpl({ ...tpl, slots: tpl.slots.map((x, j) => (j === i ? { ...x, end: e.target.value } : x)) })} />
                  <button type="button" aria-label={`Remove slot ${i + 1}`} onClick={() => setTpl({ ...tpl, slots: tpl.slots.filter((_, j) => j !== i) })}><Trash2 size={14} /></button>
                </div>
              ))}
              <Button size="sm" variant="ghost" onClick={() => setTpl({ ...tpl, slots: [...tpl.slots, { code: "", start: "10:00", end: "11:00" }] })}><Plus size={14} /> Slot</Button>
              <label className="text-sm flex items-center gap-2 mt-2"><input type="checkbox" checked={tpl.demo_last_day} onChange={(e) => setTpl({ ...tpl, demo_last_day: e.target.checked })} /> Last day is the demo day</label>
              <Button size="sm" className="mt-2" disabled={busy} onClick={() => run((x) => wem.post(`/events/${ev.id}/sessions`, { template: { ...tpl, tz_offset_min: tz, ...x } }), { onDone: list.reload, ok: "Sessions added" })}>Generate</Button>
            </div>
            <div className="rounded-md border border-slate-100 p-3">
              <p className="font-semibold text-sm mb-2">Add one session</p>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Day"><Input type="number" min={1} value={one.day_no} onChange={(e) => setOne({ ...one, day_no: Number(e.target.value) })} /></Field>
                <Field label="Code"><Input value={one.code} onChange={(e) => setOne({ ...one, code: e.target.value })} /></Field>
                <Field label="Starts"><Input type="datetime-local" value={one.starts_at} onChange={(e) => setOne({ ...one, starts_at: e.target.value })} /></Field>
                <Field label="Ends"><Input type="datetime-local" value={one.ends_at} onChange={(e) => setOne({ ...one, ends_at: e.target.value })} /></Field>
              </div>
              <label className="text-sm flex items-center gap-2 mt-2"><input type="checkbox" checked={one.is_demo} onChange={(e) => setOne({ ...one, is_demo: e.target.checked })} /> Demo session</label>
              <Button size="sm" className="mt-2" disabled={busy || !one.code || !one.starts_at || !one.ends_at} onClick={() => run(() => wem.post(`/events/${ev.id}/sessions`, { sessions: [{ ...one, starts_at: fromLocalInput(one.starts_at), ends_at: fromLocalInput(one.ends_at) }] }), { onDone: list.reload, ok: "Added" })}>Add</Button>
            </div>
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function RubricCard({ ev, admin }) {
  const r = useLoad(() => wem.get(`/events/${ev.id}/rubric`), [ev.id]);
  const [rows, setRows] = useState(null);
  const { busy, msg, run } = useAction();
  const data = rows || (Array.isArray(r.data) ? r.data : r.data?.criteria) || [];
  const upd = (i, k, v) => setRows(data.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const total = data.reduce((a, x) => a + Number(x.max_marks || 0), 0);
  return (
    <Card className="p-5">
      <Section title={`Marking rubric (total ${total})`}>
        {data.map((c, i) => (
          <div key={c.id || i} className="flex gap-2 mb-2 items-center">
            <Input className="h-9" aria-label="Criterion name" disabled={!admin} value={c.name} onChange={(e) => upd(i, "name", e.target.value)} />
            <Input className="h-9 w-24" aria-label={`Max marks for ${c.name || "criterion"}`} disabled={!admin} type="number" value={c.max_marks} onChange={(e) => upd(i, "max_marks", e.target.value)} />
            <Select className="h-9" aria-label={`Scope of ${c.name || "criterion"}`} disabled={!admin} value={c.scope} onChange={(e) => upd(i, "scope", e.target.value)}><option value="team">Team</option><option value="individual">Individual</option></Select>
            {admin && <button type="button" aria-label={`Remove ${c.name || "criterion"}`} onClick={() => setRows(data.filter((_, j) => j !== i))}><Trash2 size={14} /></button>}
          </div>
        ))}
        {admin && (
          <div className="flex gap-2">
            <Button size="sm" variant="ghost" onClick={() => setRows([...data, { name: "", max_marks: 10, scope: "team" }])}><Plus size={14} /> Criterion</Button>
            <Button size="sm" disabled={busy || !rows} onClick={() => run(() => wem.put(`/events/${ev.id}/rubric`, { criteria: data.map((x) => ({ key: x.key || null, name: x.name, max_marks: Number(x.max_marks), scope: x.scope })) }), { onDone: () => { setRows(null); r.reload(); }, ok: "Rubric saved" })}>Save rubric</Button>
          </div>
        )}
        <p className="text-xs text-slate-500 mt-2">The “Quiz” criterion comes from the event quiz and “Team process” from the charter and tracker. The rubric locks once marks exist.</p>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function RolesCard({ ev, admin }) {
  const roles = useLoad(() => wem.get(`/events/${ev.id}/roles`), [ev.id]);
  const staff = useLoad(() => (admin ? wem.get(`/colleges/${ev.college_id}/staff`).catch(() => []) : Promise.resolve([])), [ev.college_id, admin]);
  const { busy, msg, run } = useAction();
  const [pick, setPick] = useState({ staff_id: "", role: "trainer" });
  const list = (staff.data || []).filter((s) => s.status !== "deactivated" && s.user_id);
  return (
    <Card className="p-5">
      <Section title="Event staff">
        <Table head={["Name", "Role", ""]} rows={(roles.data || []).map((r) => [
          r.display_name || r.email || r.user_id, ROLE_LABEL[r.role] || r.role,
          admin ? <button key="d" type="button" className="text-rose-600 text-sm" onClick={() => window.confirm("Remove this role?") && run(() => wem.del(`/events/${ev.id}/roles/${r.id}`), { onDone: roles.reload })}>Remove</button> : "",
        ])} />
        {admin && (
          <div className="flex flex-wrap gap-2 mt-3 items-end">
            <Field label="College staff">
              <Select value={pick.staff_id} onChange={(e) => setPick({ ...pick, staff_id: e.target.value })}>
                <option value="">Choose…</option>
                {list.map((s) => <option key={s.id} value={s.id}>{s.full_name} · {s.department || ""}</option>)}
              </Select>
            </Field>
            <Field label="Role">
              <Select value={pick.role} onChange={(e) => setPick({ ...pick, role: e.target.value })}>
                {["admin", "hod", "event_coordinator", "trainer", "mentor", "judge", "industry_mentor"].map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
              </Select>
            </Field>
            <Button size="sm" disabled={busy || !pick.staff_id} onClick={() => {
              const s = list.find((x) => x.id === pick.staff_id);
              if (pick.role === "event_coordinator") return run(() => wem.post(`/events/${ev.id}/coordinators`, { staff_ids: [s.id] }), { onDone: roles.reload });
              return run(() => wem.post(`/events/${ev.id}/roles`, { user_id: s.user_id, role: pick.role, display_name: s.full_name, email: s.college_email }), { onDone: roles.reload });
            }}>Add</Button>
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function CloneCard({ ev }) {
  const [f, setF] = useState({ name: `${ev.name} (copy)`, start_date: "" });
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-5">
      <Section title="Run this event again">
        <p className="text-sm text-slate-500 mb-2">Copies the rules, sessions (moved to the new dates), rubric and staff roles. Students, teams and marks are not copied.</p>
        <div className="flex flex-wrap gap-2 items-end">
          <Field label="New name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="New start date"><Input type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
          <Button size="sm" disabled={busy || !f.start_date} onClick={() => run(async () => { const r = await wem.post(`/events/${ev.id}/clone`, f); window.location.assign(`/wem/events/${r.id}/manage`); return r; })}>Clone</Button>
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}
