import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft, Save, Send, FileDown, Sparkles, MessageSquare, Check, Trash2, Plus, ArrowUp, ArrowDown, UserPlus,
  History, BookMarked, RotateCcw, CheckCircle2, AlertTriangle, ExternalLink, ShieldCheck,
} from "lucide-react";
import CheckResult from "../CheckResult.jsx";
import { Card, Button, Badge, Field, Input } from "../ui/primitives.jsx";
import { Loading } from "../ui/states.jsx";
import { api, downloadFile } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { useLoad, useAction, Note, ErrorBox, Select, TextArea, fmtDate } from "../../pages/wem/kit.jsx";

export const PAPER_STATUS = {
  draft: ["Draft", "slate"], submitted: ["With guide", "brand"], changes_requested: ["Changes requested", "amber"],
  approved: ["Approved", "teal"],
};
export const PUB_STATUS = {
  planned: "Planned", submitted: "Submitted", under_review: "Under review", revision: "Revision asked", accepted: "Accepted",
  published: "Published", rejected: "Rejected", withdrawn: "Withdrawn",
};
const PUB_TONE = { published: "teal", accepted: "teal", rejected: "rose", withdrawn: "slate", revision: "amber" };

export function StatusBadge({ status }) {
  const [label, tone] = PAPER_STATUS[status] || [status, "slate"];
  return <Badge tone={tone}>{label}</Badge>;
}

const editableFrom = (p) => ({
  title: p.title, abstract: p.abstract || "", keywords: (p.keywords || []).join(", "), affiliation: p.affiliation || "",
  sections: p.sections.map(({ key, title, body }) => ({ key, title, body })),
  references: p.references.map(({ id, title, authors, year, venue, doi, url }) => ({ id, title, authors, year, venue, doi, url })),
});

const words = (t) => (t || "").match(/[A-Za-z0-9']+/g)?.length || 0;

function citeText(r, n) {
  const a = (r.authors || []).filter(Boolean);
  const ini = (x) => { const b = x.split(" "); return b.length < 2 ? x : `${b.slice(0, -1).map((y) => `${y[0]}.`).join(" ")} ${b[b.length - 1]}`; };
  const names = a.map(ini);
  const who = names.length > 6 ? `${names[0]} et al.` : names.length === 2 ? `${names[0]} and ${names[1]}` : names.length > 2 ? `${names.slice(0, -1).join(", ")}, and ${names[names.length - 1]}` : names[0] || "Anonymous";
  return `[${n}] ${who}, “${r.title},”${r.venue ? ` ${r.venue},` : ""} ${r.year || "n.d."}.${r.doi ? ` doi: ${r.doi}.` : ""}`;
}

// --------------------------------------------------------------- references
function LibraryPicker({ onPick, onClose }) {
  const lib = useLoad(() => api.library(), []);
  const [sel, setSel] = useState([]);
  return (
    <Card className="mt-3 p-4">
      <div className="flex items-center justify-between"><span className="font-medium text-ink-900">Add from your library</span><Button size="sm" variant="ghost" onClick={onClose}>Close</Button></div>
      {lib.loading ? <Loading /> : !(lib.data?.items || []).length ? <p className="mt-2 text-sm text-slate-500">Your library is empty. Save papers from Search first.</p> : (
        <ul className="mt-2 max-h-72 space-y-1 overflow-y-auto">
          {lib.data.items.map((x) => (
            <li key={x.id}>
              <label className="flex items-start gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-slate-50 dark:hover:bg-white/5">
                <input type="checkbox" className="mt-1" checked={sel.includes(x.id)} onChange={(e) => setSel(e.target.checked ? [...sel, x.id] : sel.filter((y) => y !== x.id))} />
                <span><span className="text-ink-900">{x.title}</span> <span className="text-xs text-slate-500">{x.authors.slice(0, 2).join(", ")}{x.year ? ` · ${x.year}` : ""}</span></span>
              </label>
            </li>
          ))}
        </ul>
      )}
      <Button size="sm" className="mt-3" disabled={!sel.length} onClick={() => onPick(sel)}>Add {sel.length || ""} reference{sel.length === 1 ? "" : "s"}</Button>
    </Card>
  );
}

function ManualRef({ onAdd }) {
  const blank = { title: "", authors: "", year: "", venue: "", doi: "" };
  const [f, setF] = useState(blank);
  return (
    <div className="mt-3 grid gap-2 sm:grid-cols-2">
      <Input placeholder="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
      <Input placeholder="Authors (comma separated)" value={f.authors} onChange={(e) => setF({ ...f, authors: e.target.value })} />
      <Input placeholder="Journal / conference" value={f.venue} onChange={(e) => setF({ ...f, venue: e.target.value })} />
      <div className="flex gap-2">
        <div className="w-24"><Input placeholder="Year" type="number" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></div>
        <Input placeholder="DOI (optional)" value={f.doi} onChange={(e) => setF({ ...f, doi: e.target.value })} />
      </div>
      <div><Button size="sm" variant="secondary" disabled={f.title.trim().length < 3} onClick={() => {
        onAdd({ id: `m${Date.now()}`, title: f.title.trim(), authors: f.authors.split(",").map((x) => x.trim()).filter(Boolean),
          year: Number(f.year) || null, venue: f.venue.trim() || null, doi: f.doi.trim() || null });
        setF(blank);
      }}><Plus size={14} /> Add reference</Button></div>
    </div>
  );
}

// --------------------------------------------------------------- publication path
function Publications({ paper, onChange }) {
  const venues = useLoad(() => api.venues(), []);
  const [f, setF] = useState({ venue_id: "", venue_name: "", status: "planned", submitted_on: "" });
  const [upd, setUpd] = useState({});
  const { busy, msg, run } = useAction();
  const pubs = paper.publications || [];
  const active = pubs.find((x) => !["published", "rejected", "withdrawn"].includes(x.status));
  async function start() {
    const body = { venue_id: f.venue_id || null, venue_name: f.venue_id ? null : f.venue_name, status: f.status, submitted_on: f.submitted_on || null };
    if (await run(() => api.addPublication(paper.id, body))) onChange();
  }
  async function move(x, status) {
    const u = upd[x.id] || {};
    const body = { status, on: u.on || null, note: u.note || null };
    if (status === "published") Object.assign(body, { doi: u.doi || null, url: u.url || null });
    if (await run(() => api.patchPublication(x.id, body))) { setUpd({ ...upd, [x.id]: {} }); onChange(); }
  }
  const set = (id, patch) => setUpd({ ...upd, [id]: { ...(upd[id] || {}), ...patch } });
  return (
    <Card className="p-5">
      <h3 className="font-display font-semibold text-ink-900">Publication path</h3>
      {paper.status !== "approved" && !pubs.length && <p className="mt-1 text-sm text-slate-500">After your guide approves the paper, choose a journal or conference and track it here until it is published.</p>}
      <Note msg={msg} />
      {pubs.map((x) => {
        const u = upd[x.id] || {};
        return (
          <div key={x.id} className="mt-3 rounded-xl border border-slate-100 p-3 dark:border-white/5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0"><div className="font-medium text-ink-900">{x.venue_name}</div>
                <div className="text-xs text-slate-500">{x.kind.replace("_", " ")}{x.indexing.length ? ` · ${x.indexing.join(", ")}` : ""}</div></div>
              <Badge tone={PUB_TONE[x.status] || "brand"}>{PUB_STATUS[x.status]}</Badge>
            </div>
            <ol className="mt-2 space-y-0.5 border-l border-slate-200 pl-3 text-xs text-slate-600 dark:border-white/10">
              {x.history.map((h, i) => <li key={i}><span className="font-medium text-ink-900">{PUB_STATUS[h.status]}</span> · {fmtDate(h.at, false)}{h.note ? ` · ${h.note}` : ""}</li>)}
            </ol>
            {(x.doi || x.url) && <a className="mt-2 inline-flex items-center gap-1 text-xs text-brand-600" href={x.doi ? `https://doi.org/${x.doi}` : x.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> {x.doi || x.url}</a>}
            {x.next.length > 0 && (
              <div className="mt-3 space-y-2">
                <div className="flex flex-wrap gap-2">
                  <div className="w-40"><Input type="date" aria-label="Date" value={u.on || ""} onChange={(e) => set(x.id, { on: e.target.value })} /></div>
                  <div className="min-w-[180px] flex-1"><Input placeholder="Note (optional)" value={u.note || ""} onChange={(e) => set(x.id, { note: e.target.value })} /></div>
                </div>
                {x.next.includes("published") && (
                  <div className="flex flex-wrap gap-2">
                    <div className="min-w-[180px] flex-1"><Input placeholder="DOI" value={u.doi || ""} onChange={(e) => set(x.id, { doi: e.target.value })} /></div>
                    <div className="min-w-[180px] flex-1"><Input placeholder="Link to the published paper" value={u.url || ""} onChange={(e) => set(x.id, { url: e.target.value })} /></div>
                  </div>
                )}
                <div className="flex flex-wrap gap-2">
                  {x.next.map((st) => (
                    <Button key={st} size="sm" variant={["rejected", "withdrawn"].includes(st) ? "ghost" : "secondary"} disabled={busy} onClick={() => move(x, st)}>Mark {PUB_STATUS[st].toLowerCase()}</Button>
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })}
      {paper.status === "approved" && !active && (
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          <Field label="Venue">
            <Select className="w-full" value={f.venue_id} onChange={(e) => setF({ ...f, venue_id: e.target.value })}>
              <option value="">Other (type the name)</option>
              {(venues.data || []).map((v) => <option key={v.id} value={v.id}>{v.name}{v.deadline ? ` (deadline ${v.deadline})` : ""}</option>)}
            </Select>
          </Field>
          {!f.venue_id && <Field label="Venue name"><Input value={f.venue_name} onChange={(e) => setF({ ...f, venue_name: e.target.value })} /></Field>}
          <Field label="Stage">
            <Select className="w-full" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
              <option value="planned">Planning to submit</option><option value="submitted">Already submitted</option>
            </Select>
          </Field>
          {f.status === "submitted" && <Field label="Submitted on"><Input type="date" value={f.submitted_on} onChange={(e) => setF({ ...f, submitted_on: e.target.value })} /></Field>}
          <div className="sm:col-span-2"><Button disabled={busy || (!f.venue_id && f.venue_name.trim().length < 3)} onClick={start}><Send size={15} /> Track this submission</Button></div>
        </div>
      )}
    </Card>
  );
}

// --------------------------------------------------------------- workspace
export default function PaperWorkspace({ id, onBack }) {
  const { user } = useAuth();
  const me = user?.full_name || "";
  const { data: p, loading, err, reload, setData } = useLoad(() => api.paper(id), [id]);
  const [d, setD] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [review, setReview] = useState({});
  const [sel, setSel] = useState({ key: null, quote: "" });
  const [comment, setComment] = useState("");
  const [pick, setPick] = useState(false);
  const [roll, setRoll] = useState("");
  const [orig, setOrig] = useState(null);
  const [note, setNote] = useState("");
  const [ver, setVer] = useState(null);
  const { busy, msg, setMsg, run } = useAction();

  useEffect(() => { if (p) { setD(editableFrom(p)); setDirty(false); } }, [p]);
  useEffect(() => {
    if (!dirty) return undefined;
    const h = (e) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [dirty]);

  const cites = useMemo(() => {
    if (!d) return { missing: [], uncited: [] };
    const used = new Set();
    const text = [d.abstract, ...d.sections.map((s) => s.body)].join(" ");
    for (const m of text.matchAll(/\[(\d+(?:\s*[,–-]\s*\d+)*)\]/g)) {
      for (const part of m[1].split(/\s*,\s*/)) {
        const r = /(\d+)\s*[–-]\s*(\d+)/.exec(part);
        if (r) { for (let i = Math.min(+r[1], +r[2]); i <= Math.min(Math.max(+r[1], +r[2]), Math.min(+r[1], +r[2]) + 50); i += 1) used.add(i); } else used.add(+part);
      }
    }
    const n = d.references.length;
    return { missing: [...used].filter((i) => i < 1 || i > n).sort((a, b) => a - b), uncited: Array.from({ length: n }, (_, i) => i + 1).filter((i) => !used.has(i)) };
  }, [d]);

  if (loading || (p && !d)) return <Loading />;
  if (err) return <><Button variant="ghost" onClick={onBack}><ArrowLeft size={15} /> Back</Button><ErrorBox err={err} /></>;

  const edit = p.can_edit;
  const staff = p.role === "staff";
  const upd = (patch) => { setD({ ...d, ...patch }); setDirty(true); };
  const updSec = (i, patch) => upd({ sections: d.sections.map((s, j) => (j === i ? { ...s, ...patch } : s)) });
  const payload = () => ({ title: d.title, abstract: d.abstract, affiliation: d.affiliation,
    keywords: d.keywords.split(",").map((x) => x.trim()).filter(Boolean), sections: d.sections, references: d.references });

  async function save(quiet) {
    const r = await run(() => api.savePaper(p.id, payload()), { ok: quiet ? undefined : "Saved" });
    if (r) { setData(r); setDirty(false); }
    return r;
  }
  async function submit() {
    if (dirty && !(await save(true))) return;
    const r = await run(() => api.submitPaper(p.id, note.trim() || null), { ok: "Sent to your guide for review" });
    if (r) { setData(r); setNote(""); }
  }
  async function aiReview(key) {
    if (dirty && edit && !(await save(true))) return;
    const r = await run(() => api.aiReviewPaper(p.id, key));
    if (r) setReview({ ...review, [key]: r });
  }
  async function addComment() {
    const r = await run(() => api.commentPaper(p.id, { section_key: sel.key, quote: sel.quote || null, text: comment.trim(), name: me }));
    if (r) { setComment(""); setSel({ key: null, quote: "" }); reload(true); }
  }
  async function decide(decision) {
    const r = await run(() => api.reviewPaper(p.id, { decision, note: note.trim() || null, name: me }), { ok: decision === "approved" ? "Approved" : "Sent back to the authors" });
    if (r) { setData(r); setNote(""); }
  }
  function capture(key, e) {
    const t = e.target;
    const q = t.value.slice(t.selectionStart, t.selectionEnd).trim();
    if (q) setSel({ key, quote: q.slice(0, 1000) });
  }
  const moveRef = (i, dir) => { const r = [...d.references]; const j = i + dir; if (j < 0 || j >= r.length) return; [r[i], r[j]] = [r[j], r[i]]; upd({ references: r }); };
  const secComments = (key) => p.comments.filter((c) => c.section_key === key);
  const fileName = (ext) => `${(p.title || "paper").replace(/[^A-Za-z0-9]+/g, "-").slice(0, 60)}.${ext}`;

  const sectionBox = (key, title, value, onChange, target, rows = 10) => (
    <div key={key} className="rounded-xl border border-slate-100 p-4 dark:border-white/5">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        {key === "abstract" || !edit ? <h4 className="font-display font-semibold text-ink-900">{title}</h4> : null}
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <span className={target && words(value) < target * 0.6 ? "text-amber-700" : ""}>{words(value)}{target ? ` / ~${target}` : ""} words</span>
          <Button size="sm" variant="ghost" disabled={busy || words(value) < 20} onClick={() => aiReview(key)}><Sparkles size={14} /> Review</Button>
          <Button size="sm" variant="ghost" aria-label={`Comment on ${title}`} onClick={() => setSel({ key, quote: sel.key === key ? sel.quote : "" })}><MessageSquare size={14} /></Button>
        </div>
      </div>
      {edit ? (
        <TextArea rows={rows} value={value} onChange={(e) => onChange(e.target.value)} onMouseUp={(e) => capture(key, e)} onKeyUp={(e) => capture(key, e)}
          placeholder={key === "abstract" ? "150–250 words: problem, method, main result." : "Write this section. Cite references as [1], [2]."} />
      ) : (
        <TextArea rows={rows} readOnly value={value} onMouseUp={(e) => capture(key, e)} onKeyUp={(e) => capture(key, e)} />
      )}
      {review[key] && (
        <div className="mt-2 rounded-lg bg-brand-500/5 p-3 text-sm">
          <div className="mb-1 text-xs font-medium text-brand-600">Suggestions{review[key].ai ? " (with AI)" : ""}</div>
          <ul className="list-disc space-y-1 pl-5 text-ink-800">{review[key].points.map((x, i) => <li key={i}>{x}</li>)}</ul>
        </div>
      )}
      {sel.key === key && (
        <div className="mt-2 space-y-2 rounded-lg bg-amber-500/5 p-3">
          {sel.quote && <p className="text-xs text-slate-600">On: “{sel.quote}”</p>}
          <TextArea rows={2} placeholder="Your comment" value={comment} onChange={(e) => setComment(e.target.value)} />
          <div className="flex gap-2"><Button size="sm" disabled={busy || !comment.trim()} onClick={addComment}>Add comment</Button>
            <Button size="sm" variant="ghost" onClick={() => setSel({ key: null, quote: "" })}>Cancel</Button></div>
        </div>
      )}
      {secComments(key).map((c) => (
        <div key={c.id} className={`mt-2 rounded-lg border px-3 py-2 text-sm ${c.resolved ? "border-slate-100 opacity-60 dark:border-white/5" : "border-amber-200 dark:border-amber-500/20"}`}>
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0"><span className="font-medium text-ink-900">{c.author_name}</span> <span className="text-xs text-slate-500">{fmtDate(c.at)}</span>
              {c.quote && <div className="text-xs italic text-slate-500">“{c.quote}”</div>}
              <div className="text-ink-800">{c.text}</div></div>
            <Button size="sm" variant="ghost" aria-label={c.resolved ? "Reopen comment" : "Resolve comment"} onClick={() => run(() => api.resolvePaperComment(p.id, c.id, !c.resolved)).then(() => reload(true))}>
              {c.resolved ? <RotateCcw size={14} /> : <Check size={14} />}
            </Button>
          </div>
        </div>
      ))}
    </div>
  );

  if (ver) {
    return (
      <div>
        <Button variant="ghost" onClick={() => setVer(null)}><ArrowLeft size={15} /> Back to the paper</Button>
        <Card className="mt-3 p-5 space-y-4">
          <div className="text-xs text-slate-500">Version {ver.version} · {fmtDate(ver.at)}{ver.note ? ` · ${ver.note}` : ""}</div>
          <h2 className="font-display text-xl font-semibold text-ink-900">{ver.title}</h2>
          <p className="whitespace-pre-line text-sm text-ink-800"><span className="font-semibold">Abstract. </span>{ver.abstract}</p>
          {(ver.sections || []).map((s) => <div key={s.key}><h4 className="font-semibold text-ink-900">{s.title}</h4><p className="whitespace-pre-line text-sm text-ink-800">{s.body}</p></div>)}
          <ol className="space-y-1 text-xs text-slate-600">{(ver.references || []).map((r, i) => <li key={i}>{citeText(r, i + 1)}</li>)}</ol>
        </Card>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="ghost" onClick={() => { if (!dirty || window.confirm("Leave without saving?")) onBack(); }}><ArrowLeft size={15} /> Back</Button>
        <div className="flex flex-wrap gap-2">
          {edit && <Button variant="secondary" disabled={busy || !dirty} onClick={() => save(false)}><Save size={15} /> {dirty ? "Save" : "Saved"}</Button>}
          <Button variant="ghost" onClick={() => downloadFile(`/lms/v1/research/papers/${p.id}/export?format=docx`, fileName("docx")).catch((e) => setMsg({ ok: false, text: e.message }))}><FileDown size={15} /> Word</Button>
          <Button variant="ghost" onClick={() => downloadFile(`/lms/v1/research/papers/${p.id}/export?format=tex`, fileName("tex")).catch((e) => setMsg({ ok: false, text: e.message }))}><FileDown size={15} /> LaTeX</Button>
          <Button variant="ghost" disabled={busy} onClick={async () => { const r = await run(() => api.paperOriginality(p.id)); if (r) setOrig(r); }}><ShieldCheck size={15} /> Originality</Button>
        </div>
      </div>
      <Note msg={msg} />
      {orig && <CheckResult r={orig} onClose={() => setOrig(null)} />}
      <div className="mt-3 grid gap-5 xl:grid-cols-[1fr_340px]">
        <div className="min-w-0 space-y-4">
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-2"><StatusBadge status={p.status} /><span className="text-xs text-slate-500">{p.template_label} · v{p.version} · {p.words} words</span></div>
            {edit ? (
              <div className="mt-3 space-y-3">
                <Field label="Title"><Input value={d.title} maxLength={500} onChange={(e) => upd({ title: e.target.value })} /></Field>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Affiliation"><Input value={d.affiliation} placeholder="Dept. of CSE, Your College, City" onChange={(e) => upd({ affiliation: e.target.value })} /></Field>
                  <Field label="Keywords (comma separated)"><Input value={d.keywords} onChange={(e) => upd({ keywords: e.target.value })} /></Field>
                </div>
              </div>
            ) : (
              <>
                <h2 className="mt-2 font-display text-xl font-semibold text-ink-900">{p.title}</h2>
                <p className="text-sm text-slate-500">{p.affiliation}{p.keywords.length ? ` · ${p.keywords.join(", ")}` : ""}</p>
              </>
            )}
            {p.review_note && p.status !== "submitted" && (
              <div className={`mt-3 rounded-lg p-3 text-sm ${p.status === "approved" ? "bg-teal-500/10 text-teal-700" : "bg-amber-500/10 text-amber-800"}`}>
                <span className="font-medium">{p.guide_name || "Guide"}:</span> {p.review_note}
              </div>
            )}
          </Card>
          {sectionBox("abstract", "Abstract", d.abstract, (v) => upd({ abstract: v }), 150, 6)}
          {d.sections.map((s, i) => (
            <div key={s.key}>
              {edit && <div className="mb-1"><Input aria-label="Section title" value={s.title} onChange={(e) => updSec(i, { title: e.target.value })} className="!h-9 font-semibold" /></div>}
              {sectionBox(s.key, s.title, s.body, (v) => updSec(i, { body: v }), p.sections.find((x) => x.key === s.key)?.target_words)}
            </div>
          ))}
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display font-semibold text-ink-900">References ({d.references.length})</h3>
              {edit && <Button size="sm" variant="secondary" onClick={() => setPick((v) => !v)}><BookMarked size={14} /> From library</Button>}
            </div>
            {(cites.missing.length > 0 || cites.uncited.length > 0) && (
              <div className="mt-2 flex items-start gap-2 rounded-lg bg-amber-500/10 p-2.5 text-xs text-amber-800">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                <span>{cites.missing.length > 0 && `Cited but not in the list: ${cites.missing.map((x) => `[${x}]`).join(", ")}. `}{cites.uncited.length > 0 && `Never cited in the text: ${cites.uncited.map((x) => `[${x}]`).join(", ")}.`}</span>
              </div>
            )}
            {pick && <LibraryPicker onClose={() => setPick(false)} onPick={async (ids) => {
              if (dirty && !(await save(true))) return;
              const r = await run(() => api.paperRefsFromLibrary(p.id, ids));
              if (r) { setData(r); setPick(false); }
            }} />}
            <ol className="mt-3 space-y-1.5">
              {d.references.map((r, i) => (
                <li key={r.id || i} className="flex items-start gap-2 text-sm">
                  <span className="min-w-0 flex-1 text-ink-800">{citeText(r, i + 1)}</span>
                  {edit && (
                    <span className="flex shrink-0">
                      <Button size="sm" variant="ghost" aria-label="Move up" onClick={() => moveRef(i, -1)}><ArrowUp size={13} /></Button>
                      <Button size="sm" variant="ghost" aria-label="Move down" onClick={() => moveRef(i, 1)}><ArrowDown size={13} /></Button>
                      <Button size="sm" variant="ghost" aria-label="Remove reference" onClick={() => upd({ references: d.references.filter((_, j) => j !== i) })}><Trash2 size={13} /></Button>
                    </span>
                  )}
                </li>
              ))}
            </ol>
            {edit && <ManualRef onAdd={(r) => upd({ references: [...d.references, r] })} />}
            {edit && <p className="mt-2 text-xs text-slate-500">Moving a reference changes its number. Update the [n] markers in the text to match.</p>}
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="p-5">
            <h3 className="font-display font-semibold text-ink-900">{staff ? "Review" : "Send for review"}</h3>
            {p.guide_name && <p className="mt-1 text-sm text-slate-600">Guide: {p.guide_name}</p>}
            {edit && (
              <div className="mt-3 space-y-2">
                <TextArea rows={2} placeholder="Note for your guide (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
                <Button disabled={busy} onClick={submit}><Send size={15} /> Submit to guide</Button>
                <p className="text-xs text-slate-500">Needs an abstract of 50+ words, every section started, and at least one reference.</p>
              </div>
            )}
            {!edit && !staff && p.status === "submitted" && <p className="mt-2 text-sm text-slate-500">Your guide is reviewing it. You can edit again once they reply.</p>}
            {!staff && p.status === "approved" && (
              <Button size="sm" variant="ghost" className="mt-2" disabled={busy} onClick={() => window.confirm("Reopen for editing? It will need approval again.") && run(() => api.reopenPaper(p.id)).then((r) => r && setData(r))}><RotateCcw size={14} /> Reopen for changes</Button>
            )}
            {staff && !p.can_review && <p className="mt-2 text-sm text-slate-500">View only. Faculty guides of this college review and approve papers.</p>}
            {staff && p.can_review && (
              <div className="mt-3 space-y-2">
                {p.guide_id !== user?.id && <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => api.guidePaper(p.id, me)).then((r) => r && setData(r))}>{p.guide_id ? "Take over as guide" : "Guide this paper"}</Button>}
                {p.status === "submitted" ? (
                  <>
                    <TextArea rows={3} placeholder="Overall feedback (needed when asking for changes)" value={note} onChange={(e) => setNote(e.target.value)} />
                    <div className="flex flex-wrap gap-2">
                      <Button disabled={busy} onClick={() => decide("approved")}><CheckCircle2 size={15} /> Approve</Button>
                      <Button variant="secondary" disabled={busy || !note.trim()} onClick={() => decide("changes_requested")}>Ask for changes</Button>
                    </div>
                  </>
                ) : <p className="text-sm text-slate-500">Reviewing opens when the authors submit.</p>}
                <p className="text-xs text-slate-500">Select text in a section and press the comment icon to comment on it.</p>
              </div>
            )}
          </Card>

          <Card className="p-5">
            <h3 className="font-display font-semibold text-ink-900">Authors</h3>
            <ul className="mt-2 space-y-1 text-sm">
              {p.authors.map((a) => (
                <li key={a.user_id} className="flex items-center justify-between gap-2"><span className="text-ink-900">{a.name} <span className="text-xs text-slate-500">{a.roll_no}</span></span>
                  {p.role === "owner" && a.user_id !== user?.id && <Button size="sm" variant="ghost" aria-label={`Remove ${a.name}`} onClick={() => run(() => api.removePaperAuthor(p.id, a.user_id)).then((r) => r && setData(r))}><Trash2 size={13} /></Button>}
                </li>
              ))}
            </ul>
            {p.role === "owner" && (
              <div className="mt-3 flex gap-2">
                <Input placeholder="Co-author roll no" value={roll} onChange={(e) => setRoll(e.target.value)} />
                <Button size="sm" variant="secondary" disabled={busy || !roll.trim()} onClick={() => run(() => api.addPaperAuthor(p.id, roll.trim())).then((r) => { if (r) { setData(r); setRoll(""); } })}><UserPlus size={14} /></Button>
              </div>
            )}
          </Card>

          {p.versions.length > 0 && (
            <Card className="p-5">
              <h3 className="flex items-center gap-2 font-display font-semibold text-ink-900"><History size={16} /> Versions</h3>
              <ul className="mt-2 space-y-1 text-sm">
                {p.versions.map((v) => (
                  <li key={v.version}><button type="button" className="text-left text-brand-600 hover:underline" onClick={() => run(() => api.paperVersion(p.id, v.version)).then((r) => r && setVer(r))}>
                    Version {v.version}</button> <span className="text-xs text-slate-500">{fmtDate(v.at)}{v.note ? ` · ${v.note}` : ""}</span></li>
                ))}
              </ul>
            </Card>
          )}

          <Publications paper={p} onChange={() => reload(true)} />
        </div>
      </div>
    </div>
  );
}
