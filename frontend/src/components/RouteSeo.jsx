import { useEffect } from "react";
import { useLocation } from "react-router-dom";

/*
 * Per-route <title>, description, canonical and robots tags.
 * Public marketing pages are indexable; everything behind a login (and
 * one-off links such as certificate checks) is marked noindex.
 */
const ORIGIN = "https://lms.lareitcloudsolutions.com";
const DEFAULT_DESC =
  "LARE is an AI-guided, four-year skilling journey that makes students job-ready, plus a proctored, evidence-driven hiring engine for campus and walk-in drives.";

const PUBLIC = {
  "/": {
    title: "LARE Learn & Hire — AI-guided skilling and campus recruitment",
    desc: DEFAULT_DESC,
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

const PRIVATE_TITLES = [
  ["/login", "Sign in"],
  ["/register", "Create account"],
  ["/learn/login", "Sign in to LARE Learn"],
  ["/hire/register", "Create a LARE Hire account"],
  ["/forgot-password", "Reset password"],
  ["/verify", "Verify certificate"],
  ["/wem", "Workshops & events"],
  ["/lms", "LARE Learn"],
  ["/drive", "LARE Hire"],
];

function setMeta(attr, key, content) {
  let el = document.head.querySelector(`meta[${attr}="${key}"]`);
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute("content", content);
}

function setCanonical(href) {
  let el = document.head.querySelector('link[rel="canonical"]');
  if (!el) {
    el = document.createElement("link");
    el.setAttribute("rel", "canonical");
    document.head.appendChild(el);
  }
  el.setAttribute("href", href);
}

export default function RouteSeo() {
  const { pathname } = useLocation();

  useEffect(() => {
    const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
    const page = PUBLIC[path];

    if (page) {
      const url = ORIGIN + (path === "/" ? "/" : path);
      document.title = page.title;
      setMeta("name", "description", page.desc);
      setMeta("name", "robots", "index, follow");
      setMeta("property", "og:title", page.title);
      setMeta("property", "og:description", page.desc);
      setMeta("property", "og:url", url);
      setCanonical(url);
      return;
    }

    const match = PRIVATE_TITLES.find(([prefix]) => path === prefix || path.startsWith(prefix + "/"));
    document.title = match ? `${match[1]} · LARE` : "LARE";
    setMeta("name", "description", DEFAULT_DESC);
    setMeta("name", "robots", "noindex, nofollow");
    setCanonical(ORIGIN + path);
  }, [pathname]);

  return null;
}
