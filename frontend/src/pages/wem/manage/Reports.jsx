// Reports (FR-ADM-3..6): exports, final report, audit log, bulk undo, photos,
// plus announcements to groups and message templates (FR-MSG).
import { useState } from "react";
import { Download, ImagePlus, Trash2, Undo2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Note, Section, Select, Table, TextArea, fmtDate, readFile, useAction, useLoad } from "../kit.jsx";

const EXPORTS = [["roster", "Roster"], ["teams", "Teams"], ["attendance", "Attendance"], ["projects", "Projects"], ["marks", "Marks"], ["certificates", "Certificates"]];

export default function Reports({ ev, has }) {
  const admin = has("admin");
  return (
    <div className="space-y-6">
      {has("admin", "event_coordinator") && <Announce ev={ev} />}
      {(ev.pre_assessment_id || ev.post_assessment_id) && <TestReport ev={ev} />}
      <ExportsCard ev={ev} />
      {has("admin", "event_coordinator") && <Templates ev={ev} />}
      <Photos ev={ev} canEdit={has("admin", "event_coordinator")} />
      {admin && <BulkOps ev={ev} />}
      {has("admin", "hod") && <Audit ev={ev} />}
    </div>
  );
}

// Pre/post test improvement (CRT, workshops, FDP/SDP).
function TestReport({ ev }) {
  const r = useLoad(() => wem.get(`/events/${ev.id}/tests/report`), [ev.id]);
  if (r.loading) return <Card className="p-5 text-sm text-slate-500">Loading test report…</Card>;
  if (r.err) return <Card className="p-5 text-sm text-rose-600">{r.err.message}</Card>;
  const d = r.data;
  const fmt = (v) => (v == null ? "—" : `${Math.round(v * 10) / 10}%`);
  const csv = () => {
    const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const lines = [["Roll no", "Name", "Branch", "Pre %", "Post %", "Gain"].map(q).join(",")]
      .concat(d.students.map((x) => [x.roll_no, x.name, x.branch, x.pre, x.post, x.gain].map(q).join(",")));
    const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url; a.download = `${ev.code_prefix || "event"}-pre-post.csv`; a.click();
    URL.revokeObjectURL(url);
  };
  const tiles = [
    ["Average pre-test", fmt(d.avg_pre), `${d.took_pre} of ${d.enrolled} took it`],
    ["Average post-test", fmt(d.avg_post), `${d.took_post} of ${d.enrolled} took it`],
    ["Average gain", d.avg_gain == null ? "—" : `${d.avg_gain > 0 ? "+" : ""}${d.avg_gain} pts`, `across ${d.took_both} who took both`],
    ["Improved", `${d.improved} / ${d.took_both}`, "students whose score went up"],
  ];
  return (
    <Card className="p-5">
      <Section title="Pre/post test improvement" right={<Button size="sm" variant="secondary" onClick={csv}><Download size={14} /> CSV</Button>}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 mb-4">
          {tiles.map(([l, v, sub]) => (
            <div key={l} className="rounded-xl border border-slate-200 p-3">
              <p className="text-xs text-slate-500">{l}</p>
              <p className="text-xl font-semibold mt-1">{v}</p>
              <p className="text-xs text-slate-500">{sub}</p>
            </div>
          ))}
        </div>
        <p className="text-sm text-slate-600 mb-3">
          Score bands, pre → post: {Object.keys(d.bands.pre).map((b) => `${b}%: ${d.bands.pre[b]} → ${d.bands.post[b]}`).join(" · ")}
        </p>
        <Table head={["Roll no", "Name", "Pre", "Post", "Gain"]}
          rows={d.students.map((x) => [x.roll_no, x.name, fmt(x.pre), fmt(x.post),
            x.gain == null ? "—" : <span className={x.gain >= 0 ? "text-teal-600" : "text-rose-600"}>{x.gain > 0 ? "+" : ""}{x.gain}</span>])} />
      </Section>
    </Card>
  );
}

function ExportsCard({ ev }) {
  const { busy, msg, run } = useAction();
  const name = ev.code_prefix || "event";
  return (
    <Card className="p-5">
      <Section title="Exports">
        <div className="flex flex-wrap gap-2">
          {EXPORTS.map(([k, l]) => (
            <span key={k} className="inline-flex rounded-md border border-slate-200 overflow-hidden text-sm">
              <span className="px-2 py-1.5 bg-slate-50">{l}</span>
              <button type="button" disabled={busy} className="px-2 hover:bg-slate-50" onClick={() => run(() => wem.download(`/events/${ev.id}/exports/${k}?format=xlsx`, `${name}-${k}.xlsx`))}>Excel</button>
              <button type="button" disabled={busy} className="px-2 hover:bg-slate-50 border-l border-slate-200" onClick={() => run(() => wem.download(`/events/${ev.id}/exports/${k}?format=pdf`, `${name}-${k}.pdf`))}>PDF</button>
            </span>
          ))}
          <Button size="sm" disabled={busy} onClick={() => run(() => wem.download(`/events/${ev.id}/final-report`, `${name}-final-report.pdf`))}><Download size={14} /> Final report (PDF)</Button>
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function Announce({ ev }) {
  const groups = useLoad(() => wem.get(`/events/${ev.id}/groups`), [ev.id]);
  const [f, setF] = useState({ body: "", body_te: "", group: "" });
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-5">
      <Section title="Announcement">
        <div className="grid gap-3">
          <Field label="Send to">
            <Select value={f.group} onChange={(e) => setF({ ...f, group: e.target.value })}>
              <option value="">Everyone (#announcements)</option>
              {(groups.data || []).map((g) => <option key={g.key} value={g.key}>{g.label} (direct message)</option>)}
            </Select>
          </Field>
          <Field label="Message"><TextArea value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></Field>
          <Field label="Telugu (optional)"><TextArea value={f.body_te} onChange={(e) => setF({ ...f, body_te: e.target.value })} className="min-h-[60px]" /></Field>
          <div><Button size="sm" disabled={busy || !f.body.trim()} onClick={() => run(() => wem.post(`/events/${ev.id}/announcements`, { body: f.body, body_te: f.body_te || null, group: f.group || null, mentions: f.group ? [] : ["@all"] }), { onDone: () => setF({ body: "", body_te: "", group: f.group }), ok: "Sent" })}>Send</Button></div>
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function Templates({ ev }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/templates`), [ev.id]);
  const [f, setF] = useState({ name: "", body: "" });
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-5">
      <Section title="Message templates">
        <Table head={["Name", "Text", ""]} rows={(list.data || []).map((t) => [t.name, <span key="b" className="text-xs whitespace-pre-line">{t.body}</span>, t.global ? "global" : <button key="d" type="button" onClick={() => run(() => wem.del(`/events/${ev.id}/templates/${t.id}`), { onDone: list.reload })}><Trash2 size={14} /></button>])} />
        <div className="grid gap-2 mt-3 md:grid-cols-[200px_1fr_auto] items-end">
          <Field label="Name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Text"><Input value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></Field>
          <Button size="sm" disabled={busy || !f.name || !f.body} onClick={() => run(() => wem.post(`/events/${ev.id}/templates`, f), { onDone: () => { setF({ name: "", body: "" }); list.reload(); } })}>Add</Button>
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function Photos({ ev, canEdit }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/photos`), [ev.id]);
  const { busy, msg, run } = useAction();
  const add = (file) => run(async () => {
    if (file.size > 3 * 1024 * 1024) throw new Error("Photos must be 3 MB or smaller");
    const caption = window.prompt("Caption (optional):") || null;
    return wem.post(`/events/${ev.id}/photos`, { caption, data_url: await readFile(file) });
  }, { onDone: list.reload });
  return (
    <Card className="p-5">
      <Section title="Photos for the final report" right={canEdit && <label className={`inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer ${busy ? "opacity-50" : ""}`}><ImagePlus size={16} /> Add photo<input type="file" accept="image/png,image/jpeg" className="hidden" onChange={(e) => e.target.files[0] && add(e.target.files[0])} /></label>}>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {(list.data || []).map((p) => (
            <figure key={p.id} className="relative">
              <img src={p.data_url} alt={p.caption || ""} className="rounded-md w-full aspect-video object-cover" />
              {p.caption && <figcaption className="text-xs text-slate-500 mt-1">{p.caption}</figcaption>}
              {canEdit && <button type="button" className="absolute top-1 right-1 bg-white/80 rounded p-1" onClick={() => run(() => wem.del(`/events/${ev.id}/photos/${p.id}`), { onDone: list.reload })}><Trash2 size={12} /></button>}
            </figure>
          ))}
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function BulkOps({ ev }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/bulk-ops`), [ev.id]);
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-5">
      <Section title="Bulk changes (undo within 7 days)">
        <Table head={["When", "Change", "Records", "Reason", ""]} rows={(list.data || []).map((o) => [
          fmtDate(o.created_at), o.kind.replace(/_/g, " "), o.count, o.reason || "",
          o.undone_at ? `undone ${fmtDate(o.undone_at)}` : o.can_undo ? <Button key="u" size="sm" variant="ghost" disabled={busy} onClick={() => window.confirm("Undo this change?") && run(() => wem.post(`/events/${ev.id}/bulk-ops/${o.id}/undo`), { onDone: list.reload, ok: "Undone" })}><Undo2 size={14} /> Undo</Button> : "",
        ])} empty="No bulk changes" />
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function Audit({ ev }) {
  const [entity, setEntity] = useState("");
  const list = useLoad(() => wem.get(`/events/${ev.id}/audit?limit=300${entity ? `&entity=${entity}` : ""}`), [ev.id, entity]);
  const short = (o) => (o ? JSON.stringify(o).slice(0, 120) : "");
  return (
    <Card className="p-5">
      <Section title="Audit log" right={
        <Select className="h-9" aria-label="Filter audit log" value={entity} onChange={(e) => setEntity(e.target.value)}>
          <option value="">Everything</option>
          {["event", "roster", "student", "team", "team_member", "project", "attendance", "submission", "score", "moderation", "certificate", "message", "session"].map((x) => <option key={x}>{x}</option>)}
        </Select>
      }>
        <Table head={["When", "Who", "What", "Before → after", "Reason"]} rows={(list.data || []).map((a) => [
          fmtDate(a.at), a.actor, `${a.entity} ${a.action}`, <span key="c" className="text-xs text-slate-500 break-all">{short(a.before)} → {short(a.after)}</span>, a.reason || "",
        ])} />
      </Section>
    </Card>
  );
}
