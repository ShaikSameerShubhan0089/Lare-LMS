import { useLocation } from "react-router-dom";
import { Loader2, Inbox, WifiOff } from "lucide-react";
import { CircuitFloor, Eyebrow, OnDarkContext, useOnDark } from "./Brand.jsx";

function sectionFor(path) {
  if (path.startsWith("/wem")) return "Workshops & Events";
  if (path.startsWith("/drive")) return "LARE Hire";
  if (path.startsWith("/lms")) return "LARE Learn";
  return "LARE Cloud Solutions";
}

// Navy page banner in the company-site style: 3D circuit floor, gold eyebrow,
// white display title. Actions in `right` render in their on-dark variants.
export function PageHeader({ title, subtitle, right, eyebrow }) {
  const { pathname } = useLocation();
  return (
    <div className="relative mb-7 overflow-hidden rounded-3xl bg-navy-950 px-6 py-7 shadow-lift ring-1 ring-white/5 sm:px-8 sm:py-8">
      <div aria-hidden className="absolute inset-0 bg-[radial-gradient(ellipse_80%_120%_at_100%_0%,rgba(27,58,107,0.85),transparent_60%)]" />
      <div aria-hidden className="absolute inset-0 opacity-[0.07] [background-image:linear-gradient(rgba(255,255,255,.6)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.6)_1px,transparent_1px)] [background-size:44px_44px]" />
      <CircuitFloor focus="82% 60%" className="opacity-80" />
      <div aria-hidden className="absolute -right-12 -top-16 h-48 w-48 rounded-full bg-amber-400/15 blur-3xl" />
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-amber-400/60 to-transparent" />
      <div className="relative flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <Eyebrow dark>{eyebrow || sectionFor(pathname)}</Eyebrow>
          <h1 className="mt-3 font-display text-2xl font-bold leading-tight text-white sm:text-[30px]">{title}</h1>
          {subtitle && <p className="mt-1.5 max-w-2xl text-navy-300">{subtitle}</p>}
        </div>
        {right && (
          <OnDarkContext.Provider value={true}>
            <div className="flex flex-wrap items-center gap-2">{right}</div>
          </OnDarkContext.Provider>
        )}
      </div>
    </div>
  );
}

export function Loading({ label = "Loading…" }) {
  return (
    <div className="grid place-items-center py-20 text-slate-400">
      <span className="relative mb-3 grid h-12 w-12 place-items-center">
        <span className="absolute inset-0 rounded-full bg-amber-400/20 blur-md" />
        <Loader2 className="relative animate-spin text-amber-500" size={28} />
      </span>
      <p className="font-mono text-xs uppercase tracking-[0.18em]">{label}</p>
    </div>
  );
}

export function EmptyState({ title = "Nothing here yet", hint }) {
  return (
    <div className="grid place-items-center py-16 text-center">
      <span className="mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-brand-50 to-amber-50 text-brand-500 shadow-card ring-1 ring-slate-200 dark:to-brand-100">
        <Inbox size={24} />
      </span>
      <p className="font-display font-semibold text-ink-900">{title}</p>
      {hint && <p className="text-sm text-slate-500 mt-1 max-w-sm">{hint}</p>}
    </div>
  );
}

// Small indicator: are we showing live backend data or the offline demo set?
export function DataSource({ live }) {
  const onDark = useOnDark();
  if (live) return null;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ring-1 ring-inset ${
      onDark ? "bg-amber-400/10 text-amber-300 ring-amber-400/30" : "bg-amber-500/15 text-amber-700 ring-amber-500/25 dark:text-amber-400"
    }`}>
      <WifiOff size={12} /> Demo data (backend offline)
    </span>
  );
}
