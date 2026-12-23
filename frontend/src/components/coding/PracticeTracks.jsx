// Coding practice extras: topic sheets and company sets, external profile
// ratings, and complexity feedback on a submission.
import { useState } from "react";
import { ArrowLeft, Building2, CheckCircle2, Circle, ExternalLink, Gauge, ListChecks, Plus, RefreshCw } from "lucide-react";
import { Badge, Button, Card, Field, Input } from "../ui/primitives.jsx";
import { Loading } from "../ui/states.jsx";
import { api } from "../../lib/api.js";
import { ErrorBox, Note, Select, TextArea, useAction, useLoad } from "../../pages/wem/kit.jsx";

const DIFF = { easy: "teal", medium: "amber", hard: "rose" };
const KIND = { topic: "Topic sheet", company: "Company set", auto: "All problems" };

function Progress({ solved, total }) {
  const pct = total ? Math.round((100 * solved) / total) : 0;
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-teal-500" style={{ width: `${pct}%` }} /></div>
      <span className="w-16 text-right text-xs tabular-nums text-slate-500">{solved}/{total}</span>
    </div>
  );
}

function SheetEditor({ bank, sheet, onDone, onCancel }) {
  const [f, setF] = useState({
    kind: sheet?.kind || "topic", title: sheet?.title || "", company: sheet?.company || "",
    description: sheet?.description || "", problem_ids: sheet?.items?.map((i) => i.id) || [], all_colleges: false,
  });
  const a = useAction();
  const toggle = (id) => setF({ ...f, problem_ids: f.problem_ids.includes(id) ? f.problem_ids.filter((x) => x !== id) : [...f.problem_ids, id] });
  const save = () => a.run(() => (sheet
    ? api.practiceX(`/sheets/${sheet.id}`, { method: "PATCH", body: { title: f.title, company: f.company, description: f.description, problem_ids: f.problem_ids } })
    : api.practiceX("/sheets", { method: "POST", body: f })), { onDone });
  return (
    <Card className="p-5 space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Type">
          <Select value={f.kind} disabled={!!sheet} onChange={(e) => setF({ ...f, kind: e.target.value })}>
            <option value="topic">Topic sheet</option><option value="company">Company set</option>
          </Select>
        </Field>
        <Field label="Title"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        {f.kind === "company" && <Field label="Company"><Input value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} /></Field>}
      </div>
      <Field label="Description"><TextArea rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
      <div>
        <div className="mb-1 text-sm font-medium">Problems, in order ({f.problem_ids.length})</div>
        <div className="max-h-64 space-y-1 overflow-y-auto rounded-xl border border-slate-200 p-2">
          {bank.map((p) => (
            <label key={p.id} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={f.problem_ids.includes(p.id)} onChange={() => toggle(p.id)} />
              <span className="flex-1">{p.title}</span>
              <span className="text-xs text-slate-500">{p.skill}</span>
              <Badge tone={DIFF[p.difficulty] || "slate"}>{p.difficulty}</Badge>
              {f.problem_ids.includes(p.id) && <span className="w-6 text-right text-xs text-slate-400">#{f.problem_ids.indexOf(p.id) + 1}</span>}
            </label>
          ))}
        </div>
      </div>
      <Note msg={a.msg} />
      <div className="flex gap-2">
        <Button size="sm" disabled={a.busy || f.title.trim().length < 2} onClick={save}>Save</Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </Card>
  );
}

export function SheetsPanel({ bank, onOpen }) {
  const list = useLoad(() => api.practiceX("/sheets"), []);
  const [open, setOpen] = useState(null);
  const [editing, setEditing] = useState(null); // "new" | sheet
  const detail = useLoad(() => (open ? api.practiceX(`/sheets/${open}`) : Promise.resolve(null)), [open]);
  const a = useAction();
  const byId = Object.fromEntries(bank.map((p) => [p.id, p]));

  if (editing) {
    return <SheetEditor bank={bank} sheet={editing === "new" ? null : editing}
      onCancel={() => setEditing(null)} onDone={() => { setEditing(null); list.reload(); detail.reload(); }} />;
  }
  if (open) {
    if (detail.loading || !detail.data) return detail.err ? <ErrorBox err={detail.err} /> : <Loading />;
    const d = detail.data;
    return (
      <div className="space-y-3">
        <Button size="sm" variant="ghost" onClick={() => { setOpen(null); list.reload(); }}><ArrowLeft size={14} /> All sheets</Button>
        <Card className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="font-display text-lg font-semibold text-ink-900">{d.title}</h2>
              <p className="text-sm text-slate-500">{KIND[d.kind]}{d.company ? ` · ${d.company}` : ""}{d.description ? ` · ${d.description}` : ""}</p>
            </div>
            {d.can_edit && (
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" onClick={() => setEditing(d)}>Edit</Button>
                <Button size="sm" variant="ghost" onClick={() => { if (window.confirm("Delete this sheet?")) a.run(() => api.practiceX(`/sheets/${d.id}`, { method: "DELETE" }), { onDone: () => { setOpen(null); list.reload(); } }); }}>Delete</Button>
              </div>
            )}
          </div>
          <div className="mt-3"><Progress solved={d.solved} total={d.problems} /></div>
          <Note msg={a.msg} />
        </Card>
        {d.items.map((p, i) => (
          <button key={p.id} type="button" onClick={() => byId[p.id] && onOpen(byId[p.id])}
            className="flex w-full items-center gap-3 rounded-xl border border-slate-200 bg-surface px-4 py-3 text-left hover:border-brand-300">
            <span className="w-6 text-xs text-slate-400">{i + 1}</span>
            {p.solved ? <CheckCircle2 size={18} className="text-teal-600" aria-label="Solved" /> : <Circle size={18} className="text-slate-300" aria-label="Not solved" />}
            <span className="flex-1 font-medium text-ink-900">{p.title}</span>
            <span className="text-xs text-slate-500">{p.skill}</span>
            <Badge tone={DIFF[p.difficulty] || "slate"}>{p.difficulty}</Badge>
          </button>
        ))}
        {!d.items.length && <Card className="p-6 text-slate-500">This sheet has no problems yet.</Card>}
      </div>
    );
  }
  if (list.loading) return <Loading />;
  if (list.err) return <ErrorBox err={list.err} />;
  const groups = [["company", "Company sets", Building2], ["topic", "Topic sheets", ListChecks], ["auto", "By skill", Gauge]];
  return (
    <div className="space-y-6">
      {list.data.can_create && <Button size="sm" onClick={() => setEditing("new")}><Plus size={14} /> New sheet</Button>}
      {groups.map(([k, label, Icon]) => {
        const rows = list.data.sheets.filter((x) => x.kind === k);
        if (!rows.length) return null;
        return (
          <div key={k}>
            <h3 className="mb-2 flex items-center gap-2 font-display font-semibold text-ink-900"><Icon size={16} /> {label}</h3>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {rows.map((x) => (
                <button key={x.id} type="button" onClick={() => setOpen(x.id)} className="rounded-xl border border-slate-200 bg-surface p-4 text-left hover:border-brand-300">
                  <div className="font-medium text-ink-900">{x.title}</div>
                  <div className="mb-2 text-xs text-slate-500">{x.company || (x.description || "").slice(0, 80)}</div>
                  <Progress solved={x.solved} total={x.problems} />
                </button>
              ))}
            </div>
          </div>
        );
      })}
      {!list.data.sheets.length && <Card className="p-6 text-slate-500">No sheets yet. Sheets appear once practice problems are published.</Card>}
    </div>
  );
}

const PLATFORM_LABEL = { codeforces: "Codeforces", codechef: "CodeChef", leetcode: "LeetCode" };

export function ProfilesPanel() {
  const p = useLoad(() => api.practiceX("/profiles"), []);
  const [h, setH] = useState(null);
  const a = useAction();
  if (p.loading) return <Loading />;
  if (p.err) return <ErrorBox err={p.err} />;
  const by = Object.fromEntries(p.data.map((x) => [x.platform, x]));
  const handles = h ?? Object.fromEntries(Object.keys(PLATFORM_LABEL).map((k) => [k, by[k]?.handle || ""]));
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        {Object.entries(PLATFORM_LABEL).map(([k, label]) => {
          const x = by[k];
          return (
            <Card key={k} className="p-4">
              <div className="flex items-center justify-between">
                <span className="font-medium text-ink-900">{label}</span>
                {x && <a href={x.url} target="_blank" rel="noreferrer noopener" className="text-brand-600" aria-label={`Open ${label} profile`}><ExternalLink size={14} /></a>}
              </div>
              {x ? (
                <div className="mt-2 text-sm">
                  <div className="font-display text-2xl font-semibold">{x.rating ?? "—"}</div>
                  <div className="text-xs text-slate-500">
                    {[x.rank, x.max_rating ? `max ${x.max_rating}` : null, x.solved !== null ? `${x.solved} solved` : null].filter(Boolean).join(" · ") || "No rating yet"}
                  </div>
                  {x.error && <div className="mt-1 text-xs text-amber-700">{x.error}</div>}
                </div>
              ) : <p className="mt-2 text-sm text-slate-500">Not linked</p>}
            </Card>
          );
        })}
      </div>
      <Card className="p-5 space-y-3">
        <p className="text-sm text-slate-600">Link your public handles. Ratings are read from each site and shown on your profile and resume. Only the handle is sent to the site.</p>
        <div className="grid gap-3 sm:grid-cols-3">
          {Object.entries(PLATFORM_LABEL).map(([k, label]) => (
            <Field key={k} label={`${label} handle`}><Input value={handles[k]} onChange={(e) => setH({ ...handles, [k]: e.target.value })} placeholder="handle" /></Field>
          ))}
        </div>
        <Note msg={a.msg} />
        <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={a.busy} onClick={() => a.run(() => api.practiceX("/profiles", { method: "PUT", body: handles }), { onDone: () => { setH(null); p.reload(); }, ok: "Saved" })}>Save handles</Button>
          {p.data.length > 0 && <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => a.run(() => api.practiceX("/profiles/refresh", { method: "POST" }), { onDone: p.reload, ok: "Ratings updated" })}><RefreshCw size={14} /> Refresh ratings</Button>}
        </div>
      </Card>
    </div>
  );
}

export function ComplexityPanel({ sid }) {
  const [d, setD] = useState(null);
  const a = useAction();
  const tone = { matches: "teal", faster: "teal", slower: "amber", unknown: "slate" };
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-display font-semibold text-ink-900"><Gauge size={16} /> Time complexity</h3>
        {!d && <Button size="sm" variant="secondary" disabled={a.busy} onClick={() => a.run(() => api.practiceX(`/${sid}/complexity`), { onDone: setD })}>Check my solution</Button>}
      </div>
      <Note msg={a.msg} />
      {d && (
        <div className="mt-3 space-y-2 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-lg font-semibold">{d.estimate || "?"}</span>
            {d.expected && <Badge tone={tone[d.verdict]}>{d.verdict === "matches" ? "matches the editorial" : d.verdict === "slower" ? `editorial: ${d.expected}` : `editorial: ${d.expected}`}</Badge>}
          </div>
          {d.reasons.length > 0 && <ul className="list-disc pl-5 text-slate-600">{d.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          {d.tip && <p className="rounded-xl bg-amber-500/10 px-3 py-2 text-amber-800">{d.tip}</p>}
          <p className="text-xs text-slate-400">{d.note}</p>
        </div>
      )}
    </Card>
  );
}
