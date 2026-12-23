// Student project track inside an event: review marks, live deployment check,
// automated code review, UML diagrams (Mermaid, stored as PNG for the report
// export) and the public showcase entry.
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, ExternalLink, Globe, Plus, RefreshCw, Save, ShieldAlert, Trash2, XCircle } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, Note, Section, Select, SmallBtn, Table, Tabs, TextArea, fmtDate, useAction, useLoad } from "./kit.jsx";

const pct = (v) => (v === null || v === undefined ? "—" : `${v}%`);
const num = (v) => (v === null || v === undefined ? "—" : v);

export default function ProjectTrack({ ev, teamId }) {
  const [sub, setSub] = useState("reviews");
  return (
    <div className="space-y-4">
      <Tabs
        tabs={[["reviews", "Review marks"], ["deploy", "Deployment check"], ["code", "Code review"], ["diagrams", "UML diagrams"], ["showcase", "Showcase"]]}
        value={sub} onChange={setSub}
      />
      {sub === "reviews" && <StudentReviews ev={ev} />}
      {sub === "deploy" && <DeployPanel eventId={ev.id} teamId={teamId} />}
      {sub === "code" && <CodeReviewPanel eventId={ev.id} teamId={teamId} />}
      {sub === "diagrams" && <DiagramsPanel eventId={ev.id} teamId={teamId} />}
      {sub === "showcase" && <ShowcasePanel eventId={ev.id} teamId={teamId} />}
    </div>
  );
}

// ---------------------------------------------------------------- reviews
function StudentReviews({ ev }) {
  const r = useLoad(() => wem.get(`/events/${ev.id}/reviews`), [ev.id]);
  if (r.loading) return <Loading />;
  if (r.err) return <ErrorBox err={r.err} />;
  const { milestones, teams } = r.data;
  const t = teams[0];
  if (!t) return <Card className="p-6 text-slate-600">Join a team to see review marks.</Card>;
  if (!milestones.length) return <Card className="p-6 text-slate-600">No review marks have been published yet.</Card>;
  return (
    <div className="space-y-4">
      <Card className="p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Weighted total so far</p>
          <p className="font-display text-3xl font-bold text-ink-900">{pct(t.overall_pct)}</p>
        </div>
        <p className="text-sm text-slate-500 max-w-md">Each review's mark is the average of your guide's mark and the panel's mark. The total weights reviews as set by the coordinator.</p>
      </Card>
      {milestones.map((m) => {
        const x = t.reviews[m.id] || {};
        return (
          <Card key={m.id} className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold text-ink-900">{m.title} <span className="text-sm font-normal text-slate-500">· weight {m.weight}%{m.scheduled_at ? ` · ${fmtDate(m.scheduled_at)}` : ""}</span></h3>
              <Badge tone={x.pct === null || x.pct === undefined ? "slate" : x.pct >= 60 ? "teal" : "amber"}>{num(x.combined)} / {m.max} · {pct(x.pct)}</Badge>
            </div>
            <p className="mt-2 text-sm text-slate-600">Guide: {num(x.guide)} · Panel: {num(x.panel)}</p>
            <p className="mt-1 text-xs text-slate-500">Criteria: {m.rubric.map((c) => `${c.name} (${c.max})`).join(", ")}</p>
            {x.remarks?.length > 0 && (
              <ul className="mt-3 space-y-1 text-sm">
                {x.remarks.map((rm, i) => <li key={i} className="rounded-lg bg-slate-50 px-3 py-2 text-slate-700">“{rm}”</li>)}
              </ul>
            )}
          </Card>
        );
      })}
    </div>
  );
}

// ---------------------------------------------------------------- deployment
function DeployPanel({ eventId, teamId }) {
  const base = `/events/${eventId}/teams/${teamId}/deploy`;
  const d = useLoad(() => wem.get(base), [base]);
  const a = useAction();
  const [url, setUrl] = useState("");
  if (d.loading) return <Loading />;
  if (d.err) return <ErrorBox err={d.err} />;
  const x = d.data;
  const last = x.checks[0];
  return (
    <div className="space-y-4">
      <Card className="p-5 space-y-3">
        <div className="flex items-center gap-2">
          {last ? (last.ok ? <CheckCircle2 className="text-teal-600" /> : <XCircle className="text-rose-600" />) : <Globe className="text-slate-400" />}
          <h3 className="font-semibold text-ink-900">{last ? (last.ok ? "Your app is live" : "Your app is not reachable") : "Check that your demo is live"}</h3>
        </div>
        <p className="text-sm text-slate-500">Judges open your demo link during the final review. Check it here first. Only public sites can be checked.</p>
        <div className="flex flex-wrap gap-2">
          <Input className="flex-1 min-w-[240px]" value={url} onChange={(e) => setUrl(e.target.value)} placeholder={x.demo_url || "https://your-app.example.com"} aria-label="Demo link" />
          <Button disabled={a.busy} onClick={() => a.run(() => wem.post(base, { url: url.trim() || null }), { onDone: () => d.reload(true) })}>
            <RefreshCw size={14} /> Check now
          </Button>
        </div>
        <Note msg={a.msg} />
      </Card>
      <Section title="Recent checks">
        <Table
          head={["When", "Link", "Result", "Speed", "HTTPS", "Note"]}
          rows={x.checks.map((c) => [
            fmtDate(c.checked_at),
            <a key="u" href={c.url} target="_blank" rel="noopener noreferrer" className="text-brand-600 break-all">{c.url}</a>,
            c.ok ? <Badge key="b" tone="teal">Live {c.status_code}</Badge> : <Badge key="b" tone="rose">{c.status_code || "Down"}</Badge>,
            c.response_ms ? `${(c.response_ms / 1000).toFixed(1)} s` : "—",
            c.https ? "Yes" : "No",
            c.error || c.page_title || "—",
          ])}
          empty="No checks yet"
        />
      </Section>
    </div>
  );
}

// ---------------------------------------------------------------- code review
const SEV_TONE = { high: "rose", medium: "amber", low: "slate" };

function CodeReviewPanel({ eventId, teamId }) {
  const base = `/events/${eventId}/teams/${teamId}/code-reviews`;
  const list = useLoad(() => wem.get(base), [base]);
  const a = useAction();
  const [mode, setMode] = useState("pr");
  const [pr, setPr] = useState("");
  const [code, setCode] = useState("");
  const [filename, setFilename] = useState("");
  const [open, setOpen] = useState(null);
  const submit = async () => {
    const body = mode === "pr" ? { pr_number: Number(pr) } : { code, filename: filename || null };
    const r = await a.run(() => wem.post(base, body));
    if (r) { setOpen(r.id); list.reload(true); }
  };
  return (
    <div className="space-y-4">
      <Card className="p-5 space-y-3">
        <h3 className="font-semibold text-ink-900">Ask for a code review</h3>
        <p className="text-sm text-slate-500">Checks for leaked secrets, SQL injection, unsafe eval, raw HTML, swallowed errors and leftover debug code, plus an AI reviewer's comments when available.</p>
        <div className="flex gap-2">
          <SmallBtn onClick={() => setMode("pr")} variant={mode === "pr" ? "primary" : "secondary"}>Pull request</SmallBtn>
          <SmallBtn onClick={() => setMode("paste")} variant={mode === "paste" ? "primary" : "secondary"}>Paste code</SmallBtn>
        </div>
        {mode === "pr" ? (
          <Field label="Pull request number" hint="From the team's public GitHub repository (saved in the workspace).">
            <Input type="number" min={1} value={pr} onChange={(e) => setPr(e.target.value)} placeholder="12" />
          </Field>
        ) : (
          <>
            <Field label="File name (optional)"><Input value={filename} onChange={(e) => setFilename(e.target.value)} placeholder="app/routes.py" /></Field>
            <Field label="Code"><TextArea rows={10} className="font-mono text-xs" value={code} onChange={(e) => setCode(e.target.value)} /></Field>
          </>
        )}
        <Button disabled={a.busy || (mode === "pr" ? !pr : code.trim().length < 10)} onClick={submit}><ShieldAlert size={14} /> Review</Button>
        <Note msg={a.msg} />
      </Card>
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : (
        <Section title="Past reviews">
          {list.data.length === 0 ? <p className="text-sm text-slate-500">No reviews yet.</p> : (
            <div className="space-y-3">
              {list.data.map((r) => (
                <Card key={r.id} className="p-4">
                  <button type="button" className="w-full text-left flex flex-wrap items-center justify-between gap-2" onClick={() => setOpen(open === r.id ? null : r.id)}>
                    <span className="font-semibold text-ink-900">{r.source}</span>
                    <span className="flex gap-2 items-center text-sm text-slate-500">
                      {["high", "medium", "low"].map((s) => {
                        const n = r.findings.filter((f) => f.severity === s).length;
                        return n ? <Badge key={s} tone={SEV_TONE[s]}>{n} {s}</Badge> : null;
                      })}
                      {fmtDate(r.created_at)}
                    </span>
                  </button>
                  {open === r.id && (
                    <div className="mt-3 space-y-2">
                      <p className="text-sm text-slate-700">{r.summary}{r.by_ai ? " (with AI review)" : ""}</p>
                      {r.findings.map((f, i) => (
                        <div key={i} className="rounded-lg border border-slate-200 p-3 text-sm">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone={SEV_TONE[f.severity]}>{f.severity}</Badge>
                            <span className="font-mono text-xs text-slate-500">{f.file}{f.line ? `:${f.line}` : ""}</span>
                            <span className="text-xs text-slate-400">{f.rule}</span>
                          </div>
                          <p className="mt-1 text-slate-700">{f.message}</p>
                          {f.code && <pre className="mt-1 overflow-x-auto rounded bg-slate-900 p-2 text-xs text-slate-100">{f.code}</pre>}
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </Section>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- diagrams
const TEMPLATES = {
  usecase: `flowchart LR
  student([Student]) --> login(Sign in)
  student --> upload(Upload photo)
  upload --> result(View diagnosis)
  admin([Admin]) --> manage(Manage crops)`,
  class: `classDiagram
  class User {
    +id: int
    +name: string
    +login()
  }
  class Report {
    +id: int
    +created: date
    +export()
  }
  User "1" --> "*" Report : creates`,
  sequence: `sequenceDiagram
  participant U as User
  participant A as App
  participant S as Server
  U->>A: Upload photo
  A->>S: POST /predict
  S-->>A: Disease and treatment
  A-->>U: Show result`,
  er: `erDiagram
  USER ||--o{ REPORT : creates
  USER {
    int id
    string name
  }
  REPORT {
    int id
    date created
  }`,
  flow: `flowchart TD
  A[Start] --> B{Photo clear?}
  B -- Yes --> C[Run model]
  B -- No --> D[Ask for a new photo]
  C --> E[Show result]`,
};
const KIND_LABEL = { usecase: "Use case", class: "Class", sequence: "Sequence", er: "ER", flow: "Flowchart" };

let mermaidReady = null;
function loadMermaid() {
  if (!mermaidReady) {
    mermaidReady = import("mermaid").then((m) => {
      const mm = m.default;
      mm.initialize({ startOnLoad: false, securityLevel: "strict", theme: "default", htmlLabels: false, flowchart: { htmlLabels: false } });
      return mm;
    });
  }
  return mermaidReady;
}

// SVG text -> PNG data URL (2x) so the server can embed it in Word/PDF exports.
function svgToPng(svgText) {
  return new Promise((resolve, reject) => {
    const doc = new DOMParser().parseFromString(svgText, "image/svg+xml");
    const svg = doc.documentElement;
    const vb = (svg.getAttribute("viewBox") || "").split(/\s+/).map(Number);
    const w = Math.ceil(vb[2] || parseFloat(svg.getAttribute("width")) || 800);
    const h = Math.ceil(vb[3] || parseFloat(svg.getAttribute("height")) || 600);
    svg.setAttribute("width", w);
    svg.setAttribute("height", h);
    const xml = new XMLSerializer().serializeToString(svg);
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(2, 2400 / Math.max(w, h));
      const c = document.createElement("canvas");
      c.width = Math.round(w * scale);
      c.height = Math.round(h * scale);
      const g = c.getContext("2d");
      g.fillStyle = "#fff";
      g.fillRect(0, 0, c.width, c.height);
      g.drawImage(img, 0, 0, c.width, c.height);
      resolve(c.toDataURL("image/png"));
    };
    img.onerror = () => reject(new Error("Could not draw the diagram"));
    img.src = `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(xml)))}`;
  });
}

function MermaidPreview({ source, onSvg }) {
  const box = useRef(null);
  const [err, setErr] = useState(null);
  useEffect(() => {
    let live = true;
    const t = setTimeout(async () => {
      try {
        const mm = await loadMermaid();
        await mm.parse(source);
        const { svg } = await mm.render(`mmd-${Math.random().toString(36).slice(2)}`, source);
        if (!live) return;
        if (box.current) box.current.innerHTML = svg; // svg from mermaid in strict mode
        setErr(null);
        onSvg?.(svg);
      } catch (e) {
        if (live) { setErr(String(e?.message || e).split("\n")[0]); onSvg?.(null); }
      }
    }, 400);
    return () => { live = false; clearTimeout(t); };
  }, [source, onSvg]);
  return (
    <div>
      <div ref={box} className="min-h-[200px] overflow-auto rounded-xl border border-slate-200 bg-white p-3 [&_svg]:max-w-full [&_svg]:h-auto" />
      {err && <p className="mt-2 text-sm text-rose-600">Diagram error: {err}</p>}
    </div>
  );
}

function DiagramsPanel({ eventId, teamId }) {
  const base = `/events/${eventId}/teams/${teamId}/diagrams`;
  const list = useLoad(() => wem.get(base), [base]);
  const [edit, setEdit] = useState(null);
  if (list.loading) return <Loading />;
  if (list.err) return <ErrorBox err={list.err} />;
  if (edit) return <DiagramEditor base={base} d={edit} onDone={() => { setEdit(null); list.reload(true); }} />;
  return (
    <div className="space-y-4">
      <Card className="p-5 flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-slate-600 max-w-xl">
          Draw use case, class, sequence, ER and flow diagrams as text. To put one in a report, write a line
          <code className="mx-1 rounded bg-slate-100 px-1">[diagram: Title]</code> in any section; the Word and PDF exports insert the picture there.
        </div>
        <Button onClick={() => setEdit({ kind: "usecase", title: "", source: TEMPLATES.usecase })}><Plus size={14} /> New diagram</Button>
      </Card>
      {list.data.length === 0 ? <p className="text-sm text-slate-500">No diagrams yet.</p> : (
        <div className="grid gap-4 md:grid-cols-2">
          {list.data.map((d) => (
            <Card key={d.id} className="p-4 cursor-pointer hover:shadow-md transition" onClick={() => setEdit(d)}>
              <div className="flex items-center justify-between gap-2">
                <b className="text-ink-900">{d.title}</b>
                <Badge tone="slate">{KIND_LABEL[d.kind] || d.kind}</Badge>
              </div>
              {d.png ? <img src={d.png} alt={d.title} className="mt-3 max-h-48 w-full object-contain" /> : <p className="mt-3 text-sm text-slate-400">No picture saved</p>}
              <p className="mt-2 text-xs text-slate-400">Updated {fmtDate(d.updated_at)}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function DiagramEditor({ base, d, onDone }) {
  const [f, setF] = useState({ kind: d.kind, title: d.title, source: d.source });
  const [svg, setSvg] = useState(null);
  const a = useAction();
  const save = async () => {
    const png = svg ? await svgToPng(svg).catch(() => null) : null;
    const body = { ...f, title: f.title.trim(), png };
    const r = await a.run(() => (d.id ? wem.put(`${base}/${d.id}`, body) : wem.post(base, body)));
    if (r) onDone();
  };
  const remove = () => {
    if (window.confirm("Delete this diagram?")) a.run(() => wem.del(`${base}/${d.id}`), { onDone });
  };
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SmallBtn onClick={onDone}>Back</SmallBtn>
        <Input className="flex-1 min-w-[200px]" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Diagram title, e.g. System use cases" aria-label="Title" maxLength={128} />
        <Select value={f.kind} onChange={(e) => {
          const kind = e.target.value;
          const untouched = Object.values(TEMPLATES).includes(f.source);
          setF({ ...f, kind, source: untouched ? TEMPLATES[kind] : f.source });
        }} aria-label="Diagram type">
          {Object.entries(KIND_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </Select>
        <Button disabled={a.busy || !f.title.trim() || !svg} onClick={save}><Save size={14} /> Save</Button>
        {d.id && <Button variant="secondary" disabled={a.busy} onClick={remove}><Trash2 size={14} /></Button>}
      </div>
      <Note msg={a.msg} />
      <div className="grid gap-4 lg:grid-cols-2">
        <TextArea rows={18} className="font-mono text-xs" value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} aria-label="Diagram source" spellCheck={false} />
        <MermaidPreview source={f.source} onSvg={setSvg} />
      </div>
      <p className="text-xs text-slate-500">Syntax follows Mermaid. Start from the template and change the names.</p>
    </div>
  );
}

// ---------------------------------------------------------------- showcase
function ShowcasePanel({ eventId, teamId }) {
  const base = `/events/${eventId}/teams/${teamId}/showcase`;
  const cur = useLoad(() => wem.get(base), [base]);
  const a = useAction();
  const [f, setF] = useState(null);
  if (cur.loading) return <Loading />;
  if (cur.err) return <ErrorBox err={cur.err} />;
  const e = cur.data;
  const v = f ?? { summary: e?.summary || "", tags: (e?.tags || []).join(", "), demo_url: e?.demo_url || "", video_url: e?.video_url || "", show_names: !!e?.show_names };
  const set = (k) => (ev) => setF({ ...v, [k]: ev.target.type === "checkbox" ? ev.target.checked : ev.target.value });
  const submit = () => a.run(() => wem.put(base, {
    summary: v.summary.trim(), tags: v.tags.split(",").map((x) => x.trim()).filter(Boolean),
    demo_url: v.demo_url.trim() || null, video_url: v.video_url.trim() || null, show_names: v.show_names,
  }), { onDone: (r) => { cur.setData(r); setF(null); }, ok: "Sent for approval. It appears publicly once the coordinator publishes it." });
  const tone = { published: "teal", pending: "amber", hidden: "slate" };
  return (
    <Card className="p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold text-ink-900">Public project showcase</h3>
        <div className="flex items-center gap-2">
          {e && <Badge tone={tone[e.status]}>{e.status}</Badge>}
          <Link to="/showcase" target="_blank" className="text-sm text-brand-600 inline-flex items-center gap-1">View showcase <ExternalLink size={12} /></Link>
        </div>
      </div>
      <p className="text-sm text-slate-500">Approved projects can be listed on the public showcase that recruiters and other colleges see. Student names are shown only if you tick the box.</p>
      <Field label="Summary (what it does and for whom)"><TextArea rows={4} value={v.summary} onChange={set("summary")} maxLength={3000} /></Field>
      <Field label="Tags, separated by commas"><Input value={v.tags} onChange={set("tags")} placeholder="ai, agriculture" /></Field>
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Demo link (https)"><Input value={v.demo_url} onChange={set("demo_url")} placeholder="https://" /></Field>
        <Field label="Video link (https)"><Input value={v.video_url} onChange={set("video_url")} placeholder="https://" /></Field>
      </div>
      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input type="checkbox" checked={v.show_names} onChange={set("show_names")} /> Show team members' names publicly (everyone in the team should agree)
      </label>
      <Button disabled={a.busy || v.summary.trim().length < 40} onClick={submit}>{e ? "Update and resubmit" : "Submit to showcase"}</Button>
      <Note msg={a.msg} />
    </Card>
  );
}
