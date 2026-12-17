// Projector screen for a live session (FR-ATT-1/4): a QR code that refreshes every
// 15 seconds, the 6-digit fallback code, and the live count.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { wem } from "../../lib/api.js";
import { Button } from "../../components/ui/primitives.jsx";

export default function QrScreen() {
  const { sid } = useParams();
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    let live = true;
    let timer;
    const tick = async () => {
      try {
        const r = await wem.get(`/sessions/${sid}/qr`);
        if (!live) return;
        setD(r);
        setErr(null);
        timer = setTimeout(tick, Math.max(3, Math.min(r.refresh_in, r.code_refresh_in)) * 1000);
      } catch (e) {
        if (!live) return;
        setErr(e);
        if (e.status !== 410) timer = setTimeout(tick, 5000);
      }
    };
    tick();
    return () => { live = false; clearTimeout(timer); };
  }, [sid]);

  if (err && !d) return <div className="min-h-screen grid place-items-center text-slate-600">{err.message} <Link to={-1} className="text-brand-600 ml-2">Back</Link></div>;
  if (!d) return <div className="min-h-screen grid place-items-center text-slate-400">Loading…</div>;
  return (
    <div className="min-h-screen bg-white flex flex-col items-center justify-center gap-6 p-6">
      <h1 className="text-3xl font-display font-bold">{d.session.name || d.session.code} · Day {d.session.day_no}</h1>
      {d.window_open ? (
        <>
          <div className="w-[min(70vh,90vw)] aspect-square" dangerouslySetInnerHTML={{ __html: d.svg.replace("<svg", '<svg width="100%" height="100%"') }} />
          <p className="text-slate-500 text-xl">Scan with your phone, or enter the code</p>
          <p className="text-7xl font-mono font-bold tracking-[0.3em]">{d.code}</p>
          <p className="text-slate-500">Check-in closes {new Date(d.window_ends_at).toLocaleTimeString()}</p>
        </>
      ) : (
        <p className="text-2xl text-rose-600">The check-in window has closed. Mark late students manually.</p>
      )}
      <p className="text-4xl font-display"><b className="text-teal-600">{d.live.present}</b> / {d.live.total} present</p>
      {d.live.flagged > 0 && <p className="text-amber-700">{d.live.flagged} flagged check-in(s)</p>}
      <Button variant="ghost" onClick={() => window.history.back()}>Close</Button>
    </div>
  );
}
