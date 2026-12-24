import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  Lightbulb, UserCheck,
  BookOpen,
  Trophy,
  Swords,
  Briefcase,
  BarChart3,
  Code2,
  Building2,
  FileStack,
  Award,
  Sparkles,
  ClipboardList,
  GraduationCap,
  BookMarked,
  Settings as SettingsIcon,
  KeyRound,
  LogOut,
  Menu,
  Bell,
  Brain,
  Compass,
  Target,
  Repeat,
  Wallet as WalletIcon,
  Gauge,
  Users,
  Boxes,
  ShieldCheck,
  ScrollText, Eraser,
  Library,
  Sun,
  Moon,
  CalendarDays,
  MessagesSquare,
  ClipboardCheck,
  Calculator,
  NotebookPen,
  Mic,
  Building,
  Rocket,
  Microscope,
  Medal,
  FileCheck2,
  Timer,
  Palette,
} from "lucide-react";
import { BrandTile } from "../ui/Brand.jsx";
import { Badge } from "../ui/primitives.jsx";
import { useAuth } from "../../lib/auth.jsx";
import { getTheme, toggleTheme } from "../../lib/theme.js";

const RECRUITER_ROLES = ["recruiter", "company_admin", "super_admin"];
const STAFF_ROLES = ["super_admin", "company_admin", "college_admin", "trainer"];
const PLATFORM_ADMIN = ["super_admin", "company_admin"];
const ACCESS_ROLES = ["super_admin", "company_admin", "college_admin", "tpo", "trainer"];
const PEOPLE_ADMIN = ["super_admin", "company_admin", "principal", "dean", "college_admin", "hod"];
const CLASS_ROLES = [...PEOPLE_ADMIN, "faculty", "tpo"];
const ANALYTICS_ROLES = ["super_admin", "company_admin", "college_admin",
  "principal", "dean", "hod", "tpo", "faculty", "trainer"];
const CONTENT_AUTHOR_ROLES = ["super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod"];
const STUDENT = ["student"];
// Poster Studio: LARE and college staff, never students.
const STUDIO_ROLES = [...PLATFORM_ADMIN, "principal", "dean", "college_admin", "hod", "tpo", "faculty", "trainer"];
const ACADEMIC_STAFF = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer"];
const INNOVATION_STAFF = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "tpo"];
const RESEARCH_GUIDES = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer", "tpo"];
const ACCREDITATION_ROLES = ["super_admin", "company_admin", "college_admin", "principal", "dean"];
const LEAGUE_STAFF = ["super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod", "tpo", "principal", "dean"];
const OFFER_STAFF = ["super_admin", "company_admin", "college_admin", "tpo", "principal", "dean", "hod"];
const PLACEMENT_STAFF = ["super_admin", "company_admin", "college_admin", "tpo", "trainer", "faculty", "hod"];

// Two standalone apps on one platform. Each product owns its own nav; they never
// appear together. Every item declares which roles may see it — students see only
// student pages, admins/recruiters only theirs. Items with no `roles` are shown
// to everyone in that app. Shared pages (profile/settings/notifications) live
// under each product's base path so the sidebar context stays consistent.
export const PRODUCTS = {
  lms: {
    key: "lms",
    title: "LARE Learn",
    tagline: "Four years. One platform. Career-ready.",
    icon: GraduationCap,
    pill: "bg-brand-500/10 text-brand-700 ring-1 ring-brand-500/20",
    tile: "bg-gradient-to-br from-navy-600 to-navy-950 text-amber-400 shadow-navy",
    base: "/lms",
    gamified: true,
    items: [
      { to: "/lms", icon: LayoutDashboard, label: "Dashboard", end: true, roles: STUDENT },
      { to: "/lms/roadmap", icon: GraduationCap, label: "My Roadmap", roles: STUDENT },
      { to: "/lms/learning", icon: BookOpen, label: "My Learning", roles: STUDENT },
      { to: "/lms/assessments", icon: ClipboardList, label: "Assessments", roles: STUDENT },
      { to: "/lms/assignments", icon: ClipboardCheck, label: "Assignments", roles: STUDENT },
      { to: "/lms/exam-prep", icon: NotebookPen, label: "Exam Prep", roles: STUDENT },
      { to: "/lms/practice", icon: Code2, label: "Coding Practice", roles: STUDENT },
      { to: "/lms/contests", icon: Swords, label: "Contests", roles: STUDENT },
      { to: "/lms/league", icon: Medal, label: "Inter-college League", roles: STUDENT },
      { to: "/lms/drill", icon: Gauge, label: "Adaptive Drill", roles: STUDENT },
      { to: "/lms/aptitude", icon: Calculator, label: "Aptitude Ladder", roles: STUDENT },
      { to: "/lms/academics", icon: GraduationCap, label: "Academics", roles: STUDENT },
      { to: "/lms/aptitude-practice", icon: Timer, label: "Aptitude Practice", roles: STUDENT },
      { to: "/lms/worlds", icon: Boxes, label: "Practice Worlds", roles: STUDENT },
      { to: "/lms/skill-map", icon: Brain, label: "My Skill Map", roles: STUDENT },
      { to: "/lms/careers", icon: Compass, label: "Career Readiness", roles: STUDENT },
      { to: "/lms/resume", icon: FileStack, label: "Resume Builder", roles: STUDENT },
      { to: "/lms/readiness", icon: Rocket, label: "Placement Readiness", roles: STUDENT },
      { to: "/lms/interview-prep", icon: Mic, label: "Interview Prep", roles: STUDENT },
      { to: "/lms/company-prep", icon: Building, label: "Company Prep", roles: STUDENT },
      { to: "/lms/research", icon: Microscope, label: "Research Studio", roles: STUDENT },
      { to: "/lms/innovation", icon: Lightbulb, label: "Patents & Startups", roles: STUDENT },
      { to: "/lms/offers", icon: Briefcase, label: "Offers & Workplace", roles: STUDENT },
      { to: "/lms/keep-sharp", icon: Repeat, label: "Keep Sharp", roles: STUDENT },
      { to: "/lms/mesh", icon: Users, label: "Peer Mesh", roles: STUDENT },
      { to: "/lms/achievements", icon: Trophy, label: "Achievements", roles: STUDENT },
      { to: "/lms/lessons", icon: BookMarked, label: "Micro-Lessons", roles: STUDENT },
      { to: "/lms/tutor", icon: Sparkles, label: "AI Tutor", roles: STUDENT },
      { to: "/lms/certificates", icon: Award, label: "Certificates", roles: STUDENT },
      { to: "/lms/wallet", icon: WalletIcon, label: "My Wallet", roles: STUDENT },
      // Workshops & events: every Learn role (students, college staff, admins).
      { to: "/wem", icon: CalendarDays, label: "Workshops & Events" },
      { to: "/wem/messages", icon: MessagesSquare, label: "Event Messages" },
      { to: "/wem/ideas", icon: Lightbulb, label: "Project Idea Bank" },
      { to: "/wem/studio", icon: Palette, label: "Poster Studio", roles: STUDIO_ROLES },
    ],
    sections: [
      {
        title: "Administration",
        // Leadership/academic roles (Principal, Dean, TPO, Faculty) reach the
        // scope-clipped analytics item; management items stay staff-only via
        // their own per-item `roles`.
        roles: ANALYTICS_ROLES,
        items: [
          { to: "/lms/institution-analytics", icon: BarChart3, label: "Institution Analytics", roles: ANALYTICS_ROLES },
          { to: "/lms/placement", icon: Briefcase, label: "Placement Readiness", roles: ANALYTICS_ROLES },
          { to: "/lms/placement-prep", icon: Rocket, label: "Placement Prep", roles: PLACEMENT_STAFF },
          { to: "/lms/research-cell", icon: Microscope, label: "Student Research", roles: RESEARCH_GUIDES },
          { to: "/lms/innovation", icon: Lightbulb, label: "Patents & Startups", roles: INNOVATION_STAFF },
          { to: "/lms/academics", icon: GraduationCap, label: "Academics & Classes", roles: ACADEMIC_STAFF },
          { to: "/lms/league", icon: Medal, label: "Inter-college League", roles: LEAGUE_STAFF },
          { to: "/lms/accreditation", icon: FileCheck2, label: "NAAC & NBA Evidence", roles: ACCREDITATION_ROLES },
          { to: "/lms/offers", icon: Briefcase, label: "Offers & Placements", roles: OFFER_STAFF },
          { to: "/lms/aptitude", icon: Calculator, label: "Aptitude Ladder", roles: ANALYTICS_ROLES },
          { to: "/lms/aptitude-practice", icon: Timer, label: "Aptitude Practice", roles: ANALYTICS_ROLES },
          { to: "/lms/admin", icon: Building2, label: "Institution", roles: STAFF_ROLES },
          { to: "/lms/users", icon: Users, label: "User Management", roles: PEOPLE_ADMIN },
          { to: "/lms/class-teachers", icon: UserCheck, label: "Class Teachers", roles: CLASS_ROLES },
          { to: "/lms/roles", icon: ShieldCheck, label: "Roles & Permissions", roles: PLATFORM_ADMIN },
          { to: "/lms/audit", icon: ScrollText, label: "Audit Trail", roles: PLATFORM_ADMIN },
          { to: "/lms/erasure", icon: Eraser, label: "Erasure Requests", roles: PLATFORM_ADMIN },
          { to: "/lms/access-codes", icon: KeyRound, label: "Access IDs", roles: ACCESS_ROLES },
          { to: "/lms/course-builder", icon: Library, label: "Course Builder", roles: CONTENT_AUTHOR_ROLES },
          { to: "/lms/assignment-studio", icon: ClipboardCheck, label: "Assignments", roles: CONTENT_AUTHOR_ROLES },
          { to: "/lms/contest-studio", icon: Swords, label: "Contest Studio", roles: CONTENT_AUTHOR_ROLES },
          { to: "/lms/syllabus-studio", icon: NotebookPen, label: "Syllabus & Exam Prep", roles: CONTENT_AUTHOR_ROLES },
          { to: "/lms/trainer", icon: GraduationCap, label: "Trainer Console", roles: STAFF_ROLES },
        ],
      },
    ],
    switchTo: { label: "Switch to Hire", to: "/drive" },
    home: "/lms",
  },
  drive: {
    key: "drive",
    title: "LARE Hire",
    tagline: "Find the right talent, faster.",
    icon: Briefcase,
    pill: "bg-amber-500/10 text-amber-700 ring-1 ring-amber-500/20",
    tile: "bg-gradient-to-br from-amber-300 to-amber-500 text-navy-900 shadow-gold",
    base: "/drive",
    gamified: false,
    // Students only browse & take their drive tests here. No LMS anything.
    items: [
      { to: "/drive", icon: Briefcase, label: "My Drives", end: true, roles: STUDENT },
      { to: "/drive/opportunities", icon: Target, label: "Matched Opportunities", roles: STUDENT },
    ],
    sections: [
      {
        title: "Recruiter",
        roles: RECRUITER_ROLES,
        items: [
          { to: "/drive/recruiter/drives", icon: Building2, label: "Manage Drives" },
          { to: "/drive/recruiter/access-codes", icon: KeyRound, label: "Drive Access IDs" },
          { to: "/drive/recruiter/questions", icon: FileStack, label: "Question Bank" },
        ],
      },
    ],
    switchTo: { label: "Switch to Learn", to: "/lms" },
    home: "/drive",
  },
};

function visibleItems(items, roles) {
  return items.filter((it) => !it.roles || roles.some((r) => it.roles.includes(r)));
}

// Active item: glass plate, gold rail and gold icon (company-site accents).
const linkClass = ({ isActive }) =>
  `relative w-full flex items-center gap-3 px-3 h-11 rounded-xl text-sm font-medium transition-all ${
    isActive
      ? "bg-gradient-to-r from-white/[0.12] to-white/[0.03] text-white ring-1 ring-inset ring-white/10 shadow-[0_8px_24px_-12px_rgba(0,0,0,0.6)] [&_svg]:text-amber-400 before:absolute before:-left-3 before:top-2.5 before:bottom-2.5 before:w-[3px] before:rounded-r-full before:bg-amber-400 before:shadow-[0_0_12px_rgba(255,201,74,0.8)]"
      : "text-navy-300 hover:bg-white/[0.06] hover:text-white"
  }`;

export function AppShell({ children, product = "lms" }) {
  const cfg = PRODUCTS[product] || PRODUCTS.lms;
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const [theme, setThemeState] = useState(getTheme());
  const roles = user?.roles || [];

  const initials = (user?.full_name || user?.email || "?")
    .split(/[\s@.]/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0]?.toUpperCase())
    .join("");

  const firstName = (user?.full_name || user?.email || "there").split(/[\s@]/)[0];

  return (
    <div className="min-h-screen bg-slate-50 bg-[radial-gradient(ellipse_70%_40%_at_100%_0%,rgb(var(--c-brand-50)),transparent_70%)] lg:grid lg:grid-cols-[260px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-3 focus:py-2 focus:rounded-lg focus:bg-invert-900 focus:text-white focus:text-sm">Skip to content</a>
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[260px] bg-navy-950 text-navy-300 flex flex-col overflow-hidden border-r border-white/5 transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Depth: navy glow + faint grid, as on the company site */}
        <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_120%_60%_at_0%_0%,rgba(27,58,107,0.75),transparent_60%)]" />
        <div aria-hidden className="pointer-events-none absolute inset-0 opacity-[0.05] [background-image:linear-gradient(rgba(255,255,255,.7)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.7)_1px,transparent_1px)] [background-size:32px_32px]" />
        <div aria-hidden className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-amber-400/10 blur-3xl" />

        <div className="relative px-4 pt-5 pb-4 border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <BrandTile src="/brand/lct-mark.webp" alt="Lare Consulting and Technologies" size={40} />
            <BrandTile src="/brand/cloud-logo.webp" alt="LARE Cloud Solutions" size={40} />
            <div className="min-w-0 leading-tight">
              <p className="font-display text-[13px] font-bold tracking-wide text-white">LARE</p>
              <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-navy-300">Cloud Solutions</p>
            </div>
          </div>
          <div className="mt-4 rounded-2xl border border-white/10 bg-white/[0.04] px-3.5 py-3 backdrop-blur">
            <p className="font-display font-bold text-white text-[17px] leading-none">{cfg.title}</p>
            <p className="mt-1.5 font-mono text-[9.5px] uppercase tracking-[0.14em] leading-snug text-amber-400/90">{cfg.tagline}</p>
          </div>
        </div>

        <nav className="relative flex-1 px-3 py-4 space-y-1 overflow-y-auto sidebar-scroll">
          {visibleItems(cfg.items, roles).map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} onClick={() => setOpen(false)} className={linkClass}>
              <item.icon size={19} strokeWidth={1.75} />
              {item.label}
            </NavLink>
          ))}

          {cfg.sections.map((sec) =>
            roles.some((r) => sec.roles.includes(r)) ? (
              <div key={sec.title}>
                <p className="flex items-center gap-2 px-3 pt-5 pb-2 font-mono text-[10px] font-medium uppercase tracking-[0.2em] text-amber-400/80">
                  <span className="h-px w-4 bg-amber-400/60" />
                  {sec.title}
                </p>
                {sec.items
                  .filter((item) => !item.roles || roles.some((r) => item.roles.includes(r)))
                  .map((item) => (
                  <NavLink key={item.to} to={item.to} onClick={() => setOpen(false)} className={linkClass}>
                    <item.icon size={19} strokeWidth={1.75} />
                    {item.label}
                  </NavLink>
                ))}
              </div>
            ) : null,
          )}
        </nav>

        {/* Settings + sign out. LARE Learn and LARE Hire are separate accounts,
            so there is no in-session product switch — signing into the other
            product means logging in with that account from the home page. */}
        <div className="relative px-3 py-2 border-t border-white/10 space-y-1">
          <NavLink to={`${cfg.base}/settings`} onClick={() => setOpen(false)} className={linkClass}>
            <SettingsIcon size={19} strokeWidth={1.75} /> Settings
          </NavLink>
          <button
            onClick={async () => { await logout(); nav(cfg.key === "drive" ? "/hire/login" : "/learn/login"); }}
            className={linkClass({ isActive: false }) + " w-full"}
          >
            <LogOut size={19} strokeWidth={1.75} /> Sign out
          </button>
        </div>

        {/* Parent-company attribution */}
        <div className="relative px-4 py-3.5 border-t border-white/10 flex items-center gap-3">
          <BrandTile src="/brand/lct-logo.webp" alt="Lare Consulting and Technologies" size={48} />
          <p className="font-mono text-[9.5px] uppercase tracking-[0.14em] leading-snug text-navy-300">
            A company of
            <span className="block font-sans normal-case tracking-normal text-white font-semibold text-xs mt-0.5">Lare Consulting and Technologies Pvt Ltd</span>
          </p>
        </div>
      </aside>

      {open && (
        <div className="fixed inset-0 z-30 bg-navy-950/60 backdrop-blur-sm lg:hidden" onClick={() => setOpen(false)} />
      )}

      <div className="flex flex-col min-h-screen min-w-0">
        <header className="h-[70px] bg-surface/80 backdrop-blur-xl border-b border-slate-200/70 shadow-[0_1px_0_rgba(255,255,255,0.6),0_10px_30px_-20px_rgba(10,22,51,0.25)] flex items-center justify-between px-4 lg:px-8 sticky top-0 z-20">
          <button
            className="lg:hidden grid place-items-center h-10 w-10 rounded-md hover:bg-slate-100"
            onClick={() => setOpen((o) => !o)}
            aria-label="Toggle menu"
          >
            <Menu size={20} />
          </button>
          <div className="hidden lg:flex items-center gap-3.5">
            <span className={`grid place-items-center h-11 w-11 rounded-xl ring-1 ring-inset ring-white/15 ${cfg.tile}`}>
              <cfg.icon size={24} strokeWidth={2} />
            </span>
            <div className="leading-tight">
              <p className="font-display font-bold text-ink-900 text-xl -mb-0.5">{cfg.title}</p>
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-amber-600 dark:text-amber-400 mt-1">{cfg.tagline}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden sm:block text-right leading-tight mr-1">
              <p className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-slate-500">Welcome back</p>
              <p className="font-display font-semibold text-ink-900 text-sm -mt-0.5">{firstName}</p>
            </div>
            {cfg.gamified && (
              <Badge tone="amber"><Trophy size={13} /> Level 4</Badge>
            )}
            <button
              onClick={() => setThemeState(toggleTheme())}
              className="grid place-items-center h-10 w-10 rounded-full border border-slate-200 bg-surface hover:border-amber-500/60 text-slate-500 transition-colors"
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              title={theme === "dark" ? "Light mode" : "Dark mode"}
            >
              {theme === "dark" ? <Sun size={19} strokeWidth={1.75} /> : <Moon size={19} strokeWidth={1.75} />}
            </button>
            <button
              onClick={() => nav(`${cfg.base}/notifications`)}
              className="relative grid place-items-center h-10 w-10 rounded-full border border-slate-200 bg-surface hover:border-amber-500/60 transition-colors"
              aria-label="Notifications"
            >
              <Bell size={19} strokeWidth={1.75} />
              <span className="absolute top-2 right-2.5 h-2 w-2 rounded-full bg-amber-500 ring-2 ring-surface" />
            </button>
            <button
              onClick={() => nav(`${cfg.base}/profile`)}
              className="grid place-items-center h-10 w-10 rounded-full bg-gradient-to-br from-navy-600 to-navy-950 text-amber-400 text-sm font-semibold ring-2 ring-amber-400/70 ring-offset-2 ring-offset-surface shadow-navy"
              aria-label={`${initials} – profile`}
            >
              {initials}
            </button>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="flex-1 min-w-0 p-4 lg:p-8 outline-none">{children}</main>
      </div>
    </div>
  );
}
