// Roster: upload with preview (FR-ROS-1/2), list and edits, HOD approval,
// "I am not listed" requests and name corrections.
import { useState } from "react";
import { Upload } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Pct, Section, Select, Table, fmtDate, readFile, useAction, useLoad } from "../kit.jsx";

export default function Roster({ ev, has, reloadEvent }) {
  const admin = has("admin");
  return (
    <div className="space-y-6">
      {admin && <UploadCard ev={ev} />}
      <ApprovalCard ev={ev} has={has} reload={reloadEvent} />
      {has("admin", "event_coordinator", "hod") && <RequestsCard ev={ev} admin={admin} />}
      <ListCard ev={ev} admin={admin} />
    </div>
  );
}

function UploadCard({ ev }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const { busy, msg, run } = useAction();
  const body = async () => {
    if (!file) return null;
    if (/\.csv$/i.test(file.name)) return { csv_text: await readFile(file, "text"), filename: file.name };
    return { content_base64: await readFile(file), filename: file.name };
  };
  return (
    <Card className="p-5">
      <Section title="Upload roster">
        <p className="text-sm text-slate-500 mb-3">CSV or Excel with columns: roll number, full name, branch, year, section, email, phone. Nothing is saved until every row is valid.</p>
        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-2 cursor-pointer text-sm font-semibold text-brand-600">
            <Upload size={16} /> {file ? file.name : "Choose file"}
            <input type="file" accept=".csv,.xlsx" className="hidden" onChange={(e) => { setFile(e.target.files[0]); setPreview(null); }} />
          </label>
          <Button size="sm" variant="secondary" disabled={!file || busy} onClick={() => run(async () => { const r = await wem.post(`/events/${ev.id}/roster/preview`, await body()); setPreview(r); return r; })}>Preview</Button>
          {preview && !preview.errors && (
            <Button size="sm" disabled={busy} onClick={() => run(async (x) => wem.post(`/events/${ev.id}/roster/commit`, { ...(await body()), ...x }), { ok: "Roster saved", onDone: () => setPreview(null) })}>Save {preview.total} rows</Button>
          )}
        </div>
        <Note msg={msg} />
        {preview && (
          <div className="mt-3">
            <p className="text-sm mb-2">{preview.total} rows · {preview.new} new · {preview.updates} updates · <b className={preview.errors ? "text-rose-600" : ""}>{preview.errors} with errors</b></p>
            <Table head={["Line", "Roll", "Name", "Branch", "Email", "Phone", "Status", "Problems"]} rows={preview.rows.slice(0, 500).map((r) => [
              r.line, r.roll_no, r.full_name, r.branch, r.email, r.phone,
              <Badge key="s" tone={r.errors.length ? "rose" : r.status === "new" ? "teal" : r.status === "update" ? "amber" : "slate"}>{r.errors.length ? "error" : r.status}</Badge>,
              <span key="p" className="text-xs">{[...r.errors.map((e) => <span key={e} className="text-rose-600 block">{e}</span>), ...r.warnings.map((w) => <span key={w} className="text-amber-700 block">{w}</span>)]}</span>,
            ])} />
          </div>
        )}
      </Section>
    </Card>
  );
}

function ApprovalCard({ ev, has, reload }) {
  const { busy, msg, run } = useAction();
  const hod = has("hod");
  const sup = has("admin");
  return (
    <Card className="p-5">
      <Section title="Roster approval">
        <p className="text-sm">
          {ev.roster_approved_at ? <>Approved {fmtDate(ev.roster_approved_at)}.</> : "Not approved yet."}{" "}
          {ev.settings?.require_roster_approval ? "Registration opens only after the HOD approves." : "Approval is optional for this event."}
        </p>
        {!ev.roster_approved_at && (hod || sup) && (
          <Button size="sm" className="mt-2" disabled={busy} onClick={() => {
            const reason = hod ? null : window.prompt("You are approving for the HOD. Give a reason:");
            if (!hod && !reason) return;
            run(() => wem.post(`/events/${ev.id}/roster/approve`, { reason }), { onDone: reload });
          }}>Approve roster</Button>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function RequestsCard({ ev, admin }) {
  const reqs = useLoad(() => wem.get(`/events/${ev.id}/enrollment-requests`), [ev.id]);
  const names = useLoad(() => wem.get(`/events/${ev.id}/name-corrections`), [ev.id]);
  const { busy, msg, run } = useAction();
  const decide = (url, decision, reload) => {
    const reason = decision === "reject" ? window.prompt("Reason for rejecting:") : null;
    if (decision === "reject" && !reason) return;
    run(() => wem.post(url, { decision, reason }), { onDone: reload });
  };
  const pending = (reqs.data || []).filter((r) => r.status === "pending");
  const pendingNames = (names.data || []).filter((r) => r.status === "pending");
  return (
    <Card className="p-5">
      <Section title={`“I am not listed” requests (${pending.length} pending)`}>
        <Table head={["Roll", "Name", "Branch", "Email", "Note", "Status", ""]} rows={(reqs.data || []).map((r) => [
          r.roll_no, r.full_name, r.branch, r.email, r.note, r.status,
          admin && r.status === "pending" ? (
            <span key="a" className="flex gap-1">
              <Button size="sm" disabled={busy} onClick={() => decide(`/enrollment-requests/${r.id}/decision`, "approve", reqs.reload)}>Approve</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => decide(`/enrollment-requests/${r.id}/decision`, "reject", reqs.reload)}>Reject</Button>
            </span>
          ) : r.reason || "",
        ])} empty="No requests" />
      </Section>
      <Section title={`Name corrections (${pendingNames.length} pending)`}>
        <Table head={["Roll", "Current", "Requested", "Status", ""]} rows={(names.data || []).map((r) => [
          r.roll_no, r.current_name, r.requested_name, r.status,
          admin && r.status === "pending" ? (
            <span key="a" className="flex gap-1">
              <Button size="sm" disabled={busy} onClick={() => decide(`/events/${ev.id}/name-corrections/${r.id}/decision`, "approve", names.reload)}>Approve</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => decide(`/events/${ev.id}/name-corrections/${r.id}/decision`, "reject", names.reload)}>Reject</Button>
            </span>
          ) : r.reason || "",
        ])} empty="No name corrections" />
      </Section>
      <Note msg={msg} />
    </Card>
  );
}

const JOINED_BY = { import: "CSV import", staff: "Added by staff", request: "Request approved", form: "Registration form" };

function ListCard({ ev, admin }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const list = useLoad(() => wem.get(`/events/${ev.id}/roster?${new URLSearchParams({ ...(q ? { q } : {}), ...(status ? { status } : {}) })}`), [ev.id, q, status]);
  const [sel, setSel] = useState([]);
  const [edit, setEdit] = useState(null);
  const [add, setAdd] = useState(false);
  const { busy, msg, run } = useAction();
  const rows = list.data || [];
  const toggle = (id) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  const min = ev.rules?.min_attendance_pct;
  return (
    <Card className="p-5">
      <Section title={`Students (${rows.length})`} right={
        <div className="flex gap-2">
          <Input className="h-9 w-48" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search roll or name" aria-label="Search roll or name" />
          <Select className="h-9" aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option><option value="invited">Not joined</option><option value="claimed">Joined</option><option value="removed">Removed</option>
          </Select>
          {admin && <Button size="sm" variant="secondary" onClick={() => setAdd(!add)}>Add student</Button>}
        </div>
      }>
        {admin && sel.length > 0 && (
          <div className="flex gap-2 mb-2 text-sm items-center">
            <span>{sel.length} selected</span>
            {[["Deactivate", false], ["Activate", true]].map(([l, active]) => (
              <Button key={l} size="sm" variant="secondary" disabled={busy} onClick={() => { const reason = window.prompt(`Reason to ${l.toLowerCase()} ${sel.length} students:`); if (reason) run((x) => wem.post(`/events/${ev.id}/roster/bulk-active`, { student_ids: sel, active, reason, ...x }), { onDone: () => { setSel([]); list.reload(); } }); }}>{l}</Button>
            ))}
          </div>
        )}
        {add && <StudentForm onSave={(f) => run(() => wem.post(`/events/${ev.id}/roster/students`, f), { onDone: () => { setAdd(false); list.reload(); } })} onCancel={() => setAdd(false)} needReason />}
        {edit && <StudentForm initial={edit} onSave={(f) => run(() => wem.patch(`/events/${ev.id}/roster/students/${edit.id}`, f), { onDone: () => { setEdit(null); list.reload(); } })} onCancel={() => setEdit(null)} needReason />}
        <Note msg={msg} />
        {list.loading ? <Loading /> : (
          <Table head={["", "Roll", "Name", "Branch", "Email", "Phone", "Joined by", "Status", "Team", "Attendance", ""]} rows={rows.map((r) => [
            admin ? <input key="c" type="checkbox" aria-label={`Select ${r.roll_no}`} checked={sel.includes(r.id)} onChange={() => toggle(r.id)} /> : "",
            r.roll_no, <span key="n">{r.full_name}{r.active === false && <Badge tone="slate"> inactive</Badge>}</span>, r.branch,
            r.email || "—", r.phone || "—",
            <Badge key="j" tone={r.source === "form" ? "teal" : "slate"}>{JOINED_BY[r.source] || "CSV import"}</Badge>,
            <Badge key="s" tone={r.enrollment_status === "invited" ? "amber" : r.enrollment_status === "removed" ? "slate" : "teal"}>{r.enrollment_status === "invited" ? "not joined" : r.enrollment_status}</Badge>,
            r.team || "—",
            r.attendance ? <Pct key="p" value={r.attendance.pct} min={min} /> : "—",
            admin ? (
              <span key="a" className="flex gap-2 text-sm">
                <button type="button" className="text-brand-600" onClick={() => setEdit(r)}>Edit</button>
                {r.enrollment_status !== "removed" && <button type="button" className="text-rose-600" onClick={() => { const reason = window.prompt("Reason for removing this student from the event:"); if (reason) run(() => wem.del(`/events/${ev.id}/roster/students/${r.id}`, { reason }), { onDone: list.reload }); }}>Remove</button>}
              </span>
            ) : "",
          ])} />
        )}
      </Section>
    </Card>
  );
}

function StudentForm({ initial, onSave, onCancel, needReason }) {
  const [f, setF] = useState({ roll_no: initial?.roll_no || "", full_name: initial?.full_name || "", branch: initial?.branch || "", year: initial?.year || "", section: initial?.section || "", email: initial?.email || "", phone: initial?.phone || "", reason: "" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const out = () => {
    const o = { ...f, year: f.year ? Number(f.year) : null };
    if (initial) delete o.roll_no;
    return o;
  };
  return (
    <div className="rounded-md border border-slate-200 p-3 mb-3 grid gap-2 md:grid-cols-4">
      {!initial && <Field label="Roll number"><Input value={f.roll_no} onChange={set("roll_no")} /></Field>}
      <Field label="Full name"><Input value={f.full_name} onChange={set("full_name")} /></Field>
      <Field label="Branch"><Input value={f.branch} onChange={set("branch")} /></Field>
      <Field label="Year"><Input type="number" value={f.year} onChange={set("year")} /></Field>
      <Field label="Section"><Input value={f.section} onChange={set("section")} /></Field>
      <Field label="Email"><Input value={f.email} onChange={set("email")} /></Field>
      <Field label="Phone"><Input value={f.phone} onChange={set("phone")} /></Field>
      {needReason && <Field label="Reason"><Input value={f.reason} onChange={set("reason")} /></Field>}
      <div className="md:col-span-4 flex gap-2">
        <Button size="sm" onClick={() => onSave(out())}>Save</Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </div>
  );
}
