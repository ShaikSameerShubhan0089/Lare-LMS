// Colleges without an MOU (outreach). LARE outreach staff and admins add a
// college with its Principal, then run its workshops with the full event
// management. Each college's own people see only their college here.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Handshake, Plus } from "lucide-react";
import { wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { EmptyState, Loading, PageHeader } from "../../components/ui/states.jsx";
import { ErrorBox, Note, Section, TextArea, useAction, useLoad } from "../wem/kit.jsx";

const STAFF = ["super_admin", "company_admin", "outreach"];

export default function Colleges() {
  const { user } = useAuth();
  const staff = (user?.roles || []).some((r) => STAFF.includes(r));
  const list = useLoad(() => wem.get("/outreach/colleges"));
  const [adding, setAdding] = useState(false);
  const rows = list.data || [];
  const live = rows.filter((c) => c.status === "outreach");
  const signed = rows.filter((c) => c.status !== "outreach");

  return (
    <div>
      <PageHeader
        eyebrow="Outreach"
        title={staff ? "Colleges without an MOU" : "Our college"}
        subtitle={staff
          ? "Run workshops and events at colleges that have not adopted the LMS yet. Each college gets its own people, letterhead, events and activity files. When the MOU is signed, everything moves into the full LMS."
          : "Your college's workshops with LARE."}
        right={staff && <Button size="sm" onClick={() => setAdding((v) => !v)}><Plus size={16} /> Add college</Button>}
      />
      {adding && <AddCollege onDone={() => { setAdding(false); list.reload(); }} />}
      <ErrorBox err={list.err} />
      {list.loading ? <Loading /> : !rows.length ? (
        <EmptyState title="No colleges yet" hint={staff ? "Add the college you are visiting, with its Principal." : "LARE has not added your college yet."} />
      ) : (
        <>
          <Grid rows={live} />
          {signed.length > 0 && (
            <div className="mt-8">
              <h2 className="text-sm font-semibold text-slate-600 mb-3">MOU signed (now partner colleges)</h2>
              <Grid rows={signed} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Grid({ rows }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {rows.map((c) => (
        <Link key={c.id} to={`/outreach/${c.id}`} className="block min-w-0">
          <Card className="p-5 h-full hover:ring-1 hover:ring-brand-500/40 transition">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="font-semibold text-ink-900 truncate">{c.name}</h3>
                <p className="text-sm text-slate-500 truncate">{[c.city, c.state].filter(Boolean).join(", ") || "No address yet"}</p>
              </div>
              {c.status === "outreach" ? <Badge tone="amber">No MOU</Badge> : <Badge tone="teal">MOU signed</Badge>}
            </div>
            <div className="mt-4 grid grid-cols-3 gap-2 text-center">
              <Stat label="Events" value={c.events} />
              <Stat label="Students" value={c.students} />
              <Stat label="Departments" value={(c.departments || []).length} />
            </div>
            <p className="mt-3 text-xs text-slate-500 truncate">
              Principal: {c.principal ? c.principal.name : <span className="text-rose-600">not added</span>}
            </p>
          </Card>
        </Link>
      ))}
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl bg-slate-50 py-2">
      <div className="text-lg font-semibold text-ink-900">{value ?? 0}</div>
      <div className="text-[11px] text-slate-500">{label}</div>
    </div>
  );
}

function AddCollege({ onDone }) {
  const nav = useNavigate();
  const { busy, msg, run } = useAction();
  const [f, setF] = useState({ name: "", short_name: "", address: "", city: "", state: "", website: "", departments: "", notes: "" });
  const [p, setP] = useState({ full_name: "", email: "", phone: "", designation: "Principal" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const setp = (k) => (e) => setP({ ...p, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    const blank = (v) => v.trim() || null;
    const r = await run(() => wem.post("/outreach/colleges", {
      name: f.name.trim(), short_name: blank(f.short_name), address: blank(f.address), city: blank(f.city),
      state: blank(f.state), website: blank(f.website), notes: blank(f.notes),
      departments: f.departments.split(",").map((d) => d.trim()).filter(Boolean),
      principal: { full_name: p.full_name.trim(), email: p.email.trim(), phone: blank(p.phone), designation: blank(p.designation) },
    }));
    if (r) { onDone(); nav(`/outreach/${r.id}`); }
  };
  return (
    <Card className="p-5 mb-6">
      <form onSubmit={submit}>
        <Section title="College">
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="College name"><Input value={f.name} onChange={set("name")} required minLength={2} /></Field>
            <Field label="Short name" hint="Used on posters, e.g. GIT"><Input value={f.short_name} onChange={set("short_name")} /></Field>
            <Field label="Website"><Input value={f.website} onChange={set("website")} /></Field>
            <Field label="Address"><Input value={f.address} onChange={set("address")} /></Field>
            <Field label="City"><Input value={f.city} onChange={set("city")} /></Field>
            <Field label="State"><Input value={f.state} onChange={set("state")} /></Field>
          </div>
          <Field label="Departments" hint="Comma separated, as the college names them, e.g. CSE, ECE, MECH">
            <Input value={f.departments} onChange={set("departments")} />
          </Field>
          <Field label="Notes" hint="Optional: who you met, what was agreed"><TextArea className="min-h-[70px]" value={f.notes} onChange={set("notes")} /></Field>
        </Section>
        <Section title="Principal (required)">
          <p className="text-sm text-slate-500 mb-3">
            Every college needs its Principal. They get a LARE Learn account for this college and approve and watch its workshops.
            Add the Dean, HODs, cell chairpersons and coordinators on the next page.
          </p>
          <div className="grid gap-3 md:grid-cols-4">
            <Field label="Full name"><Input value={p.full_name} onChange={setp("full_name")} required minLength={2} /></Field>
            <Field label="Email"><Input type="email" value={p.email} onChange={setp("email")} required /></Field>
            <Field label="Phone"><Input value={p.phone} onChange={setp("phone")} /></Field>
            <Field label="Designation"><Input value={p.designation} onChange={setp("designation")} /></Field>
          </div>
        </Section>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={busy}><Handshake size={16} /> Add college</Button>
        </div>
        <Note msg={msg} />
      </form>
    </Card>
  );
}
