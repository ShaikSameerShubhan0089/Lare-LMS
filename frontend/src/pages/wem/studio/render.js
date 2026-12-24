// One renderer for the poster studio: the editor, the layout previews, the
// thumbnails and the PNG / JPEG / PDF exports all draw through drawPoster, so
// what you see while editing is exactly what you download.
import { wem } from "../../../lib/api.js";

export const FONTS = {
  sans: "Inter, 'Segoe UI', Roboto, Arial, sans-serif",
  serif: "Georgia, 'Times New Roman', serif",
  display: "'Arial Black', 'Segoe UI Black', Impact, sans-serif",
  rounded: "'Trebuchet MS', 'Segoe UI', sans-serif",
  mono: "'Courier New', Consolas, monospace",
};
export const FONT_LABEL = { sans: "Clean sans", serif: "Classic serif", display: "Heavy display", rounded: "Friendly", mono: "Typewriter" };

const imgCache = new Map(); // src -> Promise<HTMLImageElement|null>
const qrCache = new Map(); // text -> Promise<string[]|null>

function loadUrl(url) {
  return new Promise((res) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = () => res(null);
    im.src = url;
  });
}

// brand:logo / brand:letterhead come from the brand; asset:<id> from the college library.
export function loadSrc(src, brand) {
  if (src === "brand:logo" || src === "brand:letterhead") {
    const url = brand?.[src === "brand:logo" ? "logo" : "letterhead"];
    return url ? loadUrl(url) : Promise.resolve(null);
  }
  if (!imgCache.has(src)) {
    imgCache.set(src, src.startsWith("asset:")
      ? wem.get(`/studio/assets/${src.slice(6)}`).then((a) => loadUrl(a.data_url)).catch(() => null)
      : Promise.resolve(null));
  }
  return imgCache.get(src);
}

export function rememberAsset(asset) {
  if (asset?.data_url) imgCache.set(`asset:${asset.id}`, loadUrl(asset.data_url));
}

export function loadQr(text) {
  if (!qrCache.has(text)) qrCache.set(text, wem.get(`/studio/qr?text=${encodeURIComponent(text)}`).then((r) => r.rows).catch(() => null));
  return qrCache.get(text);
}

// Every picture and QR code a document needs, keyed for drawPoster.
export async function loadAll(doc, brand) {
  const srcs = new Set((doc?.elements || []).filter((e) => e.type === "image").map((e) => e.src));
  if (doc?.bg?.src) srcs.add(doc.bg.src);
  const texts = new Set((doc?.elements || []).filter((e) => e.type === "qr").map((e) => e.text));
  const images = {};
  const qrs = {};
  await Promise.all([
    ...[...srcs].map(async (s) => { images[s] = await loadSrc(s, brand); }),
    ...[...texts].map(async (t) => { qrs[t] = await loadQr(t); }),
  ]);
  return { images, qrs };
}

function gradient(ctx, x, y, w, h, c1, c2, angle) {
  const a = ((angle - 90) * Math.PI) / 180;
  const len = (Math.abs(w * Math.cos(a)) + Math.abs(h * Math.sin(a))) / 2;
  const cx = x + w / 2;
  const cy = y + h / 2;
  const g = ctx.createLinearGradient(cx - Math.cos(a) * len, cy - Math.sin(a) * len, cx + Math.cos(a) * len, cy + Math.sin(a) * len);
  g.addColorStop(0, c1);
  g.addColorStop(1, c2);
  return g;
}

function roundRect(ctx, x, y, w, h, r) {
  const rr = Math.max(0, Math.min(r || 0, w / 2, h / 2));
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

function drawImageFit(ctx, im, x, y, w, h, fit) {
  const s = fit === "contain" ? Math.min(w / im.width, h / im.height) : Math.max(w / im.width, h / im.height);
  const dw = im.width * s;
  const dh = im.height * s;
  ctx.drawImage(im, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
}

export const fontOf = (e, size) => `${e.italic ? "italic " : ""}${e.weight === "bold" ? 700 : 400} ${size}px ${FONTS[e.font] || FONTS.sans}`;

function wrapLines(ctx, text, maxW) {
  const out = [];
  for (const para of String(text).split("\n")) {
    const words = para.split(/(\s+)/).filter((w) => w.length);
    let line = "";
    for (const w of words) {
      const next = line + w;
      if (ctx.measureText(next.trimEnd()).width <= maxW || !line.trim()) {
        if (!line.trim() && ctx.measureText(w).width > maxW) {
          // a single long word: break it by characters
          let part = "";
          for (const ch of w) {
            if (ctx.measureText(part + ch).width > maxW && part) { out.push(part); part = ch; } else part += ch;
          }
          line = part;
        } else line = next;
      } else {
        out.push(line.trimEnd());
        line = w.trimStart();
      }
    }
    out.push(line.trimEnd());
  }
  return out;
}

// The lines and font size a text box ends up with (shrinks to fit its box when autoFit).
export function layoutText(ctx, e) {
  const text = e.upper ? String(e.text || "").toUpperCase() : String(e.text || "");
  let size = e.size || 40;
  for (let i = 0; i < 40; i++) {
    ctx.font = fontOf(e, size);
    if ("letterSpacing" in ctx) ctx.letterSpacing = `${(e.letterSpacing || 0) * (size / (e.size || size))}px`;
    const lines = wrapLines(ctx, text, Math.max(4, e.w));
    const total = lines.length * size * (e.lineHeight || 1.2);
    if (e.autoFit === false || total <= e.h + 0.5 || size <= 8) return { lines, size };
    size = Math.max(8, size * 0.93);
  }
  return { lines: wrapLines(ctx, text, e.w), size };
}

function drawQr(ctx, rows, x, y, w, color, bg) {
  ctx.fillStyle = bg || "#ffffff";
  ctx.fillRect(x, y, w, w);
  if (!rows?.length) return;
  const pad = w * 0.06;
  const cell = (w - 2 * pad) / rows.length;
  ctx.fillStyle = color || "#000000";
  rows.forEach((row, r) => {
    for (let c = 0; c < row.length; c++) if (row[c] === "1") ctx.fillRect(x + pad + c * cell, y + pad + r * cell, cell + 0.4, cell + 0.4);
  });
}

function placeholder(ctx, x, y, w, h, label) {
  ctx.fillStyle = "#e5e7eb";
  ctx.fillRect(x, y, w, h);
  ctx.fillStyle = "#9ca3af";
  ctx.font = `600 ${Math.max(10, Math.min(w, h) * 0.12)}px ${FONTS.sans}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(label, x + w / 2, y + h / 2);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
}

export function drawElement(ctx, e, { images = {}, qrs = {} } = {}) {
  ctx.save();
  ctx.globalAlpha = e.opacity ?? 1;
  ctx.translate(e.x + e.w / 2, e.y + e.h / 2);
  if (e.rotation) ctx.rotate((e.rotation * Math.PI) / 180);
  ctx.translate(-e.w / 2, -e.h / 2);
  const { w, h } = e;
  if (e.type === "rect" || e.type === "ellipse") {
    if (e.type === "rect") roundRect(ctx, 0, 0, w, h, e.radius);
    else { ctx.beginPath(); ctx.ellipse(w / 2, h / 2, w / 2, h / 2, 0, 0, Math.PI * 2); }
    if (e.fill) { ctx.fillStyle = e.fill2 ? gradient(ctx, 0, 0, w, h, e.fill, e.fill2, e.angle ?? 180) : e.fill; ctx.fill(); }
    if (e.stroke && e.strokeWidth) { ctx.strokeStyle = e.stroke; ctx.lineWidth = e.strokeWidth; ctx.stroke(); }
  } else if (e.type === "image") {
    ctx.save();
    if (e.circle) { ctx.beginPath(); ctx.ellipse(w / 2, h / 2, w / 2, h / 2, 0, 0, Math.PI * 2); } else roundRect(ctx, 0, 0, w, h, e.radius);
    ctx.clip();
    const im = images[e.src];
    if (im) drawImageFit(ctx, im, 0, 0, w, h, e.fit);
    else placeholder(ctx, 0, 0, w, h, e.src === "brand:logo" ? "Logo" : "Photo");
    ctx.restore();
    if (e.borderColor && e.borderWidth) {
      if (e.circle) { ctx.beginPath(); ctx.ellipse(w / 2, h / 2, w / 2, h / 2, 0, 0, Math.PI * 2); } else roundRect(ctx, 0, 0, w, h, e.radius);
      ctx.strokeStyle = e.borderColor;
      ctx.lineWidth = e.borderWidth;
      ctx.stroke();
    }
  } else if (e.type === "text") {
    if (e.bg) { ctx.fillStyle = e.bg; roundRect(ctx, 0, 0, w, h, Math.min(w, h) * 0.12); ctx.fill(); }
    const { lines, size } = layoutText(ctx, e);
    const lh = size * (e.lineHeight || 1.2);
    ctx.fillStyle = e.color || "#111111";
    ctx.textBaseline = "top";
    ctx.textAlign = e.align || "left";
    if (e.shadow) { ctx.shadowColor = "rgba(0,0,0,0.45)"; ctx.shadowBlur = size * 0.18; ctx.shadowOffsetY = size * 0.05; }
    const ax = e.align === "center" ? w / 2 : e.align === "right" ? w : 0;
    lines.forEach((ln, i) => ctx.fillText(ln, ax, i * lh + (lh - size) / 2));
    if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
  } else if (e.type === "qr") {
    drawQr(ctx, qrs[e.text], 0, 0, w, e.color, e.bg);
  }
  ctx.restore();
}

export function drawPoster(ctx, doc, assets = {}, { skip } = {}) {
  const { w: W, h: H, bg = {} } = doc;
  ctx.save();
  ctx.fillStyle = bg.color2 ? gradient(ctx, 0, 0, W, H, bg.color || "#ffffff", bg.color2, bg.angle ?? 180) : bg.color || "#ffffff";
  ctx.fillRect(0, 0, W, H);
  const bim = bg.src && assets.images?.[bg.src];
  if (bim) { ctx.globalAlpha = bg.opacity ?? 1; drawImageFit(ctx, bim, 0, 0, W, H, "cover"); ctx.globalAlpha = 1; }
  ctx.restore();
  for (const e of doc.elements || []) if (e.id !== skip) drawElement(ctx, e, assets);
}

// The poster as an image. scale 2 gives print quality.
export async function exportImage(doc, brand, { type = "image/png", quality = 0.92, scale = 1, assets } = {}) {
  const a = assets || (await loadAll(doc, brand));
  const c = document.createElement("canvas");
  c.width = Math.round(doc.w * scale);
  c.height = Math.round(doc.h * scale);
  const ctx = c.getContext("2d");
  ctx.scale(scale, scale);
  drawPoster(ctx, doc, a);
  return c.toDataURL(type, quality);
}

export async function thumbnail(doc, brand, assets) {
  return exportImage(doc, brand, { type: "image/jpeg", quality: 0.8, scale: 360 / doc.w, assets });
}

// Downscale a picture the user picks, so uploads stay small (PNG keeps transparency).
export function shrinkFile(file, { max = 2000, type, quality = 0.88, white = false } = {}) {
  return new Promise((res, rej) => {
    const url = URL.createObjectURL(file);
    const im = new Image();
    im.onload = () => {
      const s = Math.min(1, max / Math.max(im.width, im.height));
      const c = document.createElement("canvas");
      c.width = Math.max(1, Math.round(im.width * s));
      c.height = Math.max(1, Math.round(im.height * s));
      const ctx = c.getContext("2d");
      const out = type || (file.type === "image/png" ? "image/png" : "image/jpeg");
      if (white || out === "image/jpeg") { ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, c.width, c.height); }
      ctx.drawImage(im, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      res({ data_url: c.toDataURL(out, quality), w: c.width, h: c.height, canvas: c });
    };
    im.onerror = () => { URL.revokeObjectURL(url); rej(new Error("That file is not a picture we can read")); };
    im.src = url;
  });
}

export async function uploadPhotos(cid, files) {
  const out = [];
  for (const f of files) {
    const big = await shrinkFile(f, { max: f.type === "image/png" ? 1600 : 2000 });
    const small = await shrinkFile(f, { max: 320, type: "image/jpeg", quality: 0.75 });
    const a = await wem.post(`/studio/colleges/${cid}/assets`, { data_url: big.data_url, thumb: small.data_url, name: f.name.replace(/\.[^.]+$/, "").slice(0, 120) });
    rememberAsset(a);
    out.push(a);
  }
  return out;
}

export const newId = () => Math.random().toString(36).slice(2, 10);
