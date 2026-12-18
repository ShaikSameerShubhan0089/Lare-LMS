import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { ORIGIN, OG_IMAGE } from "../content/site.js";
import { DEFAULT_DESC, ORGANIZATION, PUBLIC_PAGES } from "../content/seo.js";

/*
 * Per-route <title>, description, canonical, social tags, robots and
 * structured data. Public pages are indexable; everything behind a login
 * (and one-off links such as certificate checks) is marked noindex.
 * The same data is written into static HTML at build time by
 * scripts/prerender-seo.mjs, for crawlers that don't run JavaScript.
 */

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

function setJsonLd(items) {
  let el = document.head.querySelector('script[type="application/ld+json"]');
  if (!el) {
    el = document.createElement("script");
    el.type = "application/ld+json";
    document.head.appendChild(el);
  }
  el.textContent = JSON.stringify({ "@context": "https://schema.org", "@graph": items });
}

export default function RouteSeo() {
  const { pathname } = useLocation();

  useEffect(() => {
    const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
    const page = PUBLIC_PAGES[path];

    if (page) {
      const url = ORIGIN + (path === "/" ? "/" : path);
      document.title = page.title;
      setMeta("name", "description", page.desc);
      setMeta("name", "robots", "index, follow");
      setMeta("property", "og:type", page.type || "website");
      setMeta("property", "og:title", page.title);
      setMeta("property", "og:description", page.desc);
      setMeta("property", "og:url", url);
      setMeta("property", "og:image", page.image || OG_IMAGE);
      setMeta("name", "twitter:title", page.title);
      setMeta("name", "twitter:description", page.desc);
      setMeta("name", "twitter:image", page.image || OG_IMAGE);
      setCanonical(url);
      setJsonLd(page.ld || [ORGANIZATION]);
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
