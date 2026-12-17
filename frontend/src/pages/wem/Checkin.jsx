// Student check-in (FR-ATT-2): opened by scanning the session QR (?s=&t=), or by
// typing the 6-digit code shown on the screen.
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Button, Card, Field, Input } from "../../components/ui/primitives.jsx";

function deviceId() {
  let id = localStorage.getItem("lare_device_id");
  if (!id) {
    id = (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).slice(0, 36);
    localStorage.setItem("lare_device_id", id);
  }
  return id;
}

function position() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve({});
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve({}),
      { timeout: 6000, maximumAge: 60000 },
    );
  });
}

export default function Checkin() {
  const [params] = useSearchParams();
  const sid = params.get("s");
  const token = params.get("t");
  const [state, setState] = useState({ phase: token ? "working" : "code" });
  const [code, setCode] = useState("");
  const tried = useRef(false);

  const send = async (body) => {
    setState({ phase: "working" });
    try {
      const geo = await position();
      const r = await wem.post(`/sessions/${sid}/checkin`, { ...body, device_id: deviceId(), ...geo });
      setState({ phase: "done", r });
    } catch (e) {
      setState({ phase: "error", e });
    }
  };

  useEffect(() => {
    if (token && sid && !tried.current) {
      tried.current = true;
      send({ token });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, sid]);

  return (
    <div className="min-h-screen bg-brand-canvas grid place-items-center px-4">
      <Card className="p-8 w-full max-w-sm text-center">
        {!sid && <p className="text-slate-600">Scan the QR code shown by your trainer to check in.</p>}
        {sid && state.phase === "working" && <><Loader2 className="animate-spin mx-auto mb-3 text-brand-500" size={36} /><p>Checking you in…</p></>}
        {state.phase === "done" && (
          <>
            <CheckCircle2 className="mx-auto mb-3 text-teal-500" size={48} />
            <h1 className="text-xl font-display font-bold">{state.r.already ? "Already checked in" : "You are checked in"}</h1>
            {state.r.session && <p className="text-slate-500">Session {state.r.session.code} · Day {state.r.session.day_no}</p>}
            {state.r.flagged && <p className="text-amber-700 text-sm mt-2">This check-in was flagged for the trainer to review.</p>}
            <Link to="/wem" className="text-brand-600 text-sm mt-4 inline-block">Back to my events</Link>
          </>
        )}
        {state.phase === "error" && (
          <>
            <XCircle className="mx-auto mb-3 text-rose-500" size={48} />
            <p className="font-semibold">{state.e.message}</p>
            {["QR_EXPIRED", "CODE_INVALID", "CODE_REQUIRED"].includes(state.e.code) && (
              <Button className="mt-4" variant="secondary" onClick={() => setState({ phase: "code" })}>Enter the 6-digit code instead</Button>
            )}
            {state.e.code === "LOCATION_REQUIRED" && <p className="text-sm text-slate-500 mt-2">Allow location access in your browser and try again.</p>}
          </>
        )}
        {sid && state.phase === "code" && (
          <form onSubmit={(e) => { e.preventDefault(); send({ code }); }} className="space-y-3 text-left">
            <Field label="Code on the screen">
              <Input inputMode="numeric" maxLength={6} autoFocus value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className="text-center text-2xl tracking-widest" />
            </Field>
            <Button className="w-full" disabled={code.length !== 6}>Check in</Button>
          </form>
        )}
      </Card>
    </div>
  );
}
