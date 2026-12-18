import { useEffect } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, ArrowUpRight, ChevronRight } from "lucide-react";
import { CircuitFloor } from "../../components/ui/Brand.jsx";
import { COMPANY_NAME, LEADERSHIP, companyProfileUrl, leaderBySlug } from "../../content/site.js";
import {
  SiteHeader, StatsBand, ProductsSection, ProgrammeSection, AboutSection, LeadershipSection,
  CtaBand, SiteFooter, TiltCard, fadeUp, pillGold, pillGhost,
} from "./parts.jsx";

/*
 * Separate public pages: /products, /programme, /about, /leadership and one
 * page per leader. Each reuses the home page's sections, under its own <h1>.
 */

function Shell({ children }) {
  useEffect(() => { window.scrollTo(0, 0); }, []);
  return (
    <div className="min-h-screen bg-[#F7F9FC] text-navy-900">
      <SiteHeader solid />
      <main>{children}</main>
      <CtaBand />
      <SiteFooter />
    </div>
  );
}

function Crumbs({ items }) {
  return (
    <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-sm text-slate-400">
      <Link to="/" className="hover:text-white">Home</Link>
      {items.map(([label, to]) => (
        <span key={label} className="flex items-center gap-1.5">
          <ChevronRight size={14} className="text-slate-600" />
          {to ? <Link to={to} className="hover:text-white">{label}</Link> : <span className="text-slate-200">{label}</span>}
        </span>
      ))}
    </nav>
  );
}

function PageHero({ crumbs, title, lede }) {
  return (
    <section className="relative overflow-hidden bg-navy-950 pt-[76px]">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_70%_at_75%_10%,rgba(43,76,147,0.45),transparent_60%)]" />
      <CircuitFloor className="opacity-70" />
      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
        className="relative mx-auto max-w-7xl px-5 pt-14 pb-16 lg:pt-20 lg:pb-20">
        <Crumbs items={crumbs} />
        <h1 className="mt-6 max-w-4xl font-display font-bold leading-[1.04] tracking-[-0.02em] text-4xl sm:text-5xl lg:text-6xl">
          <span className="bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">{title}</span>
        </h1>
        {lede && <p className="mt-5 max-w-2xl text-lg leading-relaxed text-slate-300">{lede}</p>}
      </motion.div>
      <div className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-amber-400/40 to-transparent" />
    </section>
  );
}

export function ProductsPage() {
  return (
    <Shell>
      <PageHero crumbs={[["Products"]]} title="LARE Learn and LARE Hire"
        lede="LARE Learn grows job-ready talent over four years. LARE Hire proves it and places it, on the same evidence, end to end." />
      <ProductsSection />
    </Shell>
  );
}

export function ProgrammePage() {
  return (
    <Shell>
      <PageHero crumbs={[["Programme"]]} title="The four-year LARE programme"
        lede="Structured training and placement, from foundation and personality in year one to an industry capstone and an offer in year four." />
      <ProgrammeSection />
      <StatsBand />
    </Shell>
  );
}

export function AboutPage() {
  return (
    <Shell>
      <PageHero crumbs={[["About"]]} title="About LARE"
        lede="Lare Consulting and Technologies delivers software engineering. Its subsidiary, LARE Cloud Solutions, builds and runs LARE Learn and LARE Hire." />
      <AboutSection />
      <StatsBand />
    </Shell>
  );
}

export function LeadershipPage() {
  return (
    <Shell>
      <PageHero crumbs={[["Leadership"]]} title="Leadership"
        lede={`The founding, finance and advisory committees of ${COMPANY_NAME} and LARE Cloud Solutions.`} />
      <LeadershipSection internal />
    </Shell>
  );
}

export function LeaderProfilePage() {
  const { slug } = useParams();
  const p = leaderBySlug(slug);
  if (!p) return <Navigate to="/leadership" replace />;
  const others = LEADERSHIP.filter((o) => o.slug !== p.slug);

  return (
    <Shell>
      <section className="relative overflow-hidden bg-navy-950 pt-[76px]">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_70%_70%_at_80%_20%,rgba(43,76,147,0.45),transparent_60%),radial-gradient(ellipse_50%_40%_at_10%_90%,rgba(245,182,13,0.10),transparent_60%)]" />
        <CircuitFloor className="opacity-60" />
        <div className="relative mx-auto max-w-7xl px-5 pt-14 pb-20 lg:pt-20 lg:pb-24">
          <Crumbs items={[["Leadership", "/leadership"], [p.name]]} />
          <div className="mt-10 grid lg:grid-cols-[0.8fr_1.2fr] gap-12 items-center">
            <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.6 }} className="max-w-sm w-full mx-auto lg:mx-0">
              <TiltCard max={8} className="rounded-[28px]">
                <div className="rounded-[28px] border border-white/10 overflow-hidden shadow-[0_40px_80px_-30px_rgba(0,0,0,0.8)]">
                  <img src={p.photo} alt={`${p.name}, ${p.title}`} className="w-full aspect-[4/4.4] object-cover object-top" />
                </div>
              </TiltCard>
            </motion.div>
            <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.1 }}>
              <span className="inline-flex rounded-full border border-amber-400/40 bg-amber-400/10 px-3.5 py-1.5 font-mono text-[10.5px] uppercase tracking-[0.18em] text-amber-300">
                {p.committee}
              </span>
              <h1 className="mt-5 font-display font-bold leading-[1.04] tracking-[-0.02em] text-4xl sm:text-5xl lg:text-6xl text-white">{p.name}</h1>
              <p className="mt-4 text-xl text-slate-200">{p.title}</p>
              <p className="mt-2 text-slate-400">{COMPANY_NAME} · LARE Cloud Solutions</p>
              <div className="mt-6 flex flex-wrap gap-2">
                {p.tags.map((t) => (
                  <span key={t} className="rounded-full border border-white/15 px-3 py-1.5 font-mono text-[10.5px] uppercase tracking-[0.12em] text-slate-200">{t}</span>
                ))}
              </div>
              <div className="mt-9 flex flex-wrap gap-3">
                <a href={companyProfileUrl(p)} target="_blank" rel="noreferrer" className={pillGold}>
                  Full profile on lareitcloudsolutions.com <ArrowUpRight size={18} />
                </a>
                <Link to="/leadership" className={pillGhost}>All leadership</Link>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      <section className="relative">
        <div className="mx-auto max-w-7xl px-5 py-20">
          <motion.h2 {...fadeUp} className="font-display text-3xl sm:text-4xl font-bold tracking-[-0.02em] text-navy-900">Also in leadership</motion.h2>
          <div className="mt-10 grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {others.map((o) => (
              <Link key={o.slug} to={`/leadership/${o.slug}`}
                className="group flex items-center gap-4 rounded-2xl border border-slate-200 bg-white p-4 hover:border-amber-400 hover:shadow-[0_20px_40px_-25px_rgba(10,22,51,0.45)] transition-all">
                <img src={o.photo} alt="" loading="lazy" className="h-16 w-16 rounded-xl object-cover object-top" />
                <div className="min-w-0">
                  <p className="font-display font-semibold text-navy-900">{o.name}</p>
                  <p className="text-sm text-slate-500 line-clamp-2">{o.title}</p>
                </div>
                <ArrowRight size={18} className="ml-auto shrink-0 text-slate-400 group-hover:text-amber-600 transition-colors" />
              </Link>
            ))}
          </div>
        </div>
      </section>
    </Shell>
  );
}
