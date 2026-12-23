import { useEffect, useMemo, useState } from "react";
import { UserCheck, BookOpen, Plus, Trash2 } from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../../components/ui/states.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Select, ErrorBox, Note, Table } from "../wem/kit.jsx";

// Who teaches which class. Faculty and HODs may teach classes in any
// department of their own college; each class has one faculty in-charge.
// The principal, dean and college admin staff every class; an HOD staffs the
// classes of their own department (the backend enforces this). A teaching
// assignment also gives the teacher access to that class's students.
const STAFFERS = ["super_admin", "company_admin", "principal", "dean", "college_admin", "hod"];

const classLabel = (c, branches) => {
  const b = branches.find((x) => x.id === c.branch_id);
  return `${b ? b.code || b.name : "Class"} · Year ${c.year_no}${c.section ? ` · Sec ${c.section}` : ""}`;
};

export default function ClassTeachers() {
  const { user } = useAuth();
  const staffer = (user?.roles || []).some((r) => STAFFERS.includes(r));
  const [colleges, setColleges] = useState(null);
  const [collegeId, setCollegeId] = useState("");
  const [err, setErr] = useState(null);

  useEffect(() => {
    api.colleges().then((c) => {
      setColleges(c || []);
      if ((c || []).length) setCollegeId(c[0].id);
    }).catch((e) => { setErr(e); setColleges([]); });
  }, []);

  if (!colleges) return <Loading />;
  return (
    <div>
      <PageHeader eyebrow="Academics" title={staffer ? "Class Teachers" : "My Classes"}
        subtitle={staffer
          ? "Assign subject teachers and the faculty in-charge for every class. Teachers can come from any department of the college."
          : "The classes you teach or are in charge of. You can see these classes' students."} />
      {err && <ErrorBox err={err} />}
      {colleges.length > 1 && (
        <div className="mb-4 max-w-sm">
          <Select value={collegeId} onChange={(e) => setCollegeId(e.target.value)}>
            {colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        </div>
      )}
      {!collegeId ? <EmptyState title="No college" hint="You are not linked to a college yet." />
        : staffer ? <Staffing key={collegeId} collegeId={collegeId} /> : <MyClasses key={collegeId} collegeId={collegeId} />}
    </div>
  );
}

function useCollegeClasses(collegeId) {
  const [state, setState] = useState({ loading: true, branches: [], cohorts: [] });
  useEffect(() => {
    Promise.all([api.collegeBranches(collegeId).catch(() => []), api.collegeCohorts(collegeId).catch(() => [])])
      .then(([b, c]) => setState({ loading: false, branches: b || [], cohorts: c || [] }));
  }, [collegeId]);
  return state;
}

function MyClasses({ collegeId }) {
  const { loading, branches, cohorts } = useCollegeClasses(collegeId);
  const [rows, setRows] = useState(null);
  useEffect(() => { api.teaching({ college_id: collegeId }).then(setRows).catch(() => setRows([])); }, [collegeId]);
  if (loading || !rows) return <Loading />;
  if (!rows.length) return <EmptyState title="No classes yet" hint="Your HOD or principal assigns the classes you teach." />;
  return (
    <Table head={["Class", "Role", "Subject"]}
      rows={rows.map((r) => {
        const c = cohorts.find((x) => x.id === r.cohort_id);
        return [c ? classLabel(c, branches) : r.cohort_id,
          r.kind === "incharge" ? <Badge key="k" tone="brand">Faculty in-charge</Badge> : "Teaches",
          r.subject || "–"];
      })} />
  );
}

function Staffing({ collegeId }) {
  const { loading, branches, cohorts } = useCollegeClasses(collegeId);
  const [dept, setDept] = useState("");
  const [classId, setClassId] = useState("");
  const [staff, setStaff] = useState([]);
  const [rows, setRows] = useState([]);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.adminUsers({ limit: 500 }).then((u) => setStaff((u || []).filter((x) =>
      (x.assignments || []).some((a) => a.college_id === collegeId && (a.role === "faculty" || a.role === "hod")))))
      .catch(() => setStaff([]));
    api.teaching({ college_id: collegeId }).then(setRows).catch(() => setRows([]));
  }, [collegeId]);

  const shown = useMemo(() => cohorts.filter((c) => !dept || c.branch_id === dept)
    .sort((a, b) => (a.branch_id || "").localeCompare(b.branch_id || "") || a.year_no - b.year_no || (a.section || "").localeCompare(b.section || "")),
  [cohorts, dept]);
  const deptOf = (uid) => {
    const a = (staff.find((s) => s.id === uid)?.assignments || []).find((x) => x.college_id === collegeId && x.branch_id);
    const b = a && branches.find((x) => x.id === a.branch_id);
    return b ? b.code || b.name : "";
  };

  async function reload() { setRows(await api.teaching({ college_id: collegeId })); }
  async function run(fn, ok) {
    setBusy(true); setMsg(null);
    try { await fn(); await reload(); if (ok) setMsg({ ok: true, text: ok }); }
    catch (e) { setMsg({ ok: false, text: e.message || "Could not save." }); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading />;
  if (!cohorts.length) return <EmptyState title="No classes yet" hint="Add departments and sections on the Institution page first." />;
  const cls = cohorts.find((c) => c.id === classId);
  const forClass = rows.filter((r) => r.cohort_id === classId);
  const incharge = forClass.find((r) => r.kind === "incharge");

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[340px_minmax(0,1fr)]">
      <Card className="p-0 overflow-hidden self-start min-w-0">
        <div className="p-3 border-b border-slate-100">
          <Select className="w-full min-w-0" value={dept} onChange={(e) => setDept(e.target.value)}>
            <option value="">All departments</option>
            {branches.map((b) => <option key={b.id} value={b.id}>{b.name || b.code}</option>)}
          </Select>
        </div>
        <div className="max-h-[70vh] overflow-y-auto">
          {shown.map((c) => {
            const mine = rows.filter((r) => r.cohort_id === c.id);
            const ic = mine.find((r) => r.kind === "incharge");
            return (
              <button key={c.id} onClick={() => { setClassId(c.id); setMsg(null); }}
                className={`w-full text-left px-4 py-3 border-b border-slate-50 hover:bg-slate-50 ${classId === c.id ? "bg-brand-500/5 border-l-2 border-l-brand-500" : ""}`}>
                <div className="font-medium text-ink-900">{classLabel(c, branches)}</div>
                <div className="text-xs text-slate-500">
                  {mine.filter((r) => r.kind === "teaches").length} subject teachers · {ic ? `In-charge: ${ic.name}` : "No in-charge yet"}
                </div>
              </button>
            );
          })}
        </div>
      </Card>

      {!cls ? <EmptyState title="Select a class" hint="Pick a class to set its in-charge and subject teachers." /> : (
        <div className="space-y-4 min-w-0">
          <Note msg={msg} />
          <Card className="p-5">
            <h3 className="font-display font-semibold text-ink-900 flex items-center gap-2"><UserCheck size={17} className="text-brand-500" /> Faculty in-charge · {classLabel(cls, branches)}</h3>
            <p className="mt-1 text-sm text-slate-600">{incharge ? `${incharge.name}${deptOf(incharge.user_id) ? ` (${deptOf(incharge.user_id)})` : ""}` : "Not set. Each class has one faculty in-charge."}</p>
            <InchargeForm staff={staff} deptOf={deptOf} busy={busy} current={incharge?.user_id}
              onSave={(uid) => run(() => api.addTeaching({ user_id: uid, cohort_id: cls.id, kind: "incharge", college_id: collegeId, branch_id: cls.branch_id }), "In-charge saved.")} />
          </Card>
          <Card className="p-5">
            <h3 className="font-display font-semibold text-ink-900 flex items-center gap-2"><BookOpen size={17} className="text-brand-500" /> Subject teachers</h3>
            <div className="mt-3">
              <Table empty="No subject teachers yet."
                head={["Subject", "Teacher", "Home department", ""]}
                rows={forClass.filter((r) => r.kind === "teaches").map((r) => [
                  <span key="s" className="font-medium text-ink-900">{r.subject}</span>, r.name, deptOf(r.user_id) || "–",
                  <Button key="d" size="sm" variant="ghost" aria-label={`Remove ${r.name} from ${r.subject}`} disabled={busy}
                    onClick={() => window.confirm(`Remove ${r.name} from ${r.subject}?`) && run(() => api.removeTeaching(r.id), "Removed.")}><Trash2 size={14} /></Button>,
                ])} />
            </div>
            <TeacherForm staff={staff} deptOf={deptOf} busy={busy}
              onAdd={(uid, subject) => run(() => api.addTeaching({ user_id: uid, cohort_id: cls.id, kind: "teaches", subject, college_id: collegeId, branch_id: cls.branch_id }), "Teacher added.")} />
          </Card>
        </div>
      )}
    </div>
  );
}

function StaffSelect({ staff, deptOf, value, onChange }) {
  return (
    <Select className="w-full min-w-0" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Select a teacher…</option>
      {staff.map((s) => <option key={s.id} value={s.id}>{s.full_name || s.email}{deptOf(s.id) ? ` · ${deptOf(s.id)}` : ""}{(s.roles || []).includes("hod") ? " · HOD" : ""}</option>)}
    </Select>
  );
}

function InchargeForm({ staff, deptOf, busy, current, onSave }) {
  const [uid, setUid] = useState("");
  return (
    <div className="mt-3 flex flex-wrap items-end gap-2">
      <div className="min-w-0 flex-1 basis-56"><StaffSelect staff={staff} deptOf={deptOf} value={uid} onChange={setUid} /></div>
      <Button disabled={busy || !uid || uid === current} onClick={() => onSave(uid)}>{current ? "Change in-charge" : "Set in-charge"}</Button>
    </div>
  );
}

function TeacherForm({ staff, deptOf, busy, onAdd }) {
  const [uid, setUid] = useState("");
  const [subject, setSubject] = useState("");
  return (
    <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
      <Field label="Teacher"><StaffSelect staff={staff} deptOf={deptOf} value={uid} onChange={setUid} /></Field>
      <Field label="Subject"><Input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="e.g. Data Structures" maxLength={120} /></Field>
      <Button disabled={busy || !uid || !subject.trim()} onClick={() => onAdd(uid, subject.trim()).then(() => setSubject(""))}><Plus size={15} /> Add</Button>
    </div>
  );
}
