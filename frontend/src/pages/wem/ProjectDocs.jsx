// Project report documents: abstract, SRS, design, test plan, user manual and
// final report. Students write section by section with guidance points; the
// guide comments on sections (quoting the words), approves or asks for
// changes; any version exports to Word or PDF with title, certificate and
// contents pages.
import { useState } from "react";
import {
  ArrowLeft, Check, CheckCircle2, Download, FileText, History, Lightbulb, MessageSquare, Send, ShieldCheck, Sparkles, Undo2,
} from "lucide-react";
import { wem } from "../../lib/api.js";
import CheckResult from "../../components/CheckResult.jsx";
import { Badge, Button, Card, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, Note, Section, Select, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

const STATUS = {
  not_started: ["Not started", "slate"],
  draft: ["Draft", "amber"],
  submitted: ["With the guide", "brand"],
  changes_requested: ["Changes requested", "rose"],
  approved: ["Approved", "teal"],
};

function StatusBadge({ s }) {
  const [label, tone] = STATUS[s] || STATUS.draft;
  return <Badge tone={tone}>{label}</Badge>;
}

const words = (t) => (t || "").trim().split(/\s+/).filter(Boolean).length;

export default function ProjectDocs({ teamId, eventId }) {
  const [open, setOpen] = useState(null);
  const cat = useLoad(() => wem.get(`/teams/${teamId}/reports`), [teamId]);
  if (open) return <DocEditor teamId={teamId} eventId={eventId} kind={open} onBack={() => { setOpen(null); cat.reload(true); }} />;
  if (cat.loading && !cat.data) return <Loading />;
  if (cat.err) return <ErrorBox err={cat.err} />;
  return (
    <div>
      <p className="mb-4 text-sm text-slate-600 max-w-3xl">
        Write each document section by section. Open a section's guidance for what to cover, then write it in your own
        words. Submit when every section is done: your guide reviews it, comments, and approves or asks for changes.
      </p>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cat.data.documents.map((d) => (
          <Card key={d.kind} className="p-5 cursor-pointer hover:shadow-md transition" onClick={() => setOpen(d.kind)}>
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="font-semibold text-ink-900 flex items-center gap-2"><FileText size={16} className="text-brand-500 shrink-0" /> {d.name}</h3>
                <p className="text-xs text-slate-500 mt-0.5">{d.doc_title}</p>
              </div>
              <StatusBadge s={d.status} />
            </div>
            <p className="mt-2 text-sm text-slate-600 line-clamp-2">{d.about}</p>
            <div className="mt-3 h-1.5 rounded-full bg-slate-100 overflow-hidden">
              <div className="h-full rounded-full bg-teal-500" style={{ width: `${d.required ? Math.round((100 * d.filled) / d.required) : 0}%` }} />
            </div>
            <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
              <span>{d.filled}/{d.required} sections</span>
              <span>{d.words} words</span>
              {d.version_no > 0 && <span>v{d.version_no}</span>}
              {d.open_comments > 0 && <span className="text-rose-600 font-medium">{d.open_comments} open comment{d.open_comments === 1 ? "" : "s"}</span>}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

function DocEditor({ teamId, eventId, kind, onBack }) {
  const doc = useLoad(() => wem.get(`/teams/${teamId}/reports/${kind}`), [teamId, kind]);
  const [draft, setDraft] = useState({}); // key -> body edited and not saved
  const [title, setTitle] = useState(null);
  const [view, setView] = useState(null); // version number being viewed
  const { busy, msg, setMsg, run } = useAction();
  const [check, setCheck] = useState(null);

  if (doc.loading && !doc.data) return <Loading />;
  if (doc.err) return <ErrorBox err={doc.err} />;
  const d = doc.data;
  const dirty = Object.keys(draft).length > 0 || (title !== null && title !== d.title);
  const base = `/teams/${teamId}/reports/${kind}`;

  async function save() {
    const r = await run(() => wem.put(base, {
      title: title ?? d.title, sections: Object.entries(draft).map(([key, body]) => ({ key, body })),
    }), { ok: "Saved." });
    if (r) { setDraft({}); setTitle(null); doc.setData(r); }
    return r;
  }
  async function submit() {
    if (dirty && !(await save())) return;
    if (!window.confirm("Submit this version to your guide? You can't edit it until they review it.")) return;
    const r = await run(() => wem.post(`${base}/submit`), { ok: "Submitted to your guide." });
    if (r) doc.setData(r);
  }
  const exportAs = (fmt, n) => run(() => wem.download(`${base}/export?format=${fmt}${n ? `&version=${n}` : ""}`,
    `${d.name.replace(/\s+/g, "-")}${n ? `-v${n}` : ""}.${fmt}`));

  return (
    <div>
      <Button variant="ghost" size="sm" onClick={() => { if (!dirty || window.confirm("Leave without saving?")) onBack(); }}><ArrowLeft size={16} /> All documents</Button>
      <Card className="p-5 mt-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs uppercase tracking-wide text-slate-400">{d.doc_title}{d.version_no ? ` · version ${d.version_no}` : ""}</p>
            {d.can_write ? (
              <Input className="mt-1 font-semibold" value={title ?? d.title} onChange={(e) => setTitle(e.target.value)} placeholder="Project title" aria-label="Document title" maxLength={255} />
            ) : <h2 className="mt-1 font-display text-xl font-bold text-ink-900">{d.title || "Untitled"}</h2>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge s={d.status} />
            <Button size="sm" variant="secondary" disabled={busy || d.status === "not_started"} onClick={() => exportAs("docx")}><Download size={14} /> Word</Button>
            <Button size="sm" variant="secondary" disabled={busy || d.status === "not_started"} onClick={() => exportAs("pdf")}><Download size={14} /> PDF</Button>
            {eventId && (
              <Button size="sm" variant="secondary" disabled={busy || d.status === "not_started"}
                onClick={async () => { const r = await run(() => wem.get(`/events/${eventId}/teams/${teamId}/reports/${kind}/check`)); if (r) setCheck(r); }}>
                <ShieldCheck size={14} /> Originality check
              </Button>
            )}
          </div>
        </div>
        {d.guide_note && (d.status === "changes_requested" || d.status === "approved") && (
          <div className={`mt-4 rounded-xl px-4 py-3 text-sm ${d.status === "approved" ? "bg-teal-500/10 text-teal-800" : "bg-rose-500/10 text-rose-800"}`}>
            <b>Guide:</b> {d.guide_note}
          </div>
        )}
        {d.status === "submitted" && !d.can_review && <p className="mt-3 text-sm text-slate-500">Submitted {fmtDate(d.submitted_at)}. Your guide will review it.</p>}
        <Note msg={msg} />
        {check && <CheckResult r={check} onClose={() => setCheck(null)} />}
        {d.can_write && (
          <div className="mt-3 flex flex-wrap gap-2">
            <Button disabled={busy || !dirty} onClick={save}>{dirty ? "Save changes" : "Saved"}</Button>
            {d.can_submit && <Button variant="secondary" disabled={busy} onClick={submit}><Send size={15} /> Submit for review</Button>}
          </div>
        )}
        {d.can_review && <ReviewBar base={base} hasOpen={d.comments.some((x) => !x.resolved)} onDone={(r) => doc.setData(r)} />}
      </Card>

      {d.versions.length > 0 && (
        <Card className="p-4 mt-4 flex flex-wrap items-center gap-2 text-sm">
          <History size={15} className="text-slate-400" />
          <span className="text-slate-500">Versions:</span>
          {d.versions.map((v) => (
            <button key={v.version_no} onClick={() => setView(view === v.version_no ? null : v.version_no)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium ${view === v.version_no ? "bg-navy-800 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>
              v{v.version_no} · {fmtDate(v.at, false)}
            </button>
          ))}
          {view && <Button size="sm" variant="ghost" onClick={() => exportAs("pdf", view)}><Download size={13} /> v{view} PDF</Button>}
        </Card>
      )}
      {view && <VersionView base={base} n={view} current={d.sections} onClose={() => setView(null)} />}

      <div className="mt-4 space-y-4">
        {d.sections.map((sec, i) => (
          <SectionEditor key={sec.key} i={i + 1} sec={sec} d={d} base={base}
            value={draft[sec.key] ?? sec.body}
            onChange={(v) => { setMsg(null); setDraft((x) => ({ ...x, [sec.key]: v })); }}
            onComment={() => doc.reload(true)} />
        ))}
      </div>
      {d.can_write && dirty && (
        <div className="sticky bottom-3 mt-4 flex justify-end">
          <Button disabled={busy} onClick={save} className="shadow-lg">Save changes</Button>
        </div>
      )}
    </div>
  );
}

function ReviewBar({ base, hasOpen, onDone }) {
  const [note, setNote] = useState("");
  const { busy, msg, run } = useAction();
  const decide = (decision) => run(() => wem.post(`${base}/review`, { decision, note: note || null }), { onDone });
  return (
    <div className="mt-4 rounded-xl bg-slate-50 p-4 ring-1 ring-inset ring-slate-200">
      <p className="text-sm font-semibold text-ink-900">Review this version</p>
      <p className="text-xs text-slate-500 mb-2">Comment on sections below (select words first to quote them), then decide.</p>
      <TextArea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Overall note to the team (needed when asking for changes without comments)" className="text-sm" />
      <Note msg={msg} />
      <div className="mt-2 flex flex-wrap gap-2">
        <Button disabled={busy} onClick={() => decide("approved")}><CheckCircle2 size={15} /> Approve</Button>
        <Button variant="secondary" disabled={busy || (!note.trim() && !hasOpen)} onClick={() => decide("changes_requested")}><Undo2 size={15} /> Ask for changes</Button>
      </div>
    </div>
  );
}

function SectionEditor({ i, sec, d, base, value, onChange, onComment }) {
  const [showGuide, setShowGuide] = useState(false);
  const [guide, setGuide] = useState(null);
  const [cBox, setCBox] = useState(null); // {quote}
  const [cText, setCText] = useState("");
  const g = useAction();
  const c = useAction();
  const comments = d.comments.filter((x) => x.section_key === sec.key);
  const open = comments.filter((x) => !x.resolved).length;

  // The words selected in this section, kept so a comment can quote them.
  const [sel, setSel] = useState("");
  const captureArea = (e) => setSel(e.currentTarget.value.slice(e.currentTarget.selectionStart, e.currentTarget.selectionEnd));
  const captureText = (e) => {
    const s = window.getSelection();
    setSel(s && e.currentTarget.contains(s.anchorNode) ? s.toString() : "");
  };

  async function addComment() {
    const r = await c.run(() => wem.post(`${base}/comments`, { section_key: sec.key, quote: cBox?.quote || null, body: cText.trim() }));
    if (r) { setCBox(null); setCText(""); onComment(); }
  }

  return (
    <Card className="p-5">
      <Section title={`${i}. ${sec.title}${sec.optional ? " (optional)" : ""}`}
        right={
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400 tabular-nums">{words(value)} words</span>
            <Button size="sm" variant="ghost" onClick={() => setShowGuide((x) => !x)}><Lightbulb size={14} /> Guidance</Button>
          </div>
        }>
        <p className="text-sm text-slate-500 -mt-1 mb-3">{sec.guide}</p>
        {showGuide && (
          <div className="mb-3 rounded-xl bg-amber-500/5 ring-1 ring-inset ring-amber-200 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-amber-700 mb-1.5">
              {guide?.ai ? "Points for your project" : "Cover these points"} — write them in your own words
            </p>
            <ul className="list-disc pl-5 space-y-1 text-sm text-ink-900">
              {(guide?.points || sec.points).map((p, k) => <li key={k}>{p}</li>)}
            </ul>
            {!guide && (
              <Button size="sm" variant="ghost" className="mt-2" disabled={g.busy}
                onClick={async () => { const r = await g.run(() => wem.post(`${base}/guide`, { section_key: sec.key })); if (r) setGuide(r); }}>
                <Sparkles size={14} /> Tailor to our project
              </Button>
            )}
            {guide && !guide.ai && <p className="mt-2 text-xs text-slate-500">Add your project's problem and features on the Project tab for points tailored to it.</p>}
            <Note msg={g.msg} />
          </div>
        )}
        {d.can_write ? (
          <TextArea value={value} onChange={(e) => onChange(e.target.value)} rows={8}
            placeholder={"Write here. Use a blank line between paragraphs, '## ' for a sub-heading and '- ' for bullet points."}
            className="text-sm leading-relaxed min-h-[180px]" aria-label={`${sec.title} text`}
            onMouseUp={captureArea} onKeyUp={captureArea} onSelect={captureArea} />
        ) : (
          <div onMouseUp={captureText} onKeyUp={captureText} className="rounded-xl bg-slate-50 p-4 text-sm text-ink-900 whitespace-pre-wrap leading-relaxed min-h-[60px]">
            {value || <span className="text-slate-400">Not written yet.</span>}
          </div>
        )}

        {(comments.length > 0 || d.can_comment) && (
          <div className="mt-3 space-y-2">
            {comments.map((x) => <CommentRow key={x.id} x={x} base={base} canResolve={d.can_comment} onChanged={onComment} />)}
            {d.can_comment && d.status !== "not_started" && !cBox && (
              <Button size="sm" variant="ghost" onClick={() => setCBox({ quote: sel.trim().slice(0, 500) })}>
                <MessageSquare size={14} /> Comment{open ? ` (${open} open)` : ""}
              </Button>
            )}
            {cBox && (
              <div className="rounded-xl ring-1 ring-inset ring-slate-200 p-3 space-y-2">
                {cBox.quote && <p className="text-xs text-slate-500 border-l-2 border-amber-400 pl-2 italic">“{cBox.quote}”</p>}
                <TextArea value={cText} onChange={(e) => setCText(e.target.value)} placeholder="Your comment" className="text-sm min-h-[60px]" autoFocus />
                <Note msg={c.msg} />
                <div className="flex gap-2">
                  <Button size="sm" disabled={c.busy || !cText.trim()} onClick={addComment}>Add comment</Button>
                  <Button size="sm" variant="ghost" onClick={() => { setCBox(null); setCText(""); }}>Cancel</Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Section>
    </Card>
  );
}

function CommentRow({ x, base, canResolve, onChanged }) {
  const { busy, run } = useAction();
  return (
    <div className={`rounded-xl px-3 py-2 text-sm ring-1 ring-inset ${x.resolved ? "bg-slate-50 ring-slate-200 opacity-70" : x.staff ? "bg-rose-500/5 ring-rose-200" : "bg-brand-500/5 ring-brand-200"}`}>
      {x.quote && <p className="text-xs text-slate-500 border-l-2 border-amber-400 pl-2 italic mb-1">“{x.quote}”</p>}
      <p className={`text-ink-900 ${x.resolved ? "line-through" : ""}`}>{x.body}</p>
      <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span>{x.author}{x.staff ? " (guide)" : ""} · v{x.version_no} · {fmtDate(x.at)}</span>
        {canResolve && (
          <button disabled={busy} className="inline-flex items-center gap-1 font-medium text-brand-600 hover:underline"
            onClick={() => run(() => wem.post(`${base}/comments/${x.id}/resolve`, { resolved: !x.resolved }), { onDone: onChanged })}>
            {x.resolved ? "Reopen" : <><Check size={12} /> Resolve</>}
          </button>
        )}
      </div>
    </div>
  );
}

function VersionView({ base, n, current, onClose }) {
  const v = useLoad(() => wem.get(`${base}/versions/${n}`), [base, n]);
  const [mode, setMode] = useState("changes");
  if (v.loading) return <Loading />;
  if (v.err) return <ErrorBox err={v.err} />;
  const now = Object.fromEntries(current.map((s) => [s.key, s.body]));
  const secs = mode === "changes" ? v.data.sections.filter((s) => (s.body || "") !== (now[s.key] || "")) : v.data.sections;
  return (
    <Card className="p-5 mt-4">
      <Section title={`Version ${n} · ${fmtDate(v.data.at)}`}
        right={
          <div className="flex items-center gap-2">
            <Select value={mode} onChange={(e) => setMode(e.target.value)} className="h-9 text-sm" aria-label="Show">
              <option value="changes">Changed since</option>
              <option value="all">Whole version</option>
            </Select>
            <Button size="sm" variant="ghost" onClick={onClose}>Close</Button>
          </div>
        }>
        {secs.length === 0 && <p className="text-sm text-slate-500">No changes since this version.</p>}
        <div className="space-y-4">
          {secs.map((s) => (
            <div key={s.key}>
              <p className="text-sm font-semibold text-ink-900 mb-1">{s.title}</p>
              <div className={mode === "changes" ? "grid md:grid-cols-2 gap-3" : ""}>
                <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700 whitespace-pre-wrap max-h-64 overflow-auto">
                  {mode === "changes" && <p className="font-semibold text-slate-400 mb-1">v{n}</p>}{s.body || "—"}
                </div>
                {mode === "changes" && (
                  <div className="rounded-lg bg-teal-500/5 p-3 text-xs text-slate-700 whitespace-pre-wrap max-h-64 overflow-auto">
                    <p className="font-semibold text-teal-600 mb-1">Now</p>{now[s.key] || "—"}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </Section>
    </Card>
  );
}

