import { useEffect, useState } from "react";
import {
  ArrowLeft, Plus, Loader2, Search, ShieldAlert, Check, X, Award, Unlock, Eye, EyeOff, BookOpen, Save,
} from "lucide-react";
import { Card, Badge, Button, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { PhaseBadge, Leaderboard, RatingsView } from "../components/contest/ContestBoards.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";
import { fmtWhen, toLocalInput } from "../lib/contests.js";

const selectCls = "w-full h-11 px-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";
const areaCls = "w-full px-4 py-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";
const PLATFORM = ["super_admin", "company_admin"];

function Tabs({ value, onChange, items }) {
  return (
    <div className="flex flex-wrap gap-1.5 mb-5">
      {items.map(([k, l]) => (
        <button key={k} onClick={() => onChange(k)}
          className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${value === k ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
          {l}
        </button>
      ))}
    </div>
  );
}

// Staff: set contests from the practice bank, watch the leaderboard, review
// copying, apply ratings, and write editorials.
export default function ContestStudio() {
  const [tab, setTab] = useState("contests");
  const [view, setView] = useState({ name: "list" });
  const [tick, setTick] = useState(0);
  const back = () => { setView({ name: "list" }); setTick((t) => t + 1); };

  if (view.name === "new") return <NewContest onDone={back} />;
  if (view.name === "manage") return <ManageContest id={view.id} onBack={back} />;

  return (
    <div>
      <PageHeader title="Contest Studio" subtitle="Weekly contests, ratings, copy checks and editorials"
        right={tab === "contests" && <Button onClick={() => setView({ name: "new" })}><Plus size={16} /> New contest</Button>} />
      <Tabs value={tab} onChange={setTab} items={[["contests", "Contests"], ["editorials", "Editorials"], ["ratings", "Ratings"]]} />
      {tab === "contests" && <ContestTable tick={tick} onOpen={(id) => setView({ name: "manage", id })} />}
      {tab === "editorials" && <Editorials />}
      {tab === "ratings" && <RatingsView />}
    </div>
  );
}

function ContestTable({ tick, onOpen }) {
  const loaded = useAsync(() => api.contests(), [tick]);
  if (loaded.loading) return <Loading />;
  if (loaded.error) return <p className="text-sm text-rose-600">{loaded.error.message}</p>;
  const rows = loaded.data || [];
  if (!rows.length) return <EmptyState title="No contests yet" hint="Create one from problems in the practice bank." />;
  return (
    <Card className="p-0 overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-wide text-slate-400 border-b border-slate-100">
            <th className="py-3 px-4">Contest</th><th className="py-3 px-4">When</th><th className="py-3 px-4">Status</th>
            <th className="py-3 px-4 text-right">Entries</th><th className="py-3 px-4">Checks</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.id} className="border-b border-slate-50 hover:bg-slate-50 cursor-pointer" onClick={() => onOpen(c.id)}>
              <td className="py-3 px-4 font-medium text-ink-900">{c.title}<span className="block text-xs text-slate-400 font-normal">{c.problems} problems{c.rated ? " · rated" : ""}</span></td>
              <td className="py-3 px-4 text-slate-500 whitespace-nowrap">{fmtWhen(c.starts_at)} – {fmtWhen(c.ends_at)}</td>
              <td className="py-3 px-4"><div className="flex gap-1.5"><PhaseBadge phase={c.phase} />{c.status === "draft" && <Badge tone="slate">Draft</Badge>}</div></td>
              <td className="py-3 px-4 text-right tabular-nums">{c.entries}</td>
              <td className="py-3 px-4">
                {c.pending_flags > 0 ? <Badge tone="rose">{c.pending_flags} to review</Badge>
                  : c.rated_at ? <Badge tone="teal">Rated</Badge> : <span className="text-slate-300">—</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function ProblemPicker({ selected, onChange }) {
  const [q, setQ] = useState("");
  const [rows, setRows] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const t = setTimeout(() => {
      api.practiceBank(q).then((r) => setRows(r || [])).catch((e) => setErr(e.message));
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const toggle = (id) => onChange(selected.includes(id) ? selected.filter((x) => x !== id)
    : selected.length >= 10 ? selected : [...selected, id]);

  return (
    <div>
      <div className="relative">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <Input className="pl-9" placeholder="Search the practice bank" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {err && <p className="mt-2 text-sm text-rose-600">{err}</p>}
      <div className="mt-2 max-h-72 overflow-y-auto rounded-xl border border-slate-100 divide-y divide-slate-50">
        {rows === null ? <p className="p-3 text-sm text-slate-400">Loading…</p>
          : rows.length === 0 ? <p className="p-3 text-sm text-slate-400">No problems match.</p>
          : rows.map((p) => {
            const on = selected.includes(p.id);
            return (
              <label key={p.id} className={`flex items-center gap-3 px-3 py-2 text-sm cursor-pointer ${on ? "bg-brand-500/5" : ""}`}>
                <input type="checkbox" checked={on} onChange={() => toggle(p.id)} />
                <span className="flex-1 min-w-0 truncate text-ink-900">{p.title}</span>
                <span className="text-xs text-slate-400 hidden sm:inline">{p.skill}</span>
                <Badge tone={p.difficulty === "hard" ? "rose" : p.difficulty === "medium" ? "amber" : "teal"}>{p.difficulty}</Badge>
                {p.contest_only && <Badge tone="slate">Hidden</Badge>}
              </label>
            );
          })}
      </div>
      <p className="mt-1 text-xs text-slate-400">{selected.length}/10 selected · order of selection is the A, B, C order</p>
    </div>
  );
}

function NewContest({ onDone }) {
  const { user } = useAuth();
  const platform = (user?.roles || []).some((r) => PLATFORM.includes(r));
  const start = new Date(Date.now() + 86400000);
  start.setMinutes(0, 0, 0);
  const [f, setF] = useState({
    title: "", description: "", college_id: "", starts: toLocalInput(start),
    ends: toLocalInput(new Date(start.getTime() + 2 * 3600000)), rated: true, hide_problems: true,
  });
  const [ids, setIds] = useState([]);
  const [colleges, setColleges] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  useEffect(() => { if (platform) api.colleges().then((c) => setColleges(c || [])).catch(() => {}); }, [platform]);

  async function save() {
    setBusy(true); setErr("");
    try {
      await api.createContest({
        title: f.title.trim(), description: f.description.trim() || null, college_id: f.college_id || null,
        starts_at: new Date(f.starts).toISOString(), ends_at: new Date(f.ends).toISOString(),
        problem_ids: ids, rated: f.rated, hide_problems: f.hide_problems,
      });
      onDone();
    } catch (e) { setErr(e.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="max-w-3xl">
      <Button variant="ghost" size="sm" onClick={onDone}><ArrowLeft size={16} /> Back</Button>
      <Card className="p-6 mt-3 space-y-4">
        <h1 className="font-display text-xl font-semibold text-ink-900">New contest</h1>
        <Field label="Title"><Input value={f.title} onChange={set("title")} maxLength={255} placeholder="Weekly Contest 12" /></Field>
        <Field label="Description" hint="Rules, topics or prizes (optional)">
          <textarea className={areaCls} rows={3} value={f.description} onChange={set("description")} maxLength={4000} />
        </Field>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Starts"><Input type="datetime-local" value={f.starts} onChange={set("starts")} /></Field>
          <Field label="Ends"><Input type="datetime-local" value={f.ends} onChange={set("ends")} /></Field>
        </div>
        {platform && (
          <Field label="College" hint="Leave as all colleges for an open contest">
            <select className={selectCls} value={f.college_id} onChange={set("college_id")}>
              <option value="">All colleges</option>
              {colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
        )}
        <Field label="Problems"><ProblemPicker selected={ids} onChange={setIds} /></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.rated} onChange={set("rated")} /> Rated contest (changes students' ratings)</label>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.hide_problems} onChange={set("hide_problems")} /> Hide these problems from the practice bank until I release them</label>
        <p className="text-xs text-slate-500">The contest is saved as a draft. Publish it from its page when you are ready.</p>
        {err && <p className="text-sm text-rose-600">{err}</p>}
        <Button onClick={save} disabled={busy || f.title.trim().length < 3 || ids.length === 0}>
          {busy && <Loader2 size={15} className="animate-spin" />} Create contest
        </Button>
      </Card>
    </div>
  );
}

function ManageContest({ id, onBack }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.contest(id), [id, tick]);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState({ ok: "", err: "" });
  const [tab, setTab] = useState("board");
  const c = loaded.data;
  if (loaded.loading && !c) return <Loading />;
  if (loaded.error) return <div><Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> Back</Button><p className="mt-3 text-sm text-rose-600">{loaded.error.message}</p></div>;

  async function act(name, fn, done) {
    setBusy(name); setMsg({ ok: "", err: "" });
    try {
      const r = await fn();
      setMsg({ ok: done(r), err: "" });
      setTick((t) => t + 1);
    } catch (e) {
      setMsg({ ok: "", err: e.message, code: e.code });
    } finally { setBusy(""); }
  }

  const titles = Object.fromEntries((c.problems_detail || []).map((p) => [p.id, p.title]));
  const ended = c.phase === "ended";

  return (
    <div>
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All contests</Button>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-900 flex items-center gap-2">
            {c.title} <PhaseBadge phase={c.phase} />{c.status === "draft" && <Badge tone="slate">Draft</Badge>}
          </h1>
          <p className="text-sm text-slate-500 mt-1">{fmtWhen(c.starts_at)} – {fmtWhen(c.ends_at)} · {c.problems} problems{c.rated ? " · rated" : ""}{c.rated_at ? ` · ratings applied ${fmtWhen(c.rated_at)}` : ""}</p>
        </div>
        {c.can_edit && (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={!!busy}
              onClick={() => act("pub", () => api.patchContest(id, { status: c.status === "published" ? "draft" : "published" }),
                () => (c.status === "published" ? "Hidden from students." : "Published — students can see and join it."))}>
              {c.status === "published" ? <><EyeOff size={15} /> Unpublish</> : <><Eye size={15} /> Publish</>}
            </Button>
            {ended && c.rated && !c.rated_at && (
              <Button disabled={!!busy} onClick={() => act("rate", () => api.applyContestRatings(id, false), (r) => `Ratings updated for ${r.rated} students.`)}>
                {busy === "rate" ? <Loader2 size={15} className="animate-spin" /> : <Award size={15} />} Apply ratings
              </Button>
            )}
            {ended && (
              <Button variant="secondary" disabled={!!busy} onClick={() => act("rel", () => api.releaseContestProblems(id), (r) => `${r.released} problems are back in the practice bank.`)}>
                <Unlock size={15} /> Release problems
              </Button>
            )}
          </div>
        )}
      </div>
      {msg.ok && <p className="mt-3 text-sm text-teal-700">{msg.ok}</p>}
      {msg.err && (
        <div className="mt-3 text-sm text-rose-600">
          {msg.err}
          {msg.code === "flags_pending" && (
            <Button variant="ghost" size="sm" className="ml-2" onClick={() => act("rate", () => api.applyContestRatings(id, true), (r) => `Ratings updated for ${r.rated} students.`)}>
              Apply anyway
            </Button>
          )}
        </div>
      )}

      <div className="mt-5">
        <Tabs value={tab} onChange={setTab} items={[["board", "Leaderboard"], ["copy", "Copy check"], ["problems", "Problems"]]} />
        {tab === "board" && <Leaderboard contestId={id} problemIds={c.problem_ids} titles={titles} live={c.phase === "running"} />}
        {tab === "copy" && <CopyCheck contest={c} titles={titles} onChanged={() => setTick((t) => t + 1)} />}
        {tab === "problems" && (
          <div className="space-y-3">
            {(c.problems_detail || []).map((p, i) => (
              <Card key={p.id} className="p-5">
                <h3 className="font-semibold text-ink-900">{String.fromCharCode(65 + i)}. {p.title} <span className="text-xs text-slate-400 font-normal">{p.skill} · {p.difficulty} · {p.max_score} pts</span></h3>
                <p className="mt-2 text-sm text-slate-600 whitespace-pre-wrap line-clamp-4">{p.statement}</p>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function CopyCheck({ contest, titles, onChanged }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.plagiarismFlags(contest.id), [contest.id, tick]);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [open, setOpen] = useState(null);
  const frozen = !!contest.rated_at;

  async function run() {
    setBusy("run"); setNote("");
    try {
      const r = await api.runPlagiarism(contest.id);
      setNote(`Compared ${r.compared} pairs; ${r.new_flags} new flag${r.new_flags === 1 ? "" : "s"}.`);
      setTick((t) => t + 1); onChanged();
    } catch (e) { setNote(e.message); }
    finally { setBusy(""); }
  }
  async function decide(fid, decision) {
    setBusy(fid);
    try { await api.decideFlag(fid, decision); setTick((t) => t + 1); onChanged(); }
    catch (e) { setNote(e.message); }
    finally { setBusy(""); }
  }

  const flags = loaded.data || [];
  return (
    <div className="space-y-4">
      <Card className="p-5 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600 max-w-xl">
          Compares each pair of students' best submissions per problem, ignoring names, comments and spacing.
          Confirmed copies score zero on that problem. Review flags before applying ratings.
        </p>
        <Button onClick={run} disabled={!!busy || frozen}>
          {busy === "run" ? <Loader2 size={15} className="animate-spin" /> : <ShieldAlert size={15} />} Run copy check
        </Button>
      </Card>
      {note && <p className="text-sm text-slate-600">{note}</p>}
      {frozen && <p className="text-sm text-slate-500">Ratings have been applied, so decisions are locked.</p>}
      {loaded.loading ? <Loading /> : loaded.error ? <p className="text-sm text-rose-600">{loaded.error.message}</p>
        : flags.length === 0 ? <EmptyState title="No flags" hint="Run the copy check after the contest ends." />
        : flags.map((f) => (
          <Card key={f.id} className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-medium text-ink-900">{f.a.name || "Student"} ↔ {f.b.name || "Student"}</p>
                <p className="text-xs text-slate-500">{titles[f.problem_id] || "Problem"} · {Math.round(f.similarity * 100)}% similar</p>
              </div>
              <div className="flex flex-wrap items-center gap-2 [&>button]:whitespace-nowrap">
                <Badge tone={f.status === "confirmed" ? "rose" : f.status === "dismissed" ? "slate" : "amber"}>{f.status}</Badge>
                <Button variant="ghost" size="sm" onClick={() => setOpen(open === f.id ? null : f.id)}>{open === f.id ? "Hide code" : "Compare code"}</Button>
                {!frozen && f.status !== "confirmed" && (
                  <Button variant="secondary" size="sm" disabled={busy === f.id} onClick={() => decide(f.id, "confirmed")}><Check size={14} /> Copied</Button>
                )}
                {!frozen && f.status !== "dismissed" && (
                  <Button variant="ghost" size="sm" disabled={busy === f.id} onClick={() => decide(f.id, "dismissed")}><X size={14} /> Not copied</Button>
                )}
              </div>
            </div>
            {open === f.id && (
              <div className="mt-4 grid md:grid-cols-2 gap-3">
                {[f.a, f.b].map((side, i) => (
                  <div key={i} className="min-w-0">
                    <p className="text-xs text-slate-400 mb-1">{side.name || "Student"}{side.submission ? ` · ${side.submission.language} · ${fmtWhen(side.submission.submitted_at)}` : ""}</p>
                    <pre className="rounded bg-slate-900 text-slate-100 p-3 overflow-auto text-xs max-h-96">{side.submission?.code || "(not available)"}</pre>
                  </div>
                ))}
              </div>
            )}
          </Card>
        ))}
    </div>
  );
}

function Editorials() {
  const [q, setQ] = useState("");
  const [tick, setTick] = useState(0);
  const [rows, setRows] = useState(null);
  const [err, setErr] = useState("");
  const [edit, setEdit] = useState(null);
  useEffect(() => {
    const t = setTimeout(() => api.practiceBank(q).then((r) => setRows(r || [])).catch((e) => setErr(e.message)), 250);
    return () => clearTimeout(t);
  }, [q, tick]);

  if (edit) return <EditorialEditor problem={edit} onDone={() => { setEdit(null); setTick((t) => t + 1); }} />;
  return (
    <div>
      <div className="relative max-w-md mb-4">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <Input className="pl-9" placeholder="Search problems" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {err && <p className="text-sm text-rose-600 mb-2">{err}</p>}
      {rows === null ? <Loading /> : rows.length === 0 ? <EmptyState title="No problems match" /> : (
        <Card className="p-0 divide-y divide-slate-50">
          {rows.map((p) => (
            <div key={p.id} className="flex items-center gap-3 px-4 py-3 text-sm">
              <span className="flex-1 min-w-0 truncate text-ink-900">{p.title}</span>
              <span className="text-xs text-slate-400 hidden sm:inline">{p.skill} · {p.difficulty}</span>
              {p.has_editorial ? <Badge tone="teal">Written</Badge> : <Badge tone="slate">None</Badge>}
              <Button variant="ghost" size="sm" onClick={() => setEdit(p)}><BookOpen size={14} /> {p.has_editorial ? "Edit" : "Write"}</Button>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}

function EditorialEditor({ problem, onDone }) {
  const [f, setF] = useState({ approach: "", complexity: "", solution_code: "", language: problem.languages?.[0] || "python", video_url: "" });
  const [loading, setLoading] = useState(problem.has_editorial);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));

  useEffect(() => {
    if (!problem.has_editorial) return;
    api.editorial(problem.id).then((d) => setF({
      approach: d.approach || "", complexity: d.complexity || "", solution_code: d.solution_code || "",
      language: d.language || problem.languages?.[0] || "python", video_url: d.video_url || "",
    })).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  }, [problem]);

  async function save() {
    setBusy(true); setErr("");
    try {
      await api.saveEditorial(problem.id, {
        approach: f.approach.trim(), complexity: f.complexity.trim() || null,
        solution_code: f.solution_code.trim() ? f.solution_code : null, language: f.language || null,
        video_url: f.video_url.trim() || null,
      });
      onDone();
    } catch (e) { setErr(e.message); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading />;
  return (
    <div className="max-w-3xl">
      <Button variant="ghost" size="sm" onClick={onDone}><ArrowLeft size={16} /> Back</Button>
      <Card className="p-6 mt-3 space-y-4">
        <h1 className="font-display text-xl font-semibold text-ink-900">Editorial · {problem.title}</h1>
        <p className="text-sm text-slate-500">Students see this after they submit an attempt. Hints are drawn from it too.</p>
        <Field label="Approach" hint="Explain the idea, then the steps. Separate sentences help hints.">
          <textarea className={areaCls} rows={8} value={f.approach} onChange={set("approach")} maxLength={8000} />
        </Field>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Complexity"><Input value={f.complexity} onChange={set("complexity")} placeholder="O(n log n) time, O(n) space" /></Field>
          <Field label="Video link"><Input value={f.video_url} onChange={set("video_url")} placeholder="https://…" /></Field>
        </div>
        <Field label="Reference solution (optional)">
          <select className={`${selectCls} mb-2`} value={f.language} onChange={set("language")}>
            {(problem.languages?.length ? problem.languages : ["python"]).map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
          <textarea className="w-full rounded-lg bg-slate-900 text-slate-100 font-mono text-sm p-4 outline-none" rows={10}
            spellCheck={false} value={f.solution_code} onChange={set("solution_code")} />
        </Field>
        {err && <p className="text-sm text-rose-600">{err}</p>}
        <Button onClick={save} disabled={busy || f.approach.trim().length < 10}>
          {busy ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />} Save editorial
        </Button>
      </Card>
    </div>
  );
}
