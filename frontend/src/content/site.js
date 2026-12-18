/*
 * Public-site content shared by the React pages and the build-time SEO
 * script (scripts/prerender-seo.mjs). Plain data only: no JSX, no imports,
 * so Node can read it without a bundler.
 * Company facts as published on lareitcloudsolutions.com.
 */

export const ORIGIN = "https://lms.lareitcloudsolutions.com";
export const COMPANY_SITE = "https://lareitcloudsolutions.com";
export const COMPANY_NAME = "Lare Consulting and Technologies Pvt Ltd";
export const OG_IMAGE = `${ORIGIN}/brand/og-image.png`;

export const ADDRESS = {
  street: "19-11-530/2, opp. Hosanna Ministries",
  city: "Guntur",
  region: "Andhra Pradesh",
  postalCode: "522007",
  country: "IN",
};

export const YEARS = [
  { n: "01", t: "Foundation & Personality", d: "Communication, aptitude and the habits that carry a career." },
  { n: "02", t: "Technical & Stream Discovery", d: "Core programming and finding the stream that fits." },
  { n: "03", t: "Placement Readiness", d: "Adaptive drills, mock drives and a verified skill wallet." },
  { n: "04", t: "Industry & Capstone", d: "Real projects, internships and the path to an offer." },
];

export const SERVICES = [
  "Software Development", "Applied AI", "Cloud", "Automation",
  "Data & Analytics", "Digital Transformation", "Government Projects",
];
export const PROGRAMMES = ["Industry Training", "Workshops", "Internships", "Recruitment", "Government programmes"];

export const LEADERSHIP = [
  { committee: "Founding Committee", name: "Shiva Naga Teja A", title: "Founder & Chief Executive Officer", photo: "/team/shiva-naga-teja.webp", tags: ["Strategy", "ProEdge", "Government programmes"], slug: "shiva-naga-teja-a", founder: true },
  { committee: "Founding Committee", name: "Shaik Sameer", title: "Director of Software Engineering, AI Strategy & Technology", photo: "/team/shaik-sameer.webp", tags: ["Software engineering", "AI strategy", "Technology"], slug: "shaik-sameer" },
  { committee: "Founding Committee", name: "Babu Kottacheruvu Shaik", title: "Director of Human Resource, Operations & Business Development", photo: "/team/babu-shaik.webp", tags: ["Human resource", "Operations", "Business development"], slug: "babu-kottacheruvu-shaik" },
  { committee: "Finance Committee", name: "Ramesh Muttineni", title: "Chief Financial Officer", photo: "/team/ramesh-muttineni.webp", tags: ["ServiceNow", "ITSM", "Workflow automation"], slug: "ramesh-muttineni" },
  { committee: "Advisory Committee", name: "Sumanth K", title: "Co-founder & Chief Adviser", photo: "/team/sumanth-k.webp", tags: ["Strategy", "Governance"], slug: "sumanth-k", founder: true },
  { committee: "Advisory Committee", name: "Srikanth K", title: "Co-founder & Adviser", photo: "/team/srikanth-k.webp", tags: ["Advisory", "Strategy"], slug: "srikanth-k", founder: true },
];

export const leaderBySlug = (slug) => LEADERSHIP.find((p) => p.slug === slug);
export const companyProfileUrl = (p) => `${COMPANY_SITE}/about/leadership/${p.slug}`;
