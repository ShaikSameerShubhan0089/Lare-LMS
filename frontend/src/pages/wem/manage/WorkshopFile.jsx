// IQAC workshop file: the papers a college files for NAAC / NBA after a
// workshop, in order — permission, circular, poster, inauguration, day-wise
// report, closing ceremony — drafted from the event and downloaded as one PDF.
import { useEffect, useState } from "react";
import { CheckCircle2, Circle, Download, ImagePlus, Plus, Save, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { ErrorBox, Note, Section, Select, Table, TextArea, readFile, useAction, useLoad } from "../kit.jsx";

const PARTS = [
  ["details", "Basic details"],
  ["permission", "1 · Permission from the management"],
  ["circular", "2 · Circular"],
  ["poster", "3 · Poster"],
  ["inauguration", "4 · Inauguration"],
  ["days", "5 · Day-wise report"],
  ["closing", "6 · Closing ceremony"],
  ["annexure", "7 · Outcomes and signatures"],
];

export default function WorkshopFile({ ev, has }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/dossier`), [ev.id]);
  const photos = useLoad(() => wem.get(`/events/${ev.id}/photos`), [ev.id]);
  const [file, setFile] = useState(null);
  const [part, setPart] = useState("details");
  const [day, setDay] = useState("1");
  const { busy, msg, run } = useAction();
  useEffect(() => { if (d.data) setFile(structuredClone(d.data.file)); }, [d.data]);
  if (d.err) return <ErrorBox err={d.err} />;
  if (!d.data || !file) return <p className="text-slate-500">Loading…</p>;

  const full = d.data.can_edit_all;
  const trainerOnly = !full;
  const visible = trainerOnly ? PARTS.filter(([k]) => k === "days") : PARTS;
  const cur = trainerOnly ? "days" : part;
  const set = (key, patch) => setFile((f) => ({ ...f, [key]: { ...(f[key] || {}), ...patch } }));
  const setTop = (patch) => setFile((f) => ({ ...f, ...patch }));
  const setDayField = (n, patch) => setFile((f) => ({ ...f, days: { ...f.days, [n]: { ...(f.days[n] || {}), ...patch } } }));
  const save = (body) => run(() => wem.put(`/events/${ev.id}/dossier`, body), { ok: "Saved", onDone: d.reload });
  const pics = (section, dayNo) => (photos.data || []).filter((p) => p.section === section && (dayNo == null || p.day_no === dayNo));
  const checks = d.data.checklist;
  const done = checks.filter((c) => c.done).length;
  const canAddPhoto = (section) => full || (section === "day" && has("trainer"));
  const canDelete = has("admin", "event_coordinator");
  const strip = (section, dayNo, label) => (
    <PhotoStrip ev={ev} section={section} dayNo={dayNo} label={label} photos={pics(section, dayNo)}
                canAdd={canAddPhoto(section)} canDelete={canDelete} onChange={() => { photos.reload(); d.reload(); }} />
  );

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <Section title="Workshop file for the IQAC" right={d.data.can_download && (
          <Button size="sm" disabled={busy} onClick={() => run(() => wem.download(`/events/${ev.id}/dossier.pdf`, `Workshop-file-${ev.code_prefix || ev.id}.pdf`))}>
            <Download size={14} /> Download PDF
          </Button>)}>
          <p className="text-sm text-slate-500 mb-3">
            Everything the IQAC asks for after a workshop, in order. Most of it is drafted from this event's dates, sessions,
            trainers and attendance. Check each part, add the photos, then download one PDF to print and file for NAAC / NBA.
          </p>
          <div className="text-sm font-medium mb-2">{done} of {checks.length} parts ready</div>
          <div className="h-2 rounded-full bg-slate-100 overflow-hidden mb-3">
            <div className="h-full bg-teal-500" style={{ width: `${(100 * done) / checks.length}%` }} />
          </div>
          <ul className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1.5">
            {checks.map((c) => (
              <li key={c.key} className="flex items-start gap-2 text-sm min-w-0">
                {c.done ? <CheckCircle2 size={16} className="text-teal-600 mt-0.5 shrink-0" /> : <Circle size={16} className="text-slate-300 mt-0.5 shrink-0" />}
                <span className="min-w-0">{c.label}{!c.done && <span className="block text-xs text-slate-500">{c.hint}</span>}</span>
              </li>
            ))}
          </ul>
        </Section>
      </Card>

      {visible.length > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
          {visible.map(([k, l]) => (
            <button key={k} type="button" onClick={() => setPart(k)}
                    className={`shrink-0 rounded-full px-3 py-1.5 text-sm ring-1 ring-inset ${cur === k ? "bg-brand-600 text-white ring-brand-600" : "bg-surface text-ink-900 ring-slate-200 hover:ring-slate-300"}`}>
              {l}
            </button>
          ))}
        </div>
      )}

      <Card className="p-5">
        {cur === "details" && (
          <Section title="Basic details">
            <Grid>
              <F label="Department"><Input value={file.department || ""} onChange={(e) => setTop({ department: e.target.value })} placeholder="Computer Science and Engineering" /></F>
              <F label="Academic year"><Input value={file.academic_year || ""} onChange={(e) => setTop({ academic_year: e.target.value })} placeholder="2026-27" /></F>
              <F label="Programme coordinator"><Input value={file.coordinator || ""} onChange={(e) => setTop({ coordinator: e.target.value })} /></F>
              <F label="Coordinator's designation"><Input value={file.coordinator_designation || ""} onChange={(e) => setTop({ coordinator_designation: e.target.value })} placeholder="Assistant Professor" /></F>
            </Grid>
            <F label="Objectives of the programme"><TextArea value={file.objectives || ""} onChange={(e) => setTop({ objectives: e.target.value })} /></F>
            <SaveBtn busy={busy} onClick={() => save({ department: file.department, academic_year: file.academic_year, coordinator: file.coordinator, coordinator_designation: file.coordinator_designation, objectives: file.objectives })} />
          </Section>
        )}

        {cur === "permission" && (
          <Section title="Permission from the management">
            <p className="text-sm text-slate-500 mb-3">Upload the signed letter, or fill in the letter below and it is typed into the file.</p>
            {strip("permission", null, "Signed letter (scan)")}
            <Grid>
              <F label="Reference no."><Input value={file.permission.ref_no || ""} onChange={(e) => set("permission", { ref_no: e.target.value })} /></F>
              <F label="Letter date"><Input type="date" value={file.permission.date || ""} onChange={(e) => set("permission", { date: e.target.value })} /></F>
              <F label="To"><TextArea className="min-h-[64px]" value={file.permission.to || ""} onChange={(e) => set("permission", { to: e.target.value })} /></F>
              <F label="Through"><Input value={file.permission.through || ""} onChange={(e) => set("permission", { through: e.target.value })} /></F>
            </Grid>
            <F label="Subject"><Input value={file.permission.subject || ""} onChange={(e) => set("permission", { subject: e.target.value })} /></F>
            <F label="Letter"><TextArea className="min-h-[180px]" value={file.permission.body || ""} onChange={(e) => set("permission", { body: e.target.value })} /></F>
            <Grid>
              <F label="Approved by"><Input value={file.permission.approved_by || ""} onChange={(e) => set("permission", { approved_by: e.target.value })} /></F>
              <F label="Approved on"><Input type="date" value={file.permission.approved_on || ""} onChange={(e) => set("permission", { approved_on: e.target.value })} /></F>
            </Grid>
            <SaveBtn busy={busy} onClick={() => save({ permission: file.permission })} />
          </Section>
        )}

        {cur === "circular" && (
          <Section title="Circular">
            <p className="text-sm text-slate-500 mb-3">Upload the signed circular, or fill it in below.</p>
            {strip("circular", null, "Signed circular (scan)")}
            <Grid>
              <F label="Reference no."><Input value={file.circular.ref_no || ""} onChange={(e) => set("circular", { ref_no: e.target.value })} /></F>
              <F label="Date"><Input type="date" value={file.circular.date || ""} onChange={(e) => set("circular", { date: e.target.value })} /></F>
            </Grid>
            <F label="Subject"><Input value={file.circular.subject || ""} onChange={(e) => set("circular", { subject: e.target.value })} /></F>
            <F label="Circular"><TextArea className="min-h-[160px]" value={file.circular.body || ""} onChange={(e) => set("circular", { body: e.target.value })} /></F>
            <F label="Issued by"><Input value={file.circular.issued_by || ""} onChange={(e) => set("circular", { issued_by: e.target.value })} /></F>
            <SaveBtn busy={busy} onClick={() => save({ circular: file.circular })} />
          </Section>
        )}

        {cur === "poster" && (
          <Section title="Poster">
            <p className="text-sm text-slate-500 mb-3">The poster goes on a full page of its own.</p>
            {strip("poster", null, "Poster")}
          </Section>
        )}

        {(cur === "inauguration" || cur === "closing") && (
          <Ceremony key={cur} kind={cur} value={file[cur]} onChange={(p) => set(cur, p)} busy={busy}
                    onSave={() => save({ [cur]: file[cur] })} photos={strip(cur, null, "Photos")} />
        )}

        {cur === "days" && (
          <Section title="Day-wise report" right={
            <Select value={day} onChange={(e) => setDay(e.target.value)} className="w-52">
              {d.data.records.days.map((x) => <option key={x.day_no} value={String(x.day_no)}>Day {x.day_no}{x.date ? ` · ${x.date}` : ""}</option>)}
            </Select>}>
            {(() => {
              const rec = d.data.records.days.find((x) => String(x.day_no) === day) || { sessions: [] };
              const v = file.days[day] || {};
              return (
                <>
                  <div className="overflow-x-auto mb-4">
                    <Table head={["Time", "Session", "Resource person", "Present"]} empty="No sessions on this day"
                           rows={rec.sessions.map((s) => [s.time, s.name, s.trainer || "", s.held ? `${s.present} / ${s.expected}` : "Not held"])} />
                  </div>
                  <Grid>
                    <F label="Topics covered"><Input value={v.topics || ""} onChange={(e) => setDayField(day, { topics: e.target.value })} /></F>
                    <F label="Resource person"><Input value={v.resource_person || ""} onChange={(e) => setDayField(day, { resource_person: e.target.value })} /></F>
                  </Grid>
                  <F label="Report of the day" hint="What was taught, hands-on work, activities, who attended."><TextArea className="min-h-[160px]" value={v.summary || ""} onChange={(e) => setDayField(day, { summary: e.target.value })} /></F>
                  <F label="Outcomes of the day"><TextArea className="min-h-[64px]" value={v.outcomes || ""} onChange={(e) => setDayField(day, { outcomes: e.target.value })} /></F>
                  <SaveBtn busy={busy} onClick={() => save({ days: { [day]: v } })} label={`Save day ${day}`} />
                  <div className="mt-4">{strip("day", Number(day), `Photos of day ${day}`)}</div>
                </>
              );
            })()}
          </Section>
        )}

        {cur === "annexure" && (
          <Section title="Outcomes and signatures">
            <p className="text-sm text-slate-500 mb-3">The annexure also lists attendance, feedback, pre/post test results and every participant. Those come from the event's records.</p>
            <F label="Outcomes of the programme"><TextArea value={file.outcomes || ""} onChange={(e) => setTop({ outcomes: e.target.value })} /></F>
            <div className="text-sm font-medium mb-2">Signatures</div>
            <div className="space-y-2 mb-3">
              {(file.signatories || []).map((s, i) => (
                <div key={i} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-2">
                  <Input placeholder="Role" value={s.role || ""} onChange={(e) => setTop({ signatories: file.signatories.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)) })} />
                  <Input placeholder="Name" value={s.name || ""} onChange={(e) => setTop({ signatories: file.signatories.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })} />
                  <button type="button" aria-label="Remove" className="px-2 text-slate-400 hover:text-rose-600" onClick={() => setTop({ signatories: file.signatories.filter((_, j) => j !== i) })}><Trash2 size={16} /></button>
                </div>
              ))}
              {(file.signatories || []).length < 8 && (
                <button type="button" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600" onClick={() => setTop({ signatories: [...(file.signatories || []), { role: "", name: "" }] })}><Plus size={14} /> Add signature</button>
              )}
            </div>
            <SaveBtn busy={busy} onClick={() => save({ outcomes: file.outcomes, signatories: file.signatories })} />
            <div className="mt-4">{strip(null, null, "More photos (gallery)")}</div>
          </Section>
        )}
        <Note msg={msg} />
      </Card>
    </div>
  );
}

function Ceremony({ kind, value, onChange, onSave, busy, photos }) {
  const agenda = value.agenda || [];
  const setRow = (i, patch) => onChange({ agenda: agenda.map((a, j) => (j === i ? { ...a, ...patch } : a)) });
  return (
    <Section title={kind === "inauguration" ? "Inauguration" : "Closing (valedictory) ceremony"}>
      <Grid>
        <F label="Date"><Input type="date" value={value.date || ""} onChange={(e) => onChange({ date: e.target.value })} /></F>
        <F label="Time"><Input value={value.time || ""} onChange={(e) => onChange({ time: e.target.value })} placeholder="09:30 AM" /></F>
        <F label="Venue"><Input value={value.venue || ""} onChange={(e) => onChange({ venue: e.target.value })} /></F>
        <F label="Chief guest"><Input value={value.chief_guest || ""} onChange={(e) => onChange({ chief_guest: e.target.value })} /></F>
      </Grid>
      <F label="Dignitaries on the dais"><Input value={value.guests || ""} onChange={(e) => onChange({ guests: e.target.value })} /></F>
      <div className="text-sm font-medium mb-2">Agenda</div>
      <div className="space-y-2 mb-2">
        {agenda.map((a, i) => (
          <div key={i} className="grid grid-cols-[5.5rem_minmax(0,1fr)_auto] sm:grid-cols-[6.5rem_minmax(0,1.4fr)_minmax(0,1fr)_auto] gap-2">
            <Input placeholder="Time" value={a.time || ""} onChange={(e) => setRow(i, { time: e.target.value })} />
            <Input placeholder="Programme" value={a.item || ""} onChange={(e) => setRow(i, { item: e.target.value })} />
            <Input placeholder="By" className="hidden sm:block" value={a.by || ""} onChange={(e) => setRow(i, { by: e.target.value })} />
            <button type="button" aria-label="Remove" className="px-2 text-slate-400 hover:text-rose-600" onClick={() => onChange({ agenda: agenda.filter((_, j) => j !== i) })}><Trash2 size={16} /></button>
          </div>
        ))}
      </div>
      <button type="button" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600 mb-4" onClick={() => onChange({ agenda: [...agenda, { time: "", item: "", by: "" }] })}><Plus size={14} /> Add agenda item</button>
      <F label="Report" hint="Who spoke, what was said, how many attended."><TextArea className="min-h-[140px]" value={value.summary || ""} onChange={(e) => onChange({ summary: e.target.value })} /></F>
      <SaveBtn busy={busy} onClick={onSave} />
      <div className="mt-4">{photos}</div>
    </Section>
  );
}

function PhotoStrip({ ev, section, dayNo, label, photos, canAdd, canDelete, onChange }) {
  const { busy, msg, run } = useAction();
  const add = (files) => run(async () => {
    for (const file of files) {
      if (file.size > 3 * 1024 * 1024) throw new Error(`${file.name} is larger than 3 MB`);
      await wem.post(`/events/${ev.id}/photos`, { caption: null, data_url: await readFile(file), section, day_no: dayNo });
    }
  }, { onDone: onChange });
  const remove = (p) => run(() => wem.del(`/events/${ev.id}/photos/${p.id}`), { onDone: onChange });
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="text-sm font-medium">{label} <span className="text-slate-400">({photos.length})</span></span>
        {canAdd && (
          <label className={`inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer ${busy ? "opacity-50 pointer-events-none" : ""}`}>
            <ImagePlus size={16} /> Add photos
            <input type="file" multiple accept="image/png,image/jpeg" className="hidden" onChange={(e) => { const f = [...e.target.files]; e.target.value = ""; f.length && add(f); }} />
          </label>
        )}
      </div>
      {photos.length === 0 ? <p className="text-sm text-slate-400 mb-2">No photos yet.</p> : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 mb-2">
          {photos.map((p) => (
            <figure key={p.id} className="relative min-w-0">
              <img src={p.data_url} alt={p.caption || label} className="rounded-md w-full aspect-video object-cover bg-slate-100" />
              {p.caption && <figcaption className="text-xs text-slate-500 mt-1 truncate">{p.caption}</figcaption>}
              {canDelete && <button type="button" aria-label="Delete photo" className="absolute top-1 right-1 bg-white/80 rounded p-1" onClick={() => window.confirm("Delete this photo?") && remove(p)}><Trash2 size={12} /></button>}
            </figure>
          ))}
        </div>
      )}
      <Note msg={msg} />
    </div>
  );
}

const Grid = ({ children }) => <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4">{children}</div>;
const F = ({ label, hint, children }) => <div className="mb-3 min-w-0"><Field label={label} hint={hint}>{children}</Field></div>;
const SaveBtn = ({ busy, onClick, label = "Save" }) => <Button size="sm" disabled={busy} onClick={onClick}><Save size={14} /> {label}</Button>;
