// Poster Studio: a college's posters, photo library and letterhead. Only LARE
// and that college's staff reach it; each college sees only its own work.
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Copy, LayoutTemplate, Palette, Plus, Sparkles, Square, Trash2, Upload, X } from "lucide-react";
import { api, wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, Select, Tabs, TextArea, useAction, useLoad } from "./kit.jsx";
import { Library, PhotoPicker, PosterPreview } from "./studio/parts.jsx";
import { shrinkFile, thumbnail } from "./studio/render.js";

const fmt = (d) => (d ? new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "");

export function useStudio() {
  const home = useLoad(() => wem.get("/studio"));
  const colleges = useLoad(() => api.colleges().catch(() => []));
  const named = Array.isArray(colleges.data) ? colleges.data : colleges.data?.items || [];
  const list = home.data?.any_college
    ? named.map((c) => ({ id: c.id, name: c.name, can_brand: true }))
    : (home.data?.colleges || []).map((c) => ({ id: c.college_id, name: named.find((n) => n.id === c.college_id)?.name || c.name || c.college_id, can_brand: c.can_brand }));
  return { home, list, loading: home.loading || colleges.loading };
}

export default function Studio() {
  const { user } = useAuth();
  const { home, list, loading } = useStudio();
  const [cid, setCid] = useState(() => sessionStorage.getItem("studio.college") || "");
  const college = list.find((c) => c.id === cid) || list[0];
  const [tab, setTab] = useState("posters");
  useEffect(() => { if (college) sessionStorage.setItem("studio.college", college.id); }, [college]);

  if (loading) return <Loading />;
  if (home.err || !college) {
    return (
      <div>
        <PageHeader title="Poster Studio" />
        <Card className="p-5 text-sm text-slate-600">The Poster Studio is for LARE and college staff. Each college sees only its own posters, photos and letterhead.</Card>
      </div>
    );
  }
  const me = { user: user?.id, all: college.can_brand };
  return (
    <div>
      <PageHeader title="Poster Studio" eyebrow="Workshops & events"
        subtitle="Design posters, banners and social posts on the college's letterhead and colours, from a layout or by describing it to the AI."
        right={list.length > 1 ? (
          <Select value={college.id} onChange={(e) => setCid(e.target.value)} aria-label="College">
            {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        ) : <span className="text-sm font-semibold text-slate-700">{college.name}</span>} />
      <Tabs value={tab} onChange={setTab} tabs={[["posters", "Posters"], ["photos", "Photo library"], ["brand", "Letterhead & logo"]]} />
      <div className="mt-4">
        {tab === "posters" && <Posters key={college.id} cid={college.id} catalogue={home.data} />}
        {tab === "photos" && <Card className="p-5"><Library key={college.id} cid={college.id} me={me} /></Card>}
        {tab === "brand" && <BrandForm key={college.id} cid={college.id} />}
      </div>
    </div>
  );
}

function Posters({ cid, catalogue }) {
  const nav = useNavigate();
  const [eventId, setEventId] = useState("");
  const [open, setOpen] = useState(false);
  const events = useLoad(() => wem.get("/events").then((r) => (r || []).filter((e) => e.college_id === cid)).catch(() => []), [cid]);
  const posters = useLoad(() => wem.get(`/studio/colleges/${cid}/posters${eventId ? `?event_id=${eventId}` : ""}`), [cid, eventId]);
  const { msg, run } = useAction();
  const sizeLabel = (k) => catalogue.sizes.find((s) => s.key === k)?.label || k;
  const evName = (id) => (events.data || []).find((e) => e.id === id)?.name;
  return (
    <div>
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <Button onClick={() => setOpen(true)}><Plus size={16} /> New poster</Button>
        <Field label="Activity">
          <Select value={eventId} onChange={(e) => setEventId(e.target.value)}>
            <option value="">All posters</option>
            {(events.data || []).map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </Select>
        </Field>
      </div>
      <Note msg={msg} />
      {posters.loading ? <Loading /> : !(posters.data || []).length ? (
        <Card className="p-8 text-center">
          <Palette className="mx-auto text-slate-300" size={40} />
          <p className="mt-2 font-semibold">No posters yet</p>
          <p className="text-sm text-slate-500">Start from a layout made from the activity's details, describe the poster to the AI, or start blank.</p>
          <Button className="mt-4" onClick={() => setOpen(true)}><Plus size={16} /> New poster</Button>
        </Card>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
          {posters.data.map((p) => (
            <Card key={p.id} className="p-2.5 flex flex-col">
              <Link to={`/wem/studio/posters/${p.id}`} className="block bg-slate-50 rounded-md overflow-hidden">
                {p.thumb ? <img src={p.thumb} alt="" className="w-full object-contain max-h-64 mx-auto" /> : <div className="aspect-[3/4] grid place-items-center text-slate-300"><Square /></div>}
              </Link>
              <Link to={`/wem/studio/posters/${p.id}`} className="mt-2 font-semibold text-sm leading-snug hover:text-brand-600 line-clamp-2">{p.title}</Link>
              <span className="text-xs text-slate-500">{sizeLabel(p.size)} · {fmt(p.updated_at)}</span>
              {p.event_id && evName(p.event_id) && <span className="text-xs text-slate-500 truncate">{evName(p.event_id)}</span>}
              <span className="mt-auto pt-2 flex gap-3 text-xs">
                <button type="button" className="inline-flex items-center gap-1 text-brand-600" onClick={() => run(async () => { const c = await wem.post(`/studio/posters/${p.id}/copy`); nav(`/wem/studio/posters/${c.id}`); return c; })}><Copy size={12} /> Copy</button>
                {p.can_edit && <button type="button" className="inline-flex items-center gap-1 text-rose-600" onClick={() => window.confirm(`Delete "${p.title}"?`) && run(() => wem.del(`/studio/posters/${p.id}`), { onDone: posters.reload })}><Trash2 size={12} /> Delete</button>}
              </span>
            </Card>
          ))}
        </div>
      )}
      {open && <NewPoster cid={cid} catalogue={catalogue} events={events.data || []} eventId={eventId} onClose={() => setOpen(false)}
                          onCreated={(p) => nav(`/wem/studio/posters/${p.id}`)} />}
    </div>
  );
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-start sm:items-center justify-center p-2 sm:p-6 overflow-y-auto" role="dialog" aria-modal="true" aria-label={title}>
      <div className={`w-full ${wide ? "max-w-5xl" : "max-w-xl"} rounded-2xl bg-surface shadow-xl`}>
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h2 className="font-bold text-ink-900">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md p-1 hover:bg-slate-100"><X size={18} /></button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

const joinLink = (ev) => (ev?.invite_code ? `${window.location.origin}/wem/join/${ev.invite_code}` : "");

// New poster from a layout, from the AI, or blank. Also used by the editor's "Redesign".
export function NewPoster({ cid, catalogue, events, eventId = "", onClose, onCreated, onDesign, initialSize = "a4" }) {
  const brand = useLoad(() => wem.get(`/studio/colleges/${cid}/brand`), [cid]);
  const [mode, setMode] = useState("layout");
  const [size, setSize] = useState(initialSize);
  const [ev, setEv] = useState(eventId);
  const [photos, setPhotos] = useState([]);
  const [desc, setDesc] = useState("");
  const [style, setStyle] = useState("classic");
  const event = events.find((e) => e.id === ev);
  const [det, setDet] = useState({});
  const details = useMemo(() => ({ link: joinLink(event), ...det }), [event, det]);
  const [previews, setPreviews] = useState(null);
  const [ai, setAi] = useState(null);
  const { busy, msg, run } = useAction();
  const setD = (k) => (e) => setDet({ ...det, [k]: e.target.value });
  const body = (extra) => ({ size, event_id: ev || undefined, asset_ids: photos, details: Object.fromEntries(Object.entries(details).filter(([, v]) => v)), description: desc, ...extra });

  useEffect(() => {
    if (mode !== "layout") return undefined;
    let live = true;
    const t = setTimeout(() => {
      Promise.all(catalogue.styles.map((st) => wem.post(`/studio/colleges/${cid}/design`, body({ style: st.key })).then((r) => ({ ...r, style: st.key }))))
        .then((r) => live && setPreviews(r)).catch(() => live && setPreviews([]));
    }, 450);
    return () => { live = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, size, ev, photos.join(","), JSON.stringify(det), cid]);

  const finish = (design, source) => run(async () => {
    if (onDesign) { onDesign(design.doc, size); onClose(); return design; }
    const thumb = await thumbnail(design.doc, brand.data).catch(() => undefined);
    const p = await wem.post(`/studio/colleges/${cid}/posters`, { title: design.title, size, doc: design.doc, event_id: ev || undefined, source, thumb });
    onCreated(p);
    return p;
  });
  const blank = () => finish({ title: event ? `${event.name} poster` : "Untitled poster", doc: { bg: { color: "#ffffff" }, elements: [] } }, "blank");

  return (
    <Modal title={onDesign ? "Redesign this poster" : "New poster"} onClose={onClose} wide>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,22rem)_1fr]">
        <div className="space-y-3">
          <div className="grid grid-cols-3 gap-2">
            {[["layout", LayoutTemplate, "Layouts"], ["ai", Sparkles, "Describe it (AI)"], ["blank", Square, "Blank"]].map(([k, Icon, l]) => (
              <button key={k} type="button" onClick={() => setMode(k)}
                      className={`rounded-xl px-2 py-2.5 text-xs font-semibold ring-1 ring-inset flex flex-col items-center gap-1 ${mode === k ? "bg-brand-600 text-white ring-brand-600" : "ring-slate-200 hover:ring-slate-300"}`}>
                <Icon size={18} /> {l}
              </button>
            ))}
          </div>
          <Field label="Size">
            <Select value={size} onChange={(e) => setSize(e.target.value)}>
              {catalogue.sizes.map((s) => <option key={s.key} value={s.key}>{s.label} · {s.w}×{s.h}</option>)}
            </Select>
          </Field>
          <Field label="Activity" hint="Its name, dates, venue and join link fill the poster.">
            <Select value={ev} onChange={(e) => { setEv(e.target.value); setDet({}); }}>
              <option value="">Not for a listed activity</option>
              {events.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
            </Select>
          </Field>
          {mode !== "blank" && (
            <details className="rounded-lg ring-1 ring-slate-200 px-3 py-2" open={!ev}>
              <summary className="cursor-pointer text-sm font-semibold">Poster details</summary>
              <div className="grid gap-2 mt-2">
                <Input placeholder={event?.name || "Title"} value={det.title || ""} onChange={setD("title")} aria-label="Title" />
                <Input placeholder="Dates, e.g. 12 - 14 Feb 2027" value={det.dates || ""} onChange={setD("dates")} aria-label="Dates" />
                <Input placeholder="Time, e.g. 10:00 AM" value={det.time || ""} onChange={setD("time")} aria-label="Time" />
                <Input placeholder={event?.venue || "Venue"} value={det.venue || ""} onChange={setD("venue")} aria-label="Venue" />
                <Input placeholder="Organised by" value={det.organiser || ""} onChange={setD("organiser")} aria-label="Organised by" />
                <Input placeholder="Chief guest / resource person" value={det.guest || ""} onChange={setD("guest")} aria-label="Chief guest" />
                <Input placeholder="Registration link (QR code)" value={details.link || ""} onChange={setD("link")} aria-label="Registration link" />
              </div>
            </details>
          )}
          {mode === "ai" && (
            <Field label="Describe the poster" hint="The mood, what to highlight, the audience. The AI uses only the details above for dates, venue and names.">
              <TextArea value={desc} onChange={(e) => setDesc(e.target.value)} className="min-h-[96px]"
                        placeholder="A bold, modern poster for a 3-day hands-on AI and ML workshop for 3rd-year CSE students; highlight the industry trainer and certificates." />
            </Field>
          )}
          {mode === "ai" && (
            <Field label="Style hint">
              <Select value={style} onChange={(e) => setStyle(e.target.value)}>
                {catalogue.styles.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
              </Select>
            </Field>
          )}
        </div>
        <div className="min-w-0">
          {mode !== "blank" && (
            <div className="mb-4">
              <div className="text-sm font-semibold mb-1">Photos for the poster</div>
              <PhotoPicker cid={cid} selected={photos} onChange={setPhotos} max={4} />
            </div>
          )}
          {mode === "layout" && (
            <div>
              <div className="text-sm font-semibold mb-2">Pick a layout</div>
              {!previews ? <p className="text-sm text-slate-500">Making layouts…</p> : (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  {previews.map((p) => (
                    <button key={p.style} type="button" disabled={busy} onClick={() => finish(p, "template")}
                            className="group text-left rounded-lg p-1.5 ring-1 ring-slate-200 hover:ring-brand-600 disabled:opacity-60">
                      <PosterPreview doc={p.doc} brand={brand.data} width={240} fluid />
                      <span className="mt-1 block text-xs font-semibold capitalize group-hover:text-brand-600">{p.style}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
          {mode === "ai" && (
            <div>
              <Button disabled={busy || !desc.trim()} onClick={() => run(async () => { setAi(null); const r = await wem.post(`/studio/colleges/${cid}/design`, body({ mode: "ai", style })); setAi(r); return r; })}>
                <Sparkles size={16} /> {busy && !ai ? "Designing…" : ai ? "Try again" : "Design it"}
              </Button>
              {ai && (
                <div className="mt-3 flex flex-wrap items-start gap-4">
                  <PosterPreview doc={ai.doc} brand={brand.data} width={260} />
                  <div className="space-y-2 max-w-xs">
                    {ai.note ? <p className="text-sm text-amber-700">{ai.note}</p> : <p className="text-sm text-teal-700">Designed by the AI from your description and photos.</p>}
                    <Button disabled={busy} onClick={() => finish(ai, "ai")}>{onDesign ? "Use this design" : "Open in editor"}</Button>
                  </div>
                </div>
              )}
            </div>
          )}
          {mode === "blank" && (
            <div className="text-sm text-slate-600 space-y-3">
              <p>An empty canvas. Add text, shapes, photos, the college logo and a QR code in the editor.</p>
              <Button disabled={busy} onClick={blank}>{onDesign ? "Clear the canvas" : "Create blank poster"}</Button>
            </div>
          )}
          <Note msg={msg} />
        </div>
      </div>
    </Modal>
  );
}

function BrandForm({ cid }) {
  const b = useLoad(() => wem.get(`/studio/colleges/${cid}/brand`), [cid]);
  const [f, setF] = useState(null);
  const { busy, msg, run } = useAction();
  useEffect(() => { if (b.data) setF(b.data); }, [b.data]);
  if (!f) return <Loading />;
  const ro = !f.can_edit;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const pick = (key, opts) => async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const r = await shrinkFile(file, opts);
    setF((x) => ({ ...x, [key]: r.data_url }));
  };
  const save = () => run(() => {
    const out = { college_name: f.college_name, tagline: f.tagline, accreditation: f.accreditation, address: f.address, contact: f.contact,
      primary_color: f.primary_color, accent_color: f.accent_color, use_letterhead: f.use_letterhead };
    if (f.letterhead !== b.data.letterhead) out.letterhead = f.letterhead || "";
    if (f.logo !== b.data.logo) out.logo = f.logo || "";
    return wem.put(`/studio/colleges/${cid}/brand`, out);
  }, { ok: "Saved. Letters, circulars, activity files and posters now use it.", onDone: b.reload });
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <Card className="p-5">
        <fieldset disabled={ro} className="space-y-3 min-w-0">
          {ro && <p className="text-sm text-slate-500">The Principal, Dean or college admin set the letterhead. You can see it here.</p>}
          <Field label="College name"><Input value={f.college_name || ""} onChange={set("college_name")} /></Field>
          <Field label="Line under the name" hint="e.g. Autonomous · Affiliated to JNTUH · Approved by AICTE"><Input value={f.tagline || ""} onChange={set("tagline")} /></Field>
          <Field label="Accreditation" hint="e.g. NAAC A+ · NBA accredited (CSE, ECE)"><Input value={f.accreditation || ""} onChange={set("accreditation")} /></Field>
          <Field label="Address"><Input value={f.address || ""} onChange={set("address")} /></Field>
          <Field label="Phone · email · website"><Input value={f.contact || ""} onChange={set("contact")} /></Field>
          <div className="flex flex-wrap gap-4">
            <label className="text-sm flex items-center gap-2">Main colour <input type="color" value={f.primary_color} onChange={set("primary_color")} className="h-8 w-12 rounded" /></label>
            <label className="text-sm flex items-center gap-2">Accent <input type="color" value={f.accent_color} onChange={set("accent_color")} className="h-8 w-12 rounded" /></label>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <div className="text-sm font-semibold mb-1">Logo</div>
              <div className="h-24 rounded-lg ring-1 ring-slate-200 bg-slate-50 grid place-items-center overflow-hidden">
                {f.logo ? <img src={f.logo} alt="College logo" className="max-h-20 max-w-full object-contain" /> : <span className="text-xs text-slate-400">No logo</span>}
              </div>
              {!ro && <div className="mt-1 flex gap-3 text-sm">
                <label className="inline-flex items-center gap-1 text-brand-600 cursor-pointer"><Upload size={13} /> Upload<input type="file" accept="image/png,image/jpeg" className="hidden" onChange={pick("logo", { max: 600 })} /></label>
                {f.logo && <button type="button" className="text-rose-600" onClick={() => setF({ ...f, logo: null })}>Remove</button>}
              </div>}
            </div>
            <div>
              <div className="text-sm font-semibold mb-1">Letterhead header (optional)</div>
              <div className="h-24 rounded-lg ring-1 ring-slate-200 bg-slate-50 grid place-items-center overflow-hidden">
                {f.letterhead ? <img src={f.letterhead} alt="Letterhead" className="max-h-20 max-w-full object-contain" /> : <span className="text-xs text-slate-400 px-2 text-center">Scan or export the top strip of your letterhead</span>}
              </div>
              {!ro && <div className="mt-1 flex gap-3 text-sm">
                <label className="inline-flex items-center gap-1 text-brand-600 cursor-pointer"><Upload size={13} /> Upload<input type="file" accept="image/png,image/jpeg" className="hidden" onChange={pick("letterhead", { max: 2400, type: "image/jpeg", quality: 0.9, white: true })} /></label>
                {f.letterhead && <button type="button" className="text-rose-600" onClick={() => setF({ ...f, letterhead: null })}>Remove</button>}
              </div>}
            </div>
          </div>
          <label className="text-sm flex items-center gap-2"><input type="checkbox" checked={f.use_letterhead} onChange={set("use_letterhead")} /> Use the letterhead image on letters and circulars (else the logo, name and address are set as a header)</label>
          {!ro && <Button disabled={busy} onClick={save}>Save letterhead</Button>}
          <Note msg={msg} />
        </fieldset>
      </Card>
      <Card className="p-5">
        <div className="text-sm font-semibold mb-3">How letters and circulars will look</div>
        <div className="rounded-lg bg-white ring-1 ring-slate-200 shadow-sm p-5 text-[13px] text-slate-700">
          {f.use_letterhead && f.letterhead ? <img src={f.letterhead} alt="" className="w-full object-contain max-h-28" /> : (
            <div className="relative text-center min-h-[64px]">
              {f.logo && <img src={f.logo} alt="" className="absolute left-0 top-0 h-14 w-14 object-contain" />}
              <div className="font-bold text-base" style={{ color: f.primary_color }}>{f.college_name || "College name"}</div>
              {f.tagline && <div className="italic text-xs text-slate-500">{f.tagline}</div>}
              {f.accreditation && <div className="italic text-xs text-slate-500">{f.accreditation}</div>}
              {f.address && <div className="text-xs text-slate-500">{f.address}</div>}
              {f.contact && <div className="text-xs text-slate-500">{f.contact}</div>}
            </div>
          )}
          <div className="text-center text-xs text-slate-500 mt-1">Department of Computer Science and Engineering</div>
          <div className="mt-1.5 border-t-2" style={{ borderColor: f.primary_color }} />
          <div className="mt-0.5 border-t" style={{ borderColor: f.accent_color }} />
          <div className="mt-4 flex justify-between text-xs"><span>Ref: CSE/WS/2027/014</span><span>Date: 12 Jan 2027</span></div>
          <div className="mt-3 text-xs leading-relaxed text-slate-500">To,<br />The Principal …<br /><br />Subject: Permission to conduct a workshop …</div>
        </div>
        <p className="mt-3 text-xs text-slate-500">Used on the permission letter, circular, invitation and thank-you letters, the activity-file cover and the poster layouts. <Badge tone="teal">Only this college</Badge></p>
      </Card>
    </div>
  );
}
