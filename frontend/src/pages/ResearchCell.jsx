import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import { Card, Badge, StatTile, Button } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import PaperWorkspace, { StatusBadge, PUB_STATUS } from "../components/research/PaperWorkspace.jsx";
import Venues from "../components/research/Venues.jsx";
import { Tabs, Select, Table, useLoad, ErrorBox, fmtDate } from "./wem/kit.jsx";

function Queue({ onOpen }) {
  const [status, setStatus] = useState("submitted");
  const list = useLoad(() => api.papers(status), [status]);
  return (
    <div>
      <div className="mb-3 flex items-center gap-2">
        <Select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="submitted">Waiting for review</option><option value="changes_requested">Changes requested</option>
          <option value="approved">Approved</option><option value="">All (except drafts)</option>
        </Select>
      </div>
      {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : !list.data.length ? (
        <EmptyState title="Nothing here" hint="Papers students send for review appear here." />
      ) : (
        <Table head={["Paper", "Authors", "Guide", "Status", "Updated", ""]}
          rows={list.data.map((p) => [
            <div key="t" className="min-w-[200px]"><div className="font-medium text-ink-900">{p.title}</div><div className="text-xs text-slate-500">{p.template_label} · {p.words} words</div></div>,
            <span key="a" className="text-xs">{p.authors.map((a) => `${a.name} (${a.roll_no})`).join(", ")}</span>,
            p.guide_name || <span key="g" className="text-slate-400">None yet</span>,
            <StatusBadge key="s" status={p.status} />,
            fmtDate(p.updated_at),
            <Button key="o" size="sm" variant="secondary" onClick={() => onOpen(p.id)}>Open</Button>,
          ])} />
      )}
    </div>
  );
}

function Output() {
  const { data: o, loading, err } = useLoad(() => api.researchOverview(), []);
  if (loading) return <Loading />;
  if (err) return <ErrorBox err={err} />;
  const pub = o.publications || {};
  const inReview = (pub.submitted || 0) + (pub.under_review || 0) + (pub.revision || 0) + (pub.accepted || 0);
  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Papers in progress" value={o.papers} />
        <StatTile label="Student researchers" value={o.students} tone="amber" />
        <StatTile label="At journals / conferences" value={inReview} tone="brand" />
        <StatTile label="Published" value={pub.published || 0} tone="teal" />
      </div>
      <Card className="mt-4 p-4">
        <div className="flex flex-wrap gap-2 text-sm">
          {Object.entries(o.by_status).map(([k, v]) => <span key={k} className="flex items-center gap-1.5"><StatusBadge status={k} /> {v}</span>)}
          {Object.entries(pub).map(([k, v]) => <Badge key={k} tone="slate">{PUB_STATUS[k]}: {v}</Badge>)}
        </div>
      </Card>
      <h3 className="mt-6 mb-2 font-display font-semibold text-ink-900">Published papers</h3>
      <Table empty="No published papers yet."
        head={["Title", "Students", "Guide", "Venue", "Indexed in", "Published", "DOI / link"]}
        rows={o.published.map((x) => [
          <span key="t" className="font-medium text-ink-900">{x.title}</span>, x.authors.join(", "), x.guide || "–", x.venue_name,
          x.indexing.join(", ") || "–", x.published_on,
          (x.doi || x.url) ? <a key="l" className="inline-flex items-center gap-1 text-brand-600" href={x.doi ? `https://doi.org/${x.doi}` : x.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> {x.doi || "Link"}</a> : "–",
        ])} />
      <p className="mt-2 text-xs text-slate-500">These also go into the NAAC 3.3 sheet of the accreditation export.</p>
    </div>
  );
}

const TABS = [["queue", "Review queue"], ["output", "Research output"], ["venues", "Journals & conferences"]];
// Who may guide and review papers (mirrors research.GUIDES). The placement
// officer can open the cell but only watches: no reviews, no venue edits.
const GUIDES = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer"];

export default function ResearchCell() {
  const { user } = useAuth();
  const guide = (user?.roles || []).some((r) => GUIDES.includes(r));
  const [sp, setSp] = useSearchParams();
  const paper = sp.get("paper");
  const tab = TABS.some(([k]) => k === sp.get("tab")) ? sp.get("tab") : "queue";
  if (paper) return <PaperWorkspace id={paper} onBack={() => setSp({ tab: "queue" })} />;
  return (
    <div>
      <PageHeader eyebrow="Research cell" title="Student Research" subtitle={guide
        ? "Guide student papers, recommend journals and conferences, and track publications."
        : "Follow student papers and publications. Reviews and venue lists are managed by faculty guides."} />
      <Tabs tabs={TABS} value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} />
      {tab === "queue" && <Queue onOpen={(id) => setSp({ paper: id })} />}
      {tab === "output" && <Output />}
      {tab === "venues" && <Venues manage={guide} />}
    </div>
  );
}
