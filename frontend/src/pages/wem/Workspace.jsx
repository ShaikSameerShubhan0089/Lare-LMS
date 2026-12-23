// Team workspace (FR-PRJ, FR-WS, FR-SUB): project idea with the similarity check,
// charter, daily tracker, documents, comments and the final submission.
import { useState } from "react";
import { ExternalLink, FileUp, GitBranch, Lightbulb, Plus, Trash2 } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, IDEA_DRAFT_KEY, Note, Section, Select, Table, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

export async function uploadFile(file, purpose = "event") {
  const up = await api.requestUpload({ purpose, filename: file.name, mime: file.type || "application/octet-stream", size: file.size });
  const res = await api.uploadBytes(up.upload_token, file, file.type || "application/octet-stream");
  if (!res.ok) throw new Error("Upload failed");
  await api.completeUpload(up.file_id);
  return up.file_id;
}

export default function Workspace({ teamId, ev }) {
  const w = useLoad(() => wem.get(`/teams/${teamId}/workspace`), [teamId]);
  if (w.loading) return <Loading />;
  if (w.err) return <ErrorBox err={w.err} />;
  const d = w.data;
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-5">
        <ProjectCard d={d} ev={ev} teamId={teamId} reload={w.reload} />
        <CharterCard d={d} teamId={teamId} reload={w.reload} />
        <TrackerCard d={d} teamId={teamId} reload={w.reload} />
        <SubmissionCard d={d} teamId={teamId} reload={w.reload} />
      </div>
      <div className="space-y-5">
        {d.github && (
          <Card className="p-5">
            <Section title={<span className="inline-flex items-center gap-1"><GitBranch size={16} /> GitHub</span>}>
              {d.github.error ? <p className="text-sm text-rose-600">{d.github.error}</p> : (
                <ul className="text-sm space-y-1">
                  <li>{d.github.repo} {d.github.public ? <Badge tone="teal">public</Badge> : <Badge tone="rose">private</Badge>}</li>
                  <li>Last commit: {fmtDate(d.github.last_commit_at)}</li>
                  {d.github.last_commit_message && <li className="text-slate-500">“{d.github.last_commit_message}”</li>}
                </ul>
              )}
            </Section>
          </Card>
        )}
        <DocsCard d={d} teamId={teamId} reload={w.reload} />
        <CommentsCard d={d} teamId={teamId} reload={w.reload} />
      </div>
    </div>
  );
}

function ProjectCard({ d, ev, teamId, reload }) {
  const p = d.project || {};
  const canEdit = d.is_leader;
  const [edit, setEdit] = useState(!p.status && canEdit);
  const [f, setF] = useState(() => {
    let draft = {};
    if (!p.title && canEdit) {
      try { draft = JSON.parse(sessionStorage.getItem(IDEA_DRAFT_KEY) || "{}"); } catch { draft = {}; }
    }
    return {
    title: p.title || draft.title || "", area: p.area || draft.area || "", problem: p.problem || draft.problem || "", target_users: p.target_users || "",
    ai_does: p.ai_does || "", data_used: p.data_used || "", ai_tool: p.ai_tool || "",
    features: p.features?.length ? p.features : [{ name: "", mvp: true }], public_data_confirmed: !!p.public_data_confirmed,
    };
  });
  const [similar, setSimilar] = useState(null);
  const [focuses, setFocuses] = useState(null);
  const { busy, msg, run, setMsg } = useAction();
  const [review, setReview] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const save = async (confirm_similar = false) => {
    setMsg(null);
    try {
      await wem.put(`/teams/${teamId}/project`, { ...f, features: f.features.filter((x) => x.name.trim()), confirm_similar });
      sessionStorage.removeItem(IDEA_DRAFT_KEY);
      setSimilar(null); setEdit(false); reload();
    } catch (e) {
      if (e.code === "SIMILAR_PROJECTS" || e.code === "IDEA_LIMIT_REACHED") setSimilar({ list: e.details?.similar || [], blocked: e.code === "IDEA_LIMIT_REACHED", text: e.message });
      else setMsg({ ok: false, text: e.message });
    }
  };

  const statusTone = { submitted: "amber", approved: "teal", returned: "rose" }[p.status] || "slate";
  return (
    <Card className="p-5">
      <Section title="Project" right={p.status && <Badge tone={statusTone}>{p.status}</Badge>}>
        {p.mentor_comment && <Note msg={{ ok: p.status === "approved", text: `Mentor: ${p.mentor_comment}` }} />}
        {!edit ? (
          p.status ? (
            <div className="text-sm space-y-2">
              <p className="text-lg font-semibold">{p.title}</p>
              {p.area && <p className="text-slate-500">{p.area}</p>}
              <p><b>Problem:</b> {p.problem}</p>
              {p.target_users && <p><b>Users:</b> {p.target_users}</p>}
              {p.ai_does && <p><b>What the AI does:</b> {p.ai_does}</p>}
              {p.data_used && <p><b>Data:</b> {p.data_used}</p>}
              <p><b>Features:</b> {(p.features || []).map((x) => `${x.name}${x.mvp ? " (MVP)" : ""}`).join(", ")}</p>
              <div className="flex gap-2 pt-2">
                {canEdit && <Button size="sm" variant="secondary" onClick={() => setEdit(true)}>Edit</Button>}
                {d.can_mentor && p.id && (
                  <>
                    <Input className="h-9" value={review} onChange={(e) => setReview(e.target.value)} placeholder="Comment for the team" />
                    <Button size="sm" disabled={busy} onClick={() => run(() => wem.post(`/projects/${p.id}/review`, { decision: "approve", comment: review || null }), { onDone: reload })}>Approve</Button>
                    <Button size="sm" variant="danger" disabled={busy || !review} onClick={() => run(() => wem.post(`/projects/${p.id}/review`, { decision: "return", comment: review }), { onDone: reload })}>Return</Button>
                  </>
                )}
              </div>
            </div>
          ) : <p className="text-sm text-slate-500">{canEdit ? "" : "Your Team Leader has not submitted a project yet."}{canEdit && <Button size="sm" onClick={() => setEdit(true)}>Add project idea</Button>}</p>
        ) : (
          <div className="space-y-3">
            <Field label="Title"><Input value={f.title} onChange={set("title")} /></Field>
            <Field label="Area (e.g. Agriculture, Health)"><Input value={f.area} onChange={set("area")} /></Field>
            <Field label="Problem"><TextArea value={f.problem} onChange={set("problem")} /></Field>
            <Field label="Who will use it"><TextArea value={f.target_users} onChange={set("target_users")} /></Field>
            <Field label="What the AI does"><TextArea value={f.ai_does} onChange={set("ai_does")} /></Field>
            <Field label="Data used"><Input value={f.data_used} onChange={set("data_used")} /></Field>
            <Field label="AI tool or model"><Input value={f.ai_tool} onChange={set("ai_tool")} /></Field>
            <div>
              <p className="text-sm font-medium mb-1">Features (tick the MVP ones)</p>
              {f.features.map((x, i) => (
                <div key={i} className="flex items-center gap-2 mb-1">
                  <Input className="h-9" value={x.name} onChange={(e) => setF({ ...f, features: f.features.map((y, j) => (j === i ? { ...y, name: e.target.value } : y)) })} />
                  <label className="text-sm flex items-center gap-1"><input type="checkbox" checked={x.mvp} onChange={(e) => setF({ ...f, features: f.features.map((y, j) => (j === i ? { ...y, mvp: e.target.checked } : y)) })} /> MVP</label>
                  <button type="button" onClick={() => setF({ ...f, features: f.features.filter((_, j) => j !== i) })}><Trash2 size={14} /></button>
                </div>
              ))}
              <Button size="sm" variant="ghost" onClick={() => setF({ ...f, features: [...f.features, { name: "", mvp: false }] })}><Plus size={14} /> Feature</Button>
            </div>
            <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={f.public_data_confirmed} onChange={(e) => setF({ ...f, public_data_confirmed: e.target.checked })} /> We use only public or sample data (no real personal data).</label>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy || f.title.length < 3} onClick={() => save(false)}>Submit for review</Button>
              <Button variant="secondary" onClick={() => run(async () => { const r = await wem.post(`/teams/${teamId}/project/focuses`, { title: f.title, problem: f.problem }); setFocuses(r); return r; })}><Lightbulb size={14} /> Suggest focuses</Button>
              {p.status && <Button variant="ghost" onClick={() => setEdit(false)}>Cancel</Button>}
            </div>
            {focuses && (
              <div className="rounded-md bg-amber-500/10 p-3 text-sm">
                <p className="font-semibold mb-1">Ideas to make your project distinct:</p>
                <ul className="list-disc pl-5">{focuses.focuses.map((x) => <li key={x}>{x}</li>)}</ul>
              </div>
            )}
            {similar && (
              <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm">
                <p className="font-semibold">{similar.text}</p>
                <ul className="my-2 space-y-1">
                  {similar.list.map((x) => <li key={x.team_code}><b>{x.team_code}</b>: {x.title} <span className="text-slate-500">({Math.round(x.score * 100)}% similar, {x.status})</span></li>)}
                </ul>
                {!similar.blocked && <Button size="sm" onClick={() => save(true)}>Ours is different, submit anyway</Button>}
              </div>
            )}
            <p className="text-xs text-slate-500">Projects lock at {fmtDate(ev.rules?.project_lock_at)}.</p>
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function CharterCard({ d, teamId, reload }) {
  const ch = d.charter || {};
  const [f, setF] = useState({ problem: ch.problem || "", users: ch.users || "", features: ch.features || "", tools: ch.tools || "", expected_output: ch.expected_output || "", github_url: ch.github_url || "" });
  const { busy, msg, run } = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Card className="p-5">
      <Section title="Team charter" right={<Badge tone={ch.status === "complete" ? "teal" : "amber"}>{ch.status || "incomplete"}</Badge>}>
        <div className="grid gap-3 md:grid-cols-2">
          {[["problem", "Problem"], ["users", "Users"], ["features", "Features"], ["tools", "Tools"], ["expected_output", "Expected output"]].map(([k, l]) => (
            <Field key={k} label={l}><TextArea disabled={!d.is_leader} value={f[k]} onChange={set(k)} className="min-h-[60px]" /></Field>
          ))}
          <Field label="GitHub repository URL"><Input disabled={!d.is_leader} value={f.github_url} onChange={set("github_url")} placeholder="https://github.com/team/repo" /></Field>
        </div>
        <div className="flex gap-2 mt-3">
          {d.is_leader && <Button size="sm" disabled={busy} onClick={() => run(() => wem.put(`/teams/${teamId}/charter`, { ...f, github_url: f.github_url || null }), { onDone: reload, ok: "Saved" })}>Save charter</Button>}
          {d.can_mentor && <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => wem.post(`/teams/${teamId}/charter/complete`, { complete: ch.status !== "complete" }), { onDone: reload })}>{ch.status === "complete" ? "Mark incomplete" : "Mark complete"}</Button>}
        </div>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function TrackerCard({ d, teamId, reload }) {
  const [day, setDay] = useState(null);
  const [f, setF] = useState({});
  const { busy, msg, run } = useAction();
  const open = (t) => { setDay(t.day_no); setF({ status: t.status || "not_started", work_done: t.work_done || "", next_step: t.next_step || "", blockers: t.blockers || "" }); };
  const tone = { done: "teal", in_progress: "brand", blocked: "rose", not_started: "slate" };
  return (
    <Card className="p-5">
      <Section title="Daily tracker">
        <div className="flex flex-wrap gap-2 mb-3">
          {d.tracker.map((t) => (
            <button key={t.day_no} type="button" onClick={() => open(t)} className={`rounded-md border px-3 py-2 text-left ${day === t.day_no ? "border-brand-500" : "border-slate-200"}`}>
              <p className="text-xs text-slate-500">Day {t.day_no}</p>
              <Badge tone={tone[t.status] || "slate"}>{(t.status || "not_started").replace("_", " ")}</Badge>
            </button>
          ))}
        </div>
        {day && (
          <div className="space-y-2">
            <Select value={f.status} disabled={!d.is_member} onChange={(e) => setF({ ...f, status: e.target.value })}>
              {["not_started", "in_progress", "done", "blocked"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
            </Select>
            <Field label="Work done"><TextArea disabled={!d.is_member} value={f.work_done} onChange={(e) => setF({ ...f, work_done: e.target.value })} className="min-h-[60px]" /></Field>
            <Field label="Next step"><Input disabled={!d.is_member} value={f.next_step} onChange={(e) => setF({ ...f, next_step: e.target.value })} /></Field>
            <Field label="Blockers"><Input disabled={!d.is_member} value={f.blockers} onChange={(e) => setF({ ...f, blockers: e.target.value })} /></Field>
            {d.is_member && <Button size="sm" disabled={busy} onClick={() => run(() => wem.put(`/teams/${teamId}/tracker/${day}`, f), { onDone: reload, ok: "Saved" })}>Save day {day}</Button>}
          </div>
        )}
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function SubmissionCard({ d, teamId, reload }) {
  const last = d.submissions?.[0];
  const [f, setF] = useState({ github_url: last?.github_url || d.charter?.github_url || "", demo_url: last?.demo_url || "", video_url: last?.video_url || "", readme_url: last?.readme_url || "", slides_url: last?.slides_url || "" });
  const { busy, msg, run } = useAction();
  const [warn, setWarn] = useState(null);
  const clean = Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.trim() || null]));
  return (
    <Card className="p-5">
      <Section title="Final submission" right={d.deadline && <span className="text-sm text-slate-500">Deadline {fmtDate(d.deadline)}</span>}>
        {!d.submission_open && <p className="text-sm text-slate-500 mb-2">{d.submission_closed_reason}</p>}
        {d.reopened && <Note msg={{ ok: true, text: "Submission reopened for your team by the admin." }} />}
        <div className="grid gap-3 md:grid-cols-2">
          {[["github_url", "GitHub repository"], ["demo_url", "Demo link"], ["video_url", "Video link"], ["readme_url", "README link"], ["slides_url", "Slides link"]].map(([k, l]) => (
            <Field key={k} label={l}><Input disabled={!d.is_leader || !d.submission_open} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} placeholder="https://" /></Field>
          ))}
        </div>
        {d.is_leader && d.submission_open && (
          <Button className="mt-3" size="sm" disabled={busy || !f.github_url} onClick={() => run(async () => { const r = await wem.post(`/teams/${teamId}/submissions`, clean); setWarn(r.warnings); reload(); return r; }, { ok: "Submitted. You can submit again until the deadline; the last version counts." })}>Submit</Button>
        )}
        <Note msg={msg} />
        {warn?.length > 0 && <Note msg={{ ok: false, text: `Check: ${warn.join("; ")}` }} />}
        {d.submissions?.length > 0 && (
          <div className="mt-4">
            <Table head={["Version", "When", "Links", "Checks"]} rows={d.submissions.map((s) => [
              `v${s.version_no}${s.late ? " (late)" : ""}`, fmtDate(s.submitted_at),
              <span key="l" className="flex flex-wrap gap-2">{["github_url", "demo_url", "video_url", "readme_url", "slides_url"].filter((k) => s[k]).map((k) => <a key={k} href={s[k]} target="_blank" rel="noreferrer noopener" className="text-brand-600 inline-flex items-center gap-0.5">{k.replace("_url", "")}<ExternalLink size={12} /></a>)}</span>,
              s.warnings?.length ? <span key="w" className="text-rose-600 text-xs">{s.warnings.join("; ")}</span> : <Badge key="ok" tone="teal">ok</Badge>,
            ])} />
          </div>
        )}
      </Section>
    </Card>
  );
}

function DocsCard({ d, teamId, reload }) {
  const { busy, msg, run } = useAction();
  const [kind, setKind] = useState("srs");
  const upload = async (file) => run(async () => {
    const file_id = await uploadFile(file);
    return wem.post(`/teams/${teamId}/docs`, { kind, title: file.name, file_id });
  }, { onDone: reload, ok: "Uploaded" });
  return (
    <Card className="p-5">
      <Section title="Documents">
        {d.is_member && (
          <div className="flex gap-2 items-center mb-3">
            <Select value={kind} onChange={(e) => setKind(e.target.value)} className="h-9">
              <option value="srs">SRS</option><option value="design">Design</option><option value="test_cases">Test cases</option><option value="other">Other</option>
            </Select>
            <label className={`inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer ${busy ? "opacity-50" : ""}`}>
              <FileUp size={16} /> Upload
              <input type="file" className="hidden" disabled={busy} onChange={(e) => e.target.files[0] && upload(e.target.files[0])} />
            </label>
          </div>
        )}
        <ul className="text-sm divide-y divide-slate-100">
          {d.docs.map((x) => (
            <li key={x.id} className="py-1.5 flex justify-between gap-2">
              <button type="button" className="text-brand-600 text-left" onClick={() => run(async () => { const r = await wem.get(`/teams/${teamId}/docs/${x.id}/download`); window.open(r.url, "_blank", "noopener"); return r; })}>{x.title}</button>
              <span className="text-slate-500 whitespace-nowrap">{x.kind} {d.is_member && <button type="button" onClick={() => window.confirm("Delete this document?") && run(() => wem.del(`/teams/${teamId}/docs/${x.id}`), { onDone: reload })}><Trash2 size={12} /></button>}</span>
            </li>
          ))}
          {!d.docs.length && <li className="text-slate-500 py-2">No documents yet.</li>}
        </ul>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}

function CommentsCard({ d, teamId, reload }) {
  const [body, setBody] = useState("");
  const { busy, msg, run } = useAction();
  return (
    <Card className="p-5">
      <Section title="Comments">
        <div className="flex gap-2 mb-3">
          <Input className="h-9" value={body} onChange={(e) => setBody(e.target.value)} placeholder="Write a comment" />
          <Button size="sm" disabled={busy || !body.trim()} onClick={() => run(() => wem.post(`/teams/${teamId}/comments`, { body }), { onDone: () => { setBody(""); reload(); } })}>Post</Button>
        </div>
        <ul className="space-y-2 text-sm max-h-80 overflow-y-auto">
          {d.comments.map((c) => <li key={c.id}><b>{c.author}</b> <span className="text-slate-500 text-xs">{fmtDate(c.at)}</span><p className="whitespace-pre-line">{c.body}</p></li>)}
        </ul>
        <Note msg={msg} />
      </Section>
    </Card>
  );
}
