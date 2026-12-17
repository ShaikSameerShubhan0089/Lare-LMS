// Company lockup: parent (Lare Consulting and Technologies) + LARE Cloud
// Solutions, each on a white tile so the artwork stays crisp on any surface.
import { BrandTile } from "./Brand.jsx";

export function Logo({ className = "", size = 64 }) {
  const s = Math.round(size * 0.72);
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <BrandTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" size={s} />
      <BrandTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={s} />
    </span>
  );
}
