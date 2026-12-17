// Trainer attendance tools (FR-ATT): open a session and show the live QR, live
// list by team, manual marks with a reason, an offline queue that syncs later
// (NFR-7), CSV import (FR-ATT-8) and correction requests (FR-ATT-6).
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MonitorPlay, Upload, WifiOff } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Section, Table, fmtDate, readFile, useAction, useLoad } from "../kit.jsx";

const QKEY = (sid) => `wem_offline_${sid}`;
const queued = (sid) => JSON.parse(localStorage.getItem(QKEY(sid)) || "[]");

export default function AttendanceAdmin({ ev, has }) {
  const sessions = useLoad(() => wem.get(`/events/${ev.id}/sessions`), [ev.id]);
  const [sel, setSel] = useState(null);
  const { busy, msg, run } = useAction();
  const marker = has("admin", "event_coordinator", "trainer");
  const list = sessions.data || [];
  const current = list.find((s) => s.id === sel) || list.find((s) => s.status === "open");

  return (
    <div className="space-y-6">
      <Card className="p-5">
        <Section title="Sessions">
          <Note msg={msg} />
          {sessions.loading ? <Loading /> : (
            <Table head={["Day", "Session", "Time", "Status", ""]} rows={list.map((s) => [
              s.day_no, `${s.code}${s.is_demo ? " · demo" : ""}`, `${fmtDate(s.starts_at)} – ${fmtDate(s.ends_at)}`,
              <Badge key="s" tone={s.status === "open" ? "teal" : s.status === "closed" ? "slate" : s.status === "cancelled" ? "rose" : "amber"}>{s.status}</Badge>,
              <span key="a" className="flex flex-wrap gap-1">
                <Button size="sm" variant={current?.id === s.id ? "primary" : "secondary"} onClick={() => setSel(s.id)}>View</Button>
                {marker && s.status !== "open" && s.status !== "cancelled" && <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => wem.post(`/sessions/${s.id}/open`), { onDone: () => { setSel(s.id); sessions.reload(); } })}>{s.status === "closed" ? "Reopen" : "Open"}</Button>}
                {marker && s.status === "open" && (
                  <>
                    <Link to={`/wem/sessions/${s.id}/screen`} target="_blank"><Button size="sm"><MonitorPlay size={14} /> QR screen</Button></Link>
                    <Button size="sm" variant="ghost" disabled={busy} onClick={() => window.confirm("Close the session? Students not checked in are marked absent.") && run(() => wem.post(`/sessions/${s.id}/close`), { onDone: sessions.reload })}>Close</Button>
                  </>
                )}
              </span>,
            ])} />
          )}
        </Section>
      </Card>
      {current && <Live key={current.id} session={current} marker={marker} />}
      {has("admin", "event_coordinator", "trainer", "hod") && <Corrections ev={ev} canDecide={marker} />}
    </div>
  );
}

function Live({ session, marker }) {
  const live = useLoad(() => wem.get(`/sessions/${session.id}/live`), [session.id], { poll: session.status === "open" ? 5000 : 0 });
  const { busy, msg, run, setMsg } = useAction();
  const [offline, setOffline] = useState(!navigator.onLine);
  const [queue, setQueue] = useState(queued(session.id));
  useEffect(() => {
    const on = () => setOffline(false);
    const off = () => setOffline(true);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);
  const saveQueue = (q) => { localStorage.setItem(QKEY(session.id), JSON.stringify(q)); setQueue(q); };

  const mark = (st, status) => {
    if (offline) {
      saveQueue([...queue.filter((x) => x.student_id !== st.student_id), { student_id: st.student_id, status, marked_at: new Date().toISOString(), name: st.name }]);
      setMsg({ ok: true, text: `Saved offline: ${st.name} ${status}. Sync when you are back online.` });
      return;
    }
    const reason = window.prompt(`Mark ${st.name} ${status}. Reason:`, status === "present" ? "Checked by trainer" : "");
    if (reason) run(() => wem.put(`/sessions/${session.id}/attendance/${st.student_id}`, { status, reason }), { onDone: () => live.reload(true) });
  };
  const sync = () => run((x) => wem.post(`/sessions/${session.id}/attendance/bulk`, {
    marks: queue.map(({ student_id, status, marked_at }) => ({ student_id, status, marked_at })), method: "manual", reason: "offline marks synced", ...x,
  }), { onDone: () => { saveQueue([]); live.reload(); }, ok: "Offline marks synced" });
  const importCsv = (file) => run(async (x) => {
    const content = /\.csv$/i.test(file.name) ? { csv_text: await readFile(file, "text") } : { content_base64: await readFile(file), filename: file.name };
    return wem.post(`/sessions/${session.id}/attendance/import`, { ...content, reason: "imported from file", ...x });
  }, { onDone: live.reload, ok: "Imported" });

  if (live.loading) return <Loading />;
  const d = live.data;
  if (!d) return <Note msg={{ ok: false, text: live.err?.message }} />;
  return (
    <Card className="p-5">
      <Section
        title={`${session.code} · ${d.present}/${d.total} present${d.flagged ? ` · ${d.flagged} flagged` : ""}`}
        right={marker && (
          <span className="flex items-center gap-2">
            {offline && <Badge tone="amber"><WifiOff size={12} /> offline</Badge>}
            {queue.length > 0 && <Button size="sm" disabled={busy || offline} onClick={sync}>Sync {queue.length} offline marks</Button>}
            <label className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer"><Upload size={14} /> Import CSV<input type="file" accept=".csv,.xlsx" className="hidden" onChange={(e) => e.target.files[0] && importCsv(e.target.files[0])} /></label>
          </span>
        )}
      >
        <Note msg={msg} />
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {d.teams.map((g) => (
            <div key={g.team} className="rounded-md border border-slate-100 p-3">
              <p className="font-semibold text-sm mb-1">{g.team} · {g.present}/{g.students.length}</p>
              {g.students.map((st) => {
                const q = queue.find((x) => x.student_id === st.student_id);
                const status = q ? `${q.status} (offline)` : st.status;
                return (
                  <div key={st.student_id} className="flex items-center justify-between text-sm py-0.5">
                    <span className={st.flagged ? "text-amber-700" : ""} title={st.flag_reason || st.reason || ""}>{st.name} <span className="text-slate-500">{st.roll_no}</span></span>
                    <span className="flex items-center gap-1">
                      <Badge tone={status.startsWith("present") ? "teal" : status.startsWith("absent") ? "rose" : "slate"}>{status.replace("_", " ")}</Badge>
                      {marker && (
                        <>
                          <button type="button" className="text-xs text-teal-700" onClick={() => mark(st, "present")}>P</button>
                          <button type="button" className="text-xs text-rose-700" onClick={() => mark(st, "absent")}>A</button>
                        </>
                      )}
                    </span>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </Section>
    </Card>
  );
}

function Corrections({ ev, canDecide }) {
  const list = useLoad(() => wem.get(`/events/${ev.id}/corrections`), [ev.id]);
  const { busy, msg, run } = useAction();
  const decide = (id, decision) => {
    const reason = window.prompt(decision === "approve" ? "Note (optional):" : "Reason for rejecting:") ?? null;
    if (decision === "reject" && !reason) return;
    run(() => wem.post(`/corrections/${id}/decision`, { decision, reason: reason || null }), { onDone: list.reload });
  };
  return (
    <Card className="p-5">
      <Section title="Correction requests">
        <Note msg={msg} />
        <Table head={["Student", "Session", "Reason", "Status", ""]} rows={(list.data || []).map((c) => [
          `${c.name} (${c.roll_no})`, `Day ${c.day_no} · ${c.session}`, c.reason, c.status,
          canDecide && c.status === "pending" ? (
            <span key="a" className="flex gap-1">
              <Button size="sm" disabled={busy} onClick={() => decide(c.id, "approve")}>Approve</Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => decide(c.id, "reject")}>Reject</Button>
            </span>
          ) : c.decision_reason || "",
        ])} empty="No requests" />
      </Section>
    </Card>
  );
}
