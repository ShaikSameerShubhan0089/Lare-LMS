// Public certificate check (FR-CERT-4, NFR-12): only name, event, dates and number.
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { BadgeCheck, ShieldX } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Button, Card, Input } from "../../components/ui/primitives.jsx";
import { Loading } from "../../components/ui/states.jsx";
import { fmtDate, useLoad } from "./kit.jsx";

export default function Verify() {
  const { no } = useParams();
  const nav = useNavigate();
  const [q, setQ] = useState(no || "");
  const r = useLoad(() => (no ? wem.get(`/public/verify/${encodeURIComponent(no)}`) : Promise.resolve(null)), [no]);
  return (
    <div className="min-h-screen bg-brand-canvas grid place-items-center px-4">
      <div className="w-full max-w-md">
        <Link to="/" className="font-display font-bold text-brand-600">LARE</Link>
        <Card className="p-6 mt-3">
          <h1 className="text-xl font-display font-bold mb-3">Verify a certificate</h1>
          <form onSubmit={(e) => { e.preventDefault(); if (q.trim()) nav(`/wem/verify/${q.trim().toUpperCase()}`); }} className="flex gap-2 mb-4">
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="LARE-XXX-2026-0001" />
            <Button>Check</Button>
          </form>
          {no && (r.loading ? <Loading /> : r.err ? (
            <div className="flex items-center gap-2 text-rose-600"><ShieldX /> {r.err.message}</div>
          ) : r.data && (
            <div className={`rounded-md p-4 ${r.data.valid ? "bg-teal-500/10" : "bg-rose-500/10"}`}>
              <p className={`flex items-center gap-2 font-semibold ${r.data.valid ? "text-teal-700" : "text-rose-700"}`}>
                {r.data.valid ? <BadgeCheck /> : <ShieldX />} {r.data.valid ? "Valid certificate" : "This certificate was revoked"}
              </p>
              <dl className="mt-3 text-sm grid grid-cols-[120px_1fr] gap-y-1">
                <dt className="text-slate-500">Name</dt><dd className="font-semibold">{r.data.name}</dd>
                <dt className="text-slate-500">Certificate</dt><dd>{r.data.title}</dd>
                <dt className="text-slate-500">Event</dt><dd>{r.data.event}</dd>
                <dt className="text-slate-500">Dates</dt><dd>{fmtDate(r.data.start_date, false)} – {fmtDate(r.data.end_date, false)}</dd>
                <dt className="text-slate-500">Number</dt><dd className="font-mono">{r.data.certificate_no}</dd>
              </dl>
            </div>
          ))}
        </Card>
      </div>
    </div>
  );
}
