import { useRef, useState } from "react";
import {
  CalendarClock, ArrowLeft, Paperclip, Link2,
  Loader2, CheckCircle2, RotateCcw, Send,
} from "lucide-react";
import { Card, Badge, Button, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { useAsync } from "../hooks/useAsync.js";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";
import { KIND, fmtDate, isPastDue, openFile } from "../lib/assignments.js";

function statusOf(a) {
  const m = a.my_submission;
  if (m?.status === "graded") return { label: `Graded ${m.marks}/${a.max_marks}`, tone: "teal" };
  if (m?.status === "returned") return { label: "Returned for rework", tone: "rose" };
  if (m) return { label: m.late ? "Submitted late" : "Submitted", tone: "brand" };
  if (a.status === "closed") return { label: "Closed", tone: "slate" };
  if (isPastDue(a)) return { label: a.allow_late ? "Overdue" : "Missed", tone: "rose" };
  return { label: "To do", tone: "amber" };
}

export default function Assignments() {
  const [openId, setOpenId] = useState(null);
  const [tick, setTick] = useState(0);
  const [filter, setFilter] = useState("todo");
  const loaded = useAsync(() => api.myAssignments(), [tick]);

  if (openId) {
    return <AssignmentDetail id={openId} onBack={() => { setOpenId(null); setTick((t) => t + 1); }} />;
  }
  if (loaded.loading) return <Loading />;
  const all = loaded.data || [];
  const todo = all.filter((a) => !a.my_submission || a.my_submission.status === "returned");
  const rows = filter === "todo" ? todo : all;

  return (
    <div>
      <PageHeader title="Assignments" subtitle="Assignments, lab records and projects set by your faculty" />
      {loaded.error && <p className="mb-4 text-sm text-rose-600">{loaded.error.message}</p>}
      <div className="flex gap-2 mb-4">
        <Button size="sm" variant={filter === "todo" ? "primary" : "secondary"} onClick={() => setFilter("todo")}>
          To do ({todo.length})
        </Button>
        <Button size="sm" variant={filter === "all" ? "primary" : "secondary"} onClick={() => setFilter("all")}>
          All ({all.length})
        </Button>
      </div>
      {rows.length === 0 ? (
        <EmptyState title={filter === "todo" ? "Nothing due" : "No assignments yet"}
          hint="Work your faculty sets for your class appears here." />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {rows.map((a) => {
            const k = KIND[a.kind] || KIND.assignment;
            const st = statusOf(a);
            return (
              <button key={a.id} onClick={() => setOpenId(a.id)} className="text-left">
                <Card className="p-5 h-full hover:border-brand-300 hover:shadow-lift transition">
                  <div className="flex items-start gap-3">
                    <span className="grid place-items-center h-10 w-10 rounded-xl bg-brand-500/10 text-brand-600 shrink-0">
                      <k.icon size={20} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <Badge tone={k.tone}>{k.label}</Badge>
                        <Badge tone={st.tone}>{st.label}</Badge>
                      </div>
                      <h3 className="mt-2 font-display font-semibold text-ink-900 break-words">{a.title}</h3>
                      <p className="text-sm text-slate-500 mt-1 flex items-center gap-1.5">
                        <CalendarClock size={14} /> {fmtDate(a.due_at)}
                        {a.subject && <span>· {a.subject}</span>}
                      </p>
                    </div>
                  </div>
                </Card>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

function AssignmentDetail({ id, onBack }) {
  const { user } = useAuth();
  const [tick, setTick] = useState(0);
  const loaded = useAsync(() => api.myAssignment(id), [id, tick]);
  const [text, setText] = useState(null);
  const [link, setLink] = useState(null);
  const [file, setFile] = useState(null); // { id, name }
  const [uploading, setUploading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const inputRef = useRef(null);

  if (loaded.loading) return <Loading />;
  if (loaded.error) {
    return (
      <div>
        <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> Back</Button>
        <p className="mt-4 text-sm text-rose-600">{loaded.error.message}</p>
      </div>
    );
  }
  const a = loaded.data;
  const mine = a.my_submission;
  const k = KIND[a.kind] || KIND.assignment;
  const st = statusOf(a);
  const answer = text ?? mine?.answer_text ?? "";
  const url = link ?? mine?.link_url ?? "";
  const fileId = file?.id ?? mine?.file_id ?? null;
  const locked = mine?.status === "graded" || a.status === "closed" || (isPastDue(a) && !a.allow_late);

  async function onPick(e) {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    setUploading(true);
    setMsg(null);
    try {
      const mime = f.type || "application/octet-stream";
      const slot = await api.requestUpload({ purpose: "content", filename: f.name, mime, size: f.size });
      const res = await api.uploadBytes(slot.upload_token, await f.arrayBuffer(), mime);
      if (!res.ok) throw new Error("Upload failed");
      await api.completeUpload(slot.file_id);
      setFile({ id: slot.file_id, name: f.name });
    } catch (err) {
      setMsg({ tone: "error", text: err.message || "Upload failed" });
    } finally {
      setUploading(false);
    }
  }

  async function submit() {
    setBusy(true);
    setMsg(null);
    try {
      await api.submitAssignment(a.id, {
        answer_text: answer, link_url: url.trim() || null, file_id: fileId,
        name: user?.full_name || user?.name || null,
      });
      setText(null); setLink(null); setFile(null);
      setMsg({ tone: "ok", text: "Submitted. Your faculty will review it." });
      setTick((t) => t + 1);
    } catch (err) {
      setMsg({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <Button variant="ghost" size="sm" onClick={onBack}><ArrowLeft size={16} /> All assignments</Button>
      <Card className="p-6 mt-3">
        <div className="flex items-center gap-2 flex-wrap">
          <Badge tone={k.tone}>{k.label}</Badge>
          <Badge tone={st.tone}>{st.label}</Badge>
          {a.subject && <Badge tone="slate">{a.subject}</Badge>}
        </div>
        <h1 className="mt-3 font-display text-xl font-semibold text-ink-900 break-words">{a.title}</h1>
        <p className="mt-1 text-sm text-slate-500 flex items-center gap-1.5">
          <CalendarClock size={14} /> Due {fmtDate(a.due_at)} · {a.max_marks} marks
          {!a.allow_late && <span>· late submissions not accepted</span>}
        </p>
        {a.instructions && <p className="mt-4 text-sm text-ink-900 whitespace-pre-wrap break-words">{a.instructions}</p>}
        {a.rubric?.length > 0 && (
          <div className="mt-5">
            <h2 className="text-sm font-semibold text-ink-900 mb-2">How it is marked</h2>
            <ul className="text-sm divide-y divide-slate-100 rounded-xl border border-slate-200">
              {a.rubric.map((r) => {
                const got = mine?.rubric_scores?.find((x) => x.criterion === r.criterion);
                return (
                  <li key={r.criterion} className="flex justify-between gap-3 px-3 py-2">
                    <span className="break-words min-w-0">{r.criterion}</span>
                    <span className="text-slate-500 shrink-0">
                      {mine?.status === "graded" && got ? `${got.score} / ` : ""}{r.max}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </Card>

      {mine && (mine.feedback || mine.status === "graded") && (
        <Card className={`p-5 mt-4 ${mine.status === "returned" ? "border-rose-300" : "border-teal-300"}`}>
          <h2 className="font-semibold text-ink-900 flex items-center gap-2">
            {mine.status === "returned" ? <RotateCcw size={16} className="text-rose-600" /> : <CheckCircle2 size={16} className="text-teal-600" />}
            {mine.status === "returned" ? "Returned for rework" : `Marks: ${mine.marks} / ${a.max_marks}`}
          </h2>
          {mine.feedback && <p className="mt-2 text-sm whitespace-pre-wrap break-words">{mine.feedback}</p>}
        </Card>
      )}

      <Card className="p-6 mt-4">
        <h2 className="font-semibold text-ink-900">{mine ? "Your submission" : "Submit your work"}</h2>
        {mine?.submitted_at && <p className="text-sm text-slate-500 mt-1">Last submitted {fmtDate(mine.submitted_at)}{mine.late ? " (late)" : ""}</p>}
        <div className="mt-4 space-y-4">
          <Field label="Answer / notes">
            <textarea value={answer} onChange={(e) => setText(e.target.value)} disabled={locked} rows={8} maxLength={20000}
              className="w-full px-4 py-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400 disabled:opacity-60"
              placeholder="Write your answer, observations or a summary of what you built" />
          </Field>
          <Field label="Link (GitHub, Drive, deployed app)">
            <div className="relative">
              <Link2 size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <Input value={url} onChange={(e) => setLink(e.target.value)} disabled={locked} className="pl-9" placeholder="https://" maxLength={1024} />
            </div>
          </Field>
          <div className="flex items-center gap-3 flex-wrap">
            <input ref={inputRef} type="file" className="hidden" onChange={onPick} />
            <Button variant="secondary" size="sm" disabled={locked || uploading} onClick={() => inputRef.current?.click()}>
              {uploading ? <Loader2 size={16} className="animate-spin" /> : <Paperclip size={16} />}
              {fileId ? "Replace file" : "Attach file"}
            </Button>
            {fileId && (
              <button type="button" className="text-sm text-brand-600 underline break-all" onClick={() => openFile(fileId)}>
                {file?.name || "View attached file"}
              </button>
            )}
          </div>
        </div>
        {msg && <p className={`mt-4 text-sm ${msg.tone === "ok" ? "text-teal-600" : "text-rose-600"}`}>{msg.text}</p>}
        {!locked && (
          <Button className="mt-5" onClick={submit} disabled={busy || uploading || (!answer.trim() && !url.trim() && !fileId)}>
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
            {mine ? "Resubmit" : "Submit"}
          </Button>
        )}
        {locked && mine?.status !== "graded" && (
          <p className="mt-4 text-sm text-slate-500">Submissions are closed for this {k.label.toLowerCase()}.</p>
        )}
      </Card>
    </div>
  );
}
