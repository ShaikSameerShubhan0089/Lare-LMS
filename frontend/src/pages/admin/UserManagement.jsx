import { useEffect, useMemo, useState } from "react";
import {
  Search, ShieldCheck, Ban, CheckCircle2, Plus, X, Trash2, Building2,
} from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../../components/ui/states.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";

const STATUS_TONE = { active: "teal", disabled: "rose", locked: "amber" };

// User Management. LARE admins see everyone; college leadership (principal,
// dean, college admin, HOD) see only their own college's people and can create
// only the roles under them (the role ladder, from /auth/v1/roles/grantable).
// Every action is enforced by the auth service — the page only reflects that.
const PLATFORM = ["super_admin", "company_admin"];

// Faculty are bound to a home department; the classes they teach come from
// teaching assignments (Class Teachers page), not from this grant.
function scopeNeeds(roleObj) {
  const lvl = roleObj?.scope_level;
  return {
    college: !!roleObj && lvl !== "platform" && lvl !== "self",
    branch: !!roleObj && (lvl === "branch" || lvl === "section"),
    cohort: !!roleObj && lvl === "section" && roleObj.name !== "faculty",
  };
}

export default function UserManagement() {
  const { user: me } = useAuth();
  const platform = (me?.roles || []).some((r) => PLATFORM.includes(r));
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [colleges, setColleges] = useState([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [sel, setSel] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [creating, setCreating] = useState(false);

  async function loadUsers() {
    const rows = await api.adminUsers({ q, status });
    setUsers(rows || []);
    if (sel) setSel((rows || []).find((u) => u.id === sel.id) || null);
  }

  useEffect(() => {
    (async () => {
      try {
        const [r, c] = await Promise.all([api.grantableRoles(), api.colleges().catch(() => [])]);
        setRoles(r || []); setColleges(c || []);
        await loadUsers();
      } catch (e) { setErr(e.message || "Failed to load users."); }
      setLoading(false);
    })();
  }, []);

  // debounce search / filter
  useEffect(() => {
    if (loading) return;
    const t = setTimeout(() => { loadUsers().catch(() => {}); }, 250);
    return () => clearTimeout(t);
  }, [q, status]);

  async function toggleStatus(u) {
    const next = u.status === "active" ? "disabled" : "active";
    if (next === "disabled" && !confirm(`Suspend ${u.email}? Their sessions end immediately.`)) return;
    setBusy(true); setErr("");
    try { await api.setUserStatus(u.id, next); await loadUsers(); }
    catch (e) { setErr(e.message || "Could not change status."); }
    finally { setBusy(false); }
  }

  async function removeRole(u, a) {
    setBusy(true); setErr("");
    try {
      await api.unassignRole({ user_id: u.id, role: a.role, college_id: a.college_id });
      await loadUsers();
    } catch (e) { setErr(e.message || "Could not remove role."); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading />;

  return (
    <div>
      <PageHeader
        title="User Management"
        subtitle={platform
          ? "Everyone on the platform. Assign scoped roles, and suspend or reactivate accounts."
          : `People of your college. You can create: ${roles.map((r) => r.name).join(", ") || "no roles"}.`}
        right={<Button onClick={() => setCreating(true)}><Plus size={16} /> New user</Button>}
      />
      {err && <div className="rounded-md bg-rose-500/10 text-rose-600 text-sm px-3.5 py-2.5 mb-4">{err}</div>}

      {creating && (
        <CreateUserForm roles={roles} colleges={colleges} platform={platform}
          onCancel={() => setCreating(false)} setErr={setErr}
          onDone={async () => { setCreating(false); await loadUsers(); }} />
      )}

      <div className="grid lg:grid-cols-[1fr_400px] gap-5">
        {/* Users list */}
        <Card className="p-0 overflow-hidden self-start">
          <div className="p-3 border-b border-slate-100 flex gap-2">
            <div className="relative flex-1">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or email…"
                className="w-full h-10 rounded-lg border border-slate-200 bg-surface pl-9 pr-3 text-sm" />
            </div>
            <select value={status} onChange={(e) => setStatus(e.target.value)}
              className="h-10 rounded-lg border border-slate-200 bg-surface px-3 text-sm">
              <option value="">All</option>
              <option value="active">Active</option>
              <option value="disabled">Suspended</option>
            </select>
          </div>
          {users.length === 0 ? (
            <EmptyState title="No users found" hint="Try a different search." />
          ) : (
            <div className="max-h-[72vh] overflow-y-auto">
              {users.map((u) => (
                <button key={u.id} onClick={() => setSel(u)}
                  className={`w-full text-left px-4 py-3 border-b border-slate-50 last:border-0 hover:bg-slate-50 transition
                    ${sel?.id === u.id ? "bg-brand-500/5 border-l-2 border-l-brand-500" : ""}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-ink-900 truncate">{u.full_name || u.email}</span>
                    <Badge tone={STATUS_TONE[u.status] || "slate"}>{u.status}</Badge>
                  </div>
                  <div className="text-xs text-slate-500 truncate">{u.email} · <span className="uppercase">{u.product}</span></div>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {(u.roles || []).map((r) => <Badge key={r} tone="slate">{r}</Badge>)}
                    {(u.roles || []).length === 0 && <span className="text-xs text-slate-400">no roles</span>}
                  </div>
                </button>
              ))}
            </div>
          )}
        </Card>

        {/* Detail */}
        {!sel ? (
          <EmptyState title="Select a user" hint="Pick someone to manage their roles and account." />
        ) : (
          <UserDetail user={sel} roles={roles} colleges={colleges} busy={busy}
            onToggleStatus={() => toggleStatus(sel)} onRemoveRole={(a) => removeRole(sel, a)}
            onChanged={loadUsers} setErr={setErr} />
        )}
      </div>
    </div>
  );
}

function CreateUserForm({ roles, colleges, platform, onCancel, onDone, setErr }) {
  const [f, setF] = useState({ email: "", full_name: "", product: "learn", password: "", role: "" });
  const [where, setWhere] = useState({ college_id: colleges.length === 1 ? colleges[0].id : "", branch_id: "", cohort_id: "" });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const roleObj = roles.find((r) => r.name === f.role);
  const need = scopeNeeds(roleObj);

  async function submit() {
    if (!f.email || f.password.length < 8) { setErr("Email and an 8+ char password are required."); return; }
    if (!platform && !f.role) { setErr("Choose the new person's role."); return; }
    setErr(""); setBusy(true);
    try {
      await api.createUser({
        ...f, role: f.role || null,
        college_id: need.college ? where.college_id || null : null,
        branch_id: need.branch ? where.branch_id || null : null,
        cohort_id: need.cohort ? where.cohort_id || null : null,
      });
      await onDone();
    }
    catch (e) { setErr(e.message || "Could not create the user."); }
    finally { setBusy(false); }
  }

  return (
    <Card className="p-5 mb-5 border border-brand-500/20">
      <h3 className="font-display font-semibold text-ink-900 mb-4 flex items-center gap-2">
        <Plus size={17} className="text-brand-500" /> Create a user
      </h3>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Field label="Email"><Input value={f.email} onChange={set("email")} type="email" placeholder="name@college.edu" /></Field>
        <Field label="Full name"><Input value={f.full_name} onChange={set("full_name")} placeholder="Full name" /></Field>
        <Field label="Temporary password"><Input value={f.password} onChange={set("password")} type="text" placeholder="8+ characters" /></Field>
        {platform && (
          <Field label="Product">
            <select value={f.product} onChange={set("product")}
              className="w-full h-11 rounded-lg border border-slate-200 bg-surface px-3 text-sm">
              <option value="learn">Learn (LMS)</option>
              <option value="hire">Hire (Drive)</option>
            </select>
          </Field>
        )}
        <Field label={platform ? "Initial role (optional)" : "Role"}>
          <select value={f.role} onChange={set("role")}
            className="w-full h-11 rounded-lg border border-slate-200 bg-surface px-3 text-sm">
            <option value="">{platform ? "No role" : "Select a role…"}</option>
            {roles.filter((r) => r.is_active).map((r) => <option key={r.id} value={r.name}>{r.name}</option>)}
          </select>
        </Field>
      </div>
      {f.role && <div className="mt-4"><ScopePickers need={need} colleges={colleges} value={where} onChange={setWhere} /></div>}
      <div className="flex items-center justify-end gap-2 mt-4">
        <Button variant="secondary" onClick={onCancel}><X size={15} /> Cancel</Button>
        <Button onClick={submit} disabled={busy}><Plus size={15} /> {busy ? "Creating…" : "Create user"}</Button>
      </div>
    </Card>
  );
}

// College → department → section pickers, as deep as the role needs.
function ScopePickers({ need, colleges, value, onChange }) {
  const [branches, setBranches] = useState([]);
  const [cohorts, setCohorts] = useState([]);
  const cid = value.college_id;
  useEffect(() => {
    if (!cid) { setBranches([]); setCohorts([]); return; }
    api.collegeBranches(cid).then((b) => setBranches(b || [])).catch(() => setBranches([]));
    api.collegeCohorts(cid).then((c) => setCohorts(c || [])).catch(() => setCohorts([]));
  }, [cid]);
  const sel = "w-full h-10 rounded-lg border border-slate-200 bg-surface px-3 text-sm disabled:opacity-50";
  return (
    <div className="grid sm:grid-cols-3 gap-3">
      {need.college && (
        <Field label="College">
          <select value={cid} onChange={(e) => onChange({ college_id: e.target.value, branch_id: "", cohort_id: "" })} className={sel}>
            <option value="">Select college…</option>
            {colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
      )}
      {need.branch && (
        <Field label={need.cohort ? "Branch" : "Home department"}>
          <select value={value.branch_id} onChange={(e) => onChange({ ...value, branch_id: e.target.value })} disabled={!cid} className={sel}>
            <option value="">Select department…</option>
            {branches.map((b) => <option key={b.id} value={b.id}>{b.name || b.code}</option>)}
          </select>
        </Field>
      )}
      {need.cohort && (
        <Field label="Section">
          <select value={value.cohort_id} onChange={(e) => onChange({ ...value, cohort_id: e.target.value })} disabled={!cid} className={sel}>
            <option value="">Select section…</option>
            {cohorts.map((c) => <option key={c.id} value={c.id}>Year {c.year_no}{c.section ? ` · Sec ${c.section}` : ""}</option>)}
          </select>
        </Field>
      )}
    </div>
  );
}

function UserDetail({ user, roles, colleges, busy, onToggleStatus, onRemoveRole, onChanged, setErr }) {
  const [adding, setAdding] = useState(false);
  return (
    <Card className="p-5 self-start">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-display font-semibold text-ink-900 truncate">{user.full_name || "—"}</h2>
          <p className="text-sm text-slate-500 truncate">{user.email}</p>
          <div className="mt-1 flex items-center gap-2">
            <Badge tone={STATUS_TONE[user.status] || "slate"}>{user.status}</Badge>
            <Badge tone="slate">{user.product}</Badge>
          </div>
        </div>
        <Button variant="secondary" size="sm" disabled={busy} onClick={onToggleStatus}>
          {user.status === "active" ? <><Ban size={14} /> Suspend</> : <><CheckCircle2 size={14} /> Reactivate</>}
        </Button>
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-semibold text-ink-900 flex items-center gap-1.5">
            <ShieldCheck size={15} className="text-brand-500" /> Roles
          </h3>
          {!adding && <Button size="sm" onClick={() => setAdding(true)}><Plus size={14} /> Assign</Button>}
        </div>

        {(user.assignments || []).length === 0 && !adding && (
          <p className="text-sm text-slate-400 py-2">No roles assigned.</p>
        )}
        <div className="space-y-2">
          {(user.assignments || []).map((a, i) => (
            <div key={i} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2">
              <div className="min-w-0">
                <span className="text-sm font-medium text-ink-900">{a.role}</span>
                <ScopeLine a={a} colleges={colleges} />
              </div>
              <button onClick={() => onRemoveRole(a)} disabled={busy}
                className="text-slate-300 hover:text-rose-500 shrink-0"><Trash2 size={15} /></button>
            </div>
          ))}
        </div>

        {adding && (
          <AssignForm user={user} roles={roles} colleges={colleges}
            onCancel={() => setAdding(false)} setErr={setErr}
            onDone={async () => { setAdding(false); await onChanged(); }} />
        )}
      </div>
    </Card>
  );
}

function ScopeLine({ a, colleges }) {
  if (!a.college_id)
    return <span className="block text-xs text-slate-400">Platform-wide</span>;
  const cname = colleges.find((c) => c.id === a.college_id)?.name || a.college_id;
  const bits = [cname];
  if (a.branch_id) bits.push("branch");
  if (a.cohort_id) bits.push("section");
  return <span className="block text-xs text-slate-400 flex items-center gap-1">
    <Building2 size={11} /> {bits.join(" · ")}</span>;
}

function AssignForm({ user, roles, colleges, onCancel, onDone, setErr }) {
  const [role, setRole] = useState("");
  const [where, setWhere] = useState({ college_id: colleges.length === 1 ? colleges[0].id : "", branch_id: "", cohort_id: "" });
  const [busy, setBusy] = useState(false);
  const roleObj = useMemo(() => roles.find((r) => r.name === role), [roles, role]);
  const need = scopeNeeds(roleObj);

  async function assign() {
    if (!role) return;
    setErr(""); setBusy(true);
    try {
      await api.assignRole({
        user_id: user.id, role,
        college_id: need.college ? (where.college_id || null) : null,
        branch_id: need.branch ? (where.branch_id || null) : null,
        cohort_id: need.cohort ? (where.cohort_id || null) : null,
      });
      await onDone();
    } catch (e) { setErr(e.message || "Could not assign role."); }
    finally { setBusy(false); }
  }

  return (
    <div className="mt-3 rounded-lg border border-brand-500/20 bg-brand-500/5 p-3 space-y-3">
      <Field label="Role">
        <select value={role} onChange={(e) => setRole(e.target.value)}
          className="w-full h-10 rounded-lg border border-slate-200 bg-surface px-3 text-sm">
          <option value="">Select a role…</option>
          {roles.filter((r) => r.is_active).map((r) => (
            <option key={r.id} value={r.name}>{r.name} · {r.scope_level}</option>
          ))}
        </select>
      </Field>
      {role && <ScopePickers need={need} colleges={colleges} value={where} onChange={setWhere} />}
      {role === "faculty" && <p className="text-xs text-slate-500">Classes this person teaches are set on the Class Teachers page.</p>}
      <div className="flex items-center justify-end gap-2">
        <Button variant="secondary" size="sm" onClick={onCancel}><X size={14} /> Cancel</Button>
        <Button size="sm" onClick={assign} disabled={busy || !role}><Plus size={14} /> {busy ? "Assigning…" : "Assign role"}</Button>
      </div>
    </div>
  );
}
