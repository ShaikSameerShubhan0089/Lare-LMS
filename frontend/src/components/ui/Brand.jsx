// Company brand kit (lareitcloudsolutions.com look): mono gold eyebrows, the
// glowing 3D circuit floor, white logo tiles and the two-logo lockup. Shared by
// the landing page, auth screens, app shell and page banners.
import { createContext, useContext, useId, useMemo } from "react";

// Lets primitives (Button) know they sit on a navy surface and restyle.
export const OnDarkContext = createContext(false);
export const useOnDark = () => useContext(OnDarkContext);

// "01 — SECTION" eyebrow. Omit `n` for a plain label.
export function Eyebrow({ n, children, dark = false, className = "" }) {
  return (
    <p className={`flex items-center gap-3 font-mono text-[11px] font-medium uppercase tracking-[0.22em] ${dark ? "text-amber-400" : "text-amber-600 dark:text-amber-400"} ${className}`}>
      <span className={`h-px w-8 ${dark ? "bg-amber-400/70" : "bg-amber-600/70 dark:bg-amber-400/70"}`} />
      {n ? `${n} — ` : ""}{children}
    </p>
  );
}

// Deterministic pseudo-random so the circuit looks the same on every render.
function rng(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) / 2147483647);
}

// Glowing 3D circuit floor (perspective-tilted SVG with pulsing gold nodes).
// `focus` moves the visible area (CSS radial-gradient position).
export function CircuitFloor({ className = "", seed = 7, focus = "62% 55%", density = 1 }) {
  const fid = useId().replace(/:/g, "");
  const { paths, nodes } = useMemo(() => {
    const r = rng(seed);
    const cols = Math.round(14 * density), rows = Math.round(8 * density), w = 1600, h = 900;
    const pts = [];
    for (let y = 0; y < rows; y++)
      for (let x = 0; x < cols; x++)
        pts.push([(x + 0.5) * (w / cols) + (r() - 0.5) * 60, (y + 0.5) * (h / rows) + (r() - 0.5) * 40]);
    const at = (x, y) => pts[y * cols + x];
    const ps = [];
    for (let y = 0; y < rows; y++)
      for (let x = 0; x < cols; x++) {
        const [ax, ay] = at(x, y);
        if (x < cols - 1 && r() > 0.35) {
          const [bx, by] = at(x + 1, y);
          ps.push(`M${ax} ${ay}H${(ax + bx) / 2}L${bx} ${by}`);
        }
        if (y < rows - 1 && r() > 0.55) {
          const [bx, by] = at(x, y + 1);
          ps.push(`M${ax} ${ay}V${(ay + by) / 2}L${bx} ${by}`);
        }
      }
    const ns = pts.filter(() => r() > 0.62).map(([x, y], i) => ({ x, y, d: (i % 7) * 0.45, big: i % 5 === 0 }));
    return { paths: ps, nodes: ns };
  }, [seed, density]);

  const mask = `radial-gradient(ellipse 55% 70% at ${focus}, #000 30%, transparent 78%)`;
  return (
    <div aria-hidden className={`pointer-events-none absolute inset-0 overflow-hidden [perspective:1100px] ${className}`}>
      <div
        className="absolute bottom-0 left-1/2 h-[95%] w-[150%]"
        style={{ transform: "translateX(-50%) rotateX(64deg)", transformOrigin: "50% 100%", maskImage: mask, WebkitMaskImage: mask }}
      >
        <svg viewBox="0 0 1600 900" className="h-full w-full" preserveAspectRatio="none">
          <defs>
            <filter id={fid} x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="4" result="b" />
              <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
          </defs>
          <g fill="none" stroke="#4E71B5" strokeOpacity="0.55" strokeWidth="1.4">
            {paths.map((d, i) => <path key={i} d={d} />)}
          </g>
          <g filter={`url(#${fid})`}>
            {nodes.map((n, i) => (
              <circle key={i} cx={n.x} cy={n.y} r={n.big ? 6 : 4} fill="#FFC94A"
                className="animate-pulse" style={{ animationDelay: `${n.d}s`, animationDuration: "2.8s" }} />
            ))}
          </g>
        </svg>
      </div>
    </div>
  );
}

// White tile so navy artwork stays crisp on dark surfaces.
export function BrandTile({ src, alt, size = 44, className = "" }) {
  return (
    <span className={`grid shrink-0 place-items-center rounded-[10px] bg-white shadow-[0_6px_20px_-6px_rgba(0,0,0,0.5)] ring-1 ring-white/40 ${className}`}
      style={{ height: size, width: size }}>
      <img src={src} alt={alt} className="object-contain" style={{ height: size - 8, width: size - 8 }} />
    </span>
  );
}

// Parent + subsidiary logo lockup, as in the landing header.
// `compact` stacks the two names under the tiles (for narrow rails).
export function BrandLockup({ size = 40, compact = false, className = "" }) {
  if (compact) {
    return (
      <div className={`flex items-center gap-2.5 ${className}`}>
        <BrandTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" size={size} />
        <BrandTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={size} />
        <div className="min-w-0 leading-tight">
          <p className="font-display text-[13px] font-bold tracking-wide text-white">LARE</p>
          <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-navy-300">Consulting · Cloud</p>
        </div>
      </div>
    );
  }
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <BrandTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" size={size} />
      <div className="leading-tight">
        <p className="font-display text-[15px] font-bold tracking-wide text-white">LARE</p>
        <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-navy-300">Consulting and Technologies</p>
      </div>
      <span className="mx-1 h-8 w-px bg-white/15" />
      <BrandTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={size} />
      <div className="leading-tight">
        <p className="font-display text-[15px] font-bold text-white">LARE Cloud Solutions</p>
        <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-amber-400">Industry × Academia</p>
      </div>
    </div>
  );
}

// Silver-to-gold headline gradient used on dark surfaces.
export const goldText = "bg-gradient-to-r from-white via-navy-300 to-amber-400 bg-clip-text text-transparent";
