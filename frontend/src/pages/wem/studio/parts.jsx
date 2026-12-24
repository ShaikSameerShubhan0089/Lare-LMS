// Small pieces shared by the studio pages: a poster preview and the college's
// photo library picker.
import { useEffect, useRef, useState } from "react";
import { Check, ImagePlus, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Note, useAction, useLoad } from "../kit.jsx";
import { drawPoster, loadAll, uploadPhotos } from "./render.js";

export function PosterPreview({ doc, brand, width = 220, className = "", fluid = false }) {
  const ref = useRef(null);
  useEffect(() => {
    let live = true;
    if (!doc) return undefined;
    loadAll(doc, brand).then((assets) => {
      if (!live || !ref.current) return;
      const c = ref.current;
      const dpr = window.devicePixelRatio || 1;
      const s = (width / doc.w) * dpr;
      c.width = Math.round(doc.w * s);
      c.height = Math.round(doc.h * s);
      const ctx = c.getContext("2d");
      ctx.setTransform(s, 0, 0, s, 0, 0);
      drawPoster(ctx, doc, assets);
    });
    return () => { live = false; };
  }, [doc, brand, width]);
  if (!doc) return null;
  return <canvas ref={ref} className={`block rounded-md shadow-sm ring-1 ring-slate-200 bg-white ${className}`}
                 style={fluid ? { width: "100%", aspectRatio: `${doc.w} / ${doc.h}` } : { width, height: (width * doc.h) / doc.w }} />;
}

// A library picture: its small preview, or the picture itself when it has none.
export function AssetThumb({ a, className }) {
  const [url, setUrl] = useState(a.thumb || a.data_url || null);
  useEffect(() => {
    let live = true;
    if (!url) wem.get(`/studio/assets/${a.id}`).then((x) => live && setUrl(x.data_url)).catch(() => {});
    return () => { live = false; };
  }, [a.id, url]);
  return url ? <img src={url} alt={a.name || ""} className={className} /> : <span className={`block bg-slate-100 ${className}`} />;
}

export function PhotoPicker({ cid, selected = [], onChange, multiple = true, max = 6 }) {
  const lib = useLoad(() => wem.get(`/studio/colleges/${cid}/assets`), [cid]);
  const { busy, msg, run } = useAction();
  const [added, setAdded] = useState([]);
  const items = [...added, ...(lib.data || []).filter((a) => !added.some((x) => x.id === a.id))];
  const toggle = (id) => {
    if (!multiple) return onChange([id]);
    if (selected.includes(id)) return onChange(selected.filter((x) => x !== id));
    if (selected.length >= max) return undefined;
    return onChange([...selected, id]);
  };
  return (
    <div>
      <div className="flex items-center gap-3 mb-2">
        <label className={`inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 cursor-pointer ${busy ? "opacity-50" : ""}`}>
          <ImagePlus size={15} /> Upload photos
          <input type="file" accept="image/png,image/jpeg" multiple className="hidden" disabled={busy}
                 onChange={(e) => { const files = [...e.target.files]; e.target.value = ""; if (!files.length) return;
                   run(async () => { const up = await uploadPhotos(cid, files); setAdded((a) => [...up, ...a]);
                     onChange(multiple ? [...selected, ...up.map((x) => x.id)].slice(0, max) : [up[0].id]); return up; }); }} />
        </label>
        {multiple && <span className="text-xs text-slate-500">{selected.length} of up to {max} picked</span>}
        {busy && <span className="text-xs text-slate-500">Uploading…</span>}
      </div>
      <Note msg={msg} />
      {lib.loading ? <p className="text-sm text-slate-500">Loading photos…</p> : !items.length ? (
        <p className="text-sm text-slate-500">No photos yet. Upload the college's photos, guests' pictures or sponsor logos; only this college's staff see them.</p>
      ) : (
        <div className="grid grid-cols-4 sm:grid-cols-6 gap-2 max-h-64 overflow-y-auto p-0.5">
          {items.map((a) => {
            const on = selected.includes(a.id);
            return (
              <button key={a.id} type="button" onClick={() => toggle(a.id)} title={a.name || ""}
                      className={`relative aspect-square rounded-md overflow-hidden ring-2 ${on ? "ring-brand-600" : "ring-transparent hover:ring-slate-300"}`}>
                <AssetThumb a={a} className="h-full w-full object-cover bg-slate-100" />
                {on && <span className="absolute top-1 right-1 rounded-full bg-brand-600 text-white p-0.5"><Check size={12} /></span>}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function Library({ cid, me }) {
  const lib = useLoad(() => wem.get(`/studio/colleges/${cid}/assets`), [cid]);
  const { busy, msg, run } = useAction();
  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 mb-3">
        <label className={`inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3 py-2 text-sm font-semibold text-white cursor-pointer ${busy ? "opacity-50" : ""}`}>
          <ImagePlus size={15} /> Upload photos
          <input type="file" accept="image/png,image/jpeg" multiple className="hidden" disabled={busy}
                 onChange={(e) => { const files = [...e.target.files]; e.target.value = ""; if (files.length) run(() => uploadPhotos(cid, files), { onDone: lib.reload }); }} />
        </label>
        <span className="text-sm text-slate-500">Campus, guests, labs, sponsor logos. Large photos are resized before upload. Only this college's staff see them.</span>
      </div>
      <Note msg={msg} />
      {lib.loading ? <p className="text-sm text-slate-500">Loading…</p> : !(lib.data || []).length ? <p className="text-sm text-slate-500">No photos yet.</p> : (
        <div className="grid grid-cols-3 sm:grid-cols-5 lg:grid-cols-8 gap-3">
          {lib.data.map((a) => (
            <figure key={a.id} className="group relative">
              <AssetThumb a={a} className="aspect-square w-full rounded-lg object-cover bg-slate-100 ring-1 ring-slate-200" />
              <figcaption className="mt-1 truncate text-xs text-slate-500">{a.name || "Photo"} · {a.width}×{a.height}</figcaption>
              {(me.all || a.uploaded_by === me.user) && (
                <button type="button" aria-label="Delete photo" onClick={() => window.confirm("Delete this photo? Posters using it will show an empty box.") && run(() => wem.del(`/studio/assets/${a.id}`), { onDone: lib.reload })}
                        className="absolute top-1.5 right-1.5 rounded-md bg-white/90 p-1 text-rose-600 sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 shadow">
                  <Trash2 size={14} />
                </button>
              )}
            </figure>
          ))}
        </div>
      )}
    </div>
  );
}
