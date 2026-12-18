/*
 * Runs after `vite build`. For every public page in src/content/seo.js it
 * writes dist/<path>/index.html: the app shell with that page's title,
 * description, canonical URL, social tags and structured data already in the
 * HTML, plus a plain-text summary in <noscript>. Crawlers and link previews
 * (LinkedIn, WhatsApp) read these without running JavaScript; browsers load
 * the app as usual. Also writes dist/sitemap.xml.
 *
 * nginx serves them through `try_files $uri $uri/ /index.html`.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { ORIGIN, OG_IMAGE } from "../src/content/site.js";
import { ORGANIZATION, PUBLIC_PAGES, SITEMAP } from "../src/content/seo.js";

const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist");
const shell = readFileSync(join(dist, "index.html"), "utf8");

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const attr = (html, re, value) => {
  if (!re.test(html)) throw new Error(`prerender-seo: tag not found in index.html: ${re}`);
  return html.replace(re, (_, a, b) => `${a}${esc(value)}${b}`);
};

function render(path, page) {
  const url = ORIGIN + (path === "/" ? "/" : path);
  const image = page.image || OG_IMAGE;
  const ld = JSON.stringify({ "@context": "https://schema.org", "@graph": page.ld || [ORGANIZATION] }, null, 2)
    .replace(/</g, "\\u003c");
  let html = shell;
  html = html.replace(/<title>[\s\S]*?<\/title>/, `<title>${esc(page.title)}</title>`);
  html = attr(html, /(<meta\s+name="description"\s+content=")[^"]*(")/, page.desc);
  html = attr(html, /(<link rel="canonical" href=")[^"]*(")/, url);
  html = attr(html, /(<meta property="og:type" content=")[^"]*(")/, page.type || "website");
  html = attr(html, /(<meta property="og:url" content=")[^"]*(")/, url);
  html = attr(html, /(<meta property="og:title" content=")[^"]*(")/, page.title);
  html = attr(html, /(<meta property="og:description" content=")[^"]*(")/, page.desc);
  html = attr(html, /(<meta property="og:image" content=")[^"]*(")/, image);
  html = attr(html, /(<meta property="og:image:alt" content=")[^"]*(")/, page.title);
  html = attr(html, /(<meta name="twitter:title" content=")[^"]*(")/, page.title);
  html = attr(html, /(<meta name="twitter:description" content=")[^"]*(")/, page.desc);
  html = attr(html, /(<meta name="twitter:image" content=")[^"]*(")/, image);
  if (page.image) html = html.replace(/\s*<meta property="og:image:(width|height)" content="\d+" \/>/g, "");
  html = html.replace(/<script type="application\/ld\+json">[\s\S]*?<\/script>/, `<script type="application/ld+json">\n${ld}\n    </script>`);
  html = html.replace(/<noscript>[\s\S]*?<\/noscript>/, `<noscript>
      <h1>${esc(page.h1 || page.title)}</h1>
      <p>${esc(page.desc)}</p>
      <p><a href="/">Home</a> · <a href="/products">Products</a> · <a href="/programme">Programme</a> · <a href="/about">About</a> · <a href="/leadership">Leadership</a> · <a href="/drive/attend">Attend a drive</a></p>
    </noscript>`);
  return html;
}

// A folder made for /drive/attend must not hide the /drive app route: nginx's
// `$uri/` would find an empty folder and answer 403. Each in-between folder
// gets the plain app shell, marked noindex (those routes sit behind a login).
const privateShell = shell.replace(/(<meta name="robots" content=")[^"]*(")/, "$1noindex, nofollow$2");

let count = 0;
const folders = new Set();
for (const [path, page] of Object.entries(PUBLIC_PAGES)) {
  const parts = path.split("/").filter(Boolean);
  const file = path === "/" ? join(dist, "index.html") : join(dist, ...parts, "index.html");
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, render(path, page));
  for (let i = 1; i < parts.length; i++) folders.add(join(dist, ...parts.slice(0, i)));
  count++;
}
for (const dir of folders) {
  const file = join(dir, "index.html");
  if (!existsSync(file)) writeFileSync(file, privateShell);
}

const today = new Date().toISOString().slice(0, 10);
const sitemap = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${SITEMAP.map(([p, freq, pri]) => `  <url>
    <loc>${ORIGIN}${p}</loc>
    <lastmod>${today}</lastmod>
    <changefreq>${freq}</changefreq>
    <priority>${pri}</priority>
  </url>`).join("\n")}
</urlset>
`;
writeFileSync(join(dist, "sitemap.xml"), sitemap);
console.log(`prerender-seo: wrote ${count} page shells and sitemap.xml (${SITEMAP.length} URLs)`);
