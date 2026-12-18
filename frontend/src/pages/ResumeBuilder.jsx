import { useEffect, useMemo, useState } from "react";
import { Printer, Save, Plus, Trash2, Loader2, Eye, EyeOff } from "lucide-react";
import { Card, Button, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading } from "../components/ui/states.jsx";
import { api } from "../lib/api.js";
import { resumeHtml, printResume } from "../lib/resume.js";

const areaCls = "w-full px-4 py-3 rounded-xl border border-slate-200 bg-surface text-ink-900 text-sm focus:border-brand-400";

// Editable list of plain rows, e.g. links or education entries.
function Rows({ label, rows, blank, max, onChange, render }) {
  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-medium text-ink-900">{label}</span>
        <Button size="sm" variant="ghost" disabled={rows.length >= max} onClick={() => onChange([...rows, { ...blank }])}>
          <Plus size={14} /> Add
        </Button>
      </div>
      <div className="space-y-2">
        {rows.map((r, i) => (
          <div key={i} className="flex gap-2 items-start">
            <div className="flex-1 min-w-0 grid gap-2">{render(r, (patch) => onChange(rows.map((x, j) => (j === i ? { ...x, ...patch } : x))))}</div>
            <Button size="sm" variant="ghost" aria-label={`Remove ${label} row`} onClick={() => onChange(rows.filter((_, j) => j !== i))}><Trash2 size={14} /></Button>
          </div>
        ))}
      </div>
    </div>
  );
}

const lines = (s) => s.split("\n").map((x) => x.trim()).filter(Boolean);

export default function ResumeBuilder() {
  const [data, setData] = useState(null);
  const [r, setR] = useState(null);
  const [err, setErr] = useState(null);
  const [msg, setMsg] = useState(null);
  const [saving, setSaving] = useState(false);
  const [proj, setProj] = useState({ title: "", description: "", repo_url: "" });
  const [dirty, setDirty] = useState(false);

  async function load() {
    try {
      const d = await api.myResume();
      setData(d);
      setR({ ...d.resume, achievementsText: (d.resume.achievements || []).join("\n"), skillsText: (d.resume.extra_skills || []).join(", ") });
    } catch (e) {
      setErr(e.message);
    }
  }
  useEffect(() => { load(); }, []);

  const form = useMemo(() => r && {
    ...r,
    achievements: lines(r.achievementsText || ""),
    extra_skills: (r.skillsText || "").split(",").map((x) => x.trim()).filter(Boolean),
  }, [r]);
  const html = useMemo(() => (data && form ? resumeHtml(data, form) : ""), [data, form]);

  if (err && !data) return <div><PageHeader title="Resume Builder" /><p className="text-sm text-rose-600">{err}</p></div>;
  if (!data || !r) return <Loading />;

  const set = (patch) => { setR((x) => ({ ...x, ...patch })); setDirty(true); };
  const p = data.profile;
  const hidden = new Set(r.hidden || []);
  const toggleHidden = (id) => set({ hidden: hidden.has(id) ? r.hidden.filter((x) => x !== id) : [...(r.hidden || []), id] });

  async function save() {
    setSaving(true); setErr(null); setMsg(null);
    try {
      const body = {
        headline: form.headline, summary: form.summary, phone: form.phone, location: form.location,
        links: form.links.filter((l) => l.url?.trim()).map((l) => ({ label: l.label?.trim() || "Link", url: l.url.trim() })),
        education: form.education.filter((e) => e.degree?.trim()),
        experience: form.experience.filter((e) => e.role?.trim()).map((e) => ({ ...e, points: lines(e.pointsText ?? (e.points || []).join("\n")) })),
        achievements: form.achievements, extra_skills: form.extra_skills, hidden: form.hidden,
        show_cgpa: form.show_cgpa, show_aptitude: form.show_aptitude, template: form.template,
      };
      body.experience.forEach((e) => delete e.pointsText);
      const saved = await api.saveResume(body);
      setData((d) => ({ ...d, resume: saved }));
      setDirty(false);
      setMsg("Saved.");
    } catch (e) {
      setErr(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function addProject() {
    setErr(null);
    try {
      const made = await api.addResumeProject({ title: proj.title.trim(), description: proj.description.trim() || null, repo_url: proj.repo_url.trim() || null });
      setData((d) => ({ ...d, projects: [...d.projects, made] }));
      setProj({ title: "", description: "", repo_url: "" });
    } catch (e) {
      setErr(e.message);
    }
  }

  async function removeProject(id) {
    if (!confirm("Delete this project from your profile?")) return;
    try {
      await api.deleteResumeProject(id);
      setData((d) => ({ ...d, projects: d.projects.filter((x) => x.id !== id) }));
    } catch (e) {
      setErr(e.message);
    }
  }

  function print() {
    if (!printResume(data, form)) setErr("Allow pop-ups for this site to print the resume.");
  }

  return (
    <div>
      <PageHeader title="Resume Builder" subtitle="Your details, skills, projects, certificates and aptitude come in from LARE. Add the rest, then save it as a PDF."
        right={<div className="flex gap-2">
          <Button variant="secondary" onClick={save} disabled={saving}>{saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />} Save</Button>
          <Button onClick={print}><Printer size={16} /> Print / PDF</Button>
        </div>} />
      {err && <p className="mb-3 text-sm text-rose-600">{err}</p>}
      {msg && !dirty && <p className="mb-3 text-sm text-teal-600">{msg}</p>}
      {dirty && <p className="mb-3 text-sm text-amber-700">Unsaved changes.</p>}

      <div className="grid xl:grid-cols-2 gap-6 items-start">
        <div className="space-y-4 min-w-0">
          <Card className="p-5 space-y-4">
            <div className="text-sm text-slate-500">
              <span className="font-semibold text-ink-900">{p.full_name}</span> · {p.email}
              {p.college && <> · {p.college}</>}{p.branch && <> · {p.branch}</>}{p.cgpa != null && <> · CGPA {p.cgpa}</>}
            </div>
            <Field label="Headline"><Input value={r.headline || ""} onChange={(e) => set({ headline: e.target.value })} maxLength={160} placeholder="Final-year CSE student, backend and data" /></Field>
            <Field label="Summary"><textarea className={areaCls} rows={3} maxLength={1200} value={r.summary || ""} onChange={(e) => set({ summary: e.target.value })} placeholder="Two or three lines on what you do well and the role you want." /></Field>
            <div className="grid sm:grid-cols-2 gap-3">
              <Field label="Phone"><Input value={r.phone || ""} onChange={(e) => set({ phone: e.target.value })} maxLength={32} /></Field>
              <Field label="Location"><Input value={r.location || ""} onChange={(e) => set({ location: e.target.value })} maxLength={120} /></Field>
            </div>
            <Rows label="Links" rows={r.links || []} max={6} blank={{ label: "", url: "" }} onChange={(links) => set({ links })}
              render={(x, up) => (
                <div className="grid grid-cols-[1fr_2fr] gap-2">
                  <Input value={x.label} onChange={(e) => up({ label: e.target.value })} placeholder="GitHub" maxLength={40} />
                  <Input value={x.url} onChange={(e) => up({ url: e.target.value })} placeholder="github.com/you" maxLength={300} />
                </div>
              )} />
          </Card>

          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-4 flex-wrap text-sm">
              <span className="font-medium text-ink-900">Template</span>
              {["classic", "modern"].map((t) => (
                <label key={t} className="flex items-center gap-1.5 capitalize"><input type="radio" name="tpl" checked={r.template === t} onChange={() => set({ template: t })} /> {t}</label>
              ))}
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={r.show_cgpa} onChange={(e) => set({ show_cgpa: e.target.checked })} /> Show CGPA</label>
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={r.show_aptitude} onChange={(e) => set({ show_aptitude: e.target.checked })} /> Show aptitude</label>
            </div>
            <Rows label="Earlier education" rows={r.education || []} max={6} blank={{ degree: "", institution: "", year: "", score: "" }} onChange={(education) => set({ education })}
              render={(x, up) => (
                <div className="grid sm:grid-cols-4 gap-2">
                  <Input value={x.degree} onChange={(e) => up({ degree: e.target.value })} placeholder="Class XII" maxLength={120} />
                  <Input value={x.institution} onChange={(e) => up({ institution: e.target.value })} placeholder="School / college" maxLength={160} />
                  <Input value={x.year} onChange={(e) => up({ year: e.target.value })} placeholder="2022" maxLength={20} />
                  <Input value={x.score} onChange={(e) => up({ score: e.target.value })} placeholder="92%" maxLength={30} />
                </div>
              )} />
            <Rows label="Internships and experience" rows={r.experience || []} max={8} blank={{ role: "", org: "", period: "", points: [] }} onChange={(experience) => set({ experience })}
              render={(x, up) => (
                <>
                  <div className="grid sm:grid-cols-3 gap-2">
                    <Input value={x.role} onChange={(e) => up({ role: e.target.value })} placeholder="Backend intern" maxLength={120} />
                    <Input value={x.org} onChange={(e) => up({ org: e.target.value })} placeholder="Company" maxLength={120} />
                    <Input value={x.period} onChange={(e) => up({ period: e.target.value })} placeholder="May–Jul 2026" maxLength={40} />
                  </div>
                  <textarea className={areaCls} rows={2} value={x.pointsText ?? (x.points || []).join("\n")}
                    onChange={(e) => up({ pointsText: e.target.value, points: lines(e.target.value).slice(0, 6) })} placeholder="One result per line" />
                </>
              )} />
            <Field label="Extra skills" hint="Comma separated. Skills LARE already has for you are added automatically.">
              <Input value={r.skillsText} onChange={(e) => set({ skillsText: e.target.value })} placeholder="SQL, Git, Docker" />
            </Field>
            <Field label="Achievements" hint="One per line.">
              <textarea className={areaCls} rows={3} value={r.achievementsText} onChange={(e) => set({ achievementsText: e.target.value })} />
            </Field>
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-medium text-ink-900 mb-2">Projects and certificates</h2>
            <p className="text-sm text-slate-500 mb-3">Use the eye to leave an item off this resume.</p>
            <ul className="space-y-2 text-sm">
              {data.projects.map((x) => (
                <li key={x.id} className="flex items-center gap-2">
                  <button aria-label={hidden.has(x.id) ? "Show on resume" : "Hide from resume"} onClick={() => toggleHidden(x.id)}>{hidden.has(x.id) ? <EyeOff size={15} className="text-slate-400" /> : <Eye size={15} className="text-brand-600" />}</button>
                  <span className={`flex-1 min-w-0 break-words ${hidden.has(x.id) ? "line-through text-slate-400" : ""}`}>{x.title}</span>
                  <Button size="sm" variant="ghost" aria-label="Delete project" onClick={() => removeProject(x.id)}><Trash2 size={14} /></Button>
                </li>
              ))}
              {[...(data.academic_projects || []).map((x) => ({ id: x.id, label: `${x.title} (academic project)` })),
                ...(data.certificates || []).map((c) => ({ id: c.id, label: `${c.name} (certificate)` }))].map((x) => (
                <li key={x.id} className="flex items-center gap-2">
                  <button aria-label={hidden.has(x.id) ? "Show on resume" : "Hide from resume"} onClick={() => toggleHidden(x.id)}>{hidden.has(x.id) ? <EyeOff size={15} className="text-slate-400" /> : <Eye size={15} className="text-brand-600" />}</button>
                  <span className={`flex-1 min-w-0 break-words ${hidden.has(x.id) ? "line-through text-slate-400" : ""}`}>{x.label}</span>
                </li>
              ))}
            </ul>
            <div className="mt-4 grid gap-2 border-t border-slate-100 pt-4">
              <Input value={proj.title} onChange={(e) => setProj((s) => ({ ...s, title: e.target.value }))} placeholder="New project title" maxLength={255} />
              <Input value={proj.repo_url} onChange={(e) => setProj((s) => ({ ...s, repo_url: e.target.value }))} placeholder="Repo or demo link" maxLength={500} />
              <textarea className={areaCls} rows={2} value={proj.description} onChange={(e) => setProj((s) => ({ ...s, description: e.target.value }))} placeholder="What it does, the stack, your part" maxLength={1024} />
              <Button size="sm" variant="secondary" disabled={!proj.title.trim()} onClick={addProject}><Plus size={14} /> Add project</Button>
            </div>
          </Card>
        </div>

        <Card className="p-2 xl:sticky xl:top-24 min-w-0">
          <iframe title="Resume preview" srcDoc={html} sandbox="" className="w-full rounded-lg bg-white" style={{ height: "80vh", border: 0 }} />
        </Card>
      </div>
    </div>
  );
}
