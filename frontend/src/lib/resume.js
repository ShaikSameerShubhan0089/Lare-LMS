// Resume rendering: one HTML document used for the live preview (an iframe)
// and for printing to PDF. Single column, real text, no tables or images, so
// applicant tracking systems can read it. Every value is escaped.

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const safeUrl = (u) => (/^(https?:|mailto:)/i.test(u || "") ? u : "#");
const shortUrl = (u) => String(u || "").replace(/^https?:\/\//i, "").replace(/^mailto:/i, "").replace(/\/$/, "");

const THEMES = {
  classic: { font: "Georgia, 'Times New Roman', serif", accent: "#111827", head: "center", rule: "#111827" },
  modern: { font: "'Segoe UI', Arial, Helvetica, sans-serif", accent: "#1B3A6B", head: "left", rule: "#C99400" },
};

function section(title, body, t) {
  if (!body) return "";
  return `<section><h2 style="color:${t.accent};border-bottom:1.5px solid ${t.rule}">${esc(title)}</h2>${body}</section>`;
}

const list = (items) => (items.length ? `<ul>${items.map((x) => `<li>${x}</li>`).join("")}</ul>` : "");

export function resumeHtml(data, r) {
  const t = THEMES[r.template] || THEMES.classic;
  const p = data.profile || {};
  const hidden = new Set(r.hidden || []);
  const contact = [
    p.email && esc(p.email), r.phone && esc(r.phone), r.location && esc(r.location),
    ...(r.links || []).filter((l) => l.url).map((l) => `<a href="${esc(safeUrl(l.url))}">${esc(l.label || shortUrl(l.url))}: ${esc(shortUrl(l.url))}</a>`),
  ].filter(Boolean).join(" &nbsp;|&nbsp; ");

  // Education: the current programme from the platform first, then what the student added.
  const current = p.college ? [{
    degree: p.branch || "Current programme", institution: p.college,
    year: p.year_no ? `Year ${p.year_no}` : "", score: r.show_cgpa && p.cgpa != null ? `CGPA ${p.cgpa}` : "",
  }] : [];
  const edu = [...current, ...(r.education || [])].map((e) => `<div class="row"><div><b>${esc(e.degree)}</b>${e.institution ? `, ${esc(e.institution)}` : ""}</div><div class="muted">${[e.score, e.year].filter(Boolean).map(esc).join(" · ")}</div></div>`).join("");

  const skills = [...new Set([...(data.skills || []).map((s) => s.skill), ...(r.extra_skills || [])].filter(Boolean))];
  const exp = (r.experience || []).map((e) => `<div class="row"><div><b>${esc(e.role)}</b>${e.org ? `, ${esc(e.org)}` : ""}</div><div class="muted">${esc(e.period)}</div></div>${list((e.points || []).filter(Boolean).map(esc))}`).join("");
  const projects = [
    ...(data.projects || []).filter((x) => !hidden.has(x.id)).map((x) => `<div class="item"><b>${esc(x.title)}</b>${x.repo_url ? ` &nbsp;<a href="${esc(safeUrl(x.repo_url))}">${esc(shortUrl(x.repo_url))}</a>` : ""}${x.description ? `<div>${esc(x.description)}</div>` : ""}</div>`),
    ...(data.academic_projects || []).filter((x) => !hidden.has(x.id)).map((x) => `<div class="item"><b>${esc(x.title)}</b>${x.subject ? ` <span class="muted">(${esc(x.subject)}, academic project)</span>` : " <span class=\"muted\">(academic project)</span>"}</div>`),
  ].join("");
  const certs = list((data.certificates || []).filter((c) => !hidden.has(c.id)).map((c) => `${esc(c.name)}${c.verify_id ? ` <span class="muted">(verify ID ${esc(c.verify_id)})</span>` : ""}`));
  const apt = data.aptitude || {};
  const achievements = [
    ...(r.achievements || []).filter(Boolean).map(esc),
    ...(r.show_aptitude && apt.levels_cleared > 0 ? [`Cleared ${apt.levels_cleared} aptitude levels across ${apt.topics_started} topics on the LARE Aptitude Ladder`] : []),
  ];

  return `<!doctype html><html><head><meta charset="utf-8"><title>${esc(p.full_name || "Resume")}</title><style>
@page{size:A4;margin:14mm}
*{box-sizing:border-box}
body{margin:0;padding:24px;font-family:${t.font};color:#111827;font-size:10.5pt;line-height:1.4;background:#fff}
@media print{body{padding:0}}
header{text-align:${t.head};margin-bottom:10px${r.template === "modern" ? `;border-left:5px solid ${t.rule};padding-left:12px` : ""}}
h1{margin:0;font-size:21pt;color:${t.accent};letter-spacing:.3px}
.headline{margin-top:2px;font-size:11pt;color:#374151}
.contact{margin-top:6px;font-size:9.5pt;color:#374151}
a{color:${t.accent};text-decoration:none}
h2{font-size:11pt;text-transform:uppercase;letter-spacing:1px;margin:14px 0 6px;padding-bottom:2px}
section{break-inside:avoid-page}
.row{display:flex;justify-content:space-between;gap:12px;margin-top:4px}
.muted{color:#4b5563}
.item{margin-top:5px}
ul{margin:3px 0 0;padding-left:18px}
li{margin:1px 0}
p{margin:0}
</style></head><body>
<header><h1>${esc(p.full_name || "Your name")}</h1>${r.headline ? `<div class="headline">${esc(r.headline)}</div>` : ""}<div class="contact">${contact}</div></header>
${section("Summary", r.summary ? `<p>${esc(r.summary)}</p>` : "", t)}
${section("Education", edu, t)}
${section("Skills", skills.length ? `<p>${skills.map(esc).join(" · ")}</p>` : "", t)}
${section("Experience", exp, t)}
${section("Projects", projects, t)}
${section("Certifications", certs, t)}
${section("Achievements", list(achievements), t)}
</body></html>`;
}

export function printResume(data, r) {
  const w = window.open("", "_blank", "width=900,height=1000");
  if (!w) return false;
  w.document.write(resumeHtml(data, r));
  w.document.close();
  w.focus();
  setTimeout(() => w.print(), 300);
  return true;
}
