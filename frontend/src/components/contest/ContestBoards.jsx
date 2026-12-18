import { useEffect, useState } from "react";
import { Trophy, TrendingUp, TrendingDown, Loader2, RefreshCw, ShieldAlert } from "lucide-react";
import { Card, Badge, Button } from "../ui/primitives.jsx";
import { Loading, EmptyState } from "../ui/states.jsx";
import { api } from "../../lib/api.js";
import { PHASE, fmtWhen } from "../../lib/contests.js";

export function PhaseBadge({ phase }) {
  const p = PHASE[phase] || PHASE.ended;
  return <Badge tone={p.tone}>{p.label}</Badge>;
}

function Delta({ v }) {
  if (v === null || v === undefined) return <span className="text-slate-300">—</span>;
  if (v === 0) return <span className="text-slate-500 tabular-nums">0</span>;
  return v > 0
    ? <span className="inline-flex items-center gap-0.5 text-teal-600 tabular-nums"><TrendingUp size={13} />+{v}</span>
    : <span className="inline-flex items-center gap-0.5 text-rose-600 tabular-nums"><TrendingDown size={13} />{v}</span>;
}

// Live leaderboard: refreshes every 30 seconds while the contest is running.
export function Leaderboard({ contestId, problemIds = [], titles = {}, live = false }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    setBusy(true);
    try {
      setData(await api.contestLeaderboard(contestId));
      setErr("");
    } catch (e) {
      setErr(e.message);
    } finally { setBusy(false); }
  }

  useEffect(() => {
    load();
    if (!live) return undefined;
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contestId, live]);

  if (!data && !err) return <Loading label="Loading leaderboard…" />;
  const rows = data?.rows || [];
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-3 mb-3">
        <h3 className="font-semibold text-ink-900 flex items-center gap-2"><Trophy size={17} className="text-amber-500" /> Leaderboard</h3>
        <Button variant="ghost" size="sm" onClick={load} disabled={busy}>
          {busy ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Refresh
        </Button>
      </div>
      {err && <p className="text-sm text-rose-600 mb-2">{err}</p>}
      {rows.length === 0 ? (
        <p className="text-sm text-slate-500">No one has joined yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-slate-400 border-b border-slate-100">
                <th className="py-2 pr-3">#</th>
                <th className="py-2 pr-3">Name</th>
                {problemIds.map((pid, i) => (
                  <th key={pid} className="py-2 pr-3 text-center" title={titles[pid] || ""}>{String.fromCharCode(65 + i)}</th>
                ))}
                <th className="py-2 pr-3 text-right">Score</th>
                <th className="py-2 pr-3 text-right" title="Minutes to best score + 10 per earlier try">Penalty</th>
                <th className="py-2 pr-3 text-right">Rating</th>
                <th className="py-2 text-right">Change</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.user_id} className={`border-b border-slate-50 ${r.me ? "bg-brand-500/5 font-medium" : ""}`}>
                  <td className="py-2 pr-3 tabular-nums">{r.rank}</td>
                  <td className="py-2 pr-3 text-ink-900 whitespace-nowrap">{r.name}{r.me ? " (you)" : ""}</td>
                  {problemIds.map((pid) => {
                    const p = r.problems?.[pid];
                    return (
                      <td key={pid} className="py-2 pr-3 text-center tabular-nums">
                        {!p ? <span className="text-slate-300">·</span>
                          : p.disqualified ? <ShieldAlert size={14} className="inline text-rose-500" title="Disqualified for copying" />
                          : <span className={p.best > 0 ? "text-teal-700" : "text-rose-600"}>{Math.round(p.best)}<span className="text-slate-400 text-xs"> /{p.tries}</span></span>}
                      </td>
                    );
                  })}
                  <td className="py-2 pr-3 text-right tabular-nums font-semibold">{r.total}</td>
                  <td className="py-2 pr-3 text-right tabular-nums text-slate-500">{r.penalty}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{r.rating}</td>
                  <td className="py-2 text-right"><Delta v={r.rating_change} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

// Ratings: my rating and history, plus the college or all-colleges board.
export function RatingsView() {
  const [scope, setScope] = useState("college");
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    setData(null);
    api.contestRatings(scope).then(setData).catch((e) => setErr(e.message));
  }, [scope]);

  if (err) return <p className="text-sm text-rose-600">{err}</p>;
  if (!data) return <Loading />;
  const me = data.me || {};
  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <div className="space-y-4">
        <Card className="p-5">
          <p className="text-xs uppercase tracking-wide text-slate-400">My rating</p>
          <p className="font-display text-4xl font-bold text-ink-900 tabular-nums">{me.rating}</p>
          <p className="text-sm text-slate-500">Best {me.max_rating} · {me.contests} rated contest{me.contests === 1 ? "" : "s"}</p>
        </Card>
        <Card className="p-5">
          <h3 className="font-semibold text-ink-900 mb-2">History</h3>
          {(me.history || []).length === 0 ? (
            <p className="text-sm text-slate-500">Take part in a rated contest to get your first rating change.</p>
          ) : (
            <ul className="space-y-2">
              {[...me.history].reverse().map((h) => (
                <li key={h.contest_id} className="flex items-center justify-between gap-3 text-sm">
                  <div className="min-w-0">
                    <p className="text-ink-900 truncate">{h.title || "Contest"}</p>
                    <p className="text-xs text-slate-400">Rank {h.rank} · {fmtWhen(h.at)}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="tabular-nums">{h.new}</p>
                    <Delta v={h.new - h.old} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <Card className="p-5 lg:col-span-2">
        <div className="flex items-center justify-between gap-3 mb-3">
          <h3 className="font-semibold text-ink-900">Rankings</h3>
          <div className="flex gap-1.5">
            {[["college", "My college"], ["all", "All colleges"]].map(([k, l]) => (
              <button key={k} onClick={() => setScope(k)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${scope === k ? "bg-brand-500 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
                {l}
              </button>
            ))}
          </div>
        </div>
        {data.rows.length === 0 ? (
          <EmptyState title="No ratings yet" hint="Ratings appear after the first rated contest ends." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wide text-slate-400 border-b border-slate-100">
                  <th className="py-2 pr-3">#</th><th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3 text-right">Rating</th><th className="py-2 pr-3 text-right">Best</th>
                  <th className="py-2 text-right">Contests</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => (
                  <tr key={r.user_id} className={`border-b border-slate-50 ${r.me ? "bg-brand-500/5 font-medium" : ""}`}>
                    <td className="py-2 pr-3 tabular-nums">{r.rank}</td>
                    <td className="py-2 pr-3 text-ink-900">{r.name}{r.me ? " (you)" : ""}</td>
                    <td className="py-2 pr-3 text-right tabular-nums font-semibold">{r.rating}</td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-500">{r.max_rating}</td>
                    <td className="py-2 text-right tabular-nums text-slate-500">{r.contests}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
