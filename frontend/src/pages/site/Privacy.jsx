// Public privacy notices: /privacy (LARE Learn, students) and /hire/privacy
// (LARE Hire, drive candidates). The same text is shown in the consent screen.
import { useEffect } from "react";
import { Link } from "react-router-dom";
import { NOTICE, PRIVACY_CONTACT } from "../../content/privacy.js";
import { SiteFooter, SiteHeader } from "./parts.jsx";

// Paragraph text may hold [label](/path) links.
function Rich({ text }) {
  const parts = String(text).split(/(\[[^\]]+\]\([^)]+\))/g);
  return parts.map((p, i) => {
    const m = p.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (!m) return <span key={i}>{p}</span>;
    return m[2].startsWith("/")
      ? <Link key={i} to={m[2]} className="text-brand-600 underline">{m[1]}</Link>
      : <a key={i} href={m[2]} className="text-brand-600 underline">{m[1]}</a>;
  });
}

export function NoticeBody({ k, compact }) {
  const n = NOTICE[k];
  const H = compact ? "h3" : "h2";
  return (
    <div className={compact ? "space-y-4" : "space-y-8"}>
      {n.sections.map((s) => (
        <section key={s.title}>
          <H className={compact ? "font-semibold text-ink-900" : "font-display text-xl font-bold text-navy-900"}>{s.title}</H>
          {(s.paras || []).map((p) => <p key={p} className="mt-2"><Rich text={p} /></p>)}
          {s.table && (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm border-collapse">
                <thead><tr>{s.table.head.map((h) => <th key={h} className="border-b border-slate-300 py-2 pr-4 font-semibold">{h}</th>)}</tr></thead>
                <tbody>
                  {s.table.rows.map((r) => (
                    <tr key={r[0]} className="align-top">{r.map((c, i) => <td key={i} className={`border-b border-slate-200 py-2 pr-4 ${i === 0 ? "font-medium text-ink-900" : ""}`}><Rich text={c} /></td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {s.list && <ul className="mt-2 list-disc space-y-1 pl-5">{s.list.map((x) => <li key={x}><Rich text={x} /></li>)}</ul>}
          {(s.notes || []).map((p) => <p key={p} className="mt-2"><Rich text={p} /></p>)}
        </section>
      ))}
    </div>
  );
}

function Page({ k }) {
  const n = NOTICE[k];
  useEffect(() => { window.scrollTo(0, 0); }, []);
  return (
    <div className="min-h-screen bg-[#F7F9FC] text-navy-900">
      <SiteHeader solid />
      <main className="mx-auto max-w-3xl px-5 pt-28 pb-16">
        <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-amber-600">{n.product}</p>
        <h1 className="mt-3 font-display text-4xl font-bold tracking-tight">{n.title}</h1>
        <p className="mt-3 text-slate-600">{n.summary}</p>
        <p className="mt-2 text-sm text-slate-500">Version {n.version} · Contact: <a className="text-brand-600 underline" href={`mailto:${PRIVACY_CONTACT.email}`}>{PRIVACY_CONTACT.email}</a></p>
        <div className="mt-10 leading-relaxed text-slate-700"><NoticeBody k={k} /></div>
        <p className="mt-10 text-sm text-slate-500">
          {k === "learn"
            ? <>Taking part in a recruitment drive? Read the <Link className="text-brand-600 underline" to="/hire/privacy">LARE Hire notice</Link>.</>
            : <>A student on LARE Learn? Read the <Link className="text-brand-600 underline" to="/privacy">LARE Learn notice</Link>.</>}
        </p>
      </main>
      <SiteFooter />
    </div>
  );
}

export function LearnPrivacyPage() { return <Page k="learn" />; }
export function HirePrivacyPage() { return <Page k="hire" />; }
