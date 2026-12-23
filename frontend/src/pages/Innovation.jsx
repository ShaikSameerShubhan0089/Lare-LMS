// Patent and startup track: students shape a strong project into a patent
// disclosure or a startup case, check readiness, and send it to the college's
// IPR / incubation cell, which reviews it and records verified milestones.
import { useState } from "react";
import { CheckCircle2, Download, ExternalLink, Lightbulb, Plus, Rocket, Search, Send, ShieldCheck, Sparkles, Trash2, UserPlus } from "lucide-react";
import { Badge, Button, Card, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../components/ui/states.jsx";
import { api, downloadFile } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { ErrorBox, Note, Select, Table, Tabs, TextArea, fmtDate, useAction, useLoad } from "./wem/kit.jsx";

const N = (path, opts) => api.innovation(path, opts);
const CELL = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty"];
const STATUS = {
  draft: ["Draft", "slate"], submitted: ["With the cell", "amber"], changes_requested: ["Changes requested", "rose"],
  accepted: ["Accepted", "teal"], declined: ["Declined", "slate"],
};
const TRACK = { patent: "Patent", startup: "Startup" };

function StatusBadge({ s }) {
  const [l, t] = STATUS[s] || [s, "slate"];
  return <Badge tone={t}>{l}</Badge>;
}

export default function Innovation() {
  const { user } = useAuth();
  const roles = user?.roles || [];
  const staff = !roles.includes("student") && roles.some((r) => [...CELL, "tpo"].includes(r));
  const [open, setOpen] = useState(null);
  return (
    <div>
      <PageHeader title="Patents & Startups" subtitle={staff ? "Ideas sent to the IPR and incubation cell, and the college's innovation record." : "Take a strong project towards a patent filing or the incubation cell."} />
      {open ? <CaseView id={open} onBack={() => setOpen(null)} />
        : staff ? <StaffHome onOpen={setOpen} /> : <StudentHome onOpen={setOpen} />}
    </div>
  );
}

// ---------------------------------------------------------------- student
function StudentHome({ onOpen }) {
  const list = useLoad(() => N("/cases/me"), []);
  const [f, setF] = useState(null);
  const a = useAction();
  if (list.loading) return <Loading />;
  if (list.err) return <ErrorBox err={list.err} />;
  const create = async () => {
    const r = await a.run(() => N("/cases", { method: "POST", body: { title: f.title.trim(), track: f.track, source: f.source || null } }));
    if (r) onOpen(r.id);
  };
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center gap-2 font-semibold text-ink-900"><ShieldCheck size={18} /> Patent path</div>
          <p className="mt-2 text-sm text-slate-600">Check novelty against prior art, make sure it is patentable in India, and prepare an invention disclosure for the IPR cell. File before you publish or demo in public.</p>
        </Card>
        <Card className="p-5">
          <div className="flex items-center gap-2 font-semibold text-ink-900"><Rocket size={18} /> Startup path</div>
          <p className="mt-2 text-sm text-slate-600">Validate the problem with customers, build a minimum product, write the revenue model, and pitch to the incubation cell for mentoring and seed support.</p>
        </Card>
      </div>
      {f ? (
        <Card className="p-5 space-y-3">
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Title"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Low-power soil moisture probe" /></Field>
            <Field label="Track">
              <Select value={f.track} onChange={(e) => setF({ ...f, track: e.target.value })}>
                <option value="patent">Patent</option><option value="startup">Startup</option>
              </Select>
            </Field>
            <Field label="From project or paper (optional)"><Input value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} /></Field>
          </div>
          <div className="flex gap-2">
            <Button disabled={a.busy || f.title.trim().length < 4} onClick={create}>Create</Button>
            <Button variant="secondary" onClick={() => setF(null)}>Cancel</Button>
          </div>
          <Note msg={a.msg} />
        </Card>
      ) : <Button onClick={() => setF({ title: "", track: "patent", source: "" })}><Plus size={14} /> New idea</Button>}
      {list.data.length === 0 ? <Card className="p-6 text-slate-600">No ideas yet. Start with your best project.</Card> : (
        <div className="grid gap-3 md:grid-cols-2">
          {list.data.map((c) => (
            <Card key={c.id} className="p-5 cursor-pointer hover:shadow-md transition" onClick={() => onOpen(c.id)}>
              <div className="flex items-start justify-between gap-2">
                <b className="text-ink-900">{c.title}</b>
                <StatusBadge s={c.status} />
              </div>
              <p className="mt-1 text-sm text-slate-500">{TRACK[c.track]} · readiness {c.readiness.score}/100 · {c.members.length} in team</p>
              {c.milestones.length > 0 && <p className="mt-2 text-xs text-slate-500">Latest: {c.milestones[c.milestones.length - 1].label}</p>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- staff
function StaffHome({ onOpen }) {
  const [status, setStatus] = useState("submitted");
  const [track, setTrack] = useState("");
  const qs = new URLSearchParams(Object.entries({ status, track }).filter(([, v]) => v)).toString();
  const list = useLoad(() => N(`/cases${qs ? `?${qs}` : ""}`), [qs]);
  const sm = useLoad(() => N("/summary"), []);
  const [msg, setMsg] = useState(null);
  return (
    <div className="space-y-4">
      {sm.data && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile icon={ShieldCheck} label="Patent cases" value={sm.data.patents} />
          <StatTile icon={Rocket} label="Startup cases" value={sm.data.startups} tone="teal" />
          <StatTile icon={Send} label="Waiting for review" value={sm.data.by_status.submitted} tone="amber" />
          <StatTile icon={CheckCircle2} label="Patents filed (verified)" value={sm.data.milestones.provisional_filed || 0} sub={`${sm.data.milestones.granted || 0} granted · ${sm.data.milestones.incubated || 0} incubated`} />
        </div>
      )}
      <Card className="p-4 flex flex-wrap items-center gap-2">
        <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {Object.entries(STATUS).filter(([k]) => k !== "draft").map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}
        </Select>
        <Select value={track} onChange={(e) => setTrack(e.target.value)} aria-label="Track">
          <option value="">Both tracks</option><option value="patent">Patent</option><option value="startup">Startup</option>
        </Select>
        <Button variant="secondary" size="sm" onClick={() => downloadFile("/lms/v1/innovation/register", "innovation-register.xlsx").catch((e) => setMsg({ ok: false, text: e.message }))}>
          <Download size={14} /> Register (Excel)
        </Button>
        <span className="text-xs text-slate-500">Verified filings and incubations also appear in the NAAC / NBA evidence export.</span>
      </Card>
      <Note msg={msg} />
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : (
        <Table
          head={["Idea", "Track", "Team", "Readiness", "Status", "Updated", ""]}
          rows={list.data.map((c) => [
            <b key="t">{c.title}</b>, TRACK[c.track], c.members.map((m) => m.name).join(", "), `${c.readiness.score}/100`,
            <StatusBadge key="s" s={c.status} />, fmtDate(c.updated_at, false),
            <Button key="o" size="sm" variant="secondary" onClick={() => onOpen(c.id)}>Open</Button>,
          ])}
          empty="Nothing here"
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- one case
function CaseView({ id, onBack }) {
  const c = useLoad(() => N(`/cases/${id}`), [id]);
  const [tab, setTab] = useState("details");
  if (c.loading && !c.data) return <Loading />;
  if (c.err) return <ErrorBox err={c.err} />;
  const x = c.data;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="ghost" size="sm" onClick={onBack}>← All ideas</Button>
        <div className="flex items-center gap-2">
          <Badge tone="slate">{TRACK[x.track]}</Badge>
          <StatusBadge s={x.status} />
          {x.track === "patent" && (
            <Button size="sm" variant="secondary" onClick={() => downloadFile(`/lms/v1/innovation/cases/${x.id}/disclosure`, "invention-disclosure.docx")}>
              <Download size={14} /> Disclosure form
            </Button>
          )}
        </div>
      </div>
      <h2 className="font-display text-2xl font-bold text-ink-900">{x.title}</h2>
      {x.review_note && (
        <div className={`rounded-xl px-4 py-3 text-sm ${x.status === "accepted" ? "bg-teal-500/10 text-teal-800" : "bg-rose-500/10 text-rose-800"}`}>
          <b>{x.guide_name || "Cell"}:</b> {x.review_note}
        </div>
      )}
      <Tabs tabs={[["details", "Idea"], ["readiness", `Readiness ${x.readiness.score}/100`], ["milestones", "Milestones"], ["team", "Team"]]} value={tab} onChange={setTab} />
      {tab === "details" && <Details x={x} onSaved={c.setData} />}
      {tab === "readiness" && <Readiness x={x} onSaved={c.setData} />}
      {tab === "milestones" && <Milestones x={x} onSaved={c.setData} />}
      {tab === "team" && <Team x={x} onSaved={c.setData} onDeleted={onBack} />}
      {x.is_cell && x.status === "submitted" && <ReviewBox x={x} onSaved={c.setData} />}
      {x.can_edit && <SubmitBox x={x} onSaved={c.setData} />}
    </div>
  );
}

function Details({ x, onSaved }) {
  const [f, setF] = useState({ problem: x.problem || "", solution: x.solution || "", novelty: x.novelty || "", market: x.market || "", source: x.source || "" });
  const [arts, setArts] = useState(x.prior_art);
  const [q, setQ] = useState("");
  const [links, setLinks] = useState(null);
  const a = useAction();
  const ro = !x.can_edit;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const save = () => a.run(() => N(`/cases/${x.id}`, { method: "PUT", body: { ...f, prior_art: arts.filter((p) => p.title.trim()) } }), { onDone: onSaved, ok: "Saved" });
  const search = async () => { const r = await a.run(() => N(`/prior-art?q=${encodeURIComponent(q)}`)); if (r) setLinks(r); };
  return (
    <Card className="p-5 space-y-4">
      <Field label="Problem"><TextArea rows={4} value={f.problem} onChange={set("problem")} disabled={ro} /></Field>
      <Field label={x.track === "patent" ? "How the invention works" : "Solution and product"}><TextArea rows={6} value={f.solution} onChange={set("solution")} disabled={ro} /></Field>
      <Field label={x.track === "patent" ? "What is new and not obvious" : "Why customers will switch to you"}><TextArea rows={4} value={f.novelty} onChange={set("novelty")} disabled={ro} /></Field>
      {x.track === "startup" && <Field label="Customers and revenue model"><TextArea rows={4} value={f.market} onChange={set("market")} disabled={ro} /></Field>}
      <Field label="Came from (project or paper)"><Input value={f.source} onChange={set("source")} disabled={ro} /></Field>
      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-700">{x.track === "patent" ? "Closest prior art (patents and papers)" : "Competitors and alternatives"}</p>
        {arts.map((p, i) => (
          <div key={i} className="grid gap-2 md:grid-cols-[1fr_1fr_1.5fr_auto]">
            <Input value={p.title} disabled={ro} placeholder="Title or number" onChange={(e) => setArts(arts.map((y, j) => (j === i ? { ...y, title: e.target.value } : y)))} />
            <Input value={p.url || ""} disabled={ro} placeholder="https://" onChange={(e) => setArts(arts.map((y, j) => (j === i ? { ...y, url: e.target.value } : y)))} />
            <Input value={p.note || ""} disabled={ro} placeholder="How yours differs" onChange={(e) => setArts(arts.map((y, j) => (j === i ? { ...y, note: e.target.value } : y)))} />
            {!ro && <Button variant="secondary" size="sm" onClick={() => setArts(arts.filter((_, j) => j !== i))} aria-label="Remove"><Trash2 size={14} /></Button>}
          </div>
        ))}
        {!ro && <Button variant="secondary" size="sm" onClick={() => setArts([...arts, { title: "", url: "", note: "" }])}><Plus size={14} /> Add</Button>}
      </div>
      {x.track === "patent" && (
        <div className="rounded-xl bg-slate-50 p-4 space-y-2">
          <p className="text-sm font-medium text-slate-700">Search patent databases</p>
          <div className="flex gap-2">
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="key words, e.g. capacitive soil moisture low power" />
            <Button variant="secondary" disabled={a.busy || q.trim().length < 3} onClick={search}><Search size={14} /> Search</Button>
          </div>
          {links && (
            <div className="text-sm space-y-1">
              {links.links.map((l) => <a key={l.name} href={l.url} target="_blank" rel="noopener noreferrer" className="mr-4 inline-flex items-center gap-1 text-brand-600">{l.name} <ExternalLink size={12} /></a>)}
              <p className="text-xs text-slate-500">{links.tip}</p>
            </div>
          )}
        </div>
      )}
      {!ro && <Button disabled={a.busy} onClick={save}>Save</Button>}
      <Note msg={a.msg} />
    </Card>
  );
}

function Readiness({ x, onSaved }) {
  const [ans, setAns] = useState(x.checklist);
  const [adv, setAdv] = useState(null);
  const a = useAction();
  const r = x.readiness;
  const ro = !x.can_edit;
  const save = () => a.run(() => N(`/cases/${x.id}`, { method: "PUT", body: { checklist: ans } }), { onDone: onSaved, ok: "Saved" });
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <Card className="p-5 space-y-3">
        {r.checklist.map((q) => (
          <label key={q.key} className="flex items-start gap-3 text-sm text-slate-700">
            {q.number ? (
              <Input type="number" min={0} className="w-24" value={ans[q.key] ?? 0} disabled={ro} onChange={(e) => setAns({ ...ans, [q.key]: Number(e.target.value) })} />
            ) : (
              <input type="checkbox" className="mt-1" checked={!!ans[q.key]} disabled={ro} onChange={(e) => setAns({ ...ans, [q.key]: e.target.checked })} />
            )}
            <span>{q.question}{q.critical && <span className="ml-1 text-rose-600">*</span>}</span>
          </label>
        ))}
        <p className="text-xs text-slate-500"><span className="text-rose-600">*</span> must be met before the idea is ready.</p>
        {!ro && <Button disabled={a.busy} onClick={save}>Save answers</Button>}
        <Note msg={a.msg} />
      </Card>
      <div className="space-y-4">
        <Card className="p-5">
          <p className="text-sm text-slate-500">Readiness</p>
          <p className="font-display text-3xl font-bold text-ink-900">{r.score}/100</p>
          <Badge tone={r.ready ? "teal" : "amber"}>{r.ready ? "Ready for the cell" : "Not ready yet"}</Badge>
          <ul className="mt-3 list-disc pl-5 text-sm text-slate-600 space-y-1">{r.advice.map((t, i) => <li key={i}>{t}</li>)}</ul>
        </Card>
        <Card className="p-5 space-y-2">
          <Button variant="secondary" disabled={a.busy} onClick={async () => { const v = await a.run(() => N(`/cases/${x.id}/advice`, { method: "POST" })); if (v) setAdv(v); }}>
            <Sparkles size={14} /> Get advice
          </Button>
          {adv && (
            <div className="text-sm text-slate-700 space-y-2">
              {[["Strengths", adv.strengths], ["Risks", adv.risks], ["Next steps", adv.next_steps]].map(([h, items]) => items?.length > 0 && (
                <div key={h}><b>{h}</b><ul className="list-disc pl-5">{items.map((t, i) => <li key={i}>{t}</li>)}</ul></div>
              ))}
              <p className="text-xs text-slate-400">{adv.by_ai ? "AI advice" : "Rule-based advice"}</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

function Milestones({ x, onSaved }) {
  const [f, setF] = useState({ key: x.milestone_options[0]?.key || "", on: "", ref: "", note: "" });
  const a = useAction();
  const canAdd = x.status === "accepted" && (x.is_cell || x.role === "owner" || x.role === "member");
  return (
    <Card className="p-5 space-y-4">
      {x.status !== "accepted" && <p className="text-sm text-slate-500">Milestones are recorded after the cell accepts the idea.</p>}
      <Table
        head={["Milestone", "Date", "Number", "Note", "Verified", ""]}
        rows={x.milestones.map((m) => [
          m.label, m.on, m.ref || "—", m.note || "—",
          m.verified ? <Badge key="v" tone="teal">Verified</Badge> : x.is_cell
            ? <Button key="v" size="sm" variant="secondary" disabled={a.busy} onClick={() => a.run(() => N(`/cases/${x.id}/milestones/${m.id}`, { method: "PATCH", body: { verified: true } }), { onDone: onSaved })}>Verify</Button>
            : <Badge key="v" tone="amber">Waiting</Badge>,
          (x.is_cell || (!m.verified && x.role !== "staff")) && (
            <Button key="d" size="sm" variant="ghost" disabled={a.busy} aria-label="Remove" onClick={() => { if (window.confirm("Remove this milestone?")) a.run(() => N(`/cases/${x.id}/milestones/${m.id}`, { method: "DELETE" }), { onDone: onSaved }); }}><Trash2 size={14} /></Button>
          ),
        ])}
        empty="No milestones yet"
      />
      {canAdd && (
        <div className="grid gap-2 md:grid-cols-[1.4fr_1fr_1fr_1.4fr_auto] items-end">
          <Field label="Milestone"><Select value={f.key} onChange={(e) => setF({ ...f, key: e.target.value })}>{x.milestone_options.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}</Select></Field>
          <Field label="Date"><Input type="date" value={f.on} onChange={(e) => setF({ ...f, on: e.target.value })} /></Field>
          <Field label="Application / reg. no"><Input value={f.ref} onChange={(e) => setF({ ...f, ref: e.target.value })} /></Field>
          <Field label="Note"><Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
          <Button disabled={a.busy || !f.on} onClick={() => a.run(() => N(`/cases/${x.id}/milestones`, { method: "POST", body: { key: f.key, on: f.on, ref: f.ref || null, note: f.note || null } }), { onDone: (r) => { onSaved(r); setF({ ...f, on: "", ref: "", note: "" }); } })}>Add</Button>
        </div>
      )}
      {canAdd && !x.is_cell && <p className="text-xs text-slate-500">The cell verifies milestones you add; only verified ones count in the college's NAAC report.</p>}
      <Note msg={a.msg} />
    </Card>
  );
}

function Team({ x, onSaved, onDeleted }) {
  const [roll, setRoll] = useState("");
  const a = useAction();
  return (
    <Card className="p-5 space-y-3">
      <Table
        head={["Name", "Roll no", ""]}
        rows={x.members.map((m) => [m.name, m.roll_no, x.role === "owner" && m.user_id !== x.owner_id && (
          <Button key="r" size="sm" variant="ghost" disabled={a.busy} onClick={() => a.run(() => N(`/cases/${x.id}/members/${m.user_id}`, { method: "DELETE" }), { onDone: onSaved })}><Trash2 size={14} /></Button>
        )])}
      />
      {x.role === "owner" && (
        <div className="flex gap-2">
          <Input value={roll} onChange={(e) => setRoll(e.target.value)} placeholder="Teammate's roll number" />
          <Button variant="secondary" disabled={a.busy || !roll.trim()} onClick={() => a.run(() => N(`/cases/${x.id}/members`, { method: "POST", body: { roll_no: roll.trim() } }), { onDone: (r) => { onSaved(r); setRoll(""); } })}><UserPlus size={14} /> Add</Button>
        </div>
      )}
      {x.role === "owner" && x.status !== "accepted" && (
        <Button variant="secondary" disabled={a.busy} onClick={() => { if (window.confirm("Delete this idea?")) a.run(() => N(`/cases/${x.id}`, { method: "DELETE" }), { onDone: onDeleted }); }}><Trash2 size={14} /> Delete idea</Button>
      )}
      <Note msg={a.msg} />
    </Card>
  );
}

function SubmitBox({ x, onSaved }) {
  const [note, setNote] = useState("");
  const a = useAction();
  return (
    <Card className="p-5 space-y-2">
      <p className="text-sm text-slate-600">
        {x.readiness.ready ? "Ready to send to the IPR / incubation cell." : "You can send it now, but the cell will see the readiness gaps."}
      </p>
      <TextArea rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note for the cell (optional)" />
      <Button disabled={a.busy} onClick={() => a.run(() => N(`/cases/${x.id}/submit`, { method: "POST", body: { note: note || null } }), { onDone: onSaved, ok: "Sent to the cell" })}><Send size={14} /> Send to the cell</Button>
      <Note msg={a.msg} />
    </Card>
  );
}

function ReviewBox({ x, onSaved }) {
  const [note, setNote] = useState("");
  const a = useAction();
  const decide = (decision) => a.run(() => N(`/cases/${x.id}/review`, { method: "POST", body: { decision, note: note || null } }), { onDone: onSaved });
  return (
    <Card className="p-5 space-y-2 border-amber-300">
      <p className="font-semibold text-ink-900 flex items-center gap-2"><Lightbulb size={16} /> Cell review</p>
      <TextArea rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Feedback for the team (needed when asking for changes or declining)" />
      <div className="flex flex-wrap gap-2">
        <Button disabled={a.busy} onClick={() => decide("accepted")}>Accept</Button>
        <Button variant="secondary" disabled={a.busy} onClick={() => decide("changes_requested")}>Ask for changes</Button>
        <Button variant="secondary" disabled={a.busy} onClick={() => decide("declined")}>Decline</Button>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}
