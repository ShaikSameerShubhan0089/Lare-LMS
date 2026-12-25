// College staff (FR-STF): add one by one or from a CSV, edit, deactivate.
// LARE admins manage any college; a Principal, Dean or college admin manages their own,
// including HODs, cell chairpersons and the IQAC coordinator. An HOD manages the
// faculty of their own department.
// Embedded (`fixed`) it shows one college, e.g. a college without an MOU on its
// outreach page, where the Principal and Dean are added here too (`outreach`).
import { useState } from "react";
import { Upload } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, Section, Select, Table, readFile, useAction, useLoad } from "./kit.jsx";

function Cells({ catalogue, value, onChange }) {
  const has = new Set(value || []);
  return (
    <div className="flex flex-wrap gap-1.5">
      {catalogue.map((c) => (
        <button key={c.key} type="button" title={c.types.join(", ")}
          onClick={() => onChange(has.has(c.key) ? [...has].filter((k) => k !== c.key) : [...has, c.key])}
          className={`rounded-full border px-2.5 py-0.5 text-xs ${has.has(c.key) ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-500"}`}>
          {c.label}
        </button>
      ))}
    </div>
  );
}

function CellEditor({ s, catalogue, onSave }) {
  const [open, setOpen] = useState(false);
  const [cells, setCells] = useState(s.cells || []);
  const label = (k) => catalogue.find((c) => c.key === k)?.label || k;
  if (!open) {
    return (
      <span className="text-sm">
        {(s.cells || []).map(label).join(", ") || <span className="text-slate-400">none</span>}{" "}
        <button type="button" className="text-brand-600" onClick={() => { setCells(s.cells || []); setOpen(true); }}>edit</button>
      </span>
    );
  }
  return (
    <div className="space-y-2 min-w-[16rem]">
      <Cells catalogue={catalogue} value={cells} onChange={setCells} />
      <span className="flex gap-3 text-sm">
        <button type="button" className="text-brand-600 font-semibold" onClick={() => onSave(cells).then(() => setOpen(false))}>Save</button>
        <button type="button" className="text-slate-500" onClick={() => setOpen(false)}>Cancel</button>
      </span>
    </div>
  );
}

function Department({ departments, value, onChange, disabled }) {
  if (!departments.length) return <Input value={value} onChange={(e) => onChange(e.target.value)} placeholder="e.g. CSE" disabled={disabled} />;
  return (
    <Select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
      {!disabled && <option value="">No department</option>}
      {departments.map((d) => <option key={d.id || d.code} value={d.code}>{d.code}{d.name && d.name !== d.code ? ` - ${d.name}` : ""}</option>)}
    </Select>
  );
}

export default function Staff({ fixed, outreach = false }) {
  const colleges = useLoad(() => (fixed ? Promise.resolve([fixed]) : api.colleges().catch(() => [])), [fixed?.id]);
  const cr = useLoad(() => wem.get("/me/creatable").catch(() => null));
  const named = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];
  const nameOf = (id) => named.find((c) => c.id === id)?.name;
  const list = fixed ? [fixed] : cr.data?.any_college
    ? named
    : (cr.data?.colleges || []).filter((c) => c.head || c.hod).map((c) => ({ id: c.college_id, name: nameOf(c.college_id) || c.college_id }));
  const catalogue = cr.data?.cells || [];
  const [cid, setCid] = useState("");
  const college = cid || list[0]?.id || "";
  const scope = useLoad(() => (college ? wem.get(`/colleges/${college}/staff/scope`).catch(() => null) : Promise.resolve(null)), [college]);
  const staff = useLoad(() => (college ? wem.get(`/colleges/${college}/staff`) : Promise.resolve([])), [college]);
  const head = !!scope.data?.head;
  const departments = scope.data?.departments || [];
  const { busy, msg, run } = useAction();
  const blank = { full_name: "", college_email: "", phone: "", department: "", designation: "", is_hod: false, is_iqac: false, cells: [], head_role: "" };
  const [f, setF] = useState(blank);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const dept = f.department || (!head && departments.length === 1 ? departments[0].code : "");
  const collegeName = list.find((c) => c.id === college)?.name;
  const patch = (s, body) => run(() => wem.patch(`/staff/${s.id}`, body), { onDone: staff.reload });
  const show = (r) => {
    const errs = r.errors?.length ? ` · ${r.errors.length} row(s) skipped: ${r.errors.map((e) => e.error || e.message || JSON.stringify(e)).join("; ")}` : "";
    return `${r.created?.length || 0} added${errs}`;
  };
  const cellLabel = (k) => catalogue.find((c) => c.key === k)?.label || k;
  const editable = (s) => head || s.can_edit;

  if (cr.loading || colleges.loading) return <Loading />;
  if (!fixed && !cr.data?.any_college && !list.length) {
    return (
      <div>
        <PageHeader title="College staff" />
        <Card className="p-5 text-sm text-slate-600">Only LARE admins, a college's Principal, Dean or college admin, and HODs (for their own department) manage staff.</Card>
      </div>
    );
  }

  return (
    <div>
      {!fixed && <PageHeader title={head || scope.loading ? "College staff" : "Department staff"}
        subtitle={head
          ? "HODs, cell chairpersons, the IQAC coordinator and faculty who run activities. Each gets a LARE Learn account bound to their department."
          : `Faculty of ${departments.map((d) => d.code).join(", ") || "your department"}. The Principal, Dean or college admin appoint HODs, cell chairpersons and the IQAC coordinator.`}
        right={
        list.length > 1 || cr.data?.any_college ? (
          list.length ? (
            <Select value={college} onChange={(e) => setCid(e.target.value)}>{list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
          ) : <Input placeholder="College ID" value={cid} onChange={(e) => setCid(e.target.value)} />
        ) : <span className="text-sm font-semibold text-slate-700">{collegeName}</span>
      } />}
      {scope.data && (
      <Card className="p-5 mb-6">
        <Section title={head ? "Add staff" : "Add faculty to your department"}>
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Full name"><Input value={f.full_name} onChange={set("full_name")} /></Field>
            <Field label="College email"><Input type="email" value={f.college_email} onChange={set("college_email")} /></Field>
            <Field label="Phone"><Input value={f.phone} onChange={set("phone")} /></Field>
            <Field label="Department"><Department departments={departments} value={dept} disabled={!head && departments.length === 1} onChange={(v) => setF({ ...f, department: v })} /></Field>
            <Field label="Designation"><Input value={f.designation} onChange={set("designation")} /></Field>
            {head && outreach && (
              <Field label="College role">
                <Select value={f.head_role} onChange={set("head_role")}>
                  <option value="">Staff member</option>
                  <option value="principal">Principal</option>
                  <option value="dean">Dean</option>
                </Select>
              </Field>
            )}
            {head && !f.head_role && (
              <div className="flex flex-col gap-1 mt-6 text-sm">
                <label className="flex items-center gap-2"><input type="checkbox" checked={f.is_hod} onChange={set("is_hod")} /> Head of department</label>
                <label className="flex items-center gap-2"><input type="checkbox" checked={f.is_iqac} onChange={set("is_iqac")} /> IQAC coordinator</label>
              </div>
            )}
          </div>
          {head && catalogue.length > 0 && (
            <div className="mt-3">
              <div className="text-xs font-semibold text-slate-600 mb-1">Chairperson of (they create that cell's activities)</div>
              <Cells catalogue={catalogue} value={f.cells} onChange={(cells) => setF({ ...f, cells })} />
            </div>
          )}
          <div className="flex flex-wrap gap-3 mt-3 items-center">
            <Button size="sm" disabled={busy || !college || !f.full_name || !f.college_email || (f.is_hod && !dept)} onClick={() => run(async () => { const r = await wem.post(`/colleges/${college}/staff`, { staff: [{ ...f, department: dept, head_role: f.head_role || null }], college_name: collegeName }); staff.reload(); setF({ ...blank, department: f.department }); return r; }).then((r) => r && alert(show(r)))}>Add</Button>
            <label className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer">
              <Upload size={14} /> Upload CSV
              <input type="file" accept=".csv" className="hidden" onChange={async (e) => { const file = e.target.files[0]; if (!file) return; const r = await run(async () => wem.post(`/colleges/${college}/staff`, { csv_text: await readFile(file, "text"), college_name: collegeName })); if (r) { staff.reload(); alert(show(r)); } }} />
            </label>
            <span className="text-xs text-slate-500">
              {head
                ? `CSV columns: full_name, college_email, phone, department${departments.length ? ` (${departments.map((d) => d.code).join(", ")})` : ""}, designation, is_hod, is_iqac, cells (e.g. "nss;sports")`
                : "CSV columns: full_name, college_email, phone, designation (department is yours)"}
            </span>
          </div>
          <Note msg={msg} />
        </Section>
      </Card>
      )}
      <Card className="p-5">
        <Section title="Staff">
          {staff.loading ? <Loading /> : (
            <Table head={["Name", "Email", "Department", "HOD", "IQAC", "Cells", "Status", ""]} rows={(staff.data || []).map((s) => [
              <span key="n">{s.full_name}{s.head_role && <Badge tone="amber" className="ml-1.5 capitalize">{s.head_role}</Badge>}<span className="block text-xs text-slate-500">{s.designation}</span></span>,
              s.college_email || <span key="e" className="text-slate-400">-</span>,
              head && departments.length
                ? <Department key="d" departments={departments} value={s.department || ""} onChange={(v) => v !== (s.department || "") && patch(s, { department: v })} />
                : s.department,
              head
                ? <button key="h" type="button" className={s.is_hod ? "text-teal-700 font-semibold" : "text-slate-400"} onClick={() => patch(s, { is_hod: !s.is_hod })}>{s.is_hod ? "HOD" : "make HOD"}</button>
                : (s.is_hod ? <span key="h" className="text-teal-700 font-semibold">HOD</span> : ""),
              head
                ? <button key="i" type="button" className={s.is_iqac ? "text-teal-700 font-semibold" : "text-slate-400"} onClick={() => patch(s, { is_iqac: !s.is_iqac })}>{s.is_iqac ? "IQAC" : "make IQAC"}</button>
                : (s.is_iqac ? <span key="i" className="text-teal-700 font-semibold">IQAC</span> : ""),
              head
                ? <CellEditor key={`c${s.id}`} s={s} catalogue={catalogue} onSave={(cells) => patch(s, { cells })} />
                : <span key="c" className="text-sm">{(s.cells || []).map(cellLabel).join(", ")}</span>,
              <Badge key="s" tone={s.status === "deactivated" ? "slate" : s.status === "active" ? "teal" : "amber"}>{s.status}</Badge>,
              !editable(s) ? "" : s.status !== "deactivated"
                ? <button key="a" type="button" className="text-sm text-rose-600" onClick={() => { const reason = window.prompt(`Deactivate ${s.full_name}? Their sign-in is disabled and their event roles removed. Reason:`); if (reason) patch(s, { status: "deactivated", reason }); }}>Deactivate</button>
                : <button key="a" type="button" className="text-sm text-teal-700" onClick={() => patch(s, { status: "active", reason: "reactivated" })}>Reactivate</button>,
            ])} />
          )}
        </Section>
      </Card>
    </div>
  );
}
