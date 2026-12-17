import { Link } from "react-router-dom";
import { Sparkles, ShieldCheck, Trophy } from "lucide-react";
import { BrandLockup, BrandTile, CircuitFloor, Eyebrow, goldText } from "../components/ui/Brand.jsx";

// Per-product brand for the auth rail. Learn and Hire are separate apps with
// separate accounts, so each login wears its own identity.
const BRAND = {
  learn: {
    name: "LARE Learn", tagline: "Learning platform",
    heading: ["Learn. Level up.", "Get placed."],
    blurb: "An AI-integrated, gamified path from your first year to a real Pre-Placement Offer.",
    points: [
      [Sparkles, "text-amber-400", "AI tutor & personalized study plans"],
      [Trophy, "text-amber-400", "XP, badges, streaks & leaderboards"],
      [ShieldCheck, "text-teal-400", "Certificates & a verifiable skill wallet"],
    ],
  },
  hire: {
    name: "LARE Hire", tagline: "Recruitment platform",
    heading: ["Assess. Decide.", "Hire with proof."],
    blurb: "Run drives end-to-end — proctored exams, coding rounds, interviews, and evidence-based decisions.",
    points: [
      [ShieldCheck, "text-teal-400", "Proctored exams & coding rounds"],
      [Trophy, "text-amber-400", "Structured interviews & scorecards"],
      [Sparkles, "text-amber-400", "AI insights & decision intelligence"],
    ],
  },
};

// Focused single-panel auth with a navy brand rail in the company-site style.
export function AuthLayout({ title, subtitle, children, footer, product = "learn" }) {
  const b = BRAND[product] || BRAND.learn;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[1.05fr_1fr]">
      {/* Brand rail */}
      <div className="hidden lg:flex flex-col justify-between bg-navy-950 text-white p-10 xl:p-12 relative overflow-hidden">
        <div aria-hidden className="absolute inset-0 bg-[radial-gradient(ellipse_90%_70%_at_0%_0%,rgba(27,58,107,0.9),transparent_60%)]" />
        <div aria-hidden className="absolute inset-0 opacity-[0.06] [background-image:linear-gradient(rgba(255,255,255,.7)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.7)_1px,transparent_1px)] [background-size:48px_48px]" />
        <CircuitFloor focus="55% 70%" />
        <div aria-hidden className="absolute -right-16 top-1/3 h-72 w-72 rounded-full bg-amber-400/10 blur-3xl" />

        <Link to="/" className="relative">
          <BrandLockup size={42} />
        </Link>

        <div className="relative">
          <Eyebrow dark>{b.name} · {b.tagline}</Eyebrow>
          <h2 className={`mt-5 text-4xl xl:text-5xl font-display font-bold leading-[1.08] ${goldText}`}>
            {b.heading[0]}
            <br />
            {b.heading[1]}
          </h2>
          <p className="mt-5 text-navy-300 max-w-md leading-relaxed">{b.blurb}</p>
          <ul className="mt-8 grid gap-3 max-w-md">
            {b.points.map(([Icon, color, text]) => (
              <li key={text} className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-white/90 backdrop-blur shadow-[0_10px_30px_-18px_rgba(0,0,0,0.8)]">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white/[0.06] ring-1 ring-inset ring-white/10">
                  <Icon size={17} className={color} />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        <p className="relative font-mono text-[10px] uppercase tracking-[0.16em] text-navy-300/80">
          © {new Date().getFullYear()} LARE Cloud Solutions · A Lare Consulting and Technologies company
        </p>
      </div>

      {/* Form panel */}
      <div className="relative flex flex-col justify-center px-5 py-12 sm:px-10 bg-slate-50 bg-[radial-gradient(ellipse_80%_50%_at_100%_0%,rgb(var(--c-brand-50)),transparent_70%)]">
        <div className="mx-auto w-full max-w-sm">
          <div className="lg:hidden mb-8 flex flex-col items-center text-center">
            <Link to="/" className="flex items-center gap-2.5">
              <BrandTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" size={56} />
              <BrandTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={56} />
            </Link>
            <p className="mt-3 font-display font-bold text-lg text-ink-900">{b.name}</p>
          </div>
          <div className="rounded-3xl border border-slate-200/70 bg-surface/90 p-7 sm:p-8 shadow-lift backdrop-blur dark:border-white/5">
            <Eyebrow>{b.name}</Eyebrow>
            <h1 className="mt-3 text-2xl font-display font-bold text-ink-900">{title}</h1>
            {subtitle && <p className="mt-1.5 text-slate-500">{subtitle}</p>}
            <div className="mt-7">{children}</div>
          </div>
          {footer && <div className="mt-6 text-sm text-slate-500 text-center">{footer}</div>}
        </div>
      </div>
    </div>
  );
}
