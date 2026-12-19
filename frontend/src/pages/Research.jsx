import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, BookmarkPlus, BookmarkCheck, ExternalLink, Trash2, Sparkles, Copy, FileDown, Plus, FileText } from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { api, downloadFile } from "../lib/api.js";
import PaperWorkspace, { StatusBadge, PUB_STATUS } from "../components/research/PaperWorkspace.jsx";
import Venues from "../components/research/Venues.jsx";
import { Tabs, Note, Select, TextArea, useLoad, useAction, ErrorBox, fmtDate } from "./wem/kit.jsx";

const READ = { to_read: "To read", reading: "Reading", done: "Read" };

function SearchTab() {
  const [f, setF] = useState({ q: "", year_from: "", oa: false });
  const [res, setRes] = useState(null);
  const [page, setPage] = useState(1);
  const [saved, setSaved] = useState({});
  const [open, setOpen] = useState(null);
  const { busy, msg, run } = useAction();
  async function go(p = 1) {
    const r = await run(() => api.litSearch({ q: f.q.trim(), year_from: f.year_from, oa: f.oa ? "1" : "", page: p }));
    if (r) { setRes(r); setPage(p); }
  }
  async function save(x) {
    const r = await run(() => api.saveToLibrary({ ...x, oa_url: undefined, saved: undefined }));
    if (r) setSaved({ ...saved, [x.external_id]: true });
  }
  return (
    <div>
      <Card className="p-4">
        <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); go(1); }}>
          <div className="min-w-[240px] flex-1"><Field label="Topic or keywords"><Input value={f.q} placeholder="e.g. crop disease detection deep learning" onChange={(e) => setF({ ...f, q: e.target.value })} /></Field></div>
          <div className="w-32"><Field label="From year"><Input type="number" min="1950" max="2100" value={f.year_from} onChange={(e) => setF({ ...f, year_from: e.target.value })} /></Field></div>
          <label className="mb-3 flex items-center gap-2 text-sm text-ink-800"><input type="checkbox" checked={f.oa} onChange={(e) => setF({ ...f, oa: e.target.checked })} /> Free to read only</label>
          <Button type="submit" disabled={busy || f.q.trim().length < 3}><Search size={15} /> Search</Button>
        </form>
        <p className="mt-2 text-xs text-slate-500">Searches the OpenAlex index of 250 million scholarly works. Only your search words are sent.</p>
      </Card>
      <Note msg={msg} />
      {busy && !res && <Loading label="Searching…" />}
      {res && (
        <div className="mt-4">
          <div className="mb-2 text-sm text-slate-500">{res.total?.toLocaleString() ?? res.items.length} results from {res.source}</div>
          {!res.items.length ? <EmptyState title="No papers found" hint="Try fewer or broader keywords." /> : (
            <div className="space-y-2">
              {res.items.map((x) => {
                const isSaved = x.saved || saved[x.external_id];
                return (
                  <Card key={x.external_id} className="p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <button type="button" className="text-left font-medium text-ink-900 hover:text-brand-600" onClick={() => setOpen(open === x.external_id ? null : x.external_id)}>{x.title}</button>
                        <div className="mt-0.5 text-xs text-slate-500">{x.authors.slice(0, 4).join(", ")}{x.authors.length > 4 ? " et al." : ""}{x.year ? ` · ${x.year}` : ""}{x.venue ? ` · ${x.venue}` : ""}</div>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {x.citations != null && <Badge tone="slate">{x.citations} citations</Badge>}
                          {x.oa_url && <a href={x.oa_url} target="_blank" rel="noreferrer"><Badge tone="teal">Free PDF</Badge></a>}
                          {x.url && <a href={x.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-brand-600"><ExternalLink size={12} /> Open</a>}
                        </div>
                      </div>
                      <Button size="sm" variant={isSaved ? "ghost" : "secondary"} disabled={busy || isSaved} onClick={() => save(x)}>
                        {isSaved ? <><BookmarkCheck size={14} /> Saved</> : <><BookmarkPlus size={14} /> Save</>}
                      </Button>
                    </div>
                    {open === x.external_id && <p className="mt-3 text-sm text-ink-800">{x.abstract || "No abstract available."}</p>}
                  </Card>
                );
              })}
              <div className="flex justify-center gap-2 pt-2">
                <Button size="sm" variant="ghost" disabled={busy || page <= 1} onClick={() => go(page - 1)}>Previous</Button>
                <span className="self-center text-sm text-slate-500">Page {page}</span>
                <Button size="sm" variant="ghost" disabled={busy || res.items.length < 20 || page >= 10} onClick={() => go(page + 1)}>Next</Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function LibraryRow({ x, onChanged }) {
  const [notes, setNotes] = useState(x.notes || "");
  const [tags, setTags] = useState(x.tags.join(", "));
  const [open, setOpen] = useState(false);
  const { busy, msg, setMsg, run } = useAction();
  const copy = (t) => navigator.clipboard?.writeText(t).then(() => setMsg({ ok: true, text: "Copied" }));
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <button type="button" className="text-left font-medium text-ink-900 hover:text-brand-600" onClick={() => setOpen((v) => !v)}>{x.title}</button>
          <div className="text-xs text-slate-500">{x.authors.slice(0, 4).join(", ")}{x.year ? ` · ${x.year}` : ""}{x.venue ? ` · ${x.venue}` : ""}</div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">{x.tags.map((t) => <Badge key={t} tone="slate">{t}</Badge>)}</div>
        </div>
        <Select value={x.read_status} aria-label="Reading status" onChange={(e) => run(() => api.patchLibrary(x.id, { read_status: e.target.value })).then(onChanged)} className="!h-9 text-sm">
          {Object.entries(READ).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </Select>
      </div>
      {open && (
        <div className="mt-3 space-y-3">
          {x.abstract && <p className="text-sm text-ink-800">{x.abstract}</p>}
          {x.summary?.length > 0 && <ul className="list-disc space-y-1 rounded-lg bg-brand-500/5 p-3 pl-7 text-sm text-ink-800">{x.summary.map((p, i) => <li key={i}>{p}</li>)}</ul>}
          <div className="grid gap-2 sm:grid-cols-[1fr_200px]">
            <TextArea rows={3} placeholder="Your notes: key idea, method, what you can use" value={notes} onChange={(e) => setNotes(e.target.value)} />
            <Input placeholder="Tags" value={tags} onChange={(e) => setTags(e.target.value)} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy} onClick={() => run(() => api.patchLibrary(x.id, { notes, tags: tags.split(",").map((t) => t.trim()).filter(Boolean) }), { ok: "Saved" }).then(onChanged)}>Save notes</Button>
            {x.abstract && <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => api.summariseLibrary(x.id)).then(onChanged)}><Sparkles size={14} /> Key points</Button>}
            <Button size="sm" variant="ghost" onClick={() => copy(x.cite_ieee)}><Copy size={14} /> IEEE</Button>
            <Button size="sm" variant="ghost" onClick={() => copy(x.cite_apa)}><Copy size={14} /> APA</Button>
            {x.url && <Button size="sm" variant="ghost" as="a" href={x.url} target="_blank" rel="noreferrer"><ExternalLink size={14} /> Open</Button>}
            <Button size="sm" variant="ghost" aria-label="Remove from library" disabled={busy} onClick={() => window.confirm("Remove from your library?") && run(() => api.deleteLibrary(x.id)).then(onChanged)}><Trash2 size={14} /></Button>
          </div>
          <Note msg={msg} />
        </div>
      )}
    </Card>
  );
}

function LibraryTab() {
  const [f, setF] = useState({ q: "", tag: "" });
  const lib = useLoad(() => api.library(f), [f.q, f.tag]);
  const [err, setErr] = useState(null);
  const data = lib.data;
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="min-w-[200px] flex-1"><Input placeholder="Search your library" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} /></div>
        <Select value={f.tag} onChange={(e) => setF({ ...f, tag: e.target.value })}>
          <option value="">All tags</option>{(data?.tags || []).map((t) => <option key={t} value={t}>{t}</option>)}
        </Select>
        <Button variant="secondary" disabled={!data?.count} onClick={() => downloadFile(`/lms/v1/research/library/bibtex${f.tag ? `?tag=${encodeURIComponent(f.tag)}` : ""}`, "library.bib").catch(setErr)}><FileDown size={15} /> BibTeX</Button>
      </div>
      <ErrorBox err={err} />
      {lib.loading && !data ? <Loading /> : lib.err ? <ErrorBox err={lib.err} /> : !data.items.length ? (
        <EmptyState title={data.count ? "Nothing matches" : "Your library is empty"} hint="Search for papers and save the useful ones. Add notes as you read." />
      ) : (
        <div className="space-y-2">{data.items.map((x) => <LibraryRow key={x.id} x={x} onChanged={() => lib.reload(true)} />)}</div>
      )}
    </div>
  );
}

function PapersTab({ onOpen }) {
  const list = useLoad(() => api.papers(), []);
  const tpls = useLoad(() => api.paperTemplates(), []);
  const [f, setF] = useState({ title: "", template: "ieee", area: "" });
  const [adding, setAdding] = useState(false);
  const { busy, msg, run } = useAction();
  async function create() {
    const r = await run(() => api.createPaper({ ...f, title: f.title.trim(), area: f.area.trim() || null }));
    if (r) onOpen(r.id);
  }
  return (
    <div>
      <div className="mb-3 flex justify-end"><Button onClick={() => setAdding((v) => !v)}><Plus size={15} /> {adding ? "Close" : "New paper"}</Button></div>
      {adding && (
        <Card className="mb-4 p-5">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="sm:col-span-3"><Field label="Working title"><Input value={f.title} maxLength={500} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
            <Field label="Template">
              <Select className="w-full" value={f.template} onChange={(e) => setF({ ...f, template: e.target.value })}>
                {(tpls.data || [{ key: "ieee", label: "IEEE conference paper" }]).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
              </Select>
            </Field>
            <Field label="Research area"><Input value={f.area} placeholder="e.g. Computer vision" onChange={(e) => setF({ ...f, area: e.target.value })} /></Field>
          </div>
          <p className="mt-2 text-xs text-slate-500">{(tpls.data || []).find((t) => t.key === f.template)?.sections.map((s) => s.title).join(" · ")}</p>
          <Note msg={msg} />
          <Button className="mt-3" disabled={busy || f.title.trim().length < 5} onClick={create}>Create paper</Button>
        </Card>
      )}
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : !list.data.length ? (
        <EmptyState title="No papers yet" hint="Start a paper from a template. Add co-authors and send it to a guide when it is ready." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {list.data.map((p) => (
            <button key={p.id} type="button" className="text-left" onClick={() => onOpen(p.id)}>
              <Card className="h-full p-4 transition hover:-translate-y-0.5 hover:shadow-lg">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-start gap-2.5"><FileText size={18} className="mt-0.5 shrink-0 text-brand-500" /><span className="font-medium text-ink-900">{p.title}</span></div>
                  <StatusBadge status={p.status} />
                </div>
                <div className="mt-2 text-xs text-slate-500">{p.template_label} · {p.words} words · {p.references} references · updated {fmtDate(p.updated_at, false)}</div>
                <div className="mt-1 text-xs text-slate-500">{p.authors.map((a) => a.name).join(", ")}{p.guide_name ? ` · Guide: ${p.guide_name}` : ""}</div>
                {p.publication && <div className="mt-2"><Badge tone={p.publication.status === "published" ? "teal" : "brand"}>{PUB_STATUS[p.publication.status]} · {p.publication.venue}</Badge></div>}
              </Card>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

const TABS = [["search", "Literature search"], ["library", "My library"], ["papers", "My papers"], ["venues", "Journals & conferences"]];

export default function Research() {
  const [sp, setSp] = useSearchParams();
  const paper = sp.get("paper");
  const tab = TABS.some(([k]) => k === sp.get("tab")) ? sp.get("tab") : "search";
  if (paper) return <PaperWorkspace id={paper} onBack={() => setSp({ tab: "papers" })} />;
  return (
    <div>
      <PageHeader eyebrow="Research" title="Research Studio" subtitle="Find and read papers, write your own with a guide, and track it to publication." />
      <Tabs tabs={TABS} value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} />
      {tab === "search" && <SearchTab />}
      {tab === "library" && <LibraryTab />}
      {tab === "papers" && <PapersTab onOpen={(id) => setSp({ paper: id })} />}
      {tab === "venues" && <Venues />}
    </div>
  );
}
