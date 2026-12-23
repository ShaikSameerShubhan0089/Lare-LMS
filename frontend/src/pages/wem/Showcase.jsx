// Public project showcase: approved student projects that colleges chose to
// publish. No sign-in needed; names appear only where the team agreed.
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ExternalLink, Github, PlayCircle } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Card, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { ErrorBox, useLoad } from "./kit.jsx";

export default function Showcase() {
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  const tag = params.get("tag") || "";
  const qs = new URLSearchParams(Object.entries({ q: params.get("q") || "", tag, college: params.get("college") || "" }).filter(([, v]) => v)).toString();
  const list = useLoad(() => wem.get(`/public/showcase${qs ? `?${qs}` : ""}`), [qs]);
  const setParam = (k, v) => { const n = new URLSearchParams(params); if (v) n.set(k, v); else n.delete(k); setParams(n); };
  return (
    <div className="min-h-screen bg-brand-canvas px-4 py-8">
      <div className="mx-auto max-w-5xl">
        <Link to="/" className="font-display font-bold text-brand-600">LARE</Link>
        <h1 className="mt-3 font-display text-3xl font-bold text-ink-900">Student project showcase</h1>
        <p className="mt-1 text-slate-600">Final-year and hackathon projects built by students on the LARE platform and approved by their colleges.</p>
        <form className="mt-5 flex gap-2" onSubmit={(e) => { e.preventDefault(); setParam("q", q.trim()); }}>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search projects" aria-label="Search projects" />
        </form>
        {tag && (
          <p className="mt-3 text-sm">Tag: <Badge tone="brand">{tag}</Badge> <button type="button" className="ml-2 text-brand-600" onClick={() => setParam("tag", "")}>clear</button></p>
        )}
        <div className="mt-6">
          {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : list.data.length === 0 ? (
            <Card className="p-6 text-slate-600">No projects published yet.</Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {list.data.map((e) => (
                <Card key={e.id} className="p-5 flex flex-col">
                  <h2 className="font-semibold text-lg text-ink-900">{e.title}</h2>
                  <p className="text-sm text-slate-500">{e.college_name}{e.members.length ? ` · ${e.members.join(", ")}` : ""}</p>
                  <p className="mt-2 text-sm text-slate-700 flex-1">{e.summary}</p>
                  <div className="mt-3 flex flex-wrap gap-1">
                    {e.tags.map((t) => <button key={t} type="button" onClick={() => setParam("tag", t)}><Badge tone="slate">{t}</Badge></button>)}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-4 text-sm">
                    {e.demo_url && <a className="inline-flex items-center gap-1 text-brand-600" href={e.demo_url} target="_blank" rel="noopener noreferrer nofollow"><ExternalLink size={14} /> Live demo</a>}
                    {e.repo_url && <a className="inline-flex items-center gap-1 text-brand-600" href={e.repo_url} target="_blank" rel="noopener noreferrer nofollow"><Github size={14} /> Code</a>}
                    {e.video_url && <a className="inline-flex items-center gap-1 text-brand-600" href={e.video_url} target="_blank" rel="noopener noreferrer nofollow"><PlayCircle size={14} /> Video</a>}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
