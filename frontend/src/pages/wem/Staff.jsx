// College staff (FR-STF): add one by one or from a CSV, edit, deactivate.
import { useState } from "react";
import { Upload } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, Section, Select, Table, readFile, useAction, useLoad } from "./kit.jsx";

export default function Staff() {
  const colleges = useLoad(() => api.colleges().catch(() => []));
  const list = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];
  const [cid, setCid] = useState("");
  const college = cid || list[0]?.id || "";
  const staff = useLoad(() => (college ? wem.get(`/colleges/${college}/staff`) : Promise.resolve([])), [college]);
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({ full_name: "", college_email: "", phone: "", department: "", designation: "", is_hod: false });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const collegeName = list.find((c) => c.id === college)?.name;
  const show = (r) => {
    const errs = r.errors?.length ? ` · ${r.errors.length} row(s) skipped: ${r.errors.map((e) => e.error || e.message || JSON.stringify(e)).join("; ")}` : "";
    return `${r.created?.length || 0} added${errs}`;
  };

  return (
    <div>
      <PageHeader title="College staff" subtitle="HODs, faculty and coordinators who run events. Each gets a LARE Learn account." right={
        list.length ? (
          <Select value={college} onChange={(e) => setCid(e.target.value)}>{list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        ) : <Input placeholder="College ID" value={cid} onChange={(e) => setCid(e.target.value)} />
      } />
      <Card className="p-5 mb-6">
        <Section title="Add staff">
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Full name"><Input value={f.full_name} onChange={set("full_name")} /></Field>
            <Field label="College email"><Input type="email" value={f.college_email} onChange={set("college_email")} /></Field>
            <Field label="Phone"><Input value={f.phone} onChange={set("phone")} /></Field>
            <Field label="Department"><Input value={f.department} onChange={set("department")} placeholder="e.g. CSE" /></Field>
            <Field label="Designation"><Input value={f.designation} onChange={set("designation")} /></Field>
            <label className="text-sm flex items-center gap-2 mt-7"><input type="checkbox" checked={f.is_hod} onChange={set("is_hod")} /> Head of department</label>
          </div>
          <div className="flex flex-wrap gap-3 mt-3 items-center">
            <Button size="sm" disabled={busy || !college || !f.full_name || !f.college_email} onClick={() => run(async () => { const r = await wem.post(`/colleges/${college}/staff`, { staff: [f], college_name: collegeName }); staff.reload(); setF({ ...f, full_name: "", college_email: "", phone: "" }); return r; }).then((r) => r && alert(show(r)))}>Add</Button>
            <label className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer">
              <Upload size={14} /> Upload CSV
              <input type="file" accept=".csv" className="hidden" onChange={async (e) => { const file = e.target.files[0]; if (!file) return; const r = await run(async () => wem.post(`/colleges/${college}/staff`, { csv_text: await readFile(file, "text"), college_name: collegeName })); if (r) { staff.reload(); alert(show(r)); } }} />
            </label>
            <span className="text-xs text-slate-500">CSV columns: full_name, college_email, phone, department, designation, is_hod</span>
          </div>
          <Note msg={msg} />
        </Section>
      </Card>
      <Card className="p-5">
        <Section title="Staff">
          {staff.loading ? <Loading /> : (
            <Table head={["Name", "Email", "Department", "Designation", "HOD", "Status", ""]} rows={(staff.data || []).map((s) => [
              s.full_name, s.college_email, s.department, s.designation, s.is_hod ? "yes" : "",
              <Badge key="s" tone={s.status === "deactivated" ? "slate" : s.status === "active" ? "teal" : "amber"}>{s.status}</Badge>,
              <span key="a" className="flex gap-2 text-sm">
                <button type="button" className="text-brand-600" onClick={() => run(() => wem.patch(`/staff/${s.id}`, { is_hod: !s.is_hod }), { onDone: staff.reload })}>{s.is_hod ? "Not HOD" : "Make HOD"}</button>
                {s.status !== "deactivated"
                  ? <button type="button" className="text-rose-600" onClick={() => { const reason = window.prompt(`Deactivate ${s.full_name}? Their sign-in is disabled and their event roles removed. Reason:`); if (reason) run(() => wem.patch(`/staff/${s.id}`, { status: "deactivated", reason }), { onDone: staff.reload }); }}>Deactivate</button>
                  : <button type="button" className="text-teal-700" onClick={() => run(() => wem.patch(`/staff/${s.id}`, { status: "active", reason: "reactivated" }), { onDone: staff.reload })}>Reactivate</button>}
              </span>,
            ])} />
          )}
        </Section>
      </Card>
    </div>
  );
}
