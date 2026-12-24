/*
 * SEO for the public pages: title, description and structured data per path.
 * Used in the browser by components/RouteSeo.jsx and at build time by
 * scripts/prerender-seo.mjs, which writes a static HTML shell per page so
 * crawlers and link previews see the right tags without running JavaScript.
 */
import { ADDRESS, COMPANY_NAME, COMPANY_SITE, LEADERSHIP, OG_IMAGE, ORIGIN, companyProfileUrl } from "./site.js";

const LEADER_NAMES = LEADERSHIP.map((p) => p.name).join(", ");
export const DEFAULT_DESC =
  "LARE is an AI-guided, four-year skilling journey that makes students job-ready, plus a proctored, evidence-driven hiring engine for campus and walk-in drives.";

const ORG_ID = `${ORIGIN}/#org`;

function person(p) {
  return {
    "@type": "Person",
    "@id": `${ORIGIN}/leadership/${p.slug}#person`,
    name: p.name,
    jobTitle: p.title,
    image: ORIGIN + p.photo,
    url: `${ORIGIN}/leadership/${p.slug}`,
    sameAs: [companyProfileUrl(p)],
    knowsAbout: p.tags,
    worksFor: { "@id": ORG_ID },
  };
}

export const ORGANIZATION = {
  "@type": "EducationalOrganization",
  "@id": ORG_ID,
  name: COMPANY_NAME,
  alternateName: ["LARE Cloud Solutions", "LARE Consulting & Technology", "LARE"],
  url: COMPANY_SITE + "/",
  logo: `${ORIGIN}/brand/favicon-64.png`,
  image: OG_IMAGE,
  address: {
    "@type": "PostalAddress",
    streetAddress: ADDRESS.street,
    addressLocality: ADDRESS.city,
    addressRegion: ADDRESS.region,
    postalCode: ADDRESS.postalCode,
    addressCountry: ADDRESS.country,
  },
  founder: LEADERSHIP.filter((p) => p.founder).map((p) => ({ "@id": `${ORIGIN}/leadership/${p.slug}#person` })),
  employee: LEADERSHIP.filter((p) => !p.founder).map((p) => ({ "@id": `${ORIGIN}/leadership/${p.slug}#person` })),
};

const crumbs = (...items) => ({
  "@type": "BreadcrumbList",
  itemListElement: [["Home", "/"], ...items].map(([name, path], i) => ({
    "@type": "ListItem", position: i + 1, name, item: ORIGIN + path,
  })),
});

export const PUBLIC_PAGES = {
  "/": {
    title: "LARE Learn & Hire — AI-guided skilling and campus recruitment",
    desc: DEFAULT_DESC,
    ld: [ORGANIZATION, ...LEADERSHIP.map(person)],
    h1: "LARE Learn & Hire — where careers are built and proven",
  },
  "/products": {
    title: "LARE Learn and LARE Hire — Products",
    desc: "LARE Learn grows job-ready talent with an AI tutor, adaptive coding drills and proctored assessments. LARE Hire runs campus drives and shortlists on evidence.",
    ld: [crumbs(["Products", "/products"])],
    h1: "Two products, one journey: LARE Learn and LARE Hire",
  },
  "/programme": {
    title: "The four-year LARE programme — Foundation to Capstone",
    desc: "A structured four-year training and placement programme: foundation and personality, technical and stream discovery, placement readiness, and industry capstone.",
    ld: [crumbs(["Programme", "/programme"])],
    h1: "Four years, built progressively",
  },
  "/showcase": {
    title: "Student project showcase — LARE",
    desc: "Final-year and hackathon projects built by engineering students on LARE and approved by their colleges, with live demos and code.",
    ld: [crumbs(["Project showcase", "/showcase"])],
    h1: "Student project showcase",
  },
  "/about": {
    title: "About LARE — Lare Consulting and Technologies & LARE Cloud Solutions",
    desc: "Lare Consulting and Technologies delivers software, applied AI, cloud and data work. Its subsidiary LARE Cloud Solutions builds and runs LARE Learn and LARE Hire.",
    ld: [ORGANIZATION, crumbs(["About", "/about"])],
    h1: "About LARE",
  },
  "/leadership": {
    title: "Leadership — The people behind LARE",
    desc: `Meet the leadership of Lare Consulting and Technologies and LARE Cloud Solutions: ${LEADER_NAMES}.`,
    ld: [ORGANIZATION, ...LEADERSHIP.map(person), crumbs(["Leadership", "/leadership"])],
    h1: "The people behind LARE",
  },
  ...Object.fromEntries(
    LEADERSHIP.map((p) => [
      `/leadership/${p.slug}`,
      {
        title: `${p.name} — ${p.title} | LARE`,
        desc: `${p.name} is ${p.title} at ${COMPANY_NAME} (${p.committee}). Focus: ${p.tags.join(", ")}.`,
        ld: [person(p), crumbs(["Leadership", "/leadership"], [p.name, `/leadership/${p.slug}`])],
        h1: p.name,
        image: ORIGIN + p.photo,
        type: "profile",
      },
    ]),
  ),
  "/privacy": {
    title: "Privacy notice for students — LARE Learn",
    desc: "What personal data LARE Learn collects about students, why, who sees it, how long it is kept, and your rights under India's Digital Personal Data Protection Act.",
    ld: [crumbs(["Privacy notice", "/privacy"])],
    h1: "Privacy notice for students",
  },
  "/hire/privacy": {
    title: "Privacy notice for drive candidates — LARE Hire",
    desc: "What personal data LARE Hire collects about drive candidates, including test monitoring, who sees it, how long it is kept, and your rights.",
    ld: [crumbs(["Privacy notice", "/hire/privacy"])],
    h1: "Privacy notice for drive candidates",
  },
  "/learn/register": {
    title: "Create your LARE Learn account — Start your job-ready journey",
    desc: "Join LARE Learn: an AI-guided, gamified four-year roadmap with lessons, coding practice, assessments and verified certificates.",
  },
  "/drive/attend": {
    title: "Attend a LARE recruitment drive — Register & get your Student ID",
    desc: "Walking into a LARE campus or walk-in drive? Register in a minute, get your Student ID and take the proctored assessment.",
  },
  "/hire/login": {
    title: "LARE Hire — Evidence-driven recruitment for campus drives",
    desc: "LARE Hire runs proctored, AI-assisted recruitment drives with question banks, round pipelines and shortlisting.",
  },
};

/* Pages listed in sitemap.xml, most important first. */
export const SITEMAP = [
  ["/", "weekly", "1.0"],
  ["/products", "monthly", "0.9"],
  ["/programme", "monthly", "0.8"],
  ["/about", "monthly", "0.8"],
  ["/showcase", "weekly", "0.7"],
  ["/leadership", "monthly", "0.8"],
  ...LEADERSHIP.map((p) => [`/leadership/${p.slug}`, "monthly", "0.7"]),
  ["/learn/register", "monthly", "0.7"],
  ["/drive/attend", "weekly", "0.7"],
  ["/hire/login", "monthly", "0.5"],
  ["/privacy", "yearly", "0.3"],
  ["/hire/privacy", "yearly", "0.3"],
];
