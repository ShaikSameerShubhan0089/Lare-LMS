import { useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { Card, Button, Field, Input, Badge } from "../components/ui/primitives.jsx";
import { PageHeader, Loading } from "../components/ui/states.jsx";
import { api, downloadFile } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { Note, Select, Table, useLoad, ErrorBox } from "./wem/kit.jsx";

const PLATFORM = ["super_admin", "company_admin"];

function academicYear() {
  const d = new Date();
  const y = d.getMonth() >= 6 ? d.getFullYear() : d.getFullYear() - 1;
  return { from: `${y}-07-01`, to: `${y + 1}-06-30` };
}

export default function Accreditation() {
  const { user } = useAuth();
  const platform = (user?.roles || []).some((r) => PLATFORM.includes(r));
  const cols = useLoad(() => (platform ? api.colleges() : Promise.resolve([])), [platform]);
  const [f, setF] = useState({ college_id: "", ...academicYear() });
  const [q, setQ] = useState(null);
  const [open, setOpen] = useState(null);
  const [dl, setDl] = useState({ busy: false, err: null });
  const { data, loading, err } = useLoad(() => (q ? api.accreditation(q) : Promise.resolve(null)), [q?.college_id, q?.from, q?.to]);
  const ready = !platform || f.college_id;
  async function download() {
    setDl({ busy: true, err: null });
    try {
      await downloadFile(`/lms/v1/accreditation/export?${new URLSearchParams(Object.entries(q).filter(([, v]) => v))}`, "naac-nba.xlsx");
      setDl({ busy: false, err: null });
    } catch (e) { setDl({ busy: false, err: e }); }
  }
  return (
    <div>
      <PageHeader eyebrow="Accreditation" title="NAAC & NBA Evidence"
        subtitle="One workbook of the records NAAC and NBA ask for, built from what the platform already holds: programmes, attendance, certificates, publications and placement training." />
      <Card className="p-4">
        <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); setQ({ ...f }); }}>
          {platform && (
            <Field label="College">
              <Select value={f.college_id} onChange={(e) => setF({ ...f, college_id: e.target.value })}>
                <option value="">Choose a college</option>{(cols.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
          )}
          <div className="w-44"><Field label="From"><Input type="date" value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })} /></Field></div>
          <div className="w-44"><Field label="To"><Input type="date" value={f.to} onChange={(e) => setF({ ...f, to: e.target.value })} /></Field></div>
          <Button type="submit" disabled={!ready}>Show evidence</Button>
          {data && <Button type="button" variant="secondary" disabled={dl.busy} onClick={download}><Download size={15} /> {dl.busy ? "Preparing…" : "Download workbook"}</Button>}
        </form>
      </Card>
      <ErrorBox err={dl.err} />
      {!q ? (
        <Card className="mt-4 flex items-start gap-3 p-5 text-sm text-slate-600">
          <FileSpreadsheet size={20} className="mt-0.5 shrink-0 text-brand-500" />
          <div>Choose the period (the academic year by default) and press Show evidence. The workbook has a summary sheet and one sheet each for NAAC 1.3.2, 3.3, 5.1.3, 5.1.4, 5.3 and 6.3, plus student projects, with the matching NBA criterion noted. Mark CRT, FDP and SDP events with those types in Workshops & Events so they land on the right sheet.</div>
        </Card>
      ) : loading ? <Loading label="Collecting records…" /> : err ? <ErrorBox err={err} /> : data && (
        <div className="mt-4">
          <div className="mb-3 text-sm text-slate-600">{data.college} · {data.from} to {data.to}</div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {data.summary.map((x) => (
              <Card key={x.metric} className="p-4">
                <div className="flex items-start justify-between gap-2"><span className="text-xs text-slate-500">{x.metric}</span><Badge tone="slate">{x.naac}</Badge></div>
                <div className="mt-1 font-display text-2xl font-semibold tabular-nums text-ink-900">{x.count}</div>
                {x.students !== "" && <div className="text-xs text-slate-500">{x.students} students / participants</div>}
              </Card>
            ))}
          </div>
          <div className="mt-6 space-y-3">
            {data.sections.map((sec) => (
              <Card key={sec.key} className="p-4">
                <button type="button" className="flex w-full flex-wrap items-center justify-between gap-2 text-left" onClick={() => setOpen(open === sec.key ? null : sec.key)}>
                  <span className="font-display font-semibold text-ink-900">{sec.title}</span>
                  <span className="flex flex-wrap items-center gap-2 text-xs text-slate-500"><Badge tone="brand">NAAC {sec.naac}</Badge><span>NBA: {sec.nba}</span><span>{sec.total} rows</span></span>
                </button>
                {open === sec.key && (
                  <div className="mt-3">
                    <Table empty="No records in this period." head={sec.headers} rows={sec.rows.map((r) => r.map((c) => (c == null ? "–" : String(c))))} />
                    {sec.total > sec.rows.length && <p className="mt-2 text-xs text-slate-500">Showing {sec.rows.length} of {sec.total}. The workbook has all rows.</p>}
                  </div>
                )}
              </Card>
            ))}
          </div>
          <Note msg={{ ok: true, text: "Placement drive outcomes come from LARE Hire, a separate product, and are not part of this export." }} />
        </div>
      )}
    </div>
  );
}
