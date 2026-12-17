// Certificates (FR-CERT): eligibility (BR-11), awards, HOD approval, generation,
// bulk download, revoke.
import { useState } from "react";
import { Download, Plus, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Section, Select, Table, fmtDate, useAction, useLoad } from "../kit.jsx";

export default function Certs({ ev, has, reloadEvent }) {
  const o = useLoad(() => wem.get(`/events/${ev.id}/certificates`), [ev.id]);
  const teams = useLoad(() => wem.get(`/events/${ev.id}/teams`), [ev.id]);
  const { busy, msg, run } = useAction();
  const admin = has("admin");
  if (o.loading) return <Loading />;
  if (!o.data) return <Note msg={{ ok: false, text: o.err?.message }} />;
  const d = o.data;
  const reload = () => { o.reload(); reloadEvent(); };
  return (
    <div className="space-y-6">
      <Card className="p-5">
        <Section title={`Eligibility · ${d.eligible} of ${d.total} students meet the rules`}>
          {d.signatures === 0 && <Note msg={{ ok: false, text: "No director signatures uploaded yet. A super admin adds them under Events → Signatures." }} />}
          <Table head={["Roll", "Name", "Team", "Attendance", "Name confirmed", "Eligible"]} rows={d.eligibility.map((x) => [
            x.roll_no, x.name, x.team_code || "—", `${Math.round(x.attendance_pct)}%`, x.name_confirmed ? "yes" : <span key="n" className="text-amber-700">no</span>,
            x.eligible ? <Badge key="e" tone="teal">yes</Badge> : <span key="r" className="text-xs text-rose-600">{x.reasons.join("; ")}</span>,
          ])} />
        </Section>
      </Card>
      {admin && <Awards ev={ev} awards={d.awards} teams={teams.data || []} reload={reload} />}
      <Card className="p-5">
        <Section title={`Certificate list (${d.planned.length})`}>
          <p className="text-sm mb-2">
            {d.approved_at ? (d.approval_current ? <>Approved by the HOD {fmtDate(d.approved_at)}.</> : <span className="text-amber-700">The list changed after approval; it must be approved again.</span>) : "Waiting for HOD approval."}
          </p>
          <div className="flex flex-wrap gap-2 mb-3">
            {(has("hod") || admin) && !d.approval_current && (
              <Button size="sm" disabled={busy} onClick={() => {
                const reason = has("hod") ? null : window.prompt("You are approving for the HOD. Reason:");
                if (!has("hod") && !reason) return;
                run(() => wem.post(`/events/${ev.id}/certificates/approve`, { reason }), { onDone: reload });
              }}>Approve list</Button>
            )}
            {admin && <Button size="sm" disabled={busy || !d.approval_current} onClick={() => run((x) => wem.post(`/events/${ev.id}/certificates/generate`, { email: true, ...x }), { onDone: reload, ok: "Certificates generated and emailed" })}>Generate certificates</Button>}
            {d.issued.length > 0 && <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => wem.download(`/events/${ev.id}/certificates.zip`, `certificates-${ev.code_prefix || ev.id}.zip`))}><Download size={14} /> Download all (zip)</Button>}
          </div>
          <Note msg={msg} />
          <Table head={["Roll", "Name", "Type", "Title"]} rows={d.planned.map((x) => [x.roll_no, x.name, x.type, x.title])} />
        </Section>
      </Card>
      <Card className="p-5">
        <Section title={`Issued (${d.issued.length})`}>
          <Table head={["Number", "Name", "Type", "Issued", "Status", ""]} rows={d.issued.map((x) => [
            x.certificate_no, x.name, x.type, fmtDate(x.issued_at, false),
            x.revoked_at ? <Badge key="r" tone="rose">revoked</Badge> : <Badge key="v" tone="teal">valid</Badge>,
            <span key="a" className="flex gap-2 text-sm">
              <button type="button" className="text-brand-600" onClick={() => run(() => wem.download(`/certificates/${x.id}/pdf`, `${x.certificate_no}.pdf`))}>PDF</button>
              {admin && !x.revoked_at && <button type="button" className="text-rose-600" onClick={() => { const reason = window.prompt("Reason for revoking:"); if (reason) run(() => wem.post(`/certificates/${x.id}/revoke`, { reason }), { onDone: reload }); }}>Revoke</button>}
            </span>,
          ])} />
        </Section>
      </Card>
    </div>
  );
}

function Awards({ ev, awards, teams, reload }) {
  const [rows, setRows] = useState(awards.length ? awards : []);
  const { busy, msg, run } = useAction();
  const upd = (i, k, v) => setRows(rows.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <Card className="p-5">
      <Section title="Awards (winner and special certificates)">
        {rows.map((a, i) => (
          <div key={i} className="flex flex-wrap gap-2 mb-2 items-center">
            <Select className="h-9" value={a.type} onChange={(e) => upd(i, "type", e.target.value)}><option value="winner">Winner</option><option value="special">Special</option></Select>
            <Input className="h-9 max-w-xs" value={a.title} onChange={(e) => upd(i, "title", e.target.value)} placeholder="e.g. First place" />
            <Select className="h-9" value={a.team_id || ""} onChange={(e) => upd(i, "team_id", e.target.value || null)}>
              <option value="">Choose team…</option>
              {teams.filter((t) => t.status !== "dissolved").map((t) => <option key={t.id} value={t.id}>{t.code}{t.name ? ` · ${t.name}` : ""}</option>)}
            </Select>
            <button type="button" onClick={() => setRows(rows.filter((_, j) => j !== i))}><Trash2 size={14} /></button>
          </div>
        ))}
        <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={() => setRows([...rows, { type: "winner", title: "", team_id: null }])}><Plus size={14} /> Award</Button>
          <Button size="sm" disabled={busy} onClick={() => run(() => wem.put(`/events/${ev.id}/awards`, { awards: rows.filter((r) => r.title.trim()) }), { onDone: reload, ok: "Awards saved. The HOD must approve the list again." })}>Save awards</Button>
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}
