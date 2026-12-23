// Teams board (FR-TEAM-5..7): every team with members, admin moves / merges /
// splits with a reason, unplaced students with suggestions, mentors, and the
// projects board grouped by area with similar ideas flagged (FR-PRJ-5).
import { useState } from "react";
import { ChevronDown, ChevronRight, Crown } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Section, Select, Table, Tabs, useAction, useLoad } from "../kit.jsx";
import Workspace from "../Workspace.jsx";
import SprintBoard from "../SprintBoard.jsx";
import ProjectDocs from "../ProjectDocs.jsx";

export default function TeamsBoard({ ev, has }) {
  const teams = useLoad(() => wem.get(`/events/${ev.id}/teams`), [ev.id]);
  const admin = has("admin");
  const roles = useLoad(() => (admin ? wem.get(`/events/${ev.id}/roles`) : Promise.resolve([])), [ev.id, admin]);
  const mentors = (roles.data || []).filter((r) => r.role === "mentor");
  const [open, setOpen] = useState(null);
  const { busy, msg, run } = useAction();
  const list = teams.data || [];
  const reason = (q) => window.prompt(q || "Reason for this change (kept in the audit log):");

  return (
    <div className="space-y-6">
      {has("admin", "event_coordinator", "hod") && <Unplaced ev={ev} teams={list} reload={teams.reload} admin={admin} />}
      <Card className="p-5">
        <Section title={`Teams (${list.length})`}>
          <Note msg={msg} />
          {teams.loading ? <Loading /> : list.map((t) => (
            <div key={t.id} className="border-t border-slate-100 py-3 first:border-0">
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => setOpen(open === t.id ? null : t.id)} className="inline-flex items-center gap-1 font-semibold">
                  {open === t.id ? <ChevronDown size={16} /> : <ChevronRight size={16} />}{t.code}{t.name ? ` · ${t.name}` : ""}
                </button>
                <Badge tone={t.status === "locked" ? "teal" : t.status === "dissolved" ? "slate" : "amber"}>{t.status}</Badge>
                <span className={`text-sm ${t.size < t.min ? "text-rose-600" : "text-slate-500"}`}>{t.size}/{t.max}</span>
                {t.project_title && <span className="text-sm text-slate-600">· {t.project_title} ({t.project_status})</span>}
                <span className="text-sm text-slate-500">· mentor {t.mentor_name || "—"}</span>
                {admin && t.status !== "dissolved" && (
                  <span className="ml-auto flex flex-wrap gap-1">
                    <Select className="h-8 text-sm" aria-label={`Mentor for ${t.code}`} value={t.mentor_user_id || ""} onChange={(e) => run(() => wem.put(`/teams/${t.id}/mentor`, { user_id: e.target.value || null }), { onDone: teams.reload })}>
                      <option value="">No mentor</option>
                      {mentors.map((m) => <option key={m.user_id} value={m.user_id}>{m.display_name || m.user_id}</option>)}
                    </Select>
                    {t.status === "locked"
                      ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => { const r = reason("Reason for unlocking:"); if (r) run(() => wem.post(`/teams/${t.id}/lock`, { unlock: true, reason: r }), { onDone: teams.reload }); }}>Unlock</Button>
                      : <Button size="sm" variant="ghost" disabled={busy} onClick={() => run(() => wem.post(`/teams/${t.id}/lock`, {}), { onDone: teams.reload })}>Lock</Button>}
                    <Select className="h-8 text-sm" aria-label={`Merge ${t.code} into`} value="" onChange={(e) => { const to = e.target.value; if (!to) return; const r = reason(`Merge ${t.code} into the chosen team. Reason:`); if (r) run(() => wem.post(`/teams/${t.id}/admin`, { action: "merge", to_team_id: to, reason: r }), { onDone: teams.reload }); }}>
                      <option value="">Merge into…</option>
                      {list.filter((x) => x.id !== t.id && x.status !== "dissolved").map((x) => <option key={x.id} value={x.id}>{x.code}</option>)}
                    </Select>
                    <Button size="sm" variant="ghost" className="text-rose-600" disabled={busy} onClick={() => { const r = reason(`Dissolve ${t.code}? Members become unplaced. Reason:`); if (r) run(() => wem.del(`/teams/${t.id}`, { reason: r }), { onDone: teams.reload }); }}>Dissolve</Button>
                  </span>
                )}
              </div>
              {open === t.id && (
                <div className="mt-3 pl-5 space-y-4">
                  <Members t={t} teams={list} admin={admin} reload={teams.reload} run={run} busy={busy} reason={reason} />
                  <TeamDetail t={t} ev={ev} />
                </div>
              )}
            </div>
          ))}
        </Section>
      </Card>
      <ProjectsBoard ev={ev} />
    </div>
  );
}

function Members({ t, teams, admin, reload, run, busy, reason }) {
  const [split, setSplit] = useState([]);
  return (
    <div>
      <Table head={["", "Name", "Roll", "Branch", "Role", admin ? "Move to" : ""]} rows={(t.members || []).map((m) => [
        admin ? <input key="s" type="checkbox" checked={split.includes(m.student_id)} onChange={() => setSplit(split.includes(m.student_id) ? split.filter((x) => x !== m.student_id) : [...split, m.student_id])} /> : "",
        <span key="n" className="inline-flex items-center gap-1">{m.is_leader && <Crown size={12} className="text-amber-500" />}{m.name}</span>,
        m.roll_no, m.branch, m.role || "—",
        admin ? (
          <span key="m" className="flex gap-1">
            <Select className="h-8 text-sm" aria-label={`Move ${m.name} to`} value="" onChange={(e) => { const to = e.target.value; if (!to) return; const r = reason(`Move ${m.name} to the chosen team. Reason:`); if (r) run(() => wem.post(`/teams/${t.id}/admin`, { action: "move", student_id: m.student_id, to_team_id: to, reason: r }), { onDone: reload }); }}>
              <option value="">Move…</option>
              {teams.filter((x) => x.id !== t.id && x.status !== "dissolved").map((x) => <option key={x.id} value={x.id}>{x.code} ({x.size}/{x.max})</option>)}
            </Select>
            {!m.is_leader && <Button size="sm" variant="ghost" title="Make leader" onClick={() => { const r = reason(`Make ${m.name} the leader. Reason:`); if (r) run(() => wem.post(`/teams/${t.id}/leader`, { student_id: m.student_id, reason: r }), { onDone: reload }); }}><Crown size={12} /></Button>}
            <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => { const r = reason(`Remove ${m.name} from ${t.code}. Reason:`); if (r) run(() => wem.del(`/teams/${t.id}/members/${m.student_id}`, { reason: r }), { onDone: reload }); }}>Remove</Button>
          </span>
        ) : "",
      ])} />
      {admin && split.length > 0 && (
        <Button size="sm" className="mt-2" disabled={busy} onClick={() => { const r = reason(`Split ${split.length} members into a new team. Reason:`); if (r) run(() => wem.post(`/teams/${t.id}/admin`, { action: "split", student_ids: split, reason: r }), { onDone: () => { setSplit([]); reload(); } }); }}>Split selected into a new team</Button>
      )}
    </div>
  );
}

function Unplaced({ ev, teams, reload, admin }) {
  const u = useLoad(() => wem.get(`/events/${ev.id}/unplaced`), [ev.id, teams.length]);
  const { busy, msg, run } = useAction();
  const sugg = Object.fromEntries((u.data?.suggestions || []).map((s) => [s.student_id, s]));
  const place = (sid, tid) => { const r = window.prompt("Reason for placing this student:", "Unplaced after team lock"); if (r) run(() => wem.post(`/events/${ev.id}/unplaced/${sid}/place`, { team_id: tid, reason: r }), { onDone: () => { u.reload(); reload(); } }); };
  if (u.loading) return null;
  const d = u.data || { students: [], small_teams: [] };
  if (!d.students.length && !d.small_teams.length) return null;
  return (
    <Card className="p-5">
      <Section title={`Unplaced students (${d.students.length}) · teams below the minimum (${d.small_teams.length})`}>
        <Note msg={msg} />
        <Table head={["Roll", "Name", "Branch", "Suggested team", ""]} rows={d.students.map((s) => [
          s.roll_no, s.name, s.branch, sugg[s.id]?.team_code || "—",
          admin ? (
            <span key="p" className="flex gap-1">
              {sugg[s.id] && <Button size="sm" disabled={busy} onClick={() => place(s.id, sugg[s.id].team_id)}>Place in {sugg[s.id].team_code}</Button>}
              <Select className="h-8 text-sm" aria-label={`Place ${s.full_name || s.roll_no} in a team`} value="" onChange={(e) => e.target.value && place(s.id, e.target.value)}>
                <option value="">Other team…</option>
                {teams.filter((t) => t.status !== "dissolved" && t.size < t.max).map((t) => <option key={t.id} value={t.id}>{t.code} ({t.size}/{t.max})</option>)}
              </Select>
            </span>
          ) : "",
        ])} empty="Everyone is in a team" />
        {d.small_teams.length > 0 && <p className="text-sm text-rose-600 mt-2">Below the minimum: {d.small_teams.map((t) => `${t.code} (${t.size})`).join(", ")}</p>}
      </Section>
    </Card>
  );
}

function ProjectsBoard({ ev }) {
  const b = useLoad(() => wem.get(`/events/${ev.id}/projects`).catch(() => null), [ev.id]);
  if (b.loading || !b.data) return null;
  const d = b.data;
  return (
    <Card className="p-5">
      <Section title={`Projects · ${d.counts.submitted} waiting review · ${d.counts.approved ?? 0} approved · ${d.counts.returned} returned`}>
        {(d.similar_groups || []).length > 0 && (
          <div className="rounded-md bg-amber-50 border border-amber-200 p-3 mb-3 text-sm">
            <p className="font-semibold mb-1">Similar ideas</p>
            {d.similar_groups.map((g, i) => <p key={i}>{g.map((p) => `${p.team_code}: ${p.title}`).join("  ·  ")}</p>)}
          </div>
        )}
        {d.by_area.map((a) => (
          <div key={a.area} className="mb-3">
            <p className="font-semibold text-sm mb-1">{a.area} ({a.projects.length})</p>
            <Table head={["Team", "Title", "Status", "Mentor comment"]} rows={a.projects.map((p) => [p.team_code, p.title, p.status, p.mentor_comment || ""])} />
          </div>
        ))}
        {d.not_submitted.length > 0 && <p className="text-sm text-slate-500">No project yet: {d.not_submitted.map((t) => t.team_code).join(", ")}</p>}
      </Section>
    </Card>
  );
}

// Staff view of one team: its workspace, sprint board and report documents.
function TeamDetail({ t, ev }) {
  const [sub, setSub] = useState("workspace");
  return (
    <div>
      <Tabs tabs={[["workspace", "Workspace"], ["board", "Sprint board"], ["reports", "Documents"]]} value={sub} onChange={setSub} />
      {sub === "workspace" && <Workspace teamId={t.id} ev={ev} />}
      {sub === "board" && <SprintBoard teamId={t.id} eventId={ev.id} />}
      {sub === "reports" && <ProjectDocs teamId={t.id} eventId={ev.id} />}
    </div>
  );
}
