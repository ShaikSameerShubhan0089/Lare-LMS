import { useEffect, useState } from "react";
import { ArrowLeft, CalendarClock, Code2, Loader2, Send, Timer, Trophy, Users } from "lucide-react";
import { Card, Badge, Button } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { PhaseBadge, Leaderboard, RatingsView } from "../components/contest/ContestBoards.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { api } from "../lib/api.js";
import { VERDICT, fmtWhen, fmtLeft, LANG_STARTERS } from "../lib/contests.js";

// LARE Learn — weekly coding contests with a live leaderboard and ratings.
export default function Contests() {
  const [tab, setTab] = useState("contests");
  // A league round links here as /lms/contests?c=<id>.
  const [open, setOpen] = useState(() => new URLSearchParams(window.location.search).get("c"));
  const [tick, setTick] = useState(0);

  if (open) return <ContestView id={open} onBack={() => { setOpen(null); setTick((t) => t + 1); }} />;

  return (
    <div>
      <PageHeader title="Contests" subtitle="Timed coding contests, a live leaderboard and your rating" />
      <div className="flex gap-1.5 mb-5">
        {[["contests", "Contests"], ["ratings", "Ratings"]].map(([k, l]) => (
          <button key={k} onClick={() => setTab(k)}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${tab === k ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
            {l}
          </button>
        ))}
      </div>
      {tab === "ratings" ? <RatingsView /> : <ContestList tick={tick} onOpen={setOpen} />}
    </div>
  );
}

function ContestList({ tick, onOpen }) {
  const loaded = useAsync(() => api.contests(), [tick]);
  if (loaded.loading) return <Loading />;
  if (loaded.error) return <p className="text-sm text-rose-600">{loaded.error.message}</p>;
  const rows = loaded.data || [];
  if (rows.length === 0) return <EmptyState title="No contests yet" hint="Your trainers will announce contests here." />;

  const groups = [
    ["running", "Live now"],
    ["upcoming", "Coming up"],
    ["ended", "Past contests"],
  ];
  return (
    <div className="space-y-6">
      {groups.map(([ph, label]) => {
        const list = rows.filter((c) => c.phase === ph);
        if (!list.length) return null;
        return (
          <section key={ph}>
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">{label}</h2>
            <div className="grid md:grid-cols-2 gap-4">
              {list.map((c) => (
                <Card key={c.id} className="p-5 cursor-pointer hover:shadow-md transition" onClick={() => onOpen(c.id)}>
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="font-semibold text-ink-900">{c.title}</h3>
                    <PhaseBadge phase={c.phase} />
                  </div>
                  <p className="mt-1 text-sm text-slate-500 flex items-center gap-1.5">
                    <CalendarClock size={14} /> {fmtWhen(c.starts_at)} – {fmtWhen(c.ends_at)}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <Badge tone="slate">{c.problems} problem{c.problems === 1 ? "" : "s"}</Badge>
                    {c.rated && <Badge tone="brand">Rated</Badge>}
                    {c.joined && <Badge tone="teal">Joined</Badge>}
                  </div>
                </Card>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}

function useNow(every = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), every);
    return () => clearInterval(t);
  }, [every]);
  return now;
}

function ContestView({ id, onBack }) {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.contest(id), [id, tick]);
  const now = useNow();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const c = loaded.data;

  // Reload when the contest starts or ends so problems appear or lock.
  const startsIn = c ? new Date(c.starts_at).getTime() - now : 0;
  const endsIn = c ? new Date(c.ends_at).getTime() - now : 0;
  const shownPhase = !c ? null : startsIn > 0 ? "upcoming" : endsIn > 0 ? "running" : "ended";
  // Reload once per phase change (once only, so clock skew can't cause a loop).
  const [askedFor, setAskedFor] = useState(null);
  useEffect(() => {
    if (c && shownPhase !== c.phase && askedFor !== shownPhase) {
      setAskedFor(shownPhase);
      setTick((t) => t + 1);
    }
  }, [c, shownPhase, askedFor]);

  if (loaded.loading && !c) return <Loading />;
  if (loaded.error) return (
    <div>
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> Back</Button>
      <p className="mt-3 text-sm text-rose-600">{loaded.error.message}</p>
    </div>
  );

  async function join() {
    setBusy(true); setErr("");
    try { await api.joinContest(id); setTick((t) => t + 1); }
    catch (e) { setErr(e.message); }
    finally { setBusy(false); }
  }

  const problems = c.problems_detail || [];
  const titles = Object.fromEntries(problems.map((p) => [p.id, p.title]));

  return (
    <div>
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All contests</Button>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink-900 flex items-center gap-2">{c.title} <PhaseBadge phase={c.phase} /></h1>
          <p className="text-sm text-slate-500 mt-1">{fmtWhen(c.starts_at)} – {fmtWhen(c.ends_at)} · {c.problems} problems{c.rated ? " · rated" : ""}</p>
          {c.description && <p className="mt-2 text-sm text-ink-900 max-w-2xl whitespace-pre-wrap">{c.description}</p>}
        </div>
        <div className="flex items-center gap-3">
          {c.phase !== "ended" && (
            <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-3 py-2 text-sm font-medium text-ink-900 tabular-nums">
              <Timer size={15} /> {c.phase === "upcoming" ? `Starts in ${fmtLeft(startsIn)}` : `${fmtLeft(endsIn)} left`}
            </span>
          )}
          {!c.joined && c.phase !== "ended" && (
            <Button onClick={join} disabled={busy}>{busy ? <Loader2 size={15} className="animate-spin" /> : <Users size={15} />} Join contest</Button>
          )}
        </div>
      </div>
      {err && <p className="mt-3 text-sm text-rose-600">{err}</p>}

      {c.phase === "upcoming" && (
        <Card className="mt-5 p-5 text-sm text-slate-600">
          {c.joined ? "You're in. Problems open here when the contest starts." : "Join now and come back when the contest starts. Problems stay hidden until then."}
        </Card>
      )}
      {c.phase === "running" && !c.joined && (
        <Card className="mt-5 p-5 text-sm text-slate-600">Join the contest to see the problems and submit.</Card>
      )}

      {problems.length > 0 && (
        <ProblemArea contest={c} problems={problems} onSubmitted={() => setTick((t) => t + 1)} />
      )}

      <div className="mt-6">
        <Leaderboard contestId={id} problemIds={c.problem_ids} titles={titles} live={c.phase === "running"} />
      </div>
    </div>
  );
}

function ProblemArea({ contest, problems, onSubmitted }) {
  const [active, setActive] = useState(problems[0]?.id);
  const p = problems.find((x) => x.id === active) || problems[0];
  const canSubmit = contest.phase === "running" && contest.joined;
  const langs = p.languages?.length ? p.languages : ["python"];
  const [drafts, setDrafts] = useState({}); // `${pid}:${lang}` -> code
  const [lang, setLang] = useState(langs[0]);
  const [busy, setBusy] = useState(false);
  const [last, setLast] = useState(null);
  const [err, setErr] = useState("");
  const useLang = langs.includes(lang) ? lang : langs[0];
  const key = `${p.id}:${useLang}`;
  const code = drafts[key] ?? LANG_STARTERS[useLang] ?? "";
  const mine = (contest.my_submissions || []).filter((s) => s.problem_id === p.id);

  async function submit() {
    setBusy(true); setErr(""); setLast(null);
    try {
      const r = await api.submitContest(contest.id, { problem_id: p.id, language: useLang, code });
      setLast(r);
      onSubmitted();
    } catch (e) { setErr(e.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="mt-6">
      <div className="flex flex-wrap gap-1.5 mb-4">
        {problems.map((x, i) => {
          const best = Math.max(0, ...(contest.my_submissions || []).filter((s) => s.problem_id === x.id).map((s) => s.score));
          return (
            <button key={x.id} onClick={() => { setActive(x.id); setLast(null); setErr(""); }}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${x.id === p.id ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
              {String.fromCharCode(65 + i)}. {x.title}{best > 0 ? ` · ${Math.round(best)}` : ""}
            </button>
          );
        })}
      </div>
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="space-y-4">
          <Card className="p-6">
            <div className="flex items-center justify-between gap-3 mb-2">
              <h3 className="font-semibold text-ink-900 flex items-center gap-2"><Code2 size={17} className="text-brand-500" /> {p.title}</h3>
              <Badge tone="slate">{p.max_score} pts</Badge>
            </div>
            <p className="text-sm text-ink-900 whitespace-pre-wrap leading-relaxed">{p.statement}</p>
            {p.time_limit_sec && <p className="mt-3 text-xs text-slate-400">Time limit: {p.time_limit_sec}s per test</p>}
          </Card>
          {(p.sample_cases || []).length > 0 && (
            <Card className="p-6">
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">Sample cases</h4>
              <div className="space-y-3">
                {p.sample_cases.map((s, i) => (
                  <div key={i} className="grid grid-cols-2 gap-3 text-sm">
                    <pre className="rounded bg-slate-900 text-slate-100 p-2.5 overflow-x-auto text-xs">{s.input}</pre>
                    <pre className="rounded bg-slate-900 text-teal-200 p-2.5 overflow-x-auto text-xs">{s.expected}</pre>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
        <div className="space-y-4">
          <Card className="p-4">
            <div className="flex flex-wrap gap-1.5 mb-3">
              {langs.map((l) => (
                <button key={l} onClick={() => setLang(l)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize transition ${l === useLang ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
                  {l}
                </button>
              ))}
            </div>
            <textarea value={code} onChange={(e) => setDrafts((d) => ({ ...d, [key]: e.target.value }))}
              spellCheck={false} rows={16} readOnly={!canSubmit}
              className="w-full rounded-lg bg-slate-900 text-slate-100 font-mono text-sm p-4 outline-none focus:ring-2 focus:ring-brand-400 resize-y" />
            {canSubmit ? (
              <Button className="mt-3" onClick={submit} disabled={busy || !code.trim()}>
                {busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />} Submit
              </Button>
            ) : (
              <p className="mt-3 text-xs text-slate-400">
                {contest.phase === "ended" ? "The contest has ended. Practise this problem once it is released to the bank." : "Submissions are closed."}
              </p>
            )}
            {err && <p className="mt-3 text-sm text-rose-600">{err}</p>}
          </Card>
          {last && (
            <Card className="p-5 flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-ink-900 flex items-center gap-2">
                  {last.verdict === "accepted" && <Trophy size={17} className="text-amber-500" />}
                  {(VERDICT[last.verdict] || VERDICT.wrong).label}
                </p>
                <p className="text-sm text-slate-500">{last.cases_passed}/{last.total_cases} hidden tests · score {last.score}</p>
              </div>
              <Badge tone={(VERDICT[last.verdict] || VERDICT.wrong).tone}>{Math.round(last.score)}</Badge>
            </Card>
          )}
          {mine.length > 0 && (
            <Card className="p-5">
              <h4 className="font-semibold text-ink-900 mb-2">My submissions</h4>
              <ul className="divide-y divide-slate-100">
                {mine.map((s) => (
                  <li key={s.id} className="py-2 flex items-center justify-between gap-3 text-sm">
                    <span className="text-slate-500">{fmtWhen(s.submitted_at)} · <span className="capitalize">{s.language}</span></span>
                    <span className="flex items-center gap-2">
                      <span className="tabular-nums text-slate-500">{s.cases_passed}/{s.total_cases}</span>
                      <Badge tone={(VERDICT[s.verdict] || VERDICT.wrong).tone}>{Math.round(s.score)}</Badge>
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
