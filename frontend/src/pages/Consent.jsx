// Privacy notice consent (Digital Personal Data Protection Act, 2023).
// Shown once to a student (LARE Learn) or candidate (LARE Hire) before they use
// the product, and again whenever the notice version changes. Under 18, a parent
// or guardian gives the consent. The full notice is also a public page.
import { useState } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, AlertTriangle } from "lucide-react";
import { Button, Card, Field, Input } from "../components/ui/primitives.jsx";
import { Logo } from "../components/ui/Logo.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { NOTICE } from "../content/privacy.js";
import { NoticeBody } from "./site/Privacy.jsx";

export default function ConsentGate({ product }) {
  const key = product === "drive" ? "hire" : "learn";
  const n = NOTICE[key];
  const { user, reload, logout } = useAuth();
  const st = user?.consent || {};
  const prior = st.consent && !st.consent.withdrawn_at ? st.consent : null;
  const [adult, setAdult] = useState(prior ? prior.adult : null);
  const [agree, setAgree] = useState(false);
  const [g, setG] = useState({ guardian_name: "", guardian_relation: "", guardian_contact: "" });
  const [gAgree, setGAgree] = useState(false);
  const [choices, setChoices] = useState({ ...(st.optional || {}), ...(prior?.choices || {}) });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const setGf = (k) => (e) => setG({ ...g, [k]: e.target.value });
  const ready = agree && adult !== null && (adult || (g.guardian_name && g.guardian_relation && g.guardian_contact && gAgree));

  async function submit() {
    setBusy(true); setErr("");
    try {
      await api.giveConsent({ version: st.version, agree, adult, ...(adult ? {} : g), guardian_agree: gAgree, choices });
      await reload();
    } catch (e) {
      setErr(e?.message || "Could not save. Try again.");
      if (e?.code === "notice_changed") await reload();
    } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen bg-brand-canvas px-4 py-8">
      <div className="mx-auto w-full max-w-3xl">
        <div className="flex items-center gap-3 mb-5">
          <Logo size={56} />
          <div>
            <p className="font-display text-xl font-bold text-ink-900">{n.product}</p>
            <p className="text-sm text-slate-500">Before you start: how we use your personal data</p>
          </div>
        </div>
        <Card className="p-6">
          <div className="flex items-start gap-3">
            <ShieldCheck className="text-teal-600 shrink-0 mt-0.5" size={22} />
            <div>
              <h1 className="font-display text-xl font-bold text-ink-900">{prior ? "Our privacy notice has changed" : "Privacy notice"}</h1>
              <p className="mt-1 text-sm text-slate-600">{n.summary}</p>
            </div>
          </div>
          <div className="mt-5 max-h-[45vh] overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
            <NoticeBody k={key} compact />
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Version {st.version || n.version}. You can read it any time at{" "}
            <Link to={n.path} target="_blank" className="text-brand-600 hover:underline">{n.path}</Link>.
          </p>

          <div className="mt-5 space-y-4 text-sm">
            <fieldset>
              <legend className="font-semibold text-ink-900">Your age</legend>
              <div className="mt-2 flex flex-wrap gap-4">
                <label className="flex items-center gap-2"><input type="radio" name="age" checked={adult === true} onChange={() => setAdult(true)} /> I am 18 or older</label>
                <label className="flex items-center gap-2"><input type="radio" name="age" checked={adult === false} onChange={() => setAdult(false)} /> I am under 18</label>
              </div>
            </fieldset>

            {adult === false && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 space-y-3">
                <p className="text-amber-800">Under 18, the law needs your parent or lawful guardian to consent. Fill this in with them beside you.</p>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Field label="Parent / guardian name"><Input value={g.guardian_name} onChange={setGf("guardian_name")} /></Field>
                  <Field label="Relation"><Input value={g.guardian_relation} onChange={setGf("guardian_relation")} placeholder="Father, mother, guardian" /></Field>
                  <Field label="Their phone or email"><Input value={g.guardian_contact} onChange={setGf("guardian_contact")} /></Field>
                </div>
                <label className="flex items-start gap-2">
                  <input type="checkbox" className="mt-1" checked={gAgree} onChange={(e) => setGAgree(e.target.checked)} />
                  <span>I am the parent or lawful guardian named above. I have read this notice and I consent to the processing of my child&apos;s personal data as it describes.</span>
                </label>
              </div>
            )}

            {(n.optional || []).map((o) => (
              <label key={o.key} className="flex items-start gap-2 rounded-lg border border-slate-200 p-3">
                <input type="checkbox" className="mt-1" checked={!!choices[o.key]} onChange={(e) => setChoices({ ...choices, [o.key]: e.target.checked })} />
                <span><span className="font-semibold text-ink-900">{o.label}</span> <span className="text-slate-500">(optional)</span><span className="block text-slate-600">{o.text}</span></span>
              </label>
            ))}

            <label className="flex items-start gap-2">
              <input type="checkbox" className="mt-1" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
              <span>{n.agree}</span>
            </label>
          </div>

          {err && <p className="mt-4 flex items-center gap-2 rounded-md bg-rose-500/10 p-3 text-sm text-rose-700"><AlertTriangle size={15} /> {err}</p>}
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button size="lg" disabled={!ready || busy} onClick={submit}>{busy ? "Saving…" : "I agree, continue"}</Button>
            <button type="button" className="text-sm text-slate-500 hover:text-ink-900" onClick={logout}>I do not agree, sign out</button>
          </div>
          <p className="mt-3 text-xs text-slate-500">{n.decline}</p>
        </Card>
      </div>
    </div>
  );
}
