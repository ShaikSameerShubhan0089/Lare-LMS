// Event dashboard (FR-ADM-1, HOD view) and the coordinator's daily checklist.
import { Link } from "react-router-dom";
import { CalendarCheck, ClipboardList, Lightbulb, Users } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Card, StatTile } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Pct, Section, Table, fmtDate, useLoad } from "../kit.jsx";

export default function Dashboard({ ev, has }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/dashboard`), [ev.id], { poll: 60000 });
  const co = useLoad(() => wem.get(`/events/${ev.id}/coordinator`), [ev.id], { poll: 60000 });
  if (d.loading) return <Loading />;
  if (!d.data) return <Note msg={{ ok: false, text: d.err?.message }} />;
  const x = d.data;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile icon={Users} label="Joined" value={`${x.registered}/${x.roster}`} sub={`${x.not_registered} not joined yet`} />
        <StatTile icon={Users} label="Teams" value={x.teams_formed} sub={`${x.teams_locked} locked · ${x.students_without_team} students without a team`} tone="teal" />
        <StatTile icon={Lightbulb} label="Projects" value={x.projects.submitted + x.projects.approved + x.projects.returned} sub={`${x.projects.approved} approved · ${x.projects.submitted} waiting · ${x.projects.none} none`} tone="amber" />
        <StatTile icon={ClipboardList} label="Submissions" value={x.submissions} sub={`${x.certificates.issued} certificates issued`} />
      </div>
      <Card className="p-5">
        <Section title="Attendance by session">
          <div className="space-y-1.5">
            {x.attendance_by_session.map((s) => {
              const pct = s.of ? Math.round((100 * s.present) / s.of) : 0;
              return (
                <div key={s.id} className="flex items-center gap-3 text-sm">
                  <span className="w-28 shrink-0">Day {s.day_no} · {s.code}</span>
                  <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden"><div className={`h-full ${pct < x.minimum ? "bg-amber-500" : "bg-teal-500"}`} style={{ width: `${pct}%` }} /></div>
                  <span className="w-24 text-right tabular-nums">{s.present}/{s.of} ({pct}%)</span>
                  <span className="w-20 text-slate-500">{s.status}</span>
                </div>
              );
            })}
            {!x.attendance_by_session.length && <p className="text-sm text-slate-500">No sessions yet.</p>}
          </div>
        </Section>
      </Card>
      <Card className="p-5">
        <Section title={`Below ${x.minimum}% attendance (${x.below_minimum_count})`}>
          <Table head={["Roll", "Name", "Attendance"]} rows={x.below_minimum.map((s) => [s.roll_no, s.name, <Pct key="p" value={s.pct} min={x.minimum} />])} empty="Nobody is below the minimum" />
        </Section>
      </Card>
      {co.data && (
        <Card className="p-5">
          <Section title={`Today${co.data.day_no ? ` · Day ${co.data.day_no}` : ""}`}>
            <div className="grid gap-4 md:grid-cols-2 text-sm">
              <List title="Sessions today" items={co.data.today.map((s) => `${s.code} · ${fmtDate(s.starts_at)} · ${s.status}${s.present != null ? ` · ${s.present}/${s.total}` : ""}`)} />
              <List title={`Not joined (${co.data.not_registered.length})`} items={co.data.not_registered.slice(0, 15).map((s) => `${s.roll_no} ${s.name}`)} />
              <List title={`No team (${co.data.no_team.length})`} items={co.data.no_team.slice(0, 15).map((s) => `${s.roll_no} ${s.name}`)} />
              <List title="Teams with no project" items={co.data.teams_no_project.map((t) => t.code)} inline />
              <List title="Projects returned" items={co.data.teams_returned.map((t) => t.code)} inline />
              <List title="No tracker update today" items={co.data.teams_no_tracker_today.map((t) => t.code)} inline />
              <List title="Not submitted" items={co.data.pending_submissions.map((t) => t.code)} inline />
              <p>Pending “not listed” requests: <b>{co.data.pending_requests}</b> {has("admin", "event_coordinator") && <Link className="text-brand-600 underline" to={`/wem/events/${ev.id}/manage?tab=roster`}>review</Link>}</p>
            </div>
            <p className="text-sm text-slate-500 mt-3 inline-flex items-center gap-1"><CalendarCheck size={14} /> Message these groups from Reports & messages → Announcements.</p>
          </Section>
        </Card>
      )}
    </div>
  );
}

function List({ title, items, inline }) {
  return (
    <div>
      <p className="font-semibold mb-1">{title}</p>
      {!items.length ? <p className="text-slate-500">None</p> : inline ? <p>{items.join(", ")}</p> : <ul className="space-y-0.5">{items.map((i) => <li key={i}>{i}</li>)}</ul>}
    </div>
  );
}
