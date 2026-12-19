import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, Trophy, Plus, Trash2, Medal } from "lucide-react";
import { Card, Button, Badge, Field, Input, StatTile } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { PhaseBadge } from "../components/contest/ContestBoards.jsx";
import { Tabs, Note, Select, TextArea, Table, useLoad, useAction, ErrorBox, fmtDate } from "./wem/kit.jsx";

const PLATFORM = ["super_admin", "company_admin"];
const STATUS_TONE = { draft: "amber", published: "teal", closed: "slate" };

function CollegePicker({ value, onChange }) {
  const cols = useLoad(() => api.colleges().catch(() => []), []);
  const list = cols.data || [];
  return (
    <div className="max-h-48 space-y-1 overflow-y-auto rounded-xl border border-slate-200 p-2 dark:border-white/10">
      {!list.length && <p className="text-xs text-slate-500">No colleges loaded.</p>}
      {list.map((c) => (
        <label key={c.id} className="flex items-center gap-2 text-sm text-ink-800">
          <input type="checkbox" checked={value.includes(c.id)} onChange={(e) => onChange(e.target.checked ? [...value, c.id] : value.filter((x) => x !== c.id))} /> {c.name}
        </label>
      ))}
    </div>
  );
}

function LeagueForm({ league, onDone }) {
  const [f, setF] = useState({ name: league?.name || "", season: league?.season || "", description: league?.description || "",
    colleges: league?.colleges || [], top_n: league?.top_n || 5 });
  const { busy, msg, run } = useAction();
  async function save() {
    const body = { ...f, top_n: Number(f.top_n) || 5, season: f.season || null, description: f.description || null };
    const r = await run(() => (league ? api.patchLeague(league.id, body) : api.createLeague(body)));
    if (r) onDone(r);
  }
  return (
    <Card className="p-5">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="League name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Season"><Input value={f.season} placeholder="2026-27" onChange={(e) => setF({ ...f, season: e.target.value })} /></Field>
        <Field label="Best students counted per college"><Input type="number" min="1" max="50" value={f.top_n} onChange={(e) => setF({ ...f, top_n: e.target.value })} /></Field>
      </div>
      <Field label="About"><TextArea rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
      <div className="mt-3 mb-1 text-sm font-medium text-ink-900">Colleges taking part <span className="font-normal text-slate-500">(none ticked = every college)</span></div>
      <CollegePicker value={f.colleges} onChange={(v) => setF({ ...f, colleges: v })} />
      <Note msg={msg} />
      <div className="mt-3 flex gap-2"><Button disabled={busy || f.name.trim().length < 3} onClick={save}>Save league</Button><Button variant="ghost" onClick={() => onDone(null)}>Cancel</Button></div>
    </Card>
  );
}

function ManageContests({ lg, reload }) {
  const all = useLoad(() => api.contests(), []);
  const [pick, setPick] = useState("");
  const { busy, msg, run } = useAction();
  const open = (all.data || []).filter((c) => !c.college_id && !c.league_id);
  return (
    <Card className="p-4">
      <div className="text-sm font-medium text-ink-900">League rounds</div>
      <p className="text-xs text-slate-500">Add open contests (set for every college in Contest Studio). Students join them from Contests as usual.</p>
      <div className="mt-2 flex flex-wrap gap-2">
        <Select value={pick} onChange={(e) => setPick(e.target.value)}>
          <option value="">Choose an open contest</option>{open.map((c) => <option key={c.id} value={c.id}>{c.title} · {fmtDate(c.starts_at)}</option>)}
        </Select>
        <Button disabled={busy || !pick} onClick={() => run(() => api.attachLeagueContest(lg.id, pick)).then((r) => { if (r) { setPick(""); reload(); all.reload(true); } })}><Plus size={15} /> Add round</Button>
      </div>
      <Note msg={msg} />
      <ul className="mt-3 space-y-1 text-sm">
        {lg.contests.map((c) => (
          <li key={c.id} className="flex items-center justify-between gap-2">
            <span className="text-ink-900">{c.title} <span className="text-xs text-slate-500">{fmtDate(c.starts_at)}</span></span>
            <Button size="sm" variant="ghost" aria-label={`Remove ${c.title}`} disabled={busy} onClick={() => run(() => api.detachLeagueContest(lg.id, c.id)).then(() => { reload(); all.reload(true); })}><Trash2 size={14} /></Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const MEDAL = ["text-amber-500", "text-slate-400", "text-orange-600"];

function Detail({ id, onBack }) {
  const { data: lg, loading, err, reload } = useLoad(() => api.league(id), [id]);
  const [tab, setTab] = useState("colleges");
  const [editing, setEditing] = useState(false);
  const { busy, msg, run } = useAction();
  if (loading) return <Loading />;
  if (err) return <><Button variant="ghost" onClick={onBack}><ArrowLeft size={15} /> All leagues</Button><ErrorBox err={err} /></>;
  if (editing) return <LeagueForm league={lg} onDone={(r) => { setEditing(false); if (r) reload(true); }} />;
  return (
    <div>
      <Button variant="ghost" onClick={onBack}><ArrowLeft size={15} /> All leagues</Button>
      <Card className="mt-3 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2"><Badge tone={STATUS_TONE[lg.status]}>{lg.status}</Badge>{lg.season && <span className="text-xs text-slate-500">Season {lg.season}</span>}</div>
            <h2 className="mt-1 font-display text-xl font-semibold text-ink-900">{lg.name}</h2>
            {lg.description && <p className="mt-1 text-sm text-slate-600">{lg.description}</p>}
            <p className="mt-1 text-xs text-slate-500">{lg.open_to_all ? "Open to every LARE college" : `${lg.colleges.length} colleges`} · best {lg.top_n} students per college count · points {lg.points.slice(0, 5).join(", ")}… per round</p>
          </div>
          {lg.can_edit && (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>Edit</Button>
              {lg.status !== "published" && <Button size="sm" disabled={busy} onClick={() => run(() => api.patchLeague(lg.id, { status: "published" })).then(() => reload(true))}>Publish</Button>}
              {lg.status === "published" && <Button size="sm" variant="ghost" disabled={busy} onClick={() => window.confirm("Close the season?") && run(() => api.patchLeague(lg.id, { status: "closed" })).then(() => reload(true))}>Close season</Button>}
            </div>
          )}
        </div>
        <Note msg={msg} />
      </Card>
      {(lg.me || lg.my_college) && (
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {lg.my_college && <StatTile label="Your college's rank" value={`#${lg.my_college.rank}`} sub={`${lg.my_college.points} points`} tone="amber" />}
          {lg.me && <StatTile label="Your rank" value={`#${lg.me.rank}`} sub={`${lg.me.total} total over ${lg.me.contests} rounds`} />}
          <StatTile label="Rounds" value={lg.contests.length} tone="teal" />
        </div>
      )}
      {lg.can_edit && <div className="mt-4"><ManageContests lg={lg} reload={() => reload(true)} /></div>}
      <div className="mt-5"><Tabs tabs={[["colleges", "College table"], ["students", "Students"], ["rounds", "Rounds"]]} value={tab} onChange={setTab} /></div>
      {tab === "colleges" && (
        <Table empty="No results yet. The table fills in as rounds run."
          head={["#", "College", "Points", "Score", "Round wins", "Students"]}
          rows={lg.college_table.map((x) => [
            <span key="r" className="flex items-center gap-1 tabular-nums font-semibold">{x.rank <= 3 && <Medal size={14} className={MEDAL[x.rank - 1]} />}{x.rank}</span>,
            <span key="n" className={x.college_id === lg.my_college?.college_id ? "font-semibold text-brand-600" : "text-ink-900"}>{x.name}</span>,
            <span key="p" className="font-semibold tabular-nums">{x.points}</span>, x.score, x.wins, x.students])} />
      )}
      {tab === "students" && (
        <Table empty="No results yet."
          head={["#", "Student", "College", "Total", "Rounds", "Best rank"]}
          rows={lg.student_table.map((x) => [x.rank, <span key="n" className={lg.me?.user_id === x.user_id ? "font-semibold text-brand-600" : "text-ink-900"}>{x.name}</span>, x.college, x.total, x.contests, x.best_rank])} />
      )}
      {tab === "rounds" && (
        <div className="space-y-3">
          {!lg.contests.length && <EmptyState title="No rounds yet" />}
          {lg.contests.map((c) => {
            const pc = lg.per_contest.find((x) => x.contest_id === c.id);
            return (
              <Card key={c.id} className="p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div><Link to={`/lms/contests?c=${c.id}`} className="font-medium text-ink-900 hover:text-brand-600">{c.title}</Link> <span className="text-xs text-slate-500">{fmtDate(c.starts_at)}</span></div>
                  <PhaseBadge phase={c.phase} />
                </div>
                {pc && <ol className="mt-2 grid gap-1 text-sm sm:grid-cols-2">{pc.colleges.map((x) => <li key={x.college_id} className="flex justify-between gap-2"><span>{x.rank}. {x.name}</span><span className="tabular-nums text-slate-600">{x.score} · {x.points} pts</span></li>)}</ol>}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function League() {
  const { user } = useAuth();
  const platform = (user?.roles || []).some((r) => PLATFORM.includes(r));
  const [sp, setSp] = useSearchParams();
  const open = sp.get("league");
  const list = useLoad(() => api.leagues(), []);
  const [adding, setAdding] = useState(false);
  return (
    <div>
      <PageHeader eyebrow="Coding" title="Inter-college League" subtitle="A season of coding contests across colleges. Each college's best students earn points every round." />
      {open ? <Detail id={open} onBack={() => setSp({})} /> : (
        <>
          {platform && <div className="mb-3 flex justify-end"><Button onClick={() => setAdding((v) => !v)}><Plus size={15} /> {adding ? "Close" : "New league"}</Button></div>}
          {adding && <div className="mb-4"><LeagueForm onDone={(r) => { setAdding(false); if (r) { list.reload(true); setSp({ league: r.id }); } }} /></div>}
          {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : !list.data.length ? (
            <EmptyState title="No league running" hint="When LARE starts an inter-college season, it will appear here." />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {list.data.map((lg) => (
                <button key={lg.id} type="button" className="text-left" onClick={() => setSp({ league: lg.id })}>
                  <Card className="h-full p-4 transition hover:-translate-y-0.5 hover:shadow-lg">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2.5"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-amber-500/15 text-amber-600"><Trophy size={18} /></span>
                        <div className="min-w-0"><div className="truncate font-medium text-ink-900">{lg.name}</div><div className="text-xs text-slate-500">{lg.season ? `Season ${lg.season} · ` : ""}{lg.contests} rounds</div></div></div>
                      <div className="flex gap-1.5">{lg.live > 0 && <Badge tone="rose">Live</Badge>}<Badge tone={STATUS_TONE[lg.status]}>{lg.status}</Badge></div>
                    </div>
                  </Card>
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
