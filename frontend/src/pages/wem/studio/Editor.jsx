// Poster editor: drag, resize and rotate text, photos, shapes, the college
// logo and QR codes on a canvas; undo / redo; save; download PNG, JPEG or a
// print PDF; add the finished poster to the activity's IQAC file.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlignCenter, AlignLeft, AlignRight, ArrowDown, ArrowLeft, ArrowUp, Bold, Circle, Copy, Download, FileCheck2, Image as ImageIcon,
  Italic, Lock, Minus, QrCode, Redo2, RectangleHorizontal, Save, Shapes, Sparkles, Square, Stamp, Trash2, Type, Undo2, Unlock,
} from "lucide-react";
import { wem, wemFetch } from "../../../lib/api.js";
import { Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { Loading } from "../../../components/ui/states.jsx";
import { ErrorBox, Note, Select, TextArea, useAction, useLoad } from "../kit.jsx";
import { Modal, NewPoster } from "../Studio.jsx";
import { PhotoPicker } from "./parts.jsx";
import { FONT_LABEL, drawPoster, exportImage, loadAll, loadSrc, newId, thumbnail } from "./render.js";

const HANDLES = [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]];
const rad = (d) => (d * Math.PI) / 180;
const r1 = (v) => Math.round(v * 10) / 10;
const typing = (el) => el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);

function useHistory(initial) {
  const [state, setState] = useState({ past: [], now: initial, future: [] });
  const set = useCallback((next, { push = true } = {}) => setState((s) => {
    const value = typeof next === "function" ? next(s.now) : next;
    if (value === s.now) return s;
    return push ? { past: [...s.past.slice(-79), s.now], now: value, future: [] } : { ...s, now: value };
  }), []);
  const mark = useCallback(() => setState((s) => ({ past: [...s.past.slice(-79), s.now], now: s.now, future: [] })), []);
  const undo = useCallback(() => setState((s) => (s.past.length ? { past: s.past.slice(0, -1), now: s.past[s.past.length - 1], future: [s.now, ...s.future] } : s)), []);
  const redo = useCallback(() => setState((s) => (s.future.length ? { past: [...s.past, s.now], now: s.future[0], future: s.future.slice(1) } : s)), []);
  const reset = useCallback((v) => setState({ past: [], now: v, future: [] }), []);
  return { doc: state.now, set, mark, undo, redo, reset, canUndo: state.past.length > 0, canRedo: state.future.length > 0 };
}

export default function Editor() {
  const { id } = useParams();
  const nav = useNavigate();
  const poster = useLoad(() => wem.get(`/studio/posters/${id}`), [id]);
  const home = useLoad(() => wem.get("/studio"));
  const p = poster.data;
  const brand = useLoad(() => (p ? wem.get(`/studio/colleges/${p.college_id}/brand`) : Promise.resolve(null)), [p?.college_id]);
  const events = useLoad(() => (p ? wem.get("/events").then((r) => (r || []).filter((e) => e.college_id === p.college_id)).catch(() => []) : Promise.resolve([])), [p?.college_id]);
  const h = useHistory(null);
  const [title, setTitle] = useState("");
  const [size, setSize] = useState("a4");
  const [eventId, setEventId] = useState("");
  const [saved, setSaved] = useState(null);
  const [sel, setSel] = useState(null);
  const [assets, setAssets] = useState({ images: {}, qrs: {} });
  const [modal, setModal] = useState(null);
  const { busy, msg, run, setMsg } = useAction();
  const { doc, set } = h;
  const reset = h.reset;

  useEffect(() => {
    if (!p) return;
    reset(p.doc);
    setTitle(p.title);
    setSize(p.size);
    setEventId(p.event_id || "");
    setSaved({ doc: p.doc, title: p.title, size: p.size, event_id: p.event_id || "" });
  }, [p, reset]);
  // load pictures and QR codes as the document needs them
  const need = useMemo(() => JSON.stringify([...new Set([doc?.bg?.src, ...(doc?.elements || []).map((e) => (e.type === "image" ? e.src : e.type === "qr" ? `qr:${e.text}` : null))].filter(Boolean))]), [doc]);
  useEffect(() => {
    if (!doc || !brand.data) return undefined;
    let live = true;
    loadAll(doc, brand.data).then((a) => live && setAssets(a));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [need, brand.data]);

  const dirty = !!saved && (saved.doc !== doc || saved.title !== title || saved.size !== size || saved.event_id !== eventId);
  useEffect(() => {
    const w = (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", w);
    return () => window.removeEventListener("beforeunload", w);
  }, [dirty]);

  const canEdit = !!p?.can_edit;
  const elements = useMemo(() => doc?.elements || [], [doc]);
  const cur = elements.find((e) => e.id === sel) || null;
  const patchEl = useCallback((eid, patch, opts) => set((d) => ({ ...d, elements: d.elements.map((e) => (e.id === eid ? { ...e, ...patch } : e)) }), opts), [set]);
  const add = (e) => { const el = { id: newId(), rotation: 0, opacity: 1, ...e }; set((d) => ({ ...d, elements: [...d.elements, el] })); setSel(el.id); };
  const remove = useCallback((eid) => { set((d) => ({ ...d, elements: d.elements.filter((e) => e.id !== eid) })); setSel(null); }, [set]);
  const duplicate = useCallback((eid) => {
    const nid = newId();
    set((d) => {
      const i = d.elements.findIndex((e) => e.id === eid);
      if (i < 0) return d;
      const e = d.elements[i];
      const copy = { ...e, id: nid, x: e.x + d.w * 0.02, y: e.y + d.w * 0.02, locked: false };
      return { ...d, elements: [...d.elements.slice(0, i + 1), copy, ...d.elements.slice(i + 1)] };
    });
    setSel(nid);
  }, [set]);
  const move = (eid, dir) => set((d) => {
    const els = [...d.elements];
    const i = els.findIndex((e) => e.id === eid);
    const j = dir === "top" ? els.length - 1 : dir === "bottom" ? 0 : i + dir;
    if (i < 0 || j < 0 || j >= els.length || i === j) return d;
    const [e] = els.splice(i, 1);
    els.splice(j, 0, e);
    return { ...d, elements: els };
  });

  const save = useCallback(() => run(async () => {
    const thumb = await thumbnail(doc, brand.data, assets).catch(() => undefined);
    const r = await wem.put(`/studio/posters/${id}`, { title, size, doc, thumb, event_id: eventId || null });
    set(r.doc, { push: false });
    setSaved({ doc: r.doc, title: r.title, size: r.size, event_id: r.event_id || "" });
    return r;
  }, { ok: "Saved" }), [run, doc, brand.data, assets, id, title, size, eventId, set]);

  // keyboard
  useEffect(() => {
    const k = (e) => {
      if (!canEdit || modal) return;
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === "s") { e.preventDefault(); if (dirty) save(); return; }
      if (typing(document.activeElement)) return;
      if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); if (e.shiftKey) h.redo(); else h.undo(); return; }
      if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); h.redo(); return; }
      if (!cur) return;
      if (mod && e.key.toLowerCase() === "d") { e.preventDefault(); duplicate(cur.id); return; }
      if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); if (!cur.locked) remove(cur.id); return; }
      if (e.key === "Escape") { setSel(null); return; }
      const step = (e.shiftKey ? 10 : 1) * Math.max(1, doc.w / 1000);
      const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
      if (d && !cur.locked) { e.preventDefault(); patchEl(cur.id, { x: r1(cur.x + d[0]), y: r1(cur.y + d[1]) }); }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [canEdit, modal, cur, dirty, save, h, duplicate, remove, patchEl, doc]);

  if (poster.err) return <ErrorBox err={poster.err} />;
  if (!p || !doc || !home.data || brand.loading) return <Loading />;
  const B = brand.data || {};
  const W = doc.w;
  const swatches = [B.primary_color, B.accent_color, "#ffffff", "#111827", "#6b7280", "#f1f4fa"].filter(Boolean);

  const changeSize = (k) => {
    const s = home.data.sizes.find((x) => x.key === k);
    if (!s || k === size) return;
    const sx = s.w / doc.w;
    const sy = s.h / doc.h;
    const m = Math.min(sx, sy);
    set((d) => ({ ...d, w: s.w, h: s.h, elements: d.elements.map((e) => {
      const nw = e.w * m;
      const nh = e.h * m;
      const cx = (e.x + e.w / 2) * sx;
      const cy = (e.y + e.h / 2) * sy;
      return { ...e, x: r1(cx - nw / 2), y: r1(cy - nh / 2), w: r1(nw), h: r1(nh), ...(e.type === "text" ? { size: r1(e.size * m) } : {}) };
    }) }));
    setSize(k);
  };

  const center = (w, hh) => ({ x: r1((doc.w - w) / 2), y: r1((doc.h - hh) / 2), w: r1(w), h: r1(hh) });
  const addText = (kind) => {
    const z = { heading: [0.085, "bold", "display", "Your heading"], sub: [0.045, "bold", "sans", "A subheading"], body: [0.03, "normal", "sans", "Add a line of text"] }[kind];
    add({ type: "text", ...center(W * 0.8, W * z[0] * 1.5), text: z[3], size: r1(W * z[0]), weight: z[1], font: z[2], color: B.primary_color || "#111827", align: "center", lineHeight: 1.15, autoFit: true });
  };
  const addShape = (kind) => {
    if (kind === "circle") add({ type: "ellipse", ...center(W * 0.3, W * 0.3), fill: B.accent_color || "#f5b301" });
    else if (kind === "line") add({ type: "rect", ...center(W * 0.6, Math.max(4, W * 0.006)), fill: B.primary_color || "#111827" });
    else if (kind === "band") add({ type: "rect", x: 0, y: r1(doc.h * 0.4), w: W, h: r1(doc.h * 0.12), fill: B.primary_color || "#0b1f4d" });
    else add({ type: "rect", ...center(W * 0.5, W * 0.3), fill: B.primary_color || "#0b1f4d", radius: kind === "rounded" ? r1(W * 0.03) : 0 });
  };
  const addImage = async (src, opts = {}) => {
    const im = await loadSrc(src, B);
    const ratio = im ? im.height / im.width : 0.75;
    const w = W * (opts.width || 0.5);
    add({ type: "image", src, fit: opts.fit || "cover", ...(opts.top ? { x: 0, y: 0, w: r1(W), h: r1(W * ratio) } : center(w, w * ratio)) });
  };
  const addQr = () => {
    const ev = (events.data || []).find((e) => e.id === eventId);
    const def = ev?.invite_code ? `${window.location.origin}/wem/join/${ev.invite_code}` : "";
    const text = window.prompt("Link or text for the QR code", def);
    if (text?.trim()) add({ type: "qr", ...center(W * 0.18, W * 0.18), text: text.trim(), color: "#000000", bg: "#ffffff" });
  };

  const download = (kind) => run(async () => {
    const scale = Math.min(2, 5000 / Math.max(doc.w, doc.h));
    const name = (title || "poster").replace(/[^\w-]+/g, "-");
    if (kind === "pdf") {
      const url = await exportImage(doc, B, { type: "image/jpeg", quality: 0.92, scale, assets });
      const res = await wemFetch(`/studio/colleges/${p.college_id}/pdf`, { method: "POST", body: { data_url: url, size, title }, raw: true });
      if (!res.ok) throw new Error("Could not make the PDF");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = `${name}.pdf`;
      a.click();
      URL.revokeObjectURL(a.href);
      return true;
    }
    const url = await exportImage(doc, B, { type: kind === "jpg" ? "image/jpeg" : "image/png", quality: 0.93, scale, assets });
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.${kind}`;
    a.click();
    return true;
  });
  const attach = () => run(async () => {
    let url = await exportImage(doc, B, { type: "image/jpeg", quality: 0.88, assets });
    if (url.length > 3_900_000) url = await exportImage(doc, B, { type: "image/jpeg", quality: 0.7, assets });
    await wem.post(`/events/${eventId}/photos`, { data_url: url, section: "poster", caption: title.slice(0, 250) });
    return true;
  }, { ok: "Added to the activity file's Poster part." });

  return (
    <div className="-mx-2 sm:mx-0">
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <Link to="/wem/studio" onClick={(e) => { if (dirty && !window.confirm("Leave without saving your changes?")) e.preventDefault(); }}
              className="inline-flex items-center gap-1 text-sm text-slate-600 hover:text-ink-900"><ArrowLeft size={16} /> Studio</Link>
        <Input value={title} onChange={(e) => setTitle(e.target.value)} disabled={!canEdit} aria-label="Poster title" className="!h-9 max-w-xs flex-1 min-w-[10rem]" />
        <span className="text-xs text-slate-500 hidden sm:inline">{home.data.sizes.find((s) => s.key === size)?.label}</span>
        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {canEdit && <>
            <IconBtn label="Undo (Ctrl+Z)" onClick={h.undo} disabled={!h.canUndo}><Undo2 size={16} /></IconBtn>
            <IconBtn label="Redo (Ctrl+Y)" onClick={h.redo} disabled={!h.canRedo}><Redo2 size={16} /></IconBtn>
            <Button size="sm" variant="secondary" onClick={() => setModal("redesign")}><Sparkles size={14} /> Redesign</Button>
            <Button size="sm" disabled={busy || !dirty} onClick={save}><Save size={14} /> {dirty ? "Save" : "Saved"}</Button>
          </>}
          <DownloadMenu onPick={download} disabled={busy} />
          {eventId && canEdit && <Button size="sm" variant="secondary" disabled={busy} onClick={attach} title="Adds this poster to the activity's IQAC file"><FileCheck2 size={14} /> To activity file</Button>}
        </div>
      </div>
      <Note msg={msg} />
      {!canEdit && (
        <Card className="p-3 mb-3 text-sm flex flex-wrap items-center gap-3">
          <span>View only. Only the person who made this poster, or the Principal, changes it.</span>
          <Button size="sm" onClick={() => run(async () => { const c = await wem.post(`/studio/posters/${id}/copy`); nav(`/wem/studio/posters/${c.id}`); return c; })}><Copy size={14} /> Make a copy to edit</Button>
        </Card>
      )}
      <div className="grid gap-3 lg:grid-cols-[3.5rem_minmax(0,1fr)_19rem]">
        {canEdit ? (
          <div className="flex lg:flex-col gap-1.5 overflow-x-auto lg:overflow-visible rounded-xl bg-surface p-1.5 ring-1 ring-slate-200 lg:self-start lg:sticky lg:top-20">
            <Tool icon={Type} label="Text" items={[["Heading", () => addText("heading")], ["Subheading", () => addText("sub")], ["Body text", () => addText("body")]]} />
            <Tool icon={Shapes} label="Shapes" items={[["Rectangle", () => addShape("rect")], ["Rounded box", () => addShape("rounded")], ["Circle", () => addShape("circle")], ["Line", () => addShape("line")], ["Full-width band", () => addShape("band")]]} />
            <Tool icon={ImageIcon} label="Photo" onClick={() => setModal("photo")} />
            <Tool icon={Stamp} label="Logo" disabled={!B.logo && !B.letterhead} items={[
              ...(B.logo ? [["College logo", () => addImage("brand:logo", { fit: "contain", width: 0.2 })]] : []),
              ...(B.letterhead ? [["Letterhead strip", () => addImage("brand:letterhead", { fit: "contain", top: true })]] : [])]} />
            <Tool icon={QrCode} label="QR code" onClick={addQr} />
          </div>
        ) : <div className="hidden lg:block" />}
        <Stage doc={doc} assets={assets} sel={sel} setSel={setSel} canEdit={canEdit} patchEl={patchEl} mark={h.mark} />
        <div className="space-y-3 min-w-0">
          {cur && canEdit ? (
            <Props key={cur.id} e={cur} doc={doc} swatches={swatches} patch={(x, o) => patchEl(cur.id, x, o)} mark={h.mark}
                   onDelete={() => remove(cur.id)} onDuplicate={() => duplicate(cur.id)} onMove={(d) => move(cur.id, d)}
                   onReplace={() => setModal("replace")} />
          ) : canEdit ? (
            <PosterProps doc={doc} set={set} swatches={swatches} sizes={home.data.sizes} size={size} onSize={changeSize}
                         events={events.data || []} eventId={eventId} setEventId={setEventId} onBgPhoto={() => setModal("bg")} />
          ) : null}
          <Layers elements={elements} sel={sel} setSel={setSel} canEdit={canEdit} onLock={(e) => patchEl(e.id, { locked: !e.locked })} />
          {canEdit && <p className="text-xs text-slate-500 px-1">Drag to move, drag the corners to resize. Arrows nudge, Shift for bigger steps. Ctrl+D duplicates, Delete removes, Ctrl+S saves.</p>}
        </div>
      </div>
      {(modal === "photo" || modal === "replace" || modal === "bg") && (
        <Modal title={modal === "bg" ? "Background photo" : modal === "replace" ? "Replace photo" : "Add a photo"} onClose={() => setModal(null)}>
          <PhotoPicker cid={p.college_id} multiple={false} selected={[]} onChange={([aid]) => {
            const src = `asset:${aid}`;
            if (modal === "bg") set((d) => ({ ...d, bg: { ...d.bg, src, opacity: d.bg.opacity ?? 1 } }));
            else if (modal === "replace" && cur) patchEl(cur.id, { src });
            else addImage(src);
            setModal(null);
          }} />
        </Modal>
      )}
      {modal === "redesign" && (
        <NewPoster cid={p.college_id} catalogue={home.data} events={events.data || []} eventId={eventId} initialSize={size}
                   onClose={() => setModal(null)} onDesign={(d, sz) => { set({ ...d }); setSize(sz); setSel(null); setMsg({ ok: true, text: "New design in place. Undo brings back the old one." }); }} />
      )}
    </div>
  );
}

function IconBtn({ label, children, ...p }) {
  return <button type="button" aria-label={label} title={label} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 disabled:opacity-30" {...p}>{children}</button>;
}

function Tool({ icon: Icon, label, onClick, items, disabled }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative shrink-0">
      <button type="button" disabled={disabled} title={label} onClick={() => (items ? setOpen(!open) : onClick())}
              className="flex w-14 flex-col items-center gap-0.5 rounded-lg py-2 text-[11px] text-slate-600 hover:bg-slate-100 disabled:opacity-30">
        <Icon size={19} /> {label}
      </button>
      {open && items && (
        <>
          <button type="button" aria-label="Close" className="fixed inset-0 z-30 cursor-default" onClick={() => setOpen(false)} />
          <div className="absolute z-40 left-0 top-full lg:left-full lg:top-0 lg:ml-1 mt-1 lg:mt-0 w-44 rounded-lg bg-surface p-1 shadow-xl ring-1 ring-slate-200">
            {items.map(([l, fn]) => (
              <button key={l} type="button" onClick={() => { fn(); setOpen(false); }} className="block w-full rounded-md px-3 py-2 text-left text-sm hover:bg-slate-100">{l}</button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function DownloadMenu({ onPick, disabled }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <Button size="sm" variant="secondary" disabled={disabled} onClick={() => setOpen(!open)}><Download size={14} /> Download</Button>
      {open && (
        <>
          <button type="button" aria-label="Close" className="fixed inset-0 z-30 cursor-default" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-40 mt-1 w-56 rounded-lg bg-surface p-1 shadow-xl ring-1 ring-slate-200">
            {[["png", "PNG", "best for screens and WhatsApp"], ["jpg", "JPEG", "smaller file"], ["pdf", "PDF", "for printing"]].map(([k, l, s]) => (
              <button key={k} type="button" onClick={() => { setOpen(false); onPick(k); }} className="block w-full rounded-md px-3 py-2 text-left text-sm hover:bg-slate-100">
                <span className="font-semibold">{l}</span> <span className="text-xs text-slate-500">{s}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Stage({ doc, assets, sel, setSel, canEdit, patchEl, mark }) {
  const wrap = useRef(null);
  const canvas = useRef(null);
  const [box, setBox] = useState(600);
  const [guides, setGuides] = useState([]);
  const drag = useRef(null);
  useEffect(() => {
    const el = wrap.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(() => setBox(el.clientWidth - 16));
    ro.observe(el);
    setBox(el.clientWidth - 16);
    return () => ro.disconnect();
  }, []);
  const maxH = typeof window !== "undefined" && window.innerWidth >= 1024 ? window.innerHeight - 170 : Infinity;
  const scale = Math.min(box / doc.w, maxH / doc.h);
  const sw = doc.w * scale;
  const sh = doc.h * scale;
  useEffect(() => {
    const c = canvas.current;
    if (!c) return undefined;
    const raf = requestAnimationFrame(() => {
      const dpr = window.devicePixelRatio || 1;
      c.width = Math.round(sw * dpr);
      c.height = Math.round(sh * dpr);
      const ctx = c.getContext("2d");
      ctx.setTransform(scale * dpr, 0, 0, scale * dpr, 0, 0);
      drawPoster(ctx, doc, assets);
    });
    return () => cancelAnimationFrame(raf);
  }, [doc, assets, scale, sw, sh]);

  const start = (ev, e, handle) => {
    if (!canEdit) return;
    ev.stopPropagation();
    setSel(e.id);
    if (e.locked) return;
    ev.preventDefault();
    drag.current = { e, handle, px: ev.clientX, py: ev.clientY, marked: false };
    const moveFn = (m) => {
      const d = drag.current;
      if (!d) return;
      const dx = (m.clientX - d.px) / scale;
      const dy = (m.clientY - d.py) / scale;
      if (!d.marked) { if (Math.abs(dx) + Math.abs(dy) < 1.5 / scale) return; mark(); d.marked = true; }
      const o = d.e;
      if (!d.handle) {
        let x = o.x + dx;
        let y = o.y + dy;
        const snap = 7 / scale;
        const g = [];
        const cx = x + o.w / 2;
        const cy = y + o.h / 2;
        if (Math.abs(cx - doc.w / 2) < snap) { x = doc.w / 2 - o.w / 2; g.push({ v: doc.w / 2 }); }
        if (Math.abs(cy - doc.h / 2) < snap) { y = doc.h / 2 - o.h / 2; g.push({ hz: doc.h / 2 }); }
        if (Math.abs(x) < snap) { x = 0; g.push({ v: 0 }); }
        if (Math.abs(y) < snap) { y = 0; g.push({ hz: 0 }); }
        if (Math.abs(x + o.w - doc.w) < snap) { x = doc.w - o.w; g.push({ v: doc.w }); }
        if (Math.abs(y + o.h - doc.h) < snap) { y = doc.h - o.h; g.push({ hz: doc.h }); }
        setGuides(g);
        patchEl(o.id, { x: r1(x), y: r1(y) }, { push: false });
      } else {
        const [hx, hy] = d.handle;
        const t = rad(o.rotation || 0);
        let lx = dx * Math.cos(t) + dy * Math.sin(t);
        let ly = -dx * Math.sin(t) + dy * Math.cos(t);
        const keep = o.type === "qr" || ((o.type === "image" || m.shiftKey) && hx && hy);
        let nw = Math.max(8, o.w + hx * lx);
        let nh = Math.max(8, o.h + hy * ly);
        if (keep) {
          const k = Math.max(nw / o.w, nh / o.h);
          nw = Math.max(8, o.w * k);
          nh = Math.max(8, o.h * k);
        }
        if (o.type === "qr") nh = nw;
        lx = hx ? (nw - o.w) * hx : 0;
        ly = hy ? (nh - o.h) * hy : 0;
        const cx = o.x + o.w / 2 + (lx / 2) * Math.cos(t) - (ly / 2) * Math.sin(t);
        const cy = o.y + o.h / 2 + (lx / 2) * Math.sin(t) + (ly / 2) * Math.cos(t);
        patchEl(o.id, { x: r1(cx - nw / 2), y: r1(cy - nh / 2), w: r1(nw), h: r1(nh) }, { push: false });
      }
    };
    const up = () => { drag.current = null; setGuides([]); window.removeEventListener("pointermove", moveFn); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", moveFn);
    window.addEventListener("pointerup", up);
  };

  const cur = doc.elements.find((e) => e.id === sel);
  return (
    <div ref={wrap} className="min-w-0 overflow-hidden p-2">
      <div className="relative mx-auto shadow-lg ring-1 ring-slate-300 select-none" style={{ width: sw, height: sh, touchAction: "none" }}
           onPointerDown={() => setSel(null)}>
        <canvas ref={canvas} style={{ width: sw, height: sh }} className="block" aria-label="Poster canvas" />
        {doc.elements.map((e) => (
          <div key={e.id} onPointerDown={(ev) => start(ev, e)} onDoubleClick={() => document.getElementById("prop-text")?.focus()}
               className={`absolute ${canEdit ? (e.locked ? "cursor-default" : "cursor-move") : ""}`}
               style={{ left: e.x * scale, top: e.y * scale, width: e.w * scale, height: e.h * scale, transform: `rotate(${e.rotation || 0}deg)` }} />
        ))}
        {cur && canEdit && (
          <div className="absolute pointer-events-none" style={{ left: cur.x * scale, top: cur.y * scale, width: cur.w * scale, height: cur.h * scale, transform: `rotate(${cur.rotation || 0}deg)` }}>
            <div className={`absolute inset-0 ring-2 ${cur.locked ? "ring-amber-500" : "ring-sky-500"}`} />
            {!cur.locked && HANDLES.map(([hx, hy]) => (
              <span key={`${hx}${hy}`} onPointerDown={(ev) => start(ev, cur, [hx, hy])}
                    className="absolute h-3 w-3 -ml-1.5 -mt-1.5 rounded-sm bg-white ring-2 ring-sky-500 pointer-events-auto"
                    style={{ left: `${(hx + 1) * 50}%`, top: `${(hy + 1) * 50}%`, cursor: hx * hy > 0 ? "nwse-resize" : hx * hy < 0 ? "nesw-resize" : hx ? "ew-resize" : "ns-resize" }} />
            ))}
          </div>
        )}
        {guides.map((g, i) => (g.v != null
          ? <div key={i} className="absolute top-0 bottom-0 w-px bg-pink-500 pointer-events-none" style={{ left: g.v * scale }} />
          : <div key={i} className="absolute left-0 right-0 h-px bg-pink-500 pointer-events-none" style={{ top: g.hz * scale }} />))}
      </div>
    </div>
  );
}

function ColorPick({ label, value, onChange, swatches, none }) {
  return (
    <div>
      <div className="text-xs font-semibold text-slate-600 mb-1">{label}</div>
      <div className="flex flex-wrap items-center gap-1.5">
        <input type="color" value={value || "#ffffff"} onChange={(e) => onChange(e.target.value)} className="h-7 w-9 rounded cursor-pointer" aria-label={label} />
        {swatches.map((c) => (
          <button key={c} type="button" aria-label={c} onClick={() => onChange(c)} className={`h-6 w-6 rounded-full ring-1 ${value === c ? "ring-2 ring-sky-500" : "ring-slate-300"}`} style={{ background: c }} />
        ))}
        {none && <button type="button" onClick={() => onChange(null)} className={`text-xs px-1.5 rounded ${!value ? "bg-slate-200" : "text-slate-500"}`}>none</button>}
      </div>
    </div>
  );
}

function Num({ label, value, onChange, min, max, step = 1 }) {
  return (
    <label className="text-xs text-slate-600 block">
      {label}
      <input type="number" value={Math.round(value * 10) / 10} min={min} max={max} step={step} onChange={(e) => e.target.value !== "" && onChange(Number(e.target.value))}
             className="mt-0.5 w-full rounded-md border border-slate-200 bg-surface px-2 py-1 text-sm" />
    </label>
  );
}

function Range({ label, value, onChange, min, max, step = 1, onStart }) {
  return (
    <label className="text-xs text-slate-600 block">
      {label} <span className="text-slate-400">{Math.round(value * 100) / 100}</span>
      <input type="range" value={value} min={min} max={max} step={step} onPointerDown={onStart} onChange={(e) => onChange(Number(e.target.value))} className="w-full" />
    </label>
  );
}

function Toggle({ on, onClick, label, children }) {
  return <button type="button" aria-label={label} title={label} aria-pressed={!!on} onClick={onClick} className={`rounded-md p-1.5 ${on ? "bg-sky-100 text-sky-700" : "text-slate-600 hover:bg-slate-100"}`}>{children}</button>;
}

function Props({ e, doc, swatches, patch, mark, onDelete, onDuplicate, onMove, onReplace }) {
  const live = (x) => patch(x, { push: false });
  const kind = { text: "Text", image: e.src === "brand:logo" ? "Logo" : e.src === "brand:letterhead" ? "Letterhead" : "Photo", rect: "Shape", ellipse: "Circle", qr: "QR code" }[e.type];
  return (
    <Card className="p-3 space-y-3">
      <div className="flex items-center justify-between">
        <span className="font-semibold text-sm">{kind}</span>
        <span className="flex">
          <IconBtn label="Bring forward" onClick={() => onMove(1)}><ArrowUp size={15} /></IconBtn>
          <IconBtn label="Send backward" onClick={() => onMove(-1)}><ArrowDown size={15} /></IconBtn>
          <IconBtn label={e.locked ? "Unlock" : "Lock"} onClick={() => patch({ locked: !e.locked })}>{e.locked ? <Lock size={15} /> : <Unlock size={15} />}</IconBtn>
          <IconBtn label="Duplicate (Ctrl+D)" onClick={onDuplicate}><Copy size={15} /></IconBtn>
          <IconBtn label="Delete" onClick={onDelete}><Trash2 size={15} className="text-rose-600" /></IconBtn>
        </span>
      </div>
      {e.type === "text" && (
        <>
          <TextArea id="prop-text" value={e.text} onFocus={mark} onChange={(x) => live({ text: x.target.value })} className="min-h-[72px]" aria-label="Text" />
          <div className="grid grid-cols-2 gap-2">
            <Field label="Font">
              <Select value={e.font} onChange={(x) => patch({ font: x.target.value })}>{Object.entries(FONT_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
            </Field>
            <Num label="Size (px)" value={e.size} min={6} max={600} onChange={(v) => patch({ size: v })} />
          </div>
          <div className="flex flex-wrap items-center gap-0.5">
            <Toggle label="Bold" on={e.weight === "bold"} onClick={() => patch({ weight: e.weight === "bold" ? "normal" : "bold" })}><Bold size={15} /></Toggle>
            <Toggle label="Italic" on={e.italic} onClick={() => patch({ italic: !e.italic })}><Italic size={15} /></Toggle>
            <Toggle label="Capitals" on={e.upper} onClick={() => patch({ upper: !e.upper })}><span className="text-xs font-bold px-0.5">AA</span></Toggle>
            <Toggle label="Shadow" on={e.shadow} onClick={() => patch({ shadow: !e.shadow })}><span className="text-xs font-bold px-0.5" style={{ textShadow: "1px 1px 2px #0008" }}>S</span></Toggle>
            <span className="w-2" />
            <Toggle label="Align left" on={e.align === "left"} onClick={() => patch({ align: "left" })}><AlignLeft size={15} /></Toggle>
            <Toggle label="Align centre" on={e.align === "center"} onClick={() => patch({ align: "center" })}><AlignCenter size={15} /></Toggle>
            <Toggle label="Align right" on={e.align === "right"} onClick={() => patch({ align: "right" })}><AlignRight size={15} /></Toggle>
          </div>
          <ColorPick label="Colour" value={e.color} swatches={swatches} onChange={(c) => patch({ color: c })} />
          <ColorPick label="Highlight" value={e.bg} swatches={swatches} none onChange={(c) => patch({ bg: c })} />
          <div className="grid grid-cols-2 gap-2">
            <Range label="Letter spacing" value={e.letterSpacing || 0} min={-5} max={40} onStart={mark} onChange={(v) => live({ letterSpacing: v })} />
            <Range label="Line height" value={e.lineHeight || 1.2} min={0.8} max={2.5} step={0.05} onStart={mark} onChange={(v) => live({ lineHeight: v })} />
          </div>
          <label className="text-xs flex items-center gap-2"><input type="checkbox" checked={e.autoFit !== false} onChange={(x) => patch({ autoFit: x.target.checked })} /> Shrink text to fit its box</label>
        </>
      )}
      {e.type === "image" && (
        <>
          {e.src.startsWith("asset:") && <Button size="sm" variant="secondary" onClick={onReplace}><ImageIcon size={14} /> Replace photo</Button>}
          <div className="flex gap-2 text-sm">
            {[["cover", "Fill the box"], ["contain", "Show whole"]].map(([k, l]) => (
              <button key={k} type="button" onClick={() => patch({ fit: k })} className={`rounded-md px-2 py-1 ring-1 ${e.fit === k ? "bg-sky-50 ring-sky-400" : "ring-slate-200"}`}>{l}</button>
            ))}
          </div>
          <label className="text-xs flex items-center gap-2"><input type="checkbox" checked={!!e.circle} onChange={(x) => patch({ circle: x.target.checked })} /> Circle crop</label>
          {!e.circle && <Range label="Corner radius" value={e.radius || 0} min={0} max={Math.min(e.w, e.h) / 2} onStart={mark} onChange={(v) => live({ radius: v })} />}
          <ColorPick label="Border" value={e.borderColor} swatches={swatches} none onChange={(c) => patch({ borderColor: c, borderWidth: c ? e.borderWidth || Math.round(doc.w / 200) : 0 })} />
          {e.borderColor && <Range label="Border width" value={e.borderWidth || 0} min={0} max={60} onStart={mark} onChange={(v) => live({ borderWidth: v })} />}
        </>
      )}
      {(e.type === "rect" || e.type === "ellipse") && (
        <>
          <ColorPick label="Fill" value={e.fill} swatches={swatches} none onChange={(c) => patch({ fill: c })} />
          <label className="text-xs flex items-center gap-2"><input type="checkbox" checked={!!e.fill2} onChange={(x) => patch({ fill2: x.target.checked ? swatches[1] || "#000000" : null })} /> Gradient</label>
          {e.fill2 && <>
            <ColorPick label="Gradient to" value={e.fill2} swatches={swatches} onChange={(c) => patch({ fill2: c })} />
            <Range label="Gradient angle" value={e.angle ?? 180} min={0} max={360} onStart={mark} onChange={(v) => live({ angle: v })} />
          </>}
          <ColorPick label="Outline" value={e.stroke} swatches={swatches} none onChange={(c) => patch({ stroke: c, strokeWidth: c ? e.strokeWidth || Math.round(doc.w / 300) : 0 })} />
          {e.stroke && <Range label="Outline width" value={e.strokeWidth || 0} min={0} max={60} onStart={mark} onChange={(v) => live({ strokeWidth: v })} />}
          {e.type === "rect" && <Range label="Corner radius" value={e.radius || 0} min={0} max={Math.min(e.w, e.h) / 2} onStart={mark} onChange={(v) => live({ radius: v })} />}
        </>
      )}
      {e.type === "qr" && (
        <>
          <Field label="Link or text"><Input value={e.text} onFocus={mark} onChange={(x) => live({ text: x.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-2">
            <ColorPick label="Code" value={e.color} swatches={swatches.slice(0, 4)} onChange={(c) => patch({ color: c })} />
            <ColorPick label="Back" value={e.bg} swatches={["#ffffff"]} onChange={(c) => patch({ bg: c })} />
          </div>
        </>
      )}
      <Range label="Transparency" value={e.opacity ?? 1} min={0} max={1} step={0.05} onStart={mark} onChange={(v) => live({ opacity: v })} />
      <Range label="Rotate" value={e.rotation || 0} min={-180} max={180} onStart={mark} onChange={(v) => live({ rotation: v })} />
      <div className="grid grid-cols-4 gap-1.5">
        <Num label="X" value={e.x} onChange={(v) => patch({ x: v })} />
        <Num label="Y" value={e.y} onChange={(v) => patch({ y: v })} />
        <Num label="W" value={e.w} min={4} onChange={(v) => patch({ w: v, ...(e.type === "qr" ? { h: v } : {}) })} />
        <Num label="H" value={e.h} min={4} onChange={(v) => patch(e.type === "qr" ? {} : { h: v })} />
      </div>
      <div className="flex flex-wrap gap-1 text-xs">
        {[["Left", { x: 0 }], ["Centre", { x: r1((doc.w - e.w) / 2) }], ["Right", { x: r1(doc.w - e.w) }], ["Top", { y: 0 }], ["Middle", { y: r1((doc.h - e.h) / 2) }], ["Bottom", { y: r1(doc.h - e.h) }]].map(([l, v]) => (
          <button key={l} type="button" onClick={() => patch(v)} className="rounded-md px-2 py-1 ring-1 ring-slate-200 hover:bg-slate-50">{l}</button>
        ))}
      </div>
    </Card>
  );
}

function PosterProps({ doc, set, swatches, sizes, size, onSize, events, eventId, setEventId, onBgPhoto }) {
  const bg = doc.bg || {};
  const setBg = (patch, opts) => set((d) => ({ ...d, bg: { ...d.bg, ...patch } }), opts);
  return (
    <Card className="p-3 space-y-3">
      <div className="font-semibold text-sm">Poster</div>
      <Field label="Size" hint="Items are scaled to the new size; Redesign lays it out afresh.">
        <Select value={size} onChange={(e) => onSize(e.target.value)}>{sizes.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</Select>
      </Field>
      <Field label="Activity" hint="Fills the QR link and lets you add the poster to its IQAC file.">
        <Select value={eventId} onChange={(e) => setEventId(e.target.value)}>
          <option value="">None</option>
          {events.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
        </Select>
      </Field>
      <ColorPick label="Background" value={bg.color} swatches={swatches} onChange={(c) => setBg({ color: c })} />
      <label className="text-xs flex items-center gap-2"><input type="checkbox" checked={!!bg.color2} onChange={(x) => setBg({ color2: x.target.checked ? swatches[1] || "#000000" : null })} /> Gradient</label>
      {bg.color2 && <>
        <ColorPick label="Gradient to" value={bg.color2} swatches={swatches} onChange={(c) => setBg({ color2: c })} />
        <Range label="Gradient angle" value={bg.angle ?? 180} min={0} max={360} onChange={(v) => setBg({ angle: v }, { push: false })} />
      </>}
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="secondary" onClick={onBgPhoto}><ImageIcon size={14} /> {bg.src ? "Change background photo" : "Background photo"}</Button>
        {bg.src && <button type="button" className="text-xs text-rose-600" onClick={() => setBg({ src: undefined })}>Remove</button>}
      </div>
      {bg.src && <Range label="Photo strength" value={bg.opacity ?? 1} min={0.05} max={1} step={0.05} onChange={(v) => setBg({ opacity: v }, { push: false })} />}
    </Card>
  );
}

function Layers({ elements, sel, setSel, canEdit, onLock }) {
  const label = (e) => (e.type === "text" ? (e.text || "Text").slice(0, 28) : e.type === "image" ? (e.src === "brand:logo" ? "College logo" : e.src === "brand:letterhead" ? "Letterhead" : e.name || "Photo") : e.type === "qr" ? "QR code" : e.type === "ellipse" ? "Circle" : "Shape");
  const Icon = (e) => ({ text: Type, image: ImageIcon, qr: QrCode, ellipse: Circle, rect: e.h < e.w * 0.03 ? Minus : e.w >= 0.99 ? RectangleHorizontal : Square }[e.type] || Square);
  return (
    <Card className="p-2">
      <div className="px-1 pb-1 text-xs font-semibold text-slate-500">Layers (top first)</div>
      <ul className="max-h-60 overflow-y-auto">
        {[...elements].reverse().map((e) => {
          const I = Icon(e);
          return (
            <li key={e.id}>
              <button type="button" onClick={() => setSel(e.id)} className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs ${sel === e.id ? "bg-sky-50 text-sky-800" : "hover:bg-slate-50"}`}>
                <I size={13} className="shrink-0" /> <span className="truncate flex-1">{label(e)}</span>
                {canEdit && <span role="button" tabIndex={0} aria-label={e.locked ? "Unlock" : "Lock"} onClick={(x) => { x.stopPropagation(); onLock(e); }}
                                  onKeyDown={(x) => { if (x.key === "Enter") { x.stopPropagation(); onLock(e); } }}
                                  className={e.locked ? "text-amber-600" : "text-slate-300 hover:text-slate-500"}>{e.locked ? <Lock size={12} /> : <Unlock size={12} />}</span>}
              </button>
            </li>
          );
        })}
        {!elements.length && <li className="px-2 py-2 text-xs text-slate-400">Empty canvas. Add text, shapes or photos.</li>}
      </ul>
    </Card>
  );
}
