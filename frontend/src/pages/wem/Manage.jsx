// Staff console for one event. Tabs depend on the viewer's event roles.
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Copy, MessageSquare } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Button } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { ErrorBox, ROLE_LABEL, StateBadge, Tabs, fmtDate, useLoad } from "./kit.jsx";
import Setup from "./manage/Setup.jsx";
import Roster from "./manage/Roster.jsx";
import TeamsBoard from "./manage/TeamsBoard.jsx";
import AttendanceAdmin from "./manage/AttendanceAdmin.jsx";
import Judging from "./manage/Judging.jsx";
import Certs from "./manage/Certs.jsx";
import Reports from "./manage/Reports.jsx";
import Dashboard from "./manage/Dashboard.jsx";
import { Impact, Planner, TrainerTools } from "./manage/Programs.jsx";
import { Allocation, Reviews, ShowcaseQueue } from "./manage/ProjectTrack.jsx";
import ActivityFile from "./manage/ActivityFile.jsx";

const TABS = [
  ["dashboard", "Dashboard", ["admin", "hod", "event_coordinator"]],
  ["setup", "Setup", ["admin", "hod", "event_coordinator"]],
  ["roster", "Roster", ["admin", "hod", "event_coordinator", "trainer", "mentor"]],
  ["teams", "Teams & projects", ["admin", "hod", "event_coordinator", "trainer", "mentor", "judge", "industry_mentor"]],
  ["allocation", "Guide allocation", ["admin", "hod", "event_coordinator"]],
  ["reviews", "Project reviews", ["admin", "hod", "event_coordinator", "trainer", "mentor", "judge", "industry_mentor"]],
  ["showcase", "Showcase", ["admin", "hod", "event_coordinator"]],
  ["plan", "Program planner", ["admin", "hod", "event_coordinator"]],
  ["trainer", "Trainer tools", ["admin", "event_coordinator", "trainer"]],
  ["attendance", "Attendance", ["admin", "hod", "event_coordinator", "trainer"]],
  ["judging", "Submissions & judging", ["admin", "hod", "event_coordinator", "judge", "mentor"]],
  ["certificates", "Certificates", ["admin", "hod", "event_coordinator"]],
  ["reports", "Reports & messages", ["admin", "hod", "event_coordinator"]],
  ["impact", "Impact report", ["admin", "hod", "event_coordinator"]],
  ["activity-file", "Activity file (IQAC)", ["admin", "hod", "event_coordinator", "trainer"]],
];

export default function Manage() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const ev = useLoad(() => wem.get(`/events/${id}`), [id]);
  if (ev.loading) return <Loading />;
  if (ev.err) return <ErrorBox err={ev.err} />;
  const e = ev.data;
  const roles = e.my_roles || [];
  const tabs = TABS.filter(([, , who]) => who.some((r) => roles.includes(r))).map(([k, l]) => [k, l]);
  const tab = params.get("tab") && tabs.some(([k]) => k === params.get("tab")) ? params.get("tab") : tabs[0]?.[0];
  const has = (...r) => r.some((x) => roles.includes(x));
  const props = { ev: e, reloadEvent: ev.reload, has };
  return (
    <div>
      <PageHeader
        title={e.name}
        subtitle={`${e.college_name || e.college_id} · ${fmtDate(e.start_date, false)} – ${fmtDate(e.end_date, false)} · you are ${roles.map((r) => ROLE_LABEL[r] || r).join(", ")}`}
        right={
          <div className="flex items-center gap-2">
            <StateBadge state={e.state} />
            <Button size="sm" variant="ghost" onClick={() => navigator.clipboard?.writeText(`${location.origin}/wem/join/${e.invite_code}`)}><Copy size={14} /> Invite link</Button>
            <Link to={`/wem/messages?event=${id}`}><Button size="sm" variant="secondary"><MessageSquare size={14} /> Messages</Button></Link>
          </div>
        }
      />
      {tabs.length === 0 ? <p className="text-slate-500">You have no staff role in this event.</p> : (
        <>
          <Tabs tabs={tabs} value={tab} onChange={(t) => setParams({ tab: t })} />
          {tab === "dashboard" && <Dashboard {...props} />}
          {tab === "setup" && <Setup {...props} />}
          {tab === "roster" && <Roster {...props} />}
          {tab === "teams" && <TeamsBoard {...props} />}
          {tab === "allocation" && <Allocation {...props} />}
          {tab === "reviews" && <Reviews {...props} />}
          {tab === "showcase" && <ShowcaseQueue {...props} />}
          {tab === "plan" && <Planner {...props} />}
          {tab === "trainer" && <TrainerTools {...props} />}
          {tab === "impact" && <Impact {...props} />}
          {tab === "activity-file" && <ActivityFile {...props} />}
          {tab === "attendance" && <AttendanceAdmin {...props} />}
          {tab === "judging" && <Judging {...props} />}
          {tab === "certificates" && <Certs {...props} />}
          {tab === "reports" && <Reports {...props} />}
        </>
      )}
    </div>
  );
}
