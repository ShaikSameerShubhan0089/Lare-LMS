import { useRef, useState } from "react";
import {
  Calculator, Puzzle, BookType, Lock, CheckCircle2, XCircle, ArrowLeft, ArrowRight, Trophy, RotateCcw, Loader2,
} from "lucide-react";
import { Card, Badge, Button, StatTile } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

const SECTION_ICON = { quant: Calculator, logical: Puzzle, verbal: BookType };
const SECTION_LABEL = { quant: "Quantitative", logical: "Logical", verbal: "Verbal" };
const LEVEL_NAME = { 1: "Foundation", 2: "Placement", 3: "Advanced" };

export default function AptitudeLadder() {
  const { user } = useAuth();
  if (!user) return <Loading />;
  return (user.roles || []).includes("student") ? <StudentLadder /> : <StaffSummary />;
}

function LevelPips({ cleared }) {
  return (
    <span className="flex gap-1" aria-label={`${cleared} of 3 levels cleared`}>
      {[1, 2, 3].map((l) => (
        <span key={l} className={`h-2 w-6 rounded-full ${l <= cleared ? "bg-teal-500" : "bg-slate-200 dark:bg-white/10"}`} />
      ))}
    </span>
  );
}

function StudentLadder() {
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.aptitudeLadder(), [tick]);
  const [section, setSection] = useState("quant");
  const [topic, setTopic] = useState(null);

  if (loaded.loading) return <Loading />;
  if (loaded.error) {
    return (
      <div>
        <PageHeader title="Aptitude Ladder" />
        <p className="text-sm text-rose-600">{loaded.error.message}</p>
      </div>
    );
  }
  const L = loaded.data;
  if (topic) {
    return <TopicRun topic={topic} passPct={L.pass_pct} size={L.drill_size}
      onBack={() => { setTopic(null); setTick((t) => t + 1); }} />;
  }
  const sec = L.sections.find((x) => x.key === section) || L.sections[0];

  return (
    <div>
      <PageHeader title="Aptitude Ladder"
        subtitle={`Climb each topic through three levels. Score ${L.pass_pct}% or more in a ${L.drill_size}-question drill to unlock the next level.`} />
      <div className="grid sm:grid-cols-4 gap-4 mb-6">
        <StatTile icon={Trophy} label="Placement readiness" value={`${L.readiness_pct}%`} tone="amber"
          sub={`${L.levels_cleared} of ${L.levels_total} levels`} />
        {L.sections.map((x) => {
          const Icon = SECTION_ICON[x.key];
          return <StatTile key={x.key} icon={Icon} label={x.label} value={`${x.levels_cleared}/${x.levels_total}`} tone="brand" />;
        })}
      </div>
      <div className="flex gap-2 mb-4 flex-wrap">
        {L.sections.map((x) => (
          <Button key={x.key} size="sm" variant={x.key === sec.key ? "primary" : "secondary"} onClick={() => setSection(x.key)}>
            {SECTION_LABEL[x.key] || x.label}
          </Button>
        ))}
      </div>
      <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
        {sec.topics.map((t) => (
          <button key={t.key} onClick={() => setTopic(t)} className="text-left">
            <Card className="p-4 h-full hover:border-brand-300 hover:shadow-lift transition">
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-semibold text-ink-900 break-words min-w-0">{t.name}</h3>
                {t.cleared === 3 && <Badge tone="teal">Cleared</Badge>}
              </div>
              <div className="mt-3 flex items-center justify-between gap-3">
                <LevelPips cleared={t.cleared} />
                <span className="text-xs text-slate-500">
                  {t.cleared === 3 ? "All levels" : `Next: ${LEVEL_NAME[t.unlocked_level]}`}
                </span>
              </div>
            </Card>
          </button>
        ))}
      </div>
    </div>
  );
}

function TopicRun({ topic, passPct, size, onBack }) {
  const [phase, setPhase] = useState("pick"); // pick | play | done
  const [drill, setDrill] = useState(null);
  const [chosen, setChosen] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [result, setResult] = useState(null);
  const [unlocked, setUnlocked] = useState(topic.unlocked_level);
  const [bestBy, setBestBy] = useState(topic.best || {});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const startedAt = useRef(0);

  async function start(level) {
    setBusy(true); setErr("");
    try {
      const res = await api.aptitudeStart(topic.key, level);
      if (!res.item) { setErr(res.message || "No questions available for this topic yet."); return; }
      setDrill(res); setChosen(null); setFeedback(null); setResult(null);
      setPhase("play");
      startedAt.current = Date.now();
    } catch (e) {
      setErr(e.message || "Couldn't start the drill.");
    } finally {
      setBusy(false);
    }
  }

  async function answer(optId) {
    if (chosen || busy) return;
    setChosen(optId);
    setBusy(true);
    try {
      const res = await api.aptitudeAnswer(drill.drill_id, drill.item.id, optId, Date.now() - startedAt.current);
      setFeedback({ correct: res.correct, correct_option: res.correct_option, explain: res.explain });
      setDrill((d) => ({ ...d, progress: res.progress, _next: res.next_item, _done: res.done, _summary: res.summary, _ladder: res.ladder }));
    } catch (e) {
      setErr(e.message || "Couldn't record that answer.");
    } finally {
      setBusy(false);
    }
  }

  function next() {
    if (drill._done) {
      setResult({ ...(drill._summary || {}), ladder: drill._ladder });
      const lad = drill._ladder;
      if (lad?.unlocked_level) setUnlocked(lad.unlocked_level);
      if (lad) setBestBy((b) => ({ ...b, [lad.level]: Math.max(b[lad.level] ?? 0, lad.accuracy) }));
      setPhase("done");
      return;
    }
    setDrill((d) => ({ ...d, item: d._next }));
    setChosen(null); setFeedback(null);
    startedAt.current = Date.now();
  }

  return (
    <div className="max-w-2xl">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All topics</Button>
      <h1 className="mt-3 font-display text-2xl font-semibold text-ink-900">{topic.name}</h1>
      {err && <Card className="p-4 my-4 text-sm text-amber-700">{err}</Card>}

      {phase === "pick" && (
        <div className="mt-4 space-y-3">
          {[1, 2, 3].map((lv) => {
            const open = lv <= unlocked;
            const best = bestBy[String(lv)];
            const cleared = lv < unlocked;
            return (
              <Card key={lv} className={`p-4 flex items-center gap-4 ${open ? "" : "opacity-60"}`}>
                <span className={`grid place-items-center h-10 w-10 rounded-xl shrink-0 ${cleared ? "bg-teal-500/15 text-teal-600" : "bg-brand-500/10 text-brand-600"}`}>
                  {cleared ? <CheckCircle2 size={20} /> : open ? <span className="font-semibold">{lv}</span> : <Lock size={18} />}
                </span>
                <div className="flex-1 min-w-0">
                  <p className="font-semibold text-ink-900">Level {lv} · {LEVEL_NAME[lv]}</p>
                  <p className="text-sm text-slate-500">
                    {open ? (best != null ? `Best ${best}%` : `${size} questions, pass at ${passPct}%`) : `Clear level ${lv - 1} to unlock`}
                  </p>
                </div>
                <Button size="sm" variant={cleared ? "secondary" : "primary"} disabled={!open || busy} onClick={() => start(lv)}>
                  {busy ? <Loader2 size={14} className="animate-spin" /> : cleared ? "Practise" : "Start"}
                </Button>
              </Card>
            );
          })}
        </div>
      )}

      {phase === "play" && drill?.item && (
        <div className="mt-4">
          <div className="flex items-center justify-between mb-3">
            <Badge tone="brand">Level {drill.ladder_level} · {LEVEL_NAME[drill.ladder_level]}</Badge>
            <span className="text-sm text-slate-500 tabular-nums">{drill.progress.answered} / {drill.progress.target}</span>
          </div>
          <div className="h-2 rounded-full bg-slate-200 overflow-hidden mb-5">
            <div className="h-full bg-brand-500 rounded-full transition-all" style={{ width: `${(drill.progress.answered / drill.progress.target) * 100}%` }} />
          </div>
          <Card className="p-6">
            <p className="font-display text-lg font-semibold text-ink-900 mb-5 whitespace-pre-wrap break-words">{drill.item.prompt}</p>
            <div className="space-y-2.5">
              {(drill.item.options || []).map((o) => {
                const isChosen = chosen === o.id;
                const isCorrect = feedback && o.id === feedback.correct_option;
                const isWrongPick = feedback && isChosen && !feedback.correct;
                return (
                  <button key={o.id} disabled={!!chosen} onClick={() => answer(o.id)}
                    className={`w-full text-left rounded-lg border p-3.5 flex items-center gap-3 transition ${
                      isCorrect ? "border-teal-300 bg-teal-500/10"
                      : isWrongPick ? "border-rose-300 bg-rose-500/10"
                      : isChosen ? "border-brand-300 bg-brand-500/5"
                      : "border-slate-200 hover:border-brand-300"}`}>
                    <span className="grid place-items-center h-6 w-6 rounded-full border border-slate-300 text-xs font-semibold text-slate-500 shrink-0 uppercase">{o.id}</span>
                    <span className="text-sm text-ink-900 flex-1 break-words">{o.text}</span>
                    {isCorrect && <CheckCircle2 size={18} className="text-teal-500" />}
                    {isWrongPick && <XCircle size={18} className="text-rose-500" />}
                  </button>
                );
              })}
            </div>
            {feedback && (
              <div className="mt-5 flex items-center justify-between gap-3 flex-wrap">
                <p className={`text-sm ${feedback.correct ? "text-teal-600" : "text-rose-600"}`}>
                  {feedback.correct ? "Correct." : "Not quite."} {feedback.explain}
                </p>
                <Button size="sm" onClick={next}>{drill._done ? "See result" : "Next"} <ArrowRight size={14} /></Button>
              </div>
            )}
          </Card>
        </div>
      )}

      {phase === "done" && result && (
        <Card className="p-6 mt-4 text-center">
          {result.ladder?.passed
            ? <Trophy size={36} className="mx-auto text-amber-500" />
            : <RotateCcw size={36} className="mx-auto text-slate-400" />}
          <p className="mt-3 font-display text-3xl font-semibold text-ink-900">{result.accuracy}%</p>
          <p className="text-sm text-slate-500">{result.correct} of {result.answered} correct</p>
          <p className="mt-3 text-sm text-ink-900">
            {result.ladder?.passed
              ? result.ladder.unlocked_level > 3 ? "Topic cleared at every level." : `Level ${result.ladder.level} cleared. ${LEVEL_NAME[result.ladder.unlocked_level]} is now open.`
              : !result.ladder?.full_drill ? "The drill ended early because there were not enough questions. Try again later."
              : `You need ${passPct}% to clear this level. Try again.`}
          </p>
          <div className="mt-5 flex justify-center gap-2 flex-wrap">
            <Button variant="secondary" onClick={() => setPhase("pick")}>Choose level</Button>
            <Button onClick={onBack}>All topics</Button>
          </div>
        </Card>
      )}
    </div>
  );
}

function StaffSummary() {
  const loaded = useAsync(() => api.aptitudeSummary(), []);
  if (loaded.loading) return <Loading />;
  const d = loaded.data || { students: 0, topics: [] };
  return (
    <div>
      <PageHeader title="Aptitude Ladder" subtitle="How far your students have climbed in each aptitude topic" />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      <p className="mb-4 text-sm text-slate-500">{d.students} student{d.students === 1 ? "" : "s"} practising</p>
      {d.topics.length === 0 ? (
        <EmptyState title="No practice yet" hint="Topics appear here once students start the ladder." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-slate-500">
              <tr className="border-b border-slate-100">
                <th className="px-4 py-3 font-medium">Topic</th>
                <th className="px-4 py-3 font-medium">Section</th>
                <th className="px-4 py-3 font-medium text-right">Started</th>
                <th className="px-4 py-3 font-medium text-right">Foundation</th>
                <th className="px-4 py-3 font-medium text-right">Placement</th>
                <th className="px-4 py-3 font-medium text-right">Advanced</th>
                <th className="px-4 py-3 font-medium text-right">Avg best L1</th>
              </tr>
            </thead>
            <tbody>
              {d.topics.map((t) => (
                <tr key={t.key} className="border-b border-slate-50 last:border-0">
                  <td className="px-4 py-2.5 text-ink-900">{t.name}</td>
                  <td className="px-4 py-2.5 text-slate-500">{SECTION_LABEL[t.section]}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{t.started}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{t.cleared_l1}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{t.cleared_l2}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{t.cleared_l3}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{t.avg_best_l1 != null ? `${t.avg_best_l1}%` : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
