// Team sprint board (kanban by sprint, with owners, due dates and points) and
// GitHub activity per student. Used in the student event hub and, for staff,
// under each team in the manage console.
import { useState } from "react";
import {
  ChevronLeft, ChevronRight, GitBranch, GitCommit, GitPullRequest, Pencil, Play, Plus, RefreshCw, Square, Trash2,
} from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, Note, Section, Select, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

const COLS = [
  ["todo", "To do"],
  ["doing", "In progress"],
  ["review", "In review"],
  ["done", "Done"],
];
const SPRINT_TONE = { planned: "slate", active: "teal", done: "brand" };

export default function SprintBoard({ teamId, eventId, showGithub = true }) {
  const b = useLoad(() => wem.get(`/teams/${teamId}/board`), [teamId]);
  const [pick, setPick] = useState(null); // sprint id, "backlog", or null = default
  const { busy, msg, run } = useAction();

  if (b.loading && !b.data) return <Loading />;
  if (b.err) return <ErrorBox err={b.err} />;
  const d = b.data;
  const active = d.sprints.find((s) => s.status === "active");
  const current = pick || active?.id || d.sprints.find((s) => s.status === "planned")?.id || "backlog";
  const sprint = d.sprints.find((s) => s.id === current);
  const tasks = d.tasks.filter((t) => (current === "backlog" ? !t.sprint_id : t.sprint_id === current));
  const reload = () => b.reload(true);
  const move = (t, status) => run(() => wem.patch(`/teams/${teamId}/tasks/${t.id}`, { status }), { onDone: reload });

  return (
    <div className="grid gap-5 xl:grid-cols-4">
      <div className={showGithub ? "xl:col-span-3 space-y-4" : "xl:col-span-4 space-y-4"}>
        <Card className="p-5">
          <div className="flex flex-wrap items-center gap-1.5">
            {d.sprints.map((s) => (
              <button key={s.id} onClick={() => setPick(s.id)}
                className={`rounded-full px-3 py-1.5 text-sm font-medium transition whitespace-nowrap ${current === s.id ? "bg-navy-800 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
                {s.name}{s.status === "active" ? " ●" : ""}
              </button>
            ))}
            <button onClick={() => setPick("backlog")}
              className={`rounded-full px-3 py-1.5 text-sm font-medium transition ${current === "backlog" ? "bg-navy-800 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
              Backlog ({d.tasks.filter((t) => !t.sprint_id).length})
            </button>
            {d.can_plan && <NewSprint teamId={teamId} onDone={(sp) => { setPick(sp.id); reload(); }} />}
          </div>
          {sprint && <SprintHeader sprint={sprint} teamId={teamId} canPlan={d.can_plan} run={run} busy={busy}
            onChanged={reload} onDeleted={() => { setPick("backlog"); reload(); }} />}
          {current === "backlog" && <p className="mt-3 text-sm text-slate-500">Ideas and tasks not planned into a sprint yet.</p>}
          <Note msg={msg} />
        </Card>

        {d.can_edit && <AddTask teamId={teamId} sprintId={current === "backlog" ? null : current} members={d.members} onDone={reload} />}

        <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-4">
          {COLS.map(([k, label], ci) => {
            const list = tasks.filter((t) => t.status === k);
            return (
              <div key={k} className="rounded-2xl bg-slate-50 ring-1 ring-inset ring-slate-200/70 p-3 min-h-[120px]"
                onDragOver={(e) => d.can_edit && e.preventDefault()}
                onDrop={(e) => { const id = e.dataTransfer.getData("text/task"); const t = d.tasks.find((x) => x.id === id); if (t && t.status !== k) move(t, k); }}>
                <div className="flex items-center justify-between mb-2 px-1">
                  <h3 className="text-sm font-semibold text-ink-900">{label}</h3>
                  <span className="text-xs text-slate-400">{list.length}</span>
                </div>
                <div className="space-y-2">
                  {list.map((t) => (
                    <TaskCard key={t.id} t={t} teamId={teamId} d={d} busy={busy}
                      onLeft={ci > 0 ? () => move(t, COLS[ci - 1][0]) : null}
                      onRight={ci < COLS.length - 1 ? () => move(t, COLS[ci + 1][0]) : null}
                      onChanged={reload} />
                  ))}
                  {list.length === 0 && <p className="text-xs text-slate-400 px-1 py-3 text-center">Nothing here</p>}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {showGithub && <div><GithubActivity teamId={teamId} eventId={eventId} meStudentId={d.me_student_id} /></div>}
    </div>
  );
}

function SprintHeader({ sprint: s, teamId, canPlan, run, busy, onChanged, onDeleted }) {
  const pct = s.points ? Math.round((100 * s.done_points) / s.points) : s.tasks ? Math.round((100 * s.done) / s.tasks) : 0;
  const patch = (body, ok) => run(() => wem.patch(`/teams/${teamId}/sprints/${s.id}`, body), { onDone: onChanged, ok });
  return (
    <div className="mt-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold text-ink-900 flex items-center gap-2">{s.name} <Badge tone={SPRINT_TONE[s.status]}>{s.status}</Badge></p>
          <p className="text-sm text-slate-500">
            {s.starts_on || s.ends_on ? `${s.starts_on ? fmtDate(s.starts_on, false) : "…"} – ${s.ends_on ? fmtDate(s.ends_on, false) : "…"}` : "No dates set"}
            {s.goal ? ` · Goal: ${s.goal}` : ""}
          </p>
        </div>
        {canPlan && (
          <div className="flex flex-wrap gap-2">
            {s.status === "planned" && <Button size="sm" disabled={busy} onClick={() => patch({ status: "active" }, "Sprint started.")}><Play size={14} /> Start sprint</Button>}
            {s.status === "active" && <Button size="sm" variant="secondary" disabled={busy} onClick={() => patch({ status: "done" }, "Sprint finished.")}><Square size={14} /> Finish sprint</Button>}
            {s.status === "done" && <Button size="sm" variant="ghost" disabled={busy} onClick={() => patch({ status: "planned" })}>Reopen</Button>}
            <Button size="sm" variant="ghost" className="text-rose-600" disabled={busy}
              onClick={() => { if (window.confirm(`Delete ${s.name}? Its cards move to the backlog.`)) run(() => wem.del(`/teams/${teamId}/sprints/${s.id}`), { onDone: onDeleted }); }}>
              <Trash2 size={14} />
            </Button>
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center gap-3">
        <div className="h-2 flex-1 rounded-full bg-slate-100 overflow-hidden">
          <div className="h-full rounded-full bg-gradient-to-r from-teal-500 to-teal-400" style={{ width: `${pct}%` }} />
        </div>
        <span className="text-xs text-slate-500 tabular-nums whitespace-nowrap">
          {s.done}/{s.tasks} tasks{s.points ? ` · ${s.done_points}/${s.points} pts` : ""}
        </span>
      </div>
    </div>
  );
}

function NewSprint({ teamId, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ name: "", goal: "", starts_on: "", ends_on: "" });
  const { busy, msg, run } = useAction();
  if (!open) return <Button size="sm" variant="ghost" onClick={() => setOpen(true)}><Plus size={14} /> Sprint</Button>;
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  return (
    <div className="w-full mt-3 rounded-xl ring-1 ring-inset ring-slate-200 p-4 space-y-3">
      <div className="grid sm:grid-cols-2 gap-3">
        <Field label="Sprint name"><Input value={f.name} onChange={set("name")} placeholder="Sprint 1" maxLength={128} /></Field>
        <Field label="Goal"><Input value={f.goal} onChange={set("goal")} placeholder="Login and sign-up working" /></Field>
        <Field label="Starts"><Input type="date" value={f.starts_on} onChange={set("starts_on")} /></Field>
        <Field label="Ends"><Input type="date" value={f.ends_on} onChange={set("ends_on")} /></Field>
      </div>
      <Note msg={msg} />
      <div className="flex gap-2">
        <Button size="sm" disabled={busy || !f.name.trim()} onClick={() => run(
          () => wem.post(`/teams/${teamId}/sprints`, { name: f.name.trim(), goal: f.goal || null, starts_on: f.starts_on || null, ends_on: f.ends_on || null }),
          { onDone: (sp) => { setOpen(false); setF({ name: "", goal: "", starts_on: "", ends_on: "" }); onDone(sp); } },
        )}>Create sprint</Button>
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
      </div>
    </div>
  );
}

function AddTask({ teamId, sprintId, members, onDone }) {
  const [f, setF] = useState({ title: "", owner: "", due: "", points: "" });
  const { busy, msg, run } = useAction();
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  async function add(e) {
    e.preventDefault();
    if (!f.title.trim()) return;
    await run(() => wem.post(`/teams/${teamId}/tasks`, {
      title: f.title.trim(), sprint_id: sprintId, owner_student_id: f.owner || null,
      due_on: f.due || null, points: f.points === "" ? null : Number(f.points),
    }), { onDone: () => { setF({ title: "", owner: f.owner, due: "", points: "" }); onDone(); } });
  }
  return (
    <form onSubmit={add} className="flex flex-wrap items-end gap-2">
      <div className="flex-1 min-w-[200px]"><Input value={f.title} onChange={set("title")} placeholder="Add a task…" maxLength={255} aria-label="Task title" /></div>
      <Select value={f.owner} onChange={set("owner")} aria-label="Owner" className="w-full sm:w-40">
        <option value="">No owner</option>
        {members.map((m) => <option key={m.student_id} value={m.student_id}>{m.name}</option>)}
      </Select>
      <div className="w-[calc(100%-5.5rem)] sm:w-44"><Input type="date" value={f.due} onChange={set("due")} aria-label="Due date" /></div>
      <div className="w-20"><Input type="number" min={0} max={100} value={f.points} onChange={set("points")} placeholder="Pts" aria-label="Points" /></div>
      <Button type="submit" disabled={busy || !f.title.trim()}><Plus size={15} /> Add</Button>
      <div className="w-full"><Note msg={msg} /></div>
    </form>
  );
}

function TaskCard({ t, teamId, d, busy, onLeft, onRight, onChanged }) {
  const [edit, setEdit] = useState(false);
  if (edit) return <TaskEditor t={t} teamId={teamId} d={d} onClose={() => setEdit(false)} onChanged={onChanged} />;
  return (
    <div draggable={d.can_edit} onDragStart={(e) => e.dataTransfer.setData("text/task", t.id)}
      className={`rounded-xl bg-surface p-3 shadow-sm ring-1 ring-inset ${t.overdue ? "ring-rose-300" : "ring-slate-200"} ${d.can_edit ? "cursor-grab" : ""}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-ink-900 break-words min-w-0">{t.title}</p>
        {t.points != null && <span className="shrink-0 rounded-md bg-slate-100 px-1.5 text-xs font-semibold text-slate-600 tabular-nums">{t.points}</span>}
      </div>
      {t.detail && <p className="mt-1 text-xs text-slate-500 line-clamp-2">{t.detail}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
        {t.owner_name ? <Badge tone="brand">{t.owner_name}</Badge> : <span className="text-slate-400">Unassigned</span>}
        {t.due_on && <span className={t.overdue ? "text-rose-600 font-medium" : "text-slate-500"}>{t.overdue ? "Overdue · " : "Due "}{fmtDate(t.due_on, false)}</span>}
      </div>
      {d.can_edit && (
        <div className="mt-2 flex items-center justify-between">
          <div className="flex gap-1">
            <button disabled={!onLeft || busy} onClick={onLeft} aria-label="Move left" className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-ink-900 disabled:opacity-30"><ChevronLeft size={15} /></button>
            <button disabled={!onRight || busy} onClick={onRight} aria-label="Move right" className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-ink-900 disabled:opacity-30"><ChevronRight size={15} /></button>
          </div>
          <button onClick={() => setEdit(true)} aria-label="Edit task" className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-ink-900"><Pencil size={14} /></button>
        </div>
      )}
    </div>
  );
}

function TaskEditor({ t, teamId, d, onClose, onChanged }) {
  const [f, setF] = useState({
    title: t.title, detail: t.detail || "", owner: t.owner_student_id || "", due: t.due_on || "",
    points: t.points ?? "", sprint: t.sprint_id || "",
  });
  const { busy, msg, run } = useAction();
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  const save = () => run(() => wem.patch(`/teams/${teamId}/tasks/${t.id}`, {
    title: f.title.trim(), detail: f.detail, owner_student_id: f.owner || null, due_on: f.due || null,
    points: f.points === "" ? null : Number(f.points), sprint_id: f.sprint || null,
  }), { onDone: () => { onClose(); onChanged(); } });
  return (
    <div className="rounded-xl bg-surface p-3 shadow-md ring-2 ring-brand-300 space-y-2">
      <Input value={f.title} onChange={set("title")} maxLength={255} aria-label="Title" />
      <TextArea value={f.detail} onChange={set("detail")} placeholder="Details, acceptance criteria…" className="min-h-[70px] text-sm" />
      <Select value={f.owner} onChange={set("owner")} className="w-full" aria-label="Owner">
        <option value="">No owner</option>
        {d.members.map((m) => <option key={m.student_id} value={m.student_id}>{m.name}</option>)}
      </Select>
      <div className="flex gap-2">
        <Input type="date" value={f.due} onChange={set("due")} aria-label="Due date" />
        <div className="w-20 shrink-0"><Input type="number" min={0} max={100} value={f.points} onChange={set("points")} placeholder="Pts" aria-label="Points" /></div>
      </div>
      <Select value={f.sprint} onChange={set("sprint")} className="w-full" aria-label="Sprint">
        <option value="">Backlog</option>
        {d.sprints.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
      </Select>
      <Note msg={msg} />
      <div className="flex items-center justify-between gap-2">
        <div className="flex gap-2">
          <Button size="sm" disabled={busy || !f.title.trim()} onClick={save}>Save</Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
        <button aria-label="Delete task" disabled={busy} className="rounded-md p-1.5 text-rose-500 hover:bg-rose-50"
          onClick={() => { if (window.confirm("Delete this task?")) run(() => wem.del(`/teams/${teamId}/tasks/${t.id}`), { onDone: () => { onClose(); onChanged(); } }); }}>
          <Trash2 size={15} />
        </button>
      </div>
    </div>
  );
}

function GithubActivity({ teamId, eventId, meStudentId }) {
  const [refresh, setRefresh] = useState(0);
  const g = useLoad(() => wem.get(`/teams/${teamId}/github-activity${refresh ? "?refresh=1" : ""}`), [teamId, refresh]);
  const me = g.data?.members?.find((m) => m.student_id === meStudentId);
  return (
    <Card className="p-5">
      <Section title={<span className="inline-flex items-center gap-1.5"><GitBranch size={16} /> GitHub activity</span>}
        right={g.data?.linked && !g.data?.error && (
          <Button size="sm" variant="ghost" disabled={g.loading} onClick={() => setRefresh((r) => r + 1)} aria-label="Refresh GitHub activity"><RefreshCw size={14} /></Button>
        )}>
        {g.loading && !g.data ? <Loading /> : g.err ? <ErrorBox err={g.err} /> : <GithubBody g={g.data} />}
      </Section>
      {meStudentId && eventId && <GithubUsername key={me?.github_username || ""} eventId={eventId} current={me?.github_username} onSaved={() => g.reload(true)} />}
    </Card>
  );
}

function GithubBody({ g }) {
  if (!g.linked) return <p className="text-sm text-slate-500">Add the team's GitHub repository link in the charter to see commits and pull requests here.</p>;
  if (g.error) return <p className="text-sm text-rose-600">{g.error}</p>;
  return (
    <div className="space-y-4">
      <a href={g.url} target="_blank" rel="noreferrer" className="text-sm font-medium text-brand-600 hover:underline break-all">{g.repo}</a>
      <div className="grid grid-cols-3 gap-2 text-center">
        <Stat icon={GitCommit} label="Commits" value={g.total_commits} />
        <Stat icon={GitPullRequest} label="PRs open" value={g.prs_open} />
        <Stat icon={GitPullRequest} label="Merged" value={g.prs_merged} />
      </div>
      <div className="space-y-2">
        {g.members.map((m) => (
          <div key={m.student_id} className="rounded-lg bg-slate-50 px-3 py-2 text-sm">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium text-ink-900 truncate">{m.name}</span>
              {m.github_username ? <span className="text-xs text-slate-400 truncate">@{m.github_username}</span> : <span className="text-xs text-amber-600">no username</span>}
            </div>
            {m.github_username && (
              <p className="text-xs text-slate-500 mt-0.5">
                {m.commits} commits · {m.prs_opened} PRs ({m.prs_merged} merged){m.last_commit_at ? ` · last ${fmtDate(m.last_commit_at, false)}` : ""}
              </p>
            )}
          </div>
        ))}
      </div>
      {g.other_contributors?.length > 0 && (
        <p className="text-xs text-slate-500">Also committed: {g.other_contributors.map((o) => `@${o.login} (${o.commits})`).join(", ")}</p>
      )}
      {g.recent?.length > 0 && (
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-1">Recent commits</p>
          <ul className="space-y-1">
            {g.recent.slice(0, 6).map((c) => (
              <li key={c.sha} className="text-xs text-slate-600 truncate"><code className="text-slate-400">{c.sha}</code> {c.message} <span className="text-slate-400">— {c.login || c.author_name}</span></li>
            ))}
          </ul>
        </div>
      )}
      <p className="text-[11px] text-slate-400">{g.stale ? "GitHub is not answering; showing the last numbers. " : ""}Updated every 15 minutes.</p>
    </div>
  );
}

function Stat({ icon: Icon, label, value }) {
  return (
    <div className="rounded-lg bg-slate-50 py-2">
      <Icon size={14} className="mx-auto text-slate-400" />
      <p className="font-display text-lg font-bold text-ink-900 tabular-nums">{value}</p>
      <p className="text-[11px] text-slate-500">{label}</p>
    </div>
  );
}

function GithubUsername({ eventId, current, onSaved }) {
  const [v, setV] = useState(current || "");
  const [open, setOpen] = useState(!current);
  const { busy, msg, run } = useAction();
  const save = () => run(() => wem.put(`/events/${eventId}/me/github`, { username: v.trim() }),
    { onDone: () => { setOpen(false); onSaved(); }, ok: "Saved." });
  if (!open) {
    return <button className="mt-1 text-xs text-brand-600 hover:underline" onClick={() => setOpen(true)}>Change my GitHub username</button>;
  }
  return (
    <div className="mt-2 border-t border-slate-100 pt-3">
      <Field label="My GitHub username" hint="So your commits and pull requests count for you">
        <div className="flex gap-2">
          <Input value={v} onChange={(e) => setV(e.target.value)} placeholder="octocat" maxLength={39} />
          <Button size="sm" disabled={busy} onClick={save}>Save</Button>
        </div>
      </Field>
      <Note msg={msg} />
    </div>
  );
}
