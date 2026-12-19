import { useState } from "react";
import { ExternalLink, Pencil, Plus, Trash2 } from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../ui/primitives.jsx";
import { Loading, EmptyState } from "../ui/states.jsx";
import { api } from "../../lib/api.js";
import { useLoad, useAction, Note, ErrorBox, Select, TextArea } from "../../pages/wem/kit.jsx";

const KIND = { conference: "Conference", journal: "Journal", book_chapter: "Book chapter" };
const INDEXING = ["Scopus", "Web of Science", "UGC-CARE", "IEEE Xplore", "Springer", "ACM DL", "Google Scholar", "DOAJ"];
const blank = { name: "", kind: "conference", publisher: "", indexing: [], issn: "", url: "", deadline: "", fee: "", areas: "", notes: "" };

function VenueForm({ venue, onDone }) {
  const [f, setF] = useState(venue ? { ...blank, ...venue, areas: (venue.areas || []).join(", "), publisher: venue.publisher || "", issn: venue.issn || "", url: venue.url || "", deadline: venue.deadline || "", fee: venue.fee || "", notes: venue.notes || "" } : blank);
  const { busy, msg, run } = useAction();
  async function save() {
    const body = { ...f, areas: f.areas.split(",").map((x) => x.trim()).filter(Boolean), deadline: f.deadline || null };
    delete body.id; delete body.can_edit; delete body.college_id;
    const r = await run(() => (venue ? api.patchVenue(venue.id, body) : api.createVenue(body)));
    if (r) onDone(true);
  }
  return (
    <Card className="p-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Type"><Select className="w-full" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{Object.entries(KIND).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select></Field>
        <Field label="Publisher"><Input value={f.publisher} onChange={(e) => setF({ ...f, publisher: e.target.value })} /></Field>
        <Field label="Submission deadline"><Input type="date" value={f.deadline} onChange={(e) => setF({ ...f, deadline: e.target.value })} /></Field>
        <Field label="ISSN / ISBN"><Input value={f.issn} onChange={(e) => setF({ ...f, issn: e.target.value })} /></Field>
        <Field label="Fee"><Input value={f.fee} onChange={(e) => setF({ ...f, fee: e.target.value })} /></Field>
        <Field label="Website"><Input value={f.url} placeholder="https://" onChange={(e) => setF({ ...f, url: e.target.value })} /></Field>
        <Field label="Areas (comma separated)"><Input value={f.areas} onChange={(e) => setF({ ...f, areas: e.target.value })} /></Field>
      </div>
      <div className="mt-3 flex flex-wrap gap-3 text-sm">
        {INDEXING.map((i) => (
          <label key={i} className="flex items-center gap-1.5 text-ink-800"><input type="checkbox" checked={f.indexing.includes(i)}
            onChange={(e) => setF({ ...f, indexing: e.target.checked ? [...f.indexing, i] : f.indexing.filter((x) => x !== i) })} /> {i}</label>
        ))}
      </div>
      <Field label="Notes for students"><TextArea rows={2} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
      <Note msg={msg} />
      <div className="mt-3 flex gap-2"><Button disabled={busy || f.name.trim().length < 3} onClick={save}>Save venue</Button><Button variant="ghost" onClick={() => onDone(false)}>Cancel</Button></div>
    </Card>
  );
}

export default function Venues({ manage }) {
  const [q, setQ] = useState("");
  const list = useLoad(() => api.venues(), []);
  const [edit, setEdit] = useState(null);
  const { busy, msg, run } = useAction();
  if (edit) return <VenueForm venue={edit === "new" ? null : edit} onDone={(ch) => { setEdit(null); if (ch) list.reload(true); }} />;
  const today = new Date().toISOString().slice(0, 10);
  const items = (list.data || []).filter((v) => !q || `${v.name} ${v.publisher || ""} ${v.areas.join(" ")}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="min-w-[200px] flex-1"><Input placeholder="Search venues" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        {manage && <Button onClick={() => setEdit("new")}><Plus size={15} /> Add venue</Button>}
      </div>
      <Note msg={msg} />
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : !items.length ? (
        <EmptyState title="No venues yet" hint={manage ? "Add journals and conferences you recommend." : "Your college's research cell will list recommended journals and conferences here."} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {items.map((v) => (
            <Card key={v.id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-medium text-ink-900">{v.name}</div>
                  <div className="text-xs text-slate-500">{KIND[v.kind]}{v.publisher ? ` · ${v.publisher}` : ""}{v.fee ? ` · Fee ${v.fee}` : ""}</div>
                </div>
                {v.deadline && <Badge tone={v.deadline < today ? "slate" : "amber"}>{v.deadline < today ? "Closed" : `Due ${v.deadline}`}</Badge>}
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">{v.indexing.map((i) => <Badge key={i} tone="teal">{i}</Badge>)}{v.areas.map((a) => <Badge key={a} tone="slate">{a}</Badge>)}</div>
              {v.notes && <p className="mt-2 text-sm text-slate-600">{v.notes}</p>}
              <div className="mt-2 flex items-center gap-2">
                {v.url && <a href={v.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-brand-600"><ExternalLink size={12} /> Website</a>}
                {manage && v.can_edit && (
                  <span className="ml-auto flex gap-1">
                    <Button size="sm" variant="ghost" aria-label={`Edit ${v.name}`} onClick={() => setEdit(v)}><Pencil size={14} /></Button>
                    <Button size="sm" variant="ghost" aria-label={`Delete ${v.name}`} disabled={busy} onClick={() => window.confirm(`Delete ${v.name}?`) && run(() => api.deleteVenue(v.id)).then(() => list.reload(true))}><Trash2 size={14} /></Button>
                  </span>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
