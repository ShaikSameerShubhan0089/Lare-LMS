// Design-system primitives. All styling reads Tailwind tokens from
// tailwind.config.js (which mirrors DESIGN.md). No ad-hoc hex here.
import { motion } from "framer-motion";
import { useOnDark } from "./Brand.jsx";

function cx(...c) {
  return c.filter(Boolean).join(" ");
}

/* ---------- Button ---------- */
// Company-site pills: navy primary, gold accent, glass secondary. On a navy
// surface (OnDarkContext) primary turns gold and secondary/ghost turn glass.
const BTN = {
  base:
    "inline-flex items-center justify-center gap-2 font-semibold rounded-full transition-all duration-200 hover:-translate-y-px active:translate-y-0 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 select-none",
  size: {
    sm: "h-9 px-4 text-sm",
    md: "h-11 px-5 text-sm",
    lg: "h-12 px-7 text-base",
  },
  variant: {
    primary:
      "bg-gradient-to-b from-brand-400 to-brand-600 text-white shadow-navy ring-1 ring-inset ring-white/10 hover:from-brand-500 hover:to-brand-700 dark:from-amber-400 dark:to-amber-500 dark:text-navy-900 dark:shadow-gold dark:hover:from-amber-300 dark:hover:to-amber-400",
    secondary:
      "bg-surface text-ink-900 border border-slate-200 shadow-sm hover:border-amber-500/60 hover:shadow-card",
    ghost: "bg-transparent text-ink-700 hover:bg-slate-100",
    amber: "bg-amber-400 text-navy-900 shadow-gold hover:bg-amber-500",
    danger: "bg-rose-500 text-white hover:bg-rose-600 shadow-sm",
  },
  dark: {
    primary: "bg-amber-400 text-navy-900 shadow-gold hover:bg-amber-500",
    secondary: "border border-white/20 bg-white/5 text-white backdrop-blur hover:bg-white/10 hover:border-white/35",
    ghost: "bg-transparent text-white/80 hover:bg-white/10 hover:text-white",
  },
};

export function Button({ variant = "primary", size = "md", className, as: As = "button", ...p }) {
  const onDark = useOnDark();
  const v = (onDark && BTN.dark[variant]) || BTN.variant[variant];
  return <As className={cx(BTN.base, BTN.size[size], v, className)} {...p} />;
}

/* ---------- Card ---------- */
export function Card({ className, children, ...p }) {
  return (
    <div className={cx("bg-surface rounded-2xl border border-slate-200/70 shadow-card dark:border-white/5", className)} {...p}>
      {children}
    </div>
  );
}

/* ---------- Field / Input ---------- */
export function Field({ label, hint, error, children, htmlFor }) {
  return (
    <label htmlFor={htmlFor} className="block">
      {label && <span className="block text-sm font-medium text-ink-900 mb-1.5">{label}</span>}
      {children}
      {error ? (
        <span className="mt-1.5 block text-sm text-rose-600">{error}</span>
      ) : hint ? (
        <span className="mt-1.5 block text-sm text-slate-500">{hint}</span>
      ) : null}
    </label>
  );
}

export function Input({ className, invalid, ...p }) {
  return (
    <input
      className={cx(
        "w-full h-11 px-4 rounded-xl border bg-surface text-ink-900 placeholder:text-slate-400 shadow-[inset_0_1px_2px_rgba(10,22,51,0.04)]",
        "transition-colors duration-200 focus:border-brand-400",
        invalid ? "border-rose-400" : "border-slate-200 hover:border-slate-300",
        className,
      )}
      {...p}
    />
  );
}

/* ---------- Badge ---------- */
export function Badge({ tone = "brand", className, children }) {
  const tones = {
    brand: "bg-brand-500/10 text-brand-600 ring-1 ring-inset ring-brand-500/15",
    amber: "bg-amber-500/15 text-amber-800 dark:text-amber-400 ring-1 ring-inset ring-amber-500/25",
    teal: "bg-teal-500/12 text-teal-600",
    slate: "bg-slate-100 text-slate-600",
    rose: "bg-rose-500/10 text-rose-600",
  };
  const darkTones = {
    brand: "bg-white/10 text-white ring-1 ring-inset ring-white/20",
    amber: "bg-amber-400/15 text-amber-300 ring-1 ring-inset ring-amber-400/30",
    teal: "bg-teal-400/15 text-teal-400 ring-1 ring-inset ring-teal-400/30",
    slate: "bg-white/10 text-navy-300 ring-1 ring-inset ring-white/15",
    rose: "bg-rose-500/25 text-white ring-1 ring-inset ring-rose-500/40",
  };
  const onDark = useOnDark();
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold",
        (onDark ? darkTones : tones)[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

/* ---------- XP bar (gamification) ---------- */
export function XPBar({ value = 0, max = 100, label }) {
  const pct = Math.max(0, Math.min(100, Math.round((value / max) * 100)));
  return (
    <div>
      {label && (
        <div className="flex justify-between text-xs font-medium text-slate-500 mb-1.5">
          <span>{label}</span>
          <span className="tabular-nums">
            {value}/{max} XP
          </span>
        </div>
      )}
      <div className="h-2.5 w-full rounded-full bg-slate-200 overflow-hidden shadow-[inset_0_1px_2px_rgba(10,22,51,0.12)]">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-amber-600 via-amber-500 to-amber-300 shadow-[0_0_12px_rgba(245,182,13,0.55)]"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.7, ease: "easeOut" }}
        />
      </div>
    </div>
  );
}

/* ---------- Stat tile ---------- */
export function StatTile({ icon: Icon, label, value, tone = "brand", sub }) {
  const tones = {
    brand: "text-white bg-gradient-to-br from-brand-400 to-brand-700 shadow-navy",
    amber: "text-navy-900 bg-gradient-to-br from-amber-300 to-amber-500 shadow-gold",
    teal: "text-white bg-gradient-to-br from-teal-400 to-teal-600 shadow-sm",
  };
  return (
    <Card className="relative overflow-hidden p-5 transition-all duration-300 hover:-translate-y-0.5 hover:shadow-lift">
      <span aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-amber-500/60 to-transparent" />
      <div className="flex items-start justify-between">
        <div>
          <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-slate-500">{label}</p>
          <p className="mt-1.5 text-[26px] leading-none font-display font-semibold text-ink-900 tabular-nums">
            {value}
          </p>
          {sub && <p className="mt-1.5 text-xs text-slate-500">{sub}</p>}
        </div>
        {Icon && (
          <span className={cx("grid place-items-center h-11 w-11 rounded-xl ring-1 ring-inset ring-white/20", tones[tone])}>
            <Icon size={20} strokeWidth={1.75} />
          </span>
        )}
      </div>
    </Card>
  );
}
