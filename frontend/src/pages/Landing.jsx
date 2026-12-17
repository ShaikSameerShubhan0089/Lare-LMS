import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useScroll, useTransform, useMotionValue, useSpring, useMotionTemplate } from "framer-motion";
import {
  ArrowRight,
  ArrowUpRight,
  Sparkles,
  Trophy,
  Code2,
  ShieldCheck,
  GraduationCap,
  Building2,
  Users,
  Briefcase,
  Award,
  TrendingUp,
  Mail,
  MapPin,
} from "lucide-react";
import { XPBar } from "../components/ui/primitives.jsx";
import { Eyebrow, CircuitFloor, BrandTile as LogoTile } from "../components/ui/Brand.jsx";

/* ------------------------------------------------------------------ */
/* Content (company facts as published on lareitcloudsolutions.com)    */
/* ------------------------------------------------------------------ */

const COMPANY_SITE = "https://lareitcloudsolutions.com";

const STATS = [
  { icon: Users, value: 13786, suffix: "+", label: "Students trained" },
  { icon: Building2, value: 6, suffix: "", label: "Partner institutions" },
  { icon: Briefcase, value: 10, suffix: "", label: "Hiring drives" },
  { icon: Award, value: 95, suffix: "%", label: "Programme completion" },
];

const YEARS = [
  { n: "01", t: "Foundation & Personality", d: "Communication, aptitude and the habits that carry a career." },
  { n: "02", t: "Technical & Stream Discovery", d: "Core programming and finding the stream that fits." },
  { n: "03", t: "Placement Readiness", d: "Adaptive drills, mock drives and a verified skill wallet." },
  { n: "04", t: "Industry & Capstone", d: "Real projects, internships and the path to an offer." },
];

const SERVICES = [
  "Software Development", "Applied AI", "Cloud", "Automation",
  "Data & Analytics", "Digital Transformation", "Government Projects",
];
const PROGRAMMES = ["Industry Training", "Workshops", "Internships", "Recruitment", "Government programmes"];

const LEADERSHIP = [
  { committee: "Founding Committee", name: "Shiva Naga Teja A", title: "Founder & Chief Executive Officer", photo: "/team/shiva-naga-teja.webp", tags: ["Strategy", "ProEdge", "Government programmes"], slug: "shiva-naga-teja-a" },
  { committee: "Founding Committee", name: "Shaik Sameer", title: "Director of Software Engineering, AI Strategy & Technology", photo: "/team/shaik-sameer.webp", tags: ["Software engineering", "AI strategy", "Technology"], slug: "shaik-sameer" },
  { committee: "Founding Committee", name: "Babu Kottacheruvu Shaik", title: "Director of Human Resource, Operations & Business Development", photo: "/team/babu-shaik.webp", tags: ["Human resource", "Operations", "Business development"], slug: "babu-kottacheruvu-shaik" },
  { committee: "Finance Committee", name: "Ramesh Muttineni", title: "Chief Financial Officer", photo: "/team/ramesh-muttineni.webp", tags: ["ServiceNow", "ITSM", "Workflow automation"], slug: "ramesh-muttineni" },
  { committee: "Advisory Committee", name: "Sumanth K", title: "Co-founder & Chief Adviser", photo: "/team/sumanth-k.webp", tags: ["Strategy", "Governance"], slug: "sumanth-k" },
  { committee: "Advisory Committee", name: "Srikanth K", title: "Co-founder & Adviser", photo: "/team/srikanth-k.webp", tags: ["Advisory", "Strategy"], slug: "srikanth-k" },
];

/* ------------------------------------------------------------------ */
/* Visual building blocks                                              */
/* ------------------------------------------------------------------ */

function CountUp({ to, suffix = "", dur = 1.6 }) {
  const [n, setN] = useState(0);
  const started = useRef(false);
  const run = () => {
    if (started.current) return;
    started.current = true;
    const t0 = performance.now();
    const tick = (t) => {
      const p = Math.min(1, (t - t0) / (dur * 1000));
      setN(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };
  return (
    <motion.span onViewportEnter={run} viewport={{ once: true, amount: 0.5 }}>
      {n.toLocaleString()}{suffix}
    </motion.span>
  );
}

// Card that tilts in 3D toward the cursor, with a soft moving glare.
function TiltCard({ children, className = "", max = 9, glare = true }) {
  const mx = useMotionValue(0.5);
  const my = useMotionValue(0.5);
  const rx = useSpring(useTransform(my, [0, 1], [max, -max]), { stiffness: 180, damping: 18 });
  const ry = useSpring(useTransform(mx, [0, 1], [-max, max]), { stiffness: 180, damping: 18 });
  const gx = useTransform(mx, (v) => `${v * 100}%`);
  const gy = useTransform(my, (v) => `${v * 100}%`);
  const bg = useMotionTemplate`radial-gradient(420px circle at ${gx} ${gy}, rgba(255,255,255,0.14), transparent 45%)`;
  return (
    <motion.div
      onMouseMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        mx.set((e.clientX - r.left) / r.width);
        my.set((e.clientY - r.top) / r.height);
      }}
      onMouseLeave={() => { mx.set(0.5); my.set(0.5); }}
      style={{ rotateX: rx, rotateY: ry, transformPerspective: 1000, transformStyle: "preserve-3d" }}
      className={`relative will-change-transform ${className}`}
    >
      {children}
      {glare && <motion.div aria-hidden style={{ background: bg }} className="pointer-events-none absolute inset-0 rounded-[inherit]" />}
    </motion.div>
  );
}

const fadeUp = {
  initial: { opacity: 0, y: 22 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, amount: 0.2 },
  transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] },
};

const pillGold = "inline-flex items-center gap-2 h-12 px-6 rounded-full bg-amber-400 text-navy-900 font-semibold shadow-[0_10px_30px_-8px_rgba(245,182,13,0.65)] hover:bg-amber-500 hover:-translate-y-0.5 transition-all";
const pillGhost = "inline-flex items-center gap-2 h-12 px-6 rounded-full border border-white/20 bg-white/5 text-white font-semibold backdrop-blur hover:bg-white/10 hover:border-white/35 transition-all";

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function Landing() {
  const { scrollY } = useScroll();
  const heroY = useTransform(scrollY, [0, 600], [0, -70]);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => scrollY.on("change", (v) => setScrolled(v > 24)), [scrollY]);

  return (
    <div className="min-h-screen bg-[#F7F9FC] text-navy-900">
      {/* ---------- Header: both brands ---------- */}
      <header className={`fixed inset-x-0 top-0 z-50 transition-all duration-300 ${scrolled ? "bg-navy-950/95 backdrop-blur-xl border-b border-white/10 shadow-[0_10px_30px_-15px_rgba(0,0,0,0.6)]" : "bg-transparent"}`}>
        <div className="mx-auto max-w-7xl h-[76px] px-5 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-3 min-w-0" aria-label="LARE home">
            <LogoTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" />
            <span className="hidden sm:flex flex-col leading-none">
              <span className="font-display text-lg font-bold tracking-[0.18em] text-white">LARE</span>
              <span className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.2em] text-navy-300">Consulting and Technologies</span>
            </span>
            <span className="mx-1 hidden md:block h-9 w-px bg-white/15" />
            <LogoTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" />
            <span className="hidden md:flex flex-col leading-none">
              <span className="font-display text-sm font-semibold text-white">LARE Cloud Solutions</span>
              <span className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.2em] text-amber-400">Industry × Academia</span>
            </span>
          </Link>
          <nav className="flex items-center gap-1 sm:gap-2">
            <a href="#products" className="hidden lg:inline-flex px-3 py-2 text-sm text-slate-300 hover:text-white">Products</a>
            <a href="#about" className="hidden lg:inline-flex px-3 py-2 text-sm text-slate-300 hover:text-white">About</a>
            <a href="#leadership" className="hidden lg:inline-flex px-3 py-2 text-sm text-slate-300 hover:text-white">Leadership</a>
            <Link to="/learn/login" className="sm:hidden px-2 py-2 text-sm font-medium text-white">Sign in</Link>
            <Link to="/learn/login" className="hidden sm:inline-flex px-3 py-2 text-sm font-medium text-white hover:text-amber-400">Learn login</Link>
            <Link to="/hire/login" className="hidden sm:inline-flex px-3 py-2 text-sm font-medium text-white hover:text-amber-400">Hire login</Link>
            <Link to="/learn/register" className="ml-1 inline-flex items-center gap-1.5 h-10 px-5 rounded-full bg-amber-400 text-navy-900 text-sm font-semibold shadow-[0_8px_24px_-8px_rgba(245,182,13,0.7)] hover:bg-amber-500 transition-colors">
              Get started <ArrowRight size={15} />
            </Link>
          </nav>
        </div>
      </header>

      {/* ---------- Hero ---------- */}
      <section className="relative overflow-hidden bg-navy-950 pt-[76px]">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_60%_at_70%_20%,rgba(43,76,147,0.45),transparent_60%),radial-gradient(ellipse_50%_40%_at_10%_80%,rgba(245,182,13,0.10),transparent_60%)]" />
        <CircuitFloor />
        <div className="relative mx-auto max-w-7xl px-5 pt-16 pb-24 lg:pt-24 lg:pb-32 grid lg:grid-cols-[1.1fr_0.9fr] gap-14 items-center">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}>
            <span className="inline-flex items-center gap-2 rounded-full border border-amber-400/40 bg-amber-400/10 px-3.5 py-1.5 font-mono text-[10.5px] uppercase tracking-[0.2em] text-amber-300">
              <Code2 size={12} /> LARE Learn · LARE Hire
            </span>
            <h1 className="mt-6 font-display font-bold leading-[1.02] tracking-[-0.02em] text-5xl sm:text-6xl lg:text-7xl">
              <span className="bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">Where careers</span>
              <br />
              <span className="bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">are built</span>
              <br />
              <span className="bg-gradient-to-r from-amber-300 via-amber-400 to-amber-500 bg-clip-text text-transparent">— and proven.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-300">
              A four-year, AI-guided journey that makes students genuinely job-ready, and an evidence-driven
              hiring engine that places them. Built by LARE Cloud Solutions, a Lare Consulting and Technologies company.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link to="/learn/register" className={pillGold}>Start learning <ArrowRight size={18} /></Link>
              <Link to="/hire/login" className={pillGhost}><Briefcase size={17} /> Enter LARE Hire</Link>
              <Link to="/drive/attend" className={pillGhost}>Attend a drive</Link>
            </div>
            <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-2 font-mono text-[11px] uppercase tracking-[0.16em] text-slate-400">
              <span className="flex items-center gap-1.5"><ShieldCheck size={14} className="text-amber-400" /> Proctored</span>
              <span className="flex items-center gap-1.5"><Sparkles size={14} className="text-amber-400" /> AI-native</span>
              <span className="flex items-center gap-1.5"><TrendingUp size={14} className="text-amber-400" /> Evidence-driven</span>
            </div>
          </motion.div>

          {/* 3D product preview */}
          <motion.div style={{ y: heroY }} initial={{ opacity: 0, scale: 0.94 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, delay: 0.15 }} className="relative">
            <div aria-hidden className="absolute -inset-10 rounded-full bg-[radial-gradient(circle,rgba(78,113,181,0.35),transparent_65%)] blur-2xl" />
            <TiltCard max={12} className="rounded-3xl">
              <div className="rounded-3xl border border-white/15 bg-gradient-to-b from-navy-800/90 to-navy-900/90 shadow-[0_40px_80px_-30px_rgba(0,0,0,0.8)] backdrop-blur-xl overflow-hidden">
                <div className="flex items-center gap-1.5 px-5 h-11 border-b border-white/10 bg-white/[0.03]">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-teal-400/80" />
                  <span className="ml-3 font-mono text-[10.5px] text-slate-400 truncate">lms.lareitcloudsolutions.com</span>
                </div>
                <div className="p-6 [transform:translateZ(30px)]">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-mono text-[10.5px] uppercase tracking-[0.18em] text-slate-400">Your progress</p>
                      <p className="mt-1 font-display text-xl font-semibold text-white">Year 2 · Coding</p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-400/15 px-2.5 py-1 text-xs font-semibold text-amber-300"><Trophy size={13} /> Level 4</span>
                  </div>
                  <div className="mt-5 space-y-4 [&_*]:text-slate-300">
                    <XPBar value={720} max={1000} label="XP to next level" />
                  </div>
                  <div className="mt-4 grid grid-cols-3 gap-3">
                    {[
                      { k: "Streak", v: "12 days" },
                      { k: "Coding", v: "84%" },
                      { k: "Aptitude", v: "78%" },
                    ].map((s) => (
                      <div key={s.k} className="rounded-xl border border-white/10 bg-white/[0.04] p-3 text-center">
                        <p className="font-display text-lg font-semibold text-amber-300">{s.v}</p>
                        <p className="text-[11px] text-slate-400">{s.k}</p>
                      </div>
                    ))}
                  </div>
                  <div className="mt-4 rounded-xl border border-white/10 bg-white/[0.04] p-3 flex items-center gap-3">
                    <span className="grid place-items-center h-9 w-9 rounded-lg bg-amber-400/15 text-amber-300"><Code2 size={18} /></span>
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-white truncate">Next: DSA — Recursion challenge</p>
                      <p className="text-xs text-slate-400">Earn 120 XP · unlocks a badge</p>
                    </div>
                  </div>
                </div>
              </div>
            </TiltCard>
            <motion.div
              initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.7, duration: 0.5 }}
              className="absolute -bottom-6 -left-6 rounded-2xl border border-white/15 bg-navy-800/90 backdrop-blur-xl px-4 py-3 flex items-center gap-3 shadow-[0_20px_40px_-15px_rgba(0,0,0,0.7)]"
            >
              <span className="grid place-items-center h-9 w-9 rounded-xl bg-amber-400 text-navy-900"><Award size={17} /></span>
              <div><p className="text-[13px] font-semibold text-white leading-none">Offer received</p><p className="mt-1 text-[11px] text-slate-400">Shortlisted on evidence</p></div>
            </motion.div>
            <motion.div aria-hidden animate={{ y: [0, -14, 0] }} transition={{ repeat: Infinity, duration: 5, ease: "easeInOut" }}
              className="absolute -top-8 -right-5 h-20 w-20 rounded-full"
              style={{ background: "radial-gradient(circle at 32% 28%, #FFE7A8, #F5B60D 52%, #8A6400 100%)", boxShadow: "0 26px 50px -12px rgba(245,182,13,.55), inset -5px -7px 14px rgba(120,80,0,.45), inset 4px 5px 10px rgba(255,255,255,.45)" }} />
          </motion.div>
        </div>
        <div className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-amber-400/40 to-transparent" />
      </section>

      {/* ---------- Numbers ---------- */}
      <section className="relative bg-navy-900">
        <div className="mx-auto max-w-7xl px-5 py-14 grid grid-cols-2 lg:grid-cols-4 gap-4">
          {STATS.map((s, i) => (
            <motion.div key={s.label} {...fadeUp} transition={{ ...fadeUp.transition, delay: i * 0.08 }}
              className="rounded-2xl border border-white/10 bg-gradient-to-b from-white/[0.06] to-white/[0.02] p-6 text-center backdrop-blur">
              <span className="inline-grid place-items-center h-11 w-11 rounded-xl bg-amber-400/15 text-amber-300 mb-3"><s.icon size={22} /></span>
              <div className="font-display text-4xl sm:text-5xl font-bold text-white tabular-nums tracking-tight"><CountUp to={s.value} suffix={s.suffix} /></div>
              <p className="mt-1.5 font-mono text-[11px] uppercase tracking-[0.16em] text-slate-400">{s.label}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ---------- 01 Products ---------- */}
      <section id="products" className="relative scroll-mt-20 overflow-hidden">
        <div className="absolute inset-0 bg-[linear-gradient(rgba(10,22,51,0.04)_1px,transparent_1px),linear-gradient(90deg,rgba(10,22,51,0.04)_1px,transparent_1px)] bg-[size:72px_72px]" />
        <div className="relative mx-auto max-w-7xl px-5 py-24">
          <motion.div {...fadeUp} className="grid lg:grid-cols-2 gap-6 items-end mb-12">
            <div>
              <Eyebrow n="01">Two products</Eyebrow>
              <h2 className="mt-4 font-display text-4xl sm:text-5xl font-bold tracking-[-0.02em] text-navy-900">One journey.</h2>
            </div>
            <p className="text-lg text-slate-600 lg:text-right">LARE Learn grows the talent. LARE Hire proves it and places it, on the same evidence, end to end.</p>
          </motion.div>
          <div className="grid md:grid-cols-2 gap-6 [perspective:1400px]">
            {[
              {
                name: "LARE Learn", tag: "Four years. One platform. Career-ready.", icon: GraduationCap,
                points: [[Code2, "Branch-wise curriculum and adaptive coding drills"], [Sparkles, "AI tutor, skill map and micro-lessons"], [Trophy, "XP, badges and leaderboards"], [ShieldCheck, "Proctored assessments and a verifiable wallet"]],
                primary: ["/learn/register", "Start learning"], secondary: ["/learn/login", "Sign in"],
              },
              {
                name: "LARE Hire", tag: "Find the right talent, faster.", icon: Briefcase,
                points: [[Building2, "Campus drives and multi-round pipelines"], [Award, "Evidence-backed candidate intelligence"], [TrendingUp, "Decision confidence, not gut feel"], [Users, "Interviewer workspace and calibration"]],
                primary: ["/hire/login", "Hire login"], secondary: ["/drive/attend", "Attend a drive"],
              },
            ].map((p, i) => (
              <motion.div key={p.name} {...fadeUp} transition={{ ...fadeUp.transition, delay: i * 0.1 }}>
                <TiltCard max={6} className="h-full rounded-[28px]">
                  <div className={`h-full rounded-[28px] p-8 sm:p-10 border shadow-[0_30px_60px_-30px_rgba(10,22,51,0.45)] ${i === 0 ? "bg-gradient-to-br from-navy-800 to-navy-950 border-white/10 text-white" : "bg-white border-slate-200 text-navy-900"}`}>
                    <div className="flex items-center gap-4 [transform:translateZ(40px)]">
                      <span className={`grid place-items-center h-14 w-14 rounded-2xl ${i === 0 ? "bg-amber-400 text-navy-900" : "bg-navy-900 text-amber-400"} shadow-lg`}><p.icon size={26} /></span>
                      <div>
                        <p className="font-display text-2xl font-bold">{p.name}</p>
                        <p className={`text-sm ${i === 0 ? "text-slate-300" : "text-slate-500"}`}>{p.tag}</p>
                      </div>
                    </div>
                    <ul className="mt-8 space-y-3.5">
                      {p.points.map(([Ic, t]) => (
                        <li key={t} className={`flex items-start gap-3 text-[15px] ${i === 0 ? "text-slate-200" : "text-slate-600"}`}>
                          <Ic size={18} className={`mt-0.5 shrink-0 ${i === 0 ? "text-amber-400" : "text-amber-600"}`} />{t}
                        </li>
                      ))}
                    </ul>
                    <div className="mt-9 flex flex-wrap gap-3">
                      <Link to={p.primary[0]} className={i === 0 ? pillGold : "inline-flex items-center gap-2 h-12 px-6 rounded-full bg-navy-900 text-white font-semibold hover:bg-navy-700 transition-colors"}>
                        {p.primary[1]} <ArrowRight size={17} />
                      </Link>
                      <Link to={p.secondary[0]} className={i === 0 ? pillGhost : "inline-flex items-center gap-2 h-12 px-6 rounded-full border border-slate-300 font-semibold text-navy-900 hover:bg-slate-50 transition-colors"}>
                        {p.secondary[1]}
                      </Link>
                    </div>
                  </div>
                </TiltCard>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- 02 Programme ---------- */}
      <section className="relative overflow-hidden bg-navy-950">
        <div className="absolute inset-0 bg-[linear-gradient(rgba(255,255,255,0.035)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.035)_1px,transparent_1px)] bg-[size:72px_72px]" />
        <div className="absolute -top-32 left-1/2 -translate-x-1/2 h-72 w-[48rem] rounded-full bg-navy-600/40 blur-3xl" />
        <div className="relative mx-auto max-w-7xl px-5 py-24">
          <motion.div {...fadeUp}>
            <Eyebrow n="02" dark>The programme</Eyebrow>
            <h2 className="mt-4 font-display text-4xl sm:text-5xl font-bold tracking-[-0.02em] text-white">Four years, built progressively.</h2>
          </motion.div>
          <motion.div {...fadeUp} className="mt-12 rounded-[28px] border border-white/10 bg-white/[0.03] backdrop-blur overflow-hidden">
            <div className="flex items-center justify-between px-7 h-12 border-b border-white/10 font-mono text-[11px] uppercase tracking-[0.2em] text-slate-400">
              <span>Structured training &amp; placement</span><span>04 years</span>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-white/10">
              {YEARS.map((y) => (
                <div key={y.n} className="group p-7 hover:bg-white/[0.04] transition-colors">
                  <p className="font-mono text-sm text-slate-500">{y.n}</p>
                  <p className="mt-4 font-mono text-[13px] font-medium text-amber-400">year {Number(y.n)}</p>
                  <p className="mt-1 font-display text-lg font-semibold text-white">{y.t}</p>
                  <p className="mt-2 text-sm leading-relaxed text-slate-400">{y.d}</p>
                </div>
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      {/* ---------- 03 About ---------- */}
      <section id="about" className="relative scroll-mt-20">
        <div className="mx-auto max-w-7xl px-5 py-24">
          <motion.div {...fadeUp} className="grid lg:grid-cols-2 gap-6 items-end">
            <div>
              <Eyebrow n="03">About us</Eyebrow>
              <h2 className="mt-4 font-display text-4xl sm:text-5xl font-bold tracking-[-0.02em] text-navy-900">
                Software, engineered to be <span className="text-amber-600">run by your team.</span>
              </h2>
            </div>
            <p className="text-lg leading-relaxed text-slate-600">
              Software development, applied AI, cloud, automation and data work for MSMEs, enterprises and
              public-sector programmes, scoped honestly and delivered by the team that scoped it.
            </p>
          </motion.div>

          <div className="mt-14 grid lg:grid-cols-2 gap-6 [perspective:1400px]">
            {[
              { logo: "/brand/lct-logo.webp", name: "Lare Consulting and Technologies", role: "Parent company", body: "Delivers software development and engineering services.", chips: SERVICES, dark: false },
              { logo: "/brand/cloud-logo.webp", name: "LARE Cloud Solutions", role: "Subsidiary · Founded 2024", body: "Industry × Academia: training, workshops, internships and government programmes. LARE Learn and LARE Hire are built and run by this team.", chips: PROGRAMMES, dark: true },
            ].map((c, i) => (
              <motion.div key={c.name} {...fadeUp} transition={{ ...fadeUp.transition, delay: i * 0.1 }}>
                <TiltCard max={5} className="h-full rounded-[28px]">
                  <div className={`h-full rounded-[28px] border p-8 sm:p-10 shadow-[0_30px_60px_-30px_rgba(10,22,51,0.4)] ${c.dark ? "bg-gradient-to-br from-navy-800 to-navy-950 border-white/10" : "bg-white border-slate-200"}`}>
                    <div className="flex items-center gap-5 [transform:translateZ(36px)]">
                      <span className="grid place-items-center h-20 w-20 rounded-2xl bg-white shadow-lg ring-1 ring-slate-200">
                        <img src={c.logo} alt="" className="h-16 w-16 object-contain" />
                      </span>
                      <div>
                        <p className={`font-mono text-[11px] uppercase tracking-[0.18em] ${c.dark ? "text-amber-400" : "text-amber-600"}`}>{c.role}</p>
                        <p className={`mt-1 font-display text-2xl font-bold ${c.dark ? "text-white" : "text-navy-900"}`}>{c.name}</p>
                      </div>
                    </div>
                    <p className={`mt-6 leading-relaxed ${c.dark ? "text-slate-300" : "text-slate-600"}`}>{c.body}</p>
                    <div className="mt-6 flex flex-wrap gap-2">
                      {c.chips.map((s) => (
                        <span key={s} className={`rounded-full px-3 py-1.5 font-mono text-[10.5px] uppercase tracking-[0.12em] ${c.dark ? "border border-white/15 text-slate-200" : "border border-slate-200 bg-slate-50 text-navy-700"}`}>{s}</span>
                      ))}
                    </div>
                  </div>
                </TiltCard>
              </motion.div>
            ))}
          </div>

          <div className="mt-6 grid md:grid-cols-2 gap-6">
            {[
              ["Mission", "To build the platforms, run the programmes and operate the hiring infrastructure that make capability legible: to the student who has it, the institution producing it, and the employer looking for it."],
              ["Vision", "An Indian graduate's employability should be a function of what they can do, visible to anyone who needs to know it — not of which college they attended or who they know."],
            ].map(([k, v], i) => (
              <motion.div key={k} {...fadeUp} transition={{ ...fadeUp.transition, delay: i * 0.1 }}
                className="relative rounded-[28px] border border-amber-400/40 bg-gradient-to-br from-amber-400/[0.08] to-white p-8">
                <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-amber-600">{k}</p>
                <p className="mt-3 font-display text-xl leading-snug text-navy-900">{v}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- 04 Leadership ---------- */}
      <section id="leadership" className="relative scroll-mt-20 overflow-hidden bg-navy-950">
        <div className="absolute inset-0 bg-[linear-gradient(rgba(255,255,255,0.035)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.035)_1px,transparent_1px)] bg-[size:72px_72px]" />
        <div className="absolute -bottom-40 right-0 h-96 w-96 rounded-full bg-amber-400/10 blur-3xl" />
        <div className="relative mx-auto max-w-7xl px-5 py-24">
          <motion.div {...fadeUp} className="grid lg:grid-cols-2 gap-6 items-end mb-14">
            <div>
              <Eyebrow n="04" dark>Leadership</Eyebrow>
              <h2 className="mt-4 font-display text-4xl sm:text-5xl font-bold tracking-[-0.02em] text-white">The people behind LARE.</h2>
            </div>
            <p className="text-lg text-slate-400 lg:text-right">Our founders still touch delivery.</p>
          </motion.div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 [perspective:1400px]">
            {LEADERSHIP.map((p, i) => (
              <motion.div key={p.name} {...fadeUp} transition={{ ...fadeUp.transition, delay: (i % 3) * 0.08 }}>
                <TiltCard max={8} className="rounded-[26px]">
                  <a href={`${COMPANY_SITE}/about/leadership/${p.slug}`} target="_blank" rel="noreferrer"
                    className="group block rounded-[26px] border border-white/10 bg-gradient-to-b from-navy-800 to-navy-900 overflow-hidden shadow-[0_30px_60px_-30px_rgba(0,0,0,0.8)]">
                    <div className="relative aspect-[4/4.2] overflow-hidden">
                      <img src={p.photo} alt={p.name} loading="lazy"
                        className="h-full w-full object-cover object-top transition-transform duration-500 group-hover:scale-[1.05]" />
                      <div className="absolute inset-0 bg-gradient-to-t from-navy-900 via-navy-900/10 to-transparent" />
                      <span className="absolute left-5 top-5 rounded-full border border-amber-400/40 bg-navy-950/70 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.16em] text-amber-300 backdrop-blur">
                        {p.committee}
                      </span>
                      <ArrowUpRight size={20} className="absolute right-5 top-5 text-white/70 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                    </div>
                    <div className="relative -mt-14 p-6 [transform:translateZ(30px)]">
                      <p className="font-display text-xl font-bold text-white">{p.name}</p>
                      <p className="mt-1 text-sm text-slate-300">{p.title}</p>
                      <div className="mt-4 flex flex-wrap gap-1.5">
                        {p.tags.map((t) => (
                          <span key={t} className="rounded-full border border-white/15 px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.1em] text-slate-300">{t}</span>
                        ))}
                      </div>
                    </div>
                  </a>
                </TiltCard>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- CTA ---------- */}
      <section className="relative overflow-hidden bg-navy-900">
        <CircuitFloor className="opacity-60" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_60%_70%_at_50%_100%,rgba(245,182,13,0.16),transparent_70%)]" />
        <motion.div {...fadeUp} className="relative mx-auto max-w-4xl px-5 py-28 text-center">
          <h2 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold leading-[1.05] tracking-[-0.02em]">
            <span className="bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">Build career-ready talent.</span>
            <br />
            <span className="bg-gradient-to-r from-amber-300 to-amber-500 bg-clip-text text-transparent">Hire it with confidence.</span>
          </h2>
          <p className="mt-5 text-lg text-slate-300 max-w-xl mx-auto">One evidence-driven platform for students, colleges and recruiters.</p>
          <div className="mt-10 flex flex-wrap justify-center gap-3">
            <Link to="/learn/register" className={pillGold}>Start with Learn <ArrowRight size={18} /></Link>
            <Link to="/hire/login" className={pillGhost}>Enter LARE Hire</Link>
          </div>
        </motion.div>
      </section>

      {/* ---------- Footer ---------- */}
      <footer className="bg-navy-950 border-t border-white/10 text-slate-400">
        <div className="mx-auto max-w-7xl px-5 py-16 grid sm:grid-cols-2 lg:grid-cols-4 gap-10 text-sm">
          <div className="lg:col-span-2">
            <div className="flex items-center gap-3">
              <LogoTile src="/brand/lct-logo.webp" alt="Lare Consulting and Technologies" size={56} />
              <LogoTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={56} />
            </div>
            <p className="mt-5 font-display text-lg font-semibold text-white">Lare Consulting and Technologies</p>
            <p className="mt-2 max-w-md leading-relaxed">
              Software development, applied AI, cloud, automation and data work. LARE Cloud Solutions is our
              Industry × Academia subsidiary.
            </p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-amber-400">Platform</p>
            <ul className="mt-4 space-y-2.5">
              <li><Link to="/learn/login" className="hover:text-white">LARE Learn sign in</Link></li>
              <li><Link to="/hire/login" className="hover:text-white">LARE Hire sign in</Link></li>
              <li><a href="#about" className="hover:text-white">About us</a></li>
              <li><a href="#leadership" className="hover:text-white">Leadership</a></li>
              <li><a href={COMPANY_SITE} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-white">Company website <ArrowUpRight size={13} /></a></li>
            </ul>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-amber-400">Get in touch</p>
            <p className="mt-4 flex items-start gap-2"><Mail size={15} className="mt-0.5 shrink-0 text-amber-400" />
              <a href="mailto:info.market@lareitcloudsolutions.com" className="hover:text-white break-all">info.market@lareitcloudsolutions.com</a>
            </p>
            <p className="mt-3 flex items-start gap-2 leading-relaxed"><MapPin size={15} className="mt-0.5 shrink-0 text-amber-400" />
              <span>19-11-530/2, opp. Hosanna Ministries,<br />Guntur, Andhra Pradesh 522007, India</span>
            </p>
          </div>
        </div>
        <div className="border-t border-white/10">
          <p className="mx-auto max-w-7xl px-5 py-6 font-mono text-[11px] uppercase tracking-[0.14em] text-slate-500">
            © {new Date().getFullYear()} Lare Consulting and Technologies Pvt Ltd · LARE Cloud Solutions
          </p>
        </div>
      </footer>
    </div>
  );
}
