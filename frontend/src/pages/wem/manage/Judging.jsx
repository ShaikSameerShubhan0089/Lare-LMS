// Submissions board and reopen (FR-SUB), judge scoring (FR-EVAL-2), judge
// assignment, moderation, process marks and publishing results (FR-EVAL-3..5).
import { useState } from "react";
import { ExternalLink } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { Note, Section, Table, fmtDate, useAction, useLoad } from "../kit.jsx";

export default function Judging({ ev, has, reloadEvent }) {
  return (
    <div className="space-y-6">
      {has("judge") && <MyJudging ev={ev} />}
      {has("admin", "event_coordinator", "hod", "mentor", "judge") && <Submissions ev={ev} admin={has("admin")} />}
      {has("admin") && <Assign ev={ev} />}
      {has("admin", "event_coordinator", "hod") && <Results ev={ev} admin={has("admin")} reloadEvent={reloadEvent} />}
    </div>
  );
}

const Links = ({ s }) => (
  <span className="flex flex-wrap gap-2">
    {["github_url", "demo_url", "video_url", "readme_url", "slides_url"].filter((k) => s?.[k]).map((k) => (
      <a key={k} href={s[k]} target="_blank" rel="noreferrer noopener" className="text-brand-600 inline-flex items-center gap-0.5 text-sm">{k.replace("_url", "")}<ExternalLink size={12} /></a>
    ))}
  </span>
);

function Submissions({ ev, admin }) {
  const b = useLoad(() => wem.get(`/events/${ev.id}/submissions`), [ev.id]);
  const { busy, msg, run } = useAction();
  const reopen = (t) => {
    const hours = Number(window.prompt(`Reopen submission for ${t.team_code} for how many hours?`, "2"));
    if (!hours) return;
    const reason = window.prompt("Reason:");
    if (reason) run(() => wem.post(`/teams/${t.team_id}/submissions/reopen`, { hours, reason }), { onDone: b.reload, ok: "Reopened" });
  };
  return (
    <Card className="p-5">
      <Section title="Submissions">
        <Note msg={msg} />
        {b.loading ? <Loading /> : (
          <Table head={["Team", "Project", "Latest", "Links", "Checks", ""]} rows={(b.data || []).map((t) => [
            t.team_code, t.project_title || "—",
            t.latest ? `v${t.latest.version_no} · ${fmtDate(t.latest.submitted_at)}${t.latest.late ? " · late" : ""}` : <Badge key="n" tone="rose">none</Badge>,
            <Links key="l" s={t.latest} />,
            t.latest?.warnings?.length ? <span key="w" className="text-xs text-rose-600">{t.latest.warnings.join("; ")}</span> : t.latest ? <Badge key="ok" tone="teal">ok</Badge> : "",
            admin ? <Button key="r" size="sm" variant="ghost" disabled={busy} onClick={() => reopen(t)}>Reopen</Button> : "",
          ])} />
        )}
      </Section>
    </Card>
  );
}

function MyJudging({ ev }) {
  const j = useLoad(() => wem.get(`/events/${ev.id}/judging`), [ev.id]);
  if (j.loading) return <Loading />;
  if (j.err) return <Note msg={{ ok: false, text: j.err.message }} />;
  const d = j.data;
  if (!d.window_open && !d.teams.length) return <Card className="p-5 text-slate-600">Judging is not open yet. Your assigned teams appear here when the event reaches judging.</Card>;
  return (
    <Card className="p-5">
      <Section title={`My teams to judge (${d.teams.length})`}>
        {d.teams.map((t) => <ScoreTeam key={t.team_id} t={t} rubric={d.rubric} reload={j.reload} />)}
        {!d.teams.length && <p className="text-sm text-slate-500">No teams assigned to you.</p>}
      </Section>
    </Card>
  );
}

function ScoreTeam({ t, rubric, reload }) {
  const init = {};
  (t.my_scores || []).forEach((s) => { init[`${s.criterion_id}:${s.student_id || ""}`] = { marks: s.marks, comment: s.comment || "" }; });
  const [v, setV] = useState(init);
  const { busy, msg, run } = useAction();
  const teamCrit = rubric.filter((c) => c.scope === "team" && c.key !== "process");
  const indCrit = rubric.filter((c) => c.scope === "individual");
  const cell = (c, sid = "") => {
    const k = `${c.id}:${sid}`;
    return (
      <Input className="h-8 w-20" type="number" min={0} max={c.max_marks} step="0.5" value={v[k]?.marks ?? ""} onChange={(e) => setV({ ...v, [k]: { ...v[k], marks: e.target.value } })} />
    );
  };
  const save = () => {
    const scores = Object.entries(v).filter(([, x]) => x?.marks !== "" && x?.marks != null).map(([k, x]) => {
      const [criterion_id, student_id] = k.split(":");
      return { criterion_id, student_id: student_id || null, marks: Number(x.marks), comment: x.comment || null };
    });
    run(() => wem.post(`/teams/${t.team_id}/scores`, { scores }), { onDone: reload, ok: "Marks saved" });
  };
  return (
    <div className="border-t border-slate-100 py-4 first:border-0">
      <p className="font-semibold">{t.team_code}{t.name ? ` · ${t.name}` : ""} — {t.project?.title || "no project"}</p>
      {t.project?.problem && <p className="text-sm text-slate-600">{t.project.problem}</p>}
      <div className="my-2"><Links s={t.submission} /></div>
      <div className="flex flex-wrap gap-4 my-2">
        {teamCrit.map((c) => <Field key={c.id} label={`${c.name} (/${c.max_marks})`}>{cell(c)}</Field>)}
      </div>
      {indCrit.length > 0 && (
        <Table head={["Member", ...indCrit.map((c) => `${c.name} (/${c.max_marks})`)]} rows={t.members.map((m) => [m.name, ...indCrit.map((c) => <span key={c.id}>{cell(c, m.student_id)}</span>)])} />
      )}
      <Button size="sm" className="mt-2" disabled={busy} onClick={save}>Save marks</Button>
      <Note msg={msg} />
    </div>
  );
}

function Assign({ ev }) {
  const roles = useLoad(() => wem.get(`/events/${ev.id}/roles`), [ev.id]);
  const teams = useLoad(() => wem.get(`/events/${ev.id}/teams`), [ev.id]);
  const asg = useLoad(() => wem.get(`/events/${ev.id}/judges`), [ev.id]);
  const [judge, setJudge] = useState("");
  const [pick, setPick] = useState([]);
  const { busy, msg, run } = useAction();
  const judges = (roles.data || []).filter((r) => r.role === "judge");
  return (
    <Card className="p-5">
      <Section title="Judge assignments">
        <Table head={["Judge", "Teams"]} rows={(asg.data || []).map((a) => [a.judge_name || a.judge_user_id, a.teams.map((t) => t.team_code).join(", ")])} empty="No judges assigned" />
        <div className="mt-3 space-y-2">
          <select aria-label="Judge" className="border border-slate-200 rounded px-2 h-9" value={judge} onChange={(e) => { setJudge(e.target.value); const a = (asg.data || []).find((x) => x.judge_user_id === e.target.value); setPick(a ? a.teams.map((t) => t.team_id) : []); }}>
            <option value="">Choose a judge (add judges under Setup → Event staff)</option>
            {judges.map((j) => <option key={j.user_id} value={j.user_id}>{j.display_name || j.user_id}</option>)}
          </select>
          {judge && (
            <div className="flex flex-wrap gap-2">
              {(teams.data || []).filter((t) => t.status !== "dissolved").map((t) => (
                <label key={t.id} className="text-sm flex items-center gap-1 border border-slate-200 rounded px-2 py-1">
                  <input type="checkbox" checked={pick.includes(t.id)} onChange={() => setPick(pick.includes(t.id) ? pick.filter((x) => x !== t.id) : [...pick, t.id])} /> {t.code}
                </label>
              ))}
              <Button size="sm" disabled={busy} onClick={() => run(() => wem.post(`/events/${ev.id}/judges`, { judge_user_id: judge, team_ids: pick }), { onDone: asg.reload, ok: "Saved" })}>Save</Button>
            </div>
          )}
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function Results({ ev, admin, reloadEvent }) {
  const r = useLoad(() => wem.get(`/events/${ev.id}/results`), [ev.id]);
  const { busy, msg, run } = useAction();
  if (r.loading) return <Loading />;
  if (!r.data) return <Note msg={{ ok: false, text: r.err?.message }} />;
  const d = r.data;
  const teamCrit = d.rubric.filter((c) => c.scope === "team");
  const moderate = (t, c, sid = null) => {
    const marks = window.prompt(`New marks for ${t.team_code} · ${c.name} (out of ${c.max_marks}):`);
    if (marks == null || marks === "") return;
    const reason = window.prompt("Reason for the change:");
    if (reason) run(() => wem.post(`/events/${ev.id}/moderate`, { criterion_id: c.id, team_id: t.team_id, student_id: sid, marks: Number(marks), reason }), { onDone: r.reload });
  };
  const missing = d.leaderboard.filter((t) => t.missing.length);
  return (
    <Card className="p-5">
      <Section
        title={`Results${d.published ? ` · published ${fmtDate(d.published_at)}` : " · not published"}`}
        right={admin && (
          <span className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => wem.post(`/events/${ev.id}/process-marks`), { onDone: r.reload, ok: "Team process marks filled from the charter and tracker" })}>Fill process marks</Button>
            {!d.published && <Button size="sm" disabled={busy} onClick={() => {
              const force = missing.length > 0;
              if (force && !window.confirm(`${missing.length} team(s) have missing marks. Publish anyway?`)) return;
              if (!force && !window.confirm("Publish results to students?")) return;
              run(() => wem.post(`/events/${ev.id}/publish`, { force }), { onDone: () => { r.reload(); reloadEvent(); } });
            }}>Publish results</Button>}
          </span>
        )}
      >
        <Note msg={msg} />
        <Table head={["Rank", "Team", ...teamCrit.map((c) => `${c.name} /${c.max_marks}`), "Team total", "Score", "Missing"]} rows={d.leaderboard.map((t) => [
          t.rank, t.team_code,
          ...teamCrit.map((c) => admin ? <button key={c.id} type="button" className="underline decoration-dotted" title="Click to moderate" onClick={() => moderate(t, c)}>{t.criteria[c.id] ?? "—"}</button> : (t.criteria[c.id] ?? "—")),
          t.team_total, t.rank_score, t.missing.length ? <span key="m" className="text-rose-600 text-xs">{t.missing.join(", ")}</span> : "",
        ])} />
      </Section>
    </Card>
  );
}
