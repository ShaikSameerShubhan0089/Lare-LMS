// One college without an MOU: its details and departments, its people
// (Principal, Dean, HODs, cell chairpersons, coordinators), its letterhead and
// its workshops. A super admin marks the MOU as signed here.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CalendarPlus, Handshake, Palette, Save } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import Staff from "../wem/Staff.jsx";
import { ErrorBox, Note, Section, StateBadge, Table, TextArea, fmtDate, useAction, useLoad } from "../wem/kit.jsx";

const FIELDS = [["name", "College name"], ["short_name", "Short name"], ["website", "Website"],
  ["address", "Address"], ["city", "City"], ["state", "State"]];

export default function College() {
  const { id } = useParams();
  const d = useLoad(() => wem.get(`/outreach/colleges/${id}`), [id]);
  const { busy, msg, run } = useAction();
  const [f, setF] = useState(null);
  useEffect(() => {
    if (d.data) setF({ ...Object.fromEntries(FIELDS.map(([k]) => [k, d.data[k] || ""])),
      notes: d.data.notes || "", departments: (d.data.departments || []).join(", ") });
  }, [d.data]);
  if (d.err) return <ErrorBox err={d.err} />;
  if (!d.data || !f) return <Loading />;
  const c = d.data;
  const open = c.status === "outreach";
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const save = () => run(() => wem.patch(`/outreach/colleges/${id}`, {
    ...Object.fromEntries(FIELDS.map(([k]) => [k, f[k]])), notes: f.notes,
    departments: f.departments.split(",").map((x) => x.trim()).filter(Boolean),
  }), { ok: "Saved", onDone: d.reload });
  const convert = () => {
    const ref = window.prompt(`Mark the MOU with ${c.name} as signed?\n\nThe college becomes a partner college with its events, staff, students and reports. MOU reference (optional):`, "");
    if (ref === null) return;
    run(() => wem.post(`/outreach/colleges/${id}/convert`, { mou_ref: ref.trim() || null }),
      { ok: "MOU signed: the college is now a partner college", onDone: d.reload });
  };

  return (
    <div className="space-y-5">
      <Link to="/outreach" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-ink-900"><ArrowLeft size={14} /> Colleges</Link>
      <PageHeader
        eyebrow={open ? "College without an MOU" : "MOU signed"}
        title={c.name}
        subtitle={[c.address, c.city, c.state].filter(Boolean).join(", ")}
        right={
          <div className="flex flex-wrap gap-2">
            {open && <Link to={`/wem?new=${c.id}`}><Button size="sm"><CalendarPlus size={15} /> New workshop / event</Button></Link>}
            <Link to="/wem/studio"><Button size="sm" variant="secondary"><Palette size={15} /> Letterhead & posters</Button></Link>
            {c.can_convert && <Button size="sm" variant="secondary" disabled={busy} onClick={convert}><Handshake size={15} /> MOU signed</Button>}
          </div>
        }
      />
      <Note msg={msg} />
      {!open && (
        <Card className="p-4 text-sm text-teal-700 bg-teal-50/60">
          MOU signed{c.mou_ref ? ` (${c.mou_ref})` : ""} on {fmtDate(c.converted_at, false)}. This college is now a partner college:
          manage it from Institution and User Management. Its past workshops and reports are kept.
        </Card>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-4"><div className="text-xs text-slate-500">Workshops & events</div><div className="text-2xl font-semibold">{c.events}</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Students registered</div><div className="text-2xl font-semibold">{c.students}</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Principal</div>
          <div className="font-semibold truncate">{c.principal?.name || <span className="text-rose-600">not added</span>}</div>
          {c.principal?.email && <div className="text-xs text-slate-500 truncate">{c.principal.email}</div>}
        </Card>
      </div>

      <Card className="p-5">
        <Section title="Workshops & events">
          <Table head={["Name", "Type", "Dates", "State", "Students", ""]} empty="No workshops yet"
            rows={(c.event_list || []).map((e) => [
              <span key="n" className="font-medium">{e.name}</span>,
              <span key="t" className="capitalize">{e.type}</span>,
              `${fmtDate(e.start_date, false)}${e.end_date && e.end_date !== e.start_date ? ` – ${fmtDate(e.end_date, false)}` : ""}`,
              <StateBadge key="s" state={e.state} />,
              e.students,
              <Link key="o" to={`/wem/events/${e.id}/manage`} className="text-sm font-semibold text-brand-600">Open</Link>,
            ])} />
        </Section>
      </Card>

      {c.can_edit && (
        <Card className="p-5">
          <Section title="College details" right={<Button size="sm" disabled={busy} onClick={save}><Save size={14} /> Save</Button>}>
            <div className="grid gap-3 md:grid-cols-3">
              {FIELDS.map(([k, l]) => <Field key={k} label={l}><Input value={f[k]} onChange={set(k)} /></Field>)}
            </div>
            <Field label="Departments" hint="Comma separated. A department already given to staff stays."><Input value={f.departments} onChange={set("departments")} /></Field>
            <Field label="Notes"><TextArea className="min-h-[70px]" value={f.notes} onChange={set("notes")} /></Field>
          </Section>
        </Card>
      )}

      <Card className="p-5">
        <Section title="People">
          <p className="text-sm text-slate-500 mb-3">
            The Principal, Dean, HODs, cell chairpersons and faculty coordinators who run workshops here. Each gets a LARE Learn account
            for this college that opens only Workshops & Events. {open && <Badge tone="amber">No MOU</Badge>}
          </p>
          <Staff fixed={{ id: c.id, name: c.name }} outreach={open} />
        </Section>
      </Card>
    </div>
  );
}
