// Institution desk: the Principal / Dean approves activities proposed by HODs
// and cell chairpersons; the IQAC coordinator tracks and verifies every
// activity file the college will show NAAC / NBA.
import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Download } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, Section, Select, Table, TextArea, useAction, useLoad } from "./kit.jsx";

const fmt = (d) => (d ? new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "");
const TONE = { pending: "amber", rejected: "rose", approved: "teal" };

export default function Iqac() {
  const cr = useLoad(() => wem.get("/me/creatable").catch(() => null));
  const colleges = useLoad(() => api.colleges().catch(() => []));
  const named = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];
  const any = !!cr.data?.any_college;
  const mine = (cr.data?.colleges || []).filter((c) => c.head || c.iqac);
  const list = any ? named.map((c) => ({ id: c.id, name: c.name, head: true, iqac: true }))
    : mine.map((c) => ({ id: c.college_id, name: named.find((n) => n.id === c.college_id)?.name || c.college_id, head: c.head, iqac: c.iqac }));
  const [cid, setCid] = useState("");
  const college = list.find((c) => c.id === cid) || list[0];
  const [tab, setTab] = useState("");

  if (cr.loading || colleges.loading) return <Loading />;
  if (!college) {
    return (
      <div>
        <PageHeader title="Approvals & IQAC files" />
        <Card className="p-5 text-sm text-slate-600">This desk is for a college's Principal, Dean, college admin and IQAC coordinator.</Card>
      </div>
    );
  }
  const tabs = [college.head && ["approvals", "Approvals"], ["files", "Activity files"]].filter(Boolean);
  const cur = tabs.find((t) => t[0] === tab)?.[0] || tabs[0][0];

  return (
    <div>
      <PageHeader title={college.head ? "Approvals & IQAC files" : "IQAC activity files"}
        subtitle="Activities proposed by HODs and cell chairpersons wait here for approval. Every activity's file is tracked until the IQAC verifies it."
        right={list.length > 1 ? (
          <Select value={college.id} onChange={(e) => setCid(e.target.value)}>{list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        ) : <span className="text-sm font-semibold text-slate-700">{college.name}</span>} />
      {tabs.length > 1 && (
        <div className="flex gap-2 mb-4">
          {tabs.map(([k, l]) => (
            <button key={k} type="button" onClick={() => setTab(k)}
                    className={`rounded-full px-3 py-1.5 text-sm ring-1 ring-inset ${cur === k ? "bg-brand-600 text-white ring-brand-600" : "ring-slate-200"}`}>{l}</button>
          ))}
        </div>
      )}
      {cur === "approvals" ? <Approvals cid={college.id} /> : <Files cid={college.id} />}
    </div>
  );
}

function Approvals({ cid }) {
  const [status, setStatus] = useState("pending");
  const rows = useLoad(() => wem.get(`/colleges/${cid}/approvals?status=${status}`), [cid, status]);
  return (
    <Card className="p-5">
      <Section title="Activities waiting for approval" right={
        <Select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="pending">Waiting</option><option value="all">All proposals</option>
        </Select>}>
        <p className="text-sm text-slate-500 mb-3">
          An activity created by an HOD or a cell chairperson stays in Draft until you approve it. Approving fills in the
          permission letter of its IQAC file with your name and today's date.
        </p>
        {rows.loading ? <Loading /> : !(rows.data || []).length ? <p className="text-sm text-slate-500">Nothing is waiting.</p> : (
          <div className="space-y-3">{rows.data.map((ev) => <Proposal key={ev.id} ev={ev} onDone={rows.reload} />)}</div>
        )}
      </Section>
    </Card>
  );
}

function Proposal({ ev, onDone }) {
  const { busy, msg, run } = useAction();
  const [note, setNote] = useState("");
  const [back, setBack] = useState(false);
  const ap = ev.approval || {};
  const decide = (decision) => run(() => wem.post(`/events/${ev.id}/approval`, { decision, note: note || undefined }),
    { ok: decision === "approve" ? "Approved" : "Sent back", onDone });
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        <div className="min-w-0 flex-1">
          <Link to={`/wem/events/${ev.id}/manage`} className="font-semibold text-ink-900 hover:text-brand-600">{ev.name}</Link>
          <div className="text-xs text-slate-500">
            {ev.type_label || ev.type} · {fmt(ev.start_date)}{ev.end_date && ev.end_date !== ev.start_date ? ` – ${fmt(ev.end_date)}` : ""}
            {ev.branches?.length ? ` · ${ev.branches.join(", ")}` : ""}
          </div>
          <div className="text-xs text-slate-500">Proposed by {ev.created_by_name || "—"}{ap.created_as ? ` (${ap.created_as})` : ""}</div>
        </div>
        <Badge tone={TONE[ap.status] || "slate"}>{ap.status || "approved"}</Badge>
      </div>
      {ap.note && <p className="mt-2 text-sm text-slate-600">Note: {ap.note}</p>}
      {ap.status === "pending" && (
        <div className="mt-3 space-y-2">
          {back && <Field label="What should they change?"><TextArea value={note} onChange={(e) => setNote(e.target.value)} className="min-h-[64px]" /></Field>}
          <div className="flex flex-wrap gap-2">
            {!back && <Button size="sm" disabled={busy} onClick={() => decide("approve")}><CheckCircle2 size={14} /> Approve</Button>}
            {back
              ? <><Button size="sm" variant="danger" disabled={busy || !note.trim()} onClick={() => decide("reject")}>Send back</Button>
                  <Button size="sm" variant="ghost" onClick={() => setBack(false)}>Cancel</Button></>
              : <Button size="sm" variant="secondary" disabled={busy} onClick={() => setBack(true)}>Send back…</Button>}
          </div>
        </div>
      )}
      <Note msg={msg} />
    </div>
  );
}

function Files({ cid }) {
  const [frm, setFrm] = useState("");
  const [to, setTo] = useState("");
  const [show, setShow] = useState("all");
  const qs = new URLSearchParams({ ...(frm && { from: frm }), ...(to && { to }) }).toString();
  const rows = useLoad(() => wem.get(`/colleges/${cid}/activity-files${qs ? `?${qs}` : ""}`), [cid, qs]);
  const { busy, msg, run } = useAction();
  const all = rows.data || [];
  const filtered = all.filter((r) => show === "all" || (show === "verified" ? r.verified_at : show === "ready" ? !r.verified_at && r.done === r.required : r.done < r.required));
  const count = (f) => all.filter(f).length;
  return (
    <Card className="p-5">
      <Section title="Activity file register">
        <div className="flex flex-wrap items-end gap-3 mb-3">
          <Field label="From"><Input type="date" value={frm} onChange={(e) => setFrm(e.target.value)} /></Field>
          <Field label="To"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
          <Field label="Show">
            <Select value={show} onChange={(e) => setShow(e.target.value)}>
              <option value="all">All ({all.length})</option>
              <option value="incomplete">Incomplete ({count((r) => r.done < r.required)})</option>
              <option value="ready">Ready to verify ({count((r) => !r.verified_at && r.done === r.required)})</option>
              <option value="verified">Verified ({count((r) => r.verified_at)})</option>
            </Select>
          </Field>
        </div>
        {rows.loading ? <Loading /> : (
          <div className="overflow-x-auto">
            <Table head={["Activity", "Dates", "By", "File", "IQAC", ""]} empty="No activities in this period" rows={filtered.map((r) => [
              <span key="n" className="block min-w-[12rem]">
                <Link to={`/wem/events/${r.id}/manage?tab=activity-file`} className="font-semibold hover:text-brand-600">{r.name}</Link>
                <span className="block text-xs text-slate-500">{r.type_label} · NAAC {r.naac.join(", ")}</span>
              </span>,
              <span key="d" className="whitespace-nowrap text-sm">{fmt(r.start_date)}{r.end_date && r.end_date !== r.start_date ? ` – ${fmt(r.end_date)}` : ""}</span>,
              <span key="b" className="text-sm">{r.created_as || ""}{r.approval !== "approved" && <Badge tone={TONE[r.approval]} className="ml-1">{r.approval}</Badge>}</span>,
              <span key="f" className="whitespace-nowrap text-sm">
                <span className="inline-block w-16 h-1.5 rounded-full bg-slate-100 overflow-hidden align-middle mr-2">
                  <span className="block h-full bg-teal-500" style={{ width: `${r.required ? (100 * r.done) / r.required : 100}%` }} />
                </span>{r.done}/{r.required}
              </span>,
              r.verified_at
                ? <span key="v" className="text-sm text-teal-700 whitespace-nowrap"><CheckCircle2 size={14} className="inline -mt-0.5" /> {fmt(r.verified_at)}</span>
                : <span key="v" className="text-sm text-slate-400">not yet</span>,
              <span key="a" className="flex gap-3 text-sm whitespace-nowrap">
                <button type="button" className="text-brand-600 inline-flex items-center gap-1" disabled={busy}
                        onClick={() => run(() => wem.download(`/events/${r.id}/dossier.pdf`, `Activity-file-${r.name.replace(/[^\w-]+/g, "-")}.pdf`))}>
                  <Download size={13} /> PDF
                </button>
                {!r.verified_at && (
                  <button type="button" className="text-teal-700 font-semibold" disabled={busy}
                          onClick={() => { if (r.done < r.required && !window.confirm(`${r.required - r.done} required part(s) are still missing. Verify anyway?`)) return; run(() => wem.post(`/events/${r.id}/dossier/verify`, { verified: true }), { onDone: rows.reload }); }}>
                    Verify
                  </button>
                )}
              </span>,
            ])} />
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}
