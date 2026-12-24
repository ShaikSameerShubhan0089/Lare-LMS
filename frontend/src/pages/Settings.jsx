import { useEffect, useState } from "react";
import { Bell, Mail, ShieldCheck, MailCheck, CheckCircle2, Lock } from "lucide-react";
import { Link } from "react-router-dom";
import { Card, Badge, Button } from "../components/ui/primitives.jsx";
import { PageHeader } from "../components/ui/states.jsx";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

// Account settings: notification preferences + email verification.
export default function Settings() {
  const { user } = useAuth();
  const [prefs, setPrefs] = useState({ inapp: true, email: true, sms: false });
  const [flash, setFlash] = useState(null);
  const [verifySent, setVerifySent] = useState(false);

  async function toggle(channel) {
    const next = !prefs[channel];
    setPrefs({ ...prefs, [channel]: next });
    try { await api.setNotifyPref(channel, next); } catch { /* demo */ }
    setFlash(`${channel} notifications ${next ? "enabled" : "disabled"}`);
  }

  async function resendVerify() {
    try { await api.requestEmailVerify(); } catch { /* demo */ }
    setVerifySent(true);
    setFlash("Verification email sent.");
  }

  return (
    <div>
      <PageHeader title="Settings" subtitle="Manage your account and notifications" />
      {flash && (
        <div className="mb-5 rounded-md bg-brand-500/10 text-brand-700 p-3 text-sm flex items-center gap-2">
          <CheckCircle2 size={15} /> {flash}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-6">
          <h2 className="font-display font-semibold text-ink-900 mb-4 flex items-center gap-2">
            <Bell size={18} className="text-brand-500" /> Notification preferences
          </h2>
          <div className="space-y-3">
            {[
              { key: "inapp", label: "In-app inbox", icon: Bell },
              { key: "email", label: "Email", icon: Mail },
              { key: "sms", label: "SMS", icon: MailCheck },
            ].map(({ key, label, icon: Icon }) => (
              <div key={key} className="flex items-center justify-between p-3 rounded-md border border-slate-100">
                <span className="flex items-center gap-2.5 text-sm text-ink-900">
                  <Icon size={16} className="text-slate-400" /> {label}
                </span>
                <button
                  onClick={() => toggle(key)}
                  className={`relative h-6 w-11 rounded-full transition-colors ${prefs[key] ? "bg-brand-500" : "bg-slate-300"}`}
                  aria-label={`Toggle ${label}`}
                >
                  <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-surface transition-transform ${prefs[key] ? "translate-x-5" : "translate-x-0.5"}`} />
                </button>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-6">
          <h2 className="font-display font-semibold text-ink-900 mb-4 flex items-center gap-2">
            <ShieldCheck size={18} className="text-teal-500" /> Account
          </h2>
          <div className="space-y-3 text-sm">
            <Row label="Name" value={user?.full_name || "—"} />
            <Row label="Email" value={user?.email || "—"} />
            <div className="flex items-center justify-between p-3 rounded-md border border-slate-100">
              <span className="text-slate-500">Email verified</span>
              {user?.email_verified ? (
                <Badge tone="teal"><CheckCircle2 size={12} /> verified</Badge>
              ) : (
                <Button size="sm" variant="secondary" onClick={resendVerify} disabled={verifySent}>
                  {verifySent ? "Sent" : "Verify now"}
                </Button>
              )}
            </div>
            <div className="flex items-center justify-between p-3 rounded-md border border-slate-100">
              <span className="text-slate-500">Roles</span>
              <div className="flex gap-1.5 flex-wrap justify-end">
                {(user?.roles || ["student"]).map((r) => <Badge key={r} tone="slate">{r}</Badge>)}
              </div>
            </div>
          </div>
        </Card>
        <PrivacyCard />
      </div>
    </div>
  );
}

// Privacy notice consent: what was agreed, the notice, and withdrawing it.
function PrivacyCard() {
  const { user, reload } = useAuth();
  const st = user?.consent;
  const [busy, setBusy] = useState(false);
  const [er, setEr] = useState(null);
  const [err, setErr] = useState("");
  const required = !!st?.required;
  useEffect(() => {
    if (!required) return;
    api.myErasure().then(setEr).catch(() => {});
  }, [required]);
  if (!required) return null;
  const c = st.consent;
  const path = st.product === "hire" ? "/hire/privacy" : "/privacy";
  async function withdraw() {
    const reason = window.prompt("Withdraw your consent? You will not be able to use the platform until you agree again. To have your data removed as well, use Erase my data below.\n\nReason (optional):");
    if (reason === null) return;
    setBusy(true);
    try { await api.withdrawConsent(reason); await reload(); } finally { setBusy(false); }
  }
  async function askErase() {
    const reason = window.prompt("Ask LARE to erase your personal data? Your name, contact details, profile, resume, files, messages and tutor chats are removed and your account is closed. Marks, attendance and results your college or a recruiter must keep stay, with your name removed. LARE replies within 30 days.\n\nReason (optional):");
    if (reason === null) return;
    setBusy(true); setErr("");
    try { setEr(await api.requestErasure(reason)); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  async function cancelErase() {
    setBusy(true); setErr("");
    try { setEr(await api.cancelErasure()); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  const pending = er?.status === "pending";
  return (
    <Card className="p-6">
      <h2 className="font-display font-semibold text-ink-900 mb-4 flex items-center gap-2">
        <Lock size={18} className="text-brand-500" /> Privacy
      </h2>
      <div className="space-y-3 text-sm">
        <Row label="Notice" value={<Link to={path} target="_blank" className="text-brand-600 hover:underline">Read the privacy notice</Link>} />
        <Row label="You agreed" value={c?.accepted_at ? new Date(c.accepted_at).toLocaleString() : "—"} />
        <Row label="Version" value={c?.version || "—"} />
        {c && !c.adult && <Row label="Consent given by" value={`${c.guardian_name || "parent / guardian"}${c.guardian_relation ? ` (${c.guardian_relation})` : ""}`} />}
        <div className="flex items-center justify-between p-3 rounded-md border border-slate-100">
          <span className="text-slate-500">Withdraw consent</span>
          <Button size="sm" variant="secondary" disabled={busy} onClick={withdraw}>Withdraw</Button>
        </div>
        <div className="flex items-center justify-between gap-3 p-3 rounded-md border border-slate-100">
          <span className="text-slate-500">
            Erase my data
            {pending && <span className="block text-xs text-amber-700">Requested {new Date(er.requested_at).toLocaleDateString()}, waiting for LARE</span>}
            {er?.status === "rejected" && <span className="block text-xs text-red-700">Refused: {er.decision_note}</span>}
          </span>
          {pending
            ? <Button size="sm" variant="secondary" disabled={busy} onClick={cancelErase}>Cancel request</Button>
            : <Button size="sm" variant="secondary" disabled={busy} onClick={askErase}>Request erasure</Button>}
        </div>
        {err && <p className="text-xs text-red-600">{err}</p>}
      </div>
    </Card>
  );
}

function Row({ label, value }) {
  return (
    <div className="flex items-center justify-between p-3 rounded-md border border-slate-100">
      <span className="text-slate-500">{label}</span>
      <span className="text-ink-900 font-medium">{value}</span>
    </div>
  );
}
