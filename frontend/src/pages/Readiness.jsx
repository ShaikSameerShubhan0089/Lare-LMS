import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, XCircle, AlertTriangle } from "lucide-react";
import { Card, Badge } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { RadialGauge, MasteryBar } from "../components/charts.jsx";
import { api } from "../lib/api.js";
import { useLoad, ErrorBox } from "./wem/kit.jsx";

export const COMPONENT_ORDER = ["aptitude", "coding", "academics", "projects", "communication", "interview"];

export function CompanyStatus({ c }) {
  if (!c.eligible) return <Badge tone="rose"><XCircle size={13} /> Not eligible</Badge>;
  if (c.ready) return <Badge tone="teal"><CheckCircle2 size={13} /> Ready</Badge>;
  return <Badge tone="amber"><AlertTriangle size={13} /> Eligible, needs work</Badge>;
}

export function companyNote(c) {
  if (!c.eligible) return c.not_eligible_because.join("; ");
  if (c.gaps.length) return c.gaps.map((g) => `${g.label} ${Math.round(g.have)} of ${g.need}`).join(" · ");
  return "Meets every bar the placement cell set.";
}

export default function Readiness() {
  const { data: r, loading, err } = useLoad(() => api.myReadiness(), []);
  if (loading) return <Loading />;
  if (err) return <ErrorBox err={err} />;
  const comps = COMPONENT_ORDER.map((k) => [k, r.components[k]]).filter(([, v]) => v);
  return (
    <div>
      <PageHeader eyebrow="Placement" title="Placement Readiness"
        subtitle="One score from your aptitude, coding, academics, projects, communication and mock interviews." />
      <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
        <Card className="p-6 flex flex-col items-center text-center">
          <RadialGauge value={r.overall} max={100} color={r.ready ? "#14b8a6" : "#F5B60D"} size={150} label="" />
          <div className="mt-3 font-display text-lg font-semibold text-ink-900">{r.ready ? "Placement ready" : "Keep building"}</div>
          <p className="mt-1 text-sm text-slate-500">You are counted as ready at {r.ready_at}. Each part has a weight; parts with no activity count as zero.</p>
        </Card>
        <Card className="p-6">
          <div className="space-y-4">
            {comps.map(([k, c]) => (
              <div key={k}>
                <MasteryBar label={`${c.label} · ${c.weight}%`} pct={c.score} small />
                <div className="mt-1 text-xs text-slate-500">{c.has_data ? c.detail : `No activity yet. ${c.detail || ""}`}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {r.next?.length > 0 && (
        <Card className="mt-5 p-5">
          <h3 className="font-display font-semibold text-ink-900">What to do next</h3>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2">
            {r.next.map((n) => (
              <li key={n.key}>
                <Link to={n.link} className="flex items-center gap-2.5 rounded-xl border border-slate-100 px-3 py-2.5 text-sm text-ink-800 hover:bg-slate-50 dark:border-white/5 dark:hover:bg-white/5">
                  <ArrowRight size={15} className="shrink-0 text-brand-500" /> {n.text}
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <h3 className="mt-7 mb-3 font-display font-semibold text-ink-900">Company-wise eligibility</h3>
      {!r.companies?.length ? (
        <EmptyState title="No company packs yet" hint="When your placement cell adds companies, you will see where you stand for each." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {r.companies.map((c) => (
            <Card key={c.pack_id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <Link to={`/lms/company-prep?pack=${c.pack_id}`} className="font-medium text-ink-900 hover:text-brand-600">{c.name}</Link>
                  {c.package && <div className="text-xs text-slate-500">{c.package}</div>}
                </div>
                <CompanyStatus c={c} />
              </div>
              <p className="mt-2 text-xs text-slate-600">{companyNote(c)}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
