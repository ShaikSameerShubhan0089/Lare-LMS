import { useEffect, useState } from "react";
import { Eraser, RefreshCw } from "lucide-react";
import { Card, Button, Badge } from "../../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../../components/ui/states.jsx";
import { api } from "../../lib/api.js";

// Super Admin · Erasure requests (DPDP Act s.12). Students and candidates ask
// from Settings; the notice promises a decision within 30 days. Approving
// removes their identifying data from every service of their product and closes
// the account. The retention job's own erasures are listed here too.
const TONE = { pending: "amber", partial: "rose", done: "teal", rejected: "slate", cancelled: "slate" };
const FILTERS = [["pending", "Waiting"], ["partial", "Unfinished"], ["done", "Erased"], ["rejected", "Refused"], ["", "All"]];

function age(iso) {
  const d = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  return d <= 0 ? "today" : `${d} day${d === 1 ? "" : "s"} ago`;
}

export default function ErasureRequests() {
  const [status, setStatus] = useState("pending");
  const [rows, setRows] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  async function load(st = status) {
    setRows(null); setErr("");
    try { setRows(await api.erasureRequests(st)); }
    catch (e) { setErr(e.message || "Could not load requests."); setRows([]); }
  }
  useEffect(() => { load(status); }, [status]); // eslint-disable-line react-hooks/exhaustive-deps

  async function decide(r, decision) {
    let note = null;
    if (decision === "reject") {
      note = window.prompt("Reason for refusing (the person sees it; for example, an open fee or disciplinary matter that the law requires the college to keep records for):");
      if (!note) return;
    } else if (decision === "approve" && !window.confirm(`Erase ${r.full_name} (${r.email})? This cannot be undone.`)) return;
    setBusy(r.id); setErr("");
    try { await api.decideErasure(r.id, decision, note); await load(); }
    catch (e) { setErr(e.message || "Failed."); }
    finally { setBusy(""); }
  }

  return (
    <div>
      <PageHeader title="Erasure Requests"
        subtitle="Students and drive candidates asking for their personal data to be erased. Decide within 30 days."
        right={<Button variant="secondary" size="sm" onClick={() => load()}><RefreshCw size={14} /> Refresh</Button>} />
      <div className="flex flex-wrap gap-2 mb-4">
        {FILTERS.map(([k, label]) => (
          <Button key={k || "all"} size="sm" variant={status === k ? "primary" : "secondary"} onClick={() => setStatus(k)}>{label}</Button>
        ))}
      </div>
      {err && <p className="text-sm text-red-600 mb-3">{err}</p>}
      {rows === null ? <Loading /> : rows.length === 0 ? (
        <EmptyState icon={Eraser} title="Nothing here" description="No erasure requests in this list." />
      ) : (
        <div className="space-y-3">
          {rows.map((r) => {
            const failed = Object.entries(r.results || {}).filter(([, v]) => !v.ok).map(([k]) => k);
            return (
              <Card key={r.id} className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="font-medium text-ink-900 break-words">{r.full_name} <span className="text-slate-500 font-normal">{r.email}</span></div>
                    <div className="text-xs text-slate-500 mt-1 flex flex-wrap gap-2 items-center">
                      <Badge tone={TONE[r.status] || "slate"}>{r.status}</Badge>
                      <span>{r.product === "hire" ? "LARE Hire" : "LARE Learn"}</span>
                      <span>{r.source === "retention" ? "retention period" : "asked by the person"}</span>
                      <span>{age(r.requested_at)}</span>
                    </div>
                    {r.reason && <p className="text-sm text-slate-700 mt-2">{r.reason}</p>}
                    {r.decision_note && <p className="text-sm text-slate-500 mt-1">Note: {r.decision_note}</p>}
                    {failed.length > 0 && <p className="text-xs text-red-600 mt-1">Not finished in: {failed.join(", ")}</p>}
                  </div>
                  <div className="flex gap-2 shrink-0">
                    {r.status === "pending" && <>
                      <Button size="sm" disabled={busy === r.id} onClick={() => decide(r, "approve")}>Approve and erase</Button>
                      <Button size="sm" variant="secondary" disabled={busy === r.id} onClick={() => decide(r, "reject")}>Refuse</Button>
                    </>}
                    {r.status === "partial" && <Button size="sm" disabled={busy === r.id} onClick={() => decide(r, "retry")}>Retry</Button>}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
