// IQAC activity file. Each activity type (workshop, guest lecture, industrial
// visit, sports, NSS camp, ...) has its own parts in the order the IQAC files
// them; the server sends the template and most of the drafts, staff check
// them, add photos and scans, and download one file (PDF or Word) for NAAC / NBA.
// The first part is the event report itself, written like a college report:
// introduction, objectives, sessions, photo gallery, outcomes, vote of thanks.
import { useEffect, useState } from "react";
import { CheckCircle2, Circle, Download, ImagePlus, Plus, Save, Trash2 } from "lucide-react";
import { wem } from "../../../lib/api.js";
import { Button, Card, Field, Input } from "../../../components/ui/primitives.jsx";
import { ErrorBox, Note, Section, Select, Table, TextArea, readFile, useAction, useLoad } from "../kit.jsx";

const AUTO = new Set(["participants", "summary"]);

export default function ActivityFile({ ev, has }) {
  const d = useLoad(() => wem.get(`/events/${ev.id}/dossier`), [ev.id]);
  const photos = useLoad(() => wem.get(`/events/${ev.id}/photos`), [ev.id]);
  const [file, setFile] = useState(null);
  const [part, setPart] = useState("details");
  const [day, setDay] = useState("1");
  const { busy, msg, run } = useAction();
  useEffect(() => { if (d.data) setFile(structuredClone(d.data.file)); }, [d.data]);
  if (d.err) return <ErrorBox err={d.err} />;
  if (!d.data || !file) return <p className="text-slate-500">Loading…</p>;

  const tpl = d.data.template;
  const full = d.data.can_edit_all;
  const parts = [{ key: "details", kind: "details", title: "Basic details" }, ...tpl.parts];
  const viewOnly = !d.data.can_edit;
  const visible = full || viewOnly ? parts : parts.filter((p) => p.kind === "days");
  const cur = visible.find((p) => p.key === part) || visible[0];
  const set = (key, patch) => setFile((f) => ({ ...f, [key]: { ...(f[key] || {}), ...patch } }));
  const setTop = (patch) => setFile((f) => ({ ...f, ...patch }));
  const save = (body) => run(() => wem.put(`/events/${ev.id}/dossier`, body), { ok: "Saved", onDone: d.reload });
  const pics = (section, dayNo) => (photos.data || []).filter((p) => p.section === section && (dayNo == null || p.day_no === dayNo));
  const checks = d.data.checklist;
  const req = checks.filter((c) => c.required);
  const done = req.filter((c) => c.done).length;
  const canAdd = (section) => full || (section === "day" && has("trainer"));
  const strip = (section, dayNo, label) => (
    <PhotoStrip ev={ev} section={section} dayNo={dayNo} label={label} photos={pics(section, dayNo)}
                canAdd={canAdd(section)} canDelete={has("admin", "event_coordinator")} onChange={() => { photos.reload(); d.reload(); }} />
  );
  const stateOf = (key) => {
    const c = checks.filter((x) => x.part === key);
    if (!c.length) return null;
    return c.every((x) => x.done);
  };

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <Section title={`IQAC activity file · ${tpl.label}`} right={d.data.can_download && (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy} onClick={() => run(() => wem.download(`/events/${ev.id}/dossier.pdf`, `Report-${ev.code_prefix || ev.id}.pdf`))}>
              <Download size={14} /> Download PDF
            </Button>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => run(() => wem.download(`/events/${ev.id}/dossier.docx`, `Report-${ev.code_prefix || ev.id}.docx`))}>
              <Download size={14} /> Download Word
            </Button>
          </div>)}>
          <p className="text-sm text-slate-500 mb-2">
            Every activity has its own file for the IQAC. This one has {tpl.parts.length} parts, in the order they are filed.
            Most of it is drafted from this event's dates, sessions, staff and attendance. Check each part, add the photos and scans,
            then download the file as PDF to print, or as Word to edit further.
          </p>
          <div className="text-xs text-slate-500 mb-3">
            <span className="font-semibold text-ink-900">Evidence for:</span> NAAC {tpl.naac.join("; ")} · NBA {tpl.nba.join("; ")}
          </div>
          <Verify ev={ev} d={d.data} onDone={d.reload} />
          <div className="text-sm font-medium mb-2">{done} of {req.length} required parts ready</div>
          <div className="h-2 rounded-full bg-slate-100 overflow-hidden mb-3">
            <div className="h-full bg-teal-500" style={{ width: `${req.length ? (100 * done) / req.length : 100}%` }} />
          </div>
          <ul className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1.5">
            {checks.map((c) => (
              <li key={c.key} className="flex items-start gap-2 text-sm min-w-0">
                {c.done ? <CheckCircle2 size={16} className="text-teal-600 mt-0.5 shrink-0" /> : <Circle size={16} className="text-slate-300 mt-0.5 shrink-0" />}
                <span className="min-w-0">{c.label}{!c.required && <span className="text-slate-400"> (optional)</span>}
                  {!c.done && c.required && <span className="block text-xs text-slate-500">{c.hint}</span>}</span>
              </li>
            ))}
          </ul>
        </Section>
      </Card>

      {visible.length === 0 ? <Card className="p-5"><p className="text-sm text-slate-500">This activity's file has no part for trainers to write.</p></Card> : (<>
        {visible.length > 1 && (
          <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
            {visible.map((p, i) => {
              const st = stateOf(p.key);
              return (
                <button key={p.key} type="button" onClick={() => setPart(p.key)}
                        className={`shrink-0 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm ring-1 ring-inset ${cur.key === p.key ? "bg-brand-600 text-white ring-brand-600" : "bg-surface text-ink-900 ring-slate-200 hover:ring-slate-300"}`}>
                  {st === true && <CheckCircle2 size={13} className={cur.key === p.key ? "text-white" : "text-teal-600"} />}
                  {i === 0 ? p.title : `${i} · ${p.title}`}
                </button>
              );
            })}
          </div>
        )}

        {viewOnly && <p className="text-xs text-slate-500">You can read and download this file; the activity's organisers edit it.</p>}
        {viewOnly && cur.kind === "days" && d.data.records.days.length > 1 && (
          <div className="flex gap-2 overflow-x-auto pb-1">
            {d.data.records.days.map((x) => (
              <button key={x.day_no} type="button" onClick={() => setDay(String(x.day_no))}
                      className={`shrink-0 rounded-full px-3 py-1 text-xs ring-1 ring-inset ${String(x.day_no) === day ? "bg-ink-900 text-white ring-ink-900" : "ring-slate-200"}`}>
                Day {x.day_no}{x.date ? ` · ${x.date}` : ""}
              </button>
            ))}
          </div>
        )}
        <Card className="p-5"><fieldset disabled={viewOnly} className="min-w-0">
          {cur.kind === "details" && <Details d={d.data} tpl={tpl} file={file} setTop={setTop} busy={busy} save={save} />}
          {cur.kind === "narrative" && <Narrative p={cur} v={file[cur.key] || {}} onChange={(x) => set(cur.key, x)} busy={busy}
                                                  onSave={() => save({ [cur.key]: file[cur.key] })} photos={strip(cur.key, null, "Photo gallery")} />}
          {cur.kind === "letter" && <Letter p={cur} v={file[cur.key] || {}} onChange={(x) => set(cur.key, x)} busy={busy}
                                            onSave={() => save({ [cur.key]: file[cur.key] })} photos={strip(cur.key, null, "Signed copy (scan)")} />}
          {cur.kind === "circular" && <Circular p={cur} v={file[cur.key] || {}} onChange={(x) => set(cur.key, x)} busy={busy}
                                                onSave={() => save({ [cur.key]: file[cur.key] })} photos={strip(cur.key, null, "Signed circular (scan)")} />}
          {cur.kind === "image" && (
            <Section title={cur.title}><p className="text-sm text-slate-500 mb-3">{cur.hint}</p>{strip(cur.key, null, "Pages")}</Section>
          )}
          {cur.kind === "ceremony" && <Ceremony key={cur.key} p={cur} value={file[cur.key] || {}} onChange={(x) => set(cur.key, x)} busy={busy}
                                                onSave={() => save({ [cur.key]: file[cur.key] })} photos={strip(cur.key, null, "Photos")} />}
          {cur.kind === "report" && <Report p={cur} v={file[cur.key] || {}} onChange={(x) => set(cur.key, x)} busy={busy}
                                            onSave={() => save({ [cur.key]: file[cur.key] })} photos={cur.photos ? strip(cur.key, null, "Photos") : null} />}
          {cur.kind === "table" && <TablePart p={cur} rows={(file[cur.key] || {}).rows || []} onChange={(rows) => set(cur.key, { rows })} busy={busy}
                                              onSave={() => save({ [cur.key]: { rows: (file[cur.key] || {}).rows || [] } })} />}
          {cur.kind === "days" && <Days ro={viewOnly} d={d.data} file={file} day={day} setDay={setDay} setFile={setFile} busy={busy} save={save} strip={strip} />}
          {AUTO.has(cur.kind) && <Auto p={cur} d={d.data} file={file} setTop={setTop} busy={busy} save={save} />}
          {cur.kind === "signatures" && <Signatures file={file} setTop={setTop} busy={busy} save={save} strip={strip} />}
        </fieldset><Note msg={msg} /></Card>
      </>)}
    </div>
  );
}

function Details({ d, tpl, file, setTop, busy, save }) {
  const keys = ["template", "department", "organised_by", "level", "academic_year", "coordinator", "coordinator_designation", "objectives", "criteria"];
  return (
    <Section title="Basic details">
      <Grid>
        <F label="Activity type" hint="Changes the parts of this file.">
          <Select value={file.template || tpl.type} onChange={(e) => setTop({ template: e.target.value })} className="w-full">
            {d.types.map((t) => <option key={t.type} value={t.type}>{t.group} · {t.label}</option>)}
          </Select>
        </F>
        <F label="Department"><Input value={file.department || ""} onChange={(e) => setTop({ department: e.target.value })} placeholder="Computer Science and Engineering" /></F>
        <F label="Organised by" hint="Club, cell, NSS unit or professional chapter (IEEE, CSI, ISTE)."><Input value={file.organised_by || ""} onChange={(e) => setTop({ organised_by: e.target.value })} /></F>
        {tpl.level && (
          <F label="Level">
            <Select value={file.level || ""} onChange={(e) => setTop({ level: e.target.value })} className="w-full">
              <option value="">Select…</option>{d.levels.map((l) => <option key={l}>{l}</option>)}
            </Select>
          </F>
        )}
        <F label="Academic year"><Input value={file.academic_year || ""} onChange={(e) => setTop({ academic_year: e.target.value })} placeholder="2026-27" /></F>
        <F label="Programme coordinator"><Input value={file.coordinator || ""} onChange={(e) => setTop({ coordinator: e.target.value })} /></F>
        <F label="Coordinator's designation"><Input value={file.coordinator_designation || ""} onChange={(e) => setTop({ coordinator_designation: e.target.value })} placeholder="Assistant Professor" /></F>
      </Grid>
      <F label="Objectives"><TextArea value={file.objectives || ""} onChange={(e) => setTop({ objectives: e.target.value })} /></F>
      <F label="Evidence for (NAAC / NBA)" hint="Printed on the cover. Leave empty to use the standard mapping shown above, or type your manual's numbering.">
        <TextArea className="min-h-[64px]" value={file.criteria || ""} onChange={(e) => setTop({ criteria: e.target.value })}
                  placeholder={`NAAC: ${tpl.naac.join("; ")}\nNBA: ${tpl.nba.join("; ")}`} />
      </F>
      <SaveBtn busy={busy} onClick={() => save(Object.fromEntries(keys.map((k) => [k, k === "template" ? (file.template || tpl.type) : file[k]])))} />
    </Section>
  );
}

// The report, section by section. **bold** marks bold words in the file.
// A section left empty is left out of the file.
function Narrative({ p, v, onChange, onSave, busy, photos }) {
  const rows = (t) => (t === "text" ? "min-h-[110px]" : "min-h-[90px]");
  const hint = { list: "One objective per line; they are numbered.", bullets: "One per line; each becomes a bullet.", links: "One link per line." };
  return (
    <Section title={p.title}>
      {p.hint && <p className="text-sm text-slate-500 mb-3">{p.hint}</p>}
      <F label="Report title"><Input value={v.title || ""} onChange={(e) => onChange({ title: e.target.value })} /></F>
      <Grid>
        <F label="Organised by"><Input value={v.organised_by_line || ""} onChange={(e) => onChange({ organised_by_line: e.target.value })} /></F>
        <F label="In collaboration with" hint="Optional"><Input value={v.collaboration || ""} onChange={(e) => onChange({ collaboration: e.target.value })} /></F>
        <F label="Held on"><Input value={v.held || ""} onChange={(e) => onChange({ held: e.target.value })} /></F>
        <F label="Photo caption" hint="Used for photos without their own caption"><Input value={v.gallery_caption || ""} onChange={(e) => onChange({ gallery_caption: e.target.value })} /></F>
      </Grid>
      <p className="text-xs text-slate-500 mb-3">Write **word** to make a word bold. Sections left empty are left out of the file.</p>
      {(p.sections || []).map((x) => (
        <F key={x.key} label={x.label} hint={hint[x.type]}>
          <TextArea className={rows(x.type)} value={v[x.key] || ""} onChange={(e) => onChange({ [x.key]: e.target.value })} />
        </F>
      ))}
      <SaveBtn busy={busy} onClick={onSave} />
      <div className="mt-4">{photos}</div>
    </Section>
  );
}

function Letter({ p, v, onChange, onSave, busy, photos }) {
  const perm = p.variant === "permission";
  return (
    <Section title={p.title}>
      <p className="text-sm text-slate-500 mb-3">{p.hint}</p>
      {photos}
      <Grid>
        <F label="Reference no."><Input value={v.ref_no || ""} onChange={(e) => onChange({ ref_no: e.target.value })} /></F>
        <F label="Letter date"><Input type="date" value={v.date || ""} onChange={(e) => onChange({ date: e.target.value })} /></F>
        <F label="To"><TextArea className="min-h-[64px]" value={v.to || ""} onChange={(e) => onChange({ to: e.target.value })} /></F>
        {perm ? <F label="Through"><Input value={v.through || ""} onChange={(e) => onChange({ through: e.target.value })} /></F>
          : <F label="From"><Input value={v.from_name || ""} onChange={(e) => onChange({ from_name: e.target.value })} /></F>}
      </Grid>
      <F label="Subject"><Input value={v.subject || ""} onChange={(e) => onChange({ subject: e.target.value })} /></F>
      <F label="Letter"><TextArea className="min-h-[180px]" value={v.body || ""} onChange={(e) => onChange({ body: e.target.value })} /></F>
      {perm && (
        <Grid>
          <F label="Approved by"><Input value={v.approved_by || ""} onChange={(e) => onChange({ approved_by: e.target.value })} /></F>
          <F label="Approved on"><Input type="date" value={v.approved_on || ""} onChange={(e) => onChange({ approved_on: e.target.value })} /></F>
        </Grid>
      )}
      <SaveBtn busy={busy} onClick={onSave} />
    </Section>
  );
}

function Circular({ p, v, onChange, onSave, busy, photos }) {
  return (
    <Section title={p.title}>
      <p className="text-sm text-slate-500 mb-3">{p.hint}</p>
      {photos}
      <Grid>
        <F label="Reference no."><Input value={v.ref_no || ""} onChange={(e) => onChange({ ref_no: e.target.value })} /></F>
        <F label="Date"><Input type="date" value={v.date || ""} onChange={(e) => onChange({ date: e.target.value })} /></F>
      </Grid>
      <F label="Subject"><Input value={v.subject || ""} onChange={(e) => onChange({ subject: e.target.value })} /></F>
      <F label="Circular"><TextArea className="min-h-[160px]" value={v.body || ""} onChange={(e) => onChange({ body: e.target.value })} /></F>
      <F label="Issued by"><Input value={v.issued_by || ""} onChange={(e) => onChange({ issued_by: e.target.value })} /></F>
      <SaveBtn busy={busy} onClick={onSave} />
    </Section>
  );
}

function Ceremony({ p, value, onChange, onSave, busy, photos }) {
  const agenda = value.agenda || [];
  const setRow = (i, patch) => onChange({ agenda: agenda.map((a, j) => (j === i ? { ...a, ...patch } : a)) });
  return (
    <Section title={p.title}>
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

function Report({ p, v, onChange, onSave, busy, photos }) {
  return (
    <Section title={p.title}>
      {p.hint && <p className="text-sm text-slate-500 mb-3">{p.hint}</p>}
      <Grid>
        {p.fields.map((f) => (
          <F key={f.key} label={f.label}>
            <Input type={f.type === "date" ? "date" : f.type === "number" ? "number" : "text"} min={f.type === "number" ? 0 : undefined}
                   value={v[f.key] || ""} onChange={(e) => onChange({ [f.key]: e.target.value })} />
          </F>
        ))}
      </Grid>
      <F label={p.label || "Report"}><TextArea className="min-h-[160px]" value={v.summary || ""} onChange={(e) => onChange({ summary: e.target.value })} /></F>
      <SaveBtn busy={busy} onClick={onSave} />
      {photos && <div className="mt-4">{photos}</div>}
    </Section>
  );
}

function TablePart({ p, rows, onChange, onSave, busy }) {
  const blank = Object.fromEntries(p.columns.map((c) => [c.key, ""]));
  const setCell = (i, k, val) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: val } : r)));
  return (
    <Section title={p.title}>
      {p.hint && <p className="text-sm text-slate-500 mb-3">{p.hint}</p>}
      <div className="space-y-3 mb-3">
        {rows.map((r, i) => (
          <div key={i} className="rounded-xl ring-1 ring-slate-200 p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-slate-500">Row {i + 1}</span>
              <button type="button" aria-label={`Remove row ${i + 1}`} className="text-slate-400 hover:text-rose-600" onClick={() => onChange(rows.filter((_, j) => j !== i))}><Trash2 size={15} /></button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {p.columns.map((c) => <Input key={c.key} aria-label={c.label} placeholder={c.label} value={r[c.key] || ""} onChange={(e) => setCell(i, c.key, e.target.value)} />)}
            </div>
          </div>
        ))}
        {rows.length === 0 && <p className="text-sm text-slate-400">No rows yet.</p>}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600" onClick={() => onChange([...rows, blank])}><Plus size={14} /> Add row</button>
        <SaveBtn busy={busy} onClick={onSave} />
      </div>
    </Section>
  );
}

function Days({ ro, d, file, day, setDay, setFile, busy, save, strip }) {
  const days = d.records.days;
  const rec = days.find((x) => String(x.day_no) === day) || days[0] || { sessions: [], day_no: 1 };
  const key = String(rec.day_no);
  const v = (file.days || {})[key] || {};
  const setDayField = (patch) => setFile((f) => ({ ...f, days: { ...(f.days || {}), [key]: { ...((f.days || {})[key] || {}), ...patch } } }));
  return (
    <Section title="Day-wise report" right={ro ? null :
      <Select value={key} onChange={(e) => setDay(e.target.value)} className="w-52">
        {days.map((x) => <option key={x.day_no} value={String(x.day_no)}>Day {x.day_no}{x.date ? ` · ${x.date}` : ""}</option>)}
      </Select>}>
      <div className="overflow-x-auto mb-4">
        <Table head={["Time", "Session", "Resource person", "Present"]} empty="No sessions on this day"
               rows={rec.sessions.map((s) => [s.time, s.name, s.trainer || "", s.held ? `${s.present} / ${s.expected}` : "Not held"])} />
      </div>
      <Grid>
        <F label="Topics / activities"><Input value={v.topics || ""} onChange={(e) => setDayField({ topics: e.target.value })} /></F>
        <F label="Resource person"><Input value={v.resource_person || ""} onChange={(e) => setDayField({ resource_person: e.target.value })} /></F>
      </Grid>
      <F label="Report of the day" hint="What was done, hands-on work, activities, who attended."><TextArea className="min-h-[160px]" value={v.summary || ""} onChange={(e) => setDayField({ summary: e.target.value })} /></F>
      <F label="Outcomes of the day"><TextArea className="min-h-[64px]" value={v.outcomes || ""} onChange={(e) => setDayField({ outcomes: e.target.value })} /></F>
      <SaveBtn busy={busy} onClick={() => save({ days: { [key]: v } })} label={`Save day ${key}`} />
      <div className="mt-4">{strip("day", rec.day_no, `Photos of day ${key}`)}</div>
    </Section>
  );
}

function Auto({ p, d, file, setTop, busy, save }) {
  const st = d.records.stats;
  return (
    <Section title={p.title}>
      <p className="text-sm text-slate-500 mb-3">This part is filled from the event's records: the roster, attendance, feedback, tests and certificates.</p>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
        {[["Participants", st.enrolled], ["Sessions held", `${st.held} / ${st.sessions}`], ["Attendance", st.attendance_pct != null ? `${st.attendance_pct}%` : "-"], ["Certificates", st.certificates]].map(([l, val]) => (
          <div key={l} className="rounded-xl ring-1 ring-slate-200 p-3 min-w-0"><div className="text-xs text-slate-500">{l}</div><div className="text-lg font-semibold">{val}</div></div>
        ))}
      </div>
      {p.kind === "summary" && (<>
        <F label="Outcomes of the activity"><TextArea value={file.outcomes || ""} onChange={(e) => setTop({ outcomes: e.target.value })} /></F>
        <SaveBtn busy={busy} onClick={() => save({ outcomes: file.outcomes })} />
      </>)}
    </Section>
  );
}

function Signatures({ file, setTop, busy, save, strip }) {
  const sig = file.signatories || [];
  return (
    <Section title="Signatures">
      <div className="space-y-2 mb-3">
        {sig.map((s, i) => (
          <div key={i} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-2">
            <Input placeholder="Role" value={s.role || ""} onChange={(e) => setTop({ signatories: sig.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)) })} />
            <Input placeholder="Name" value={s.name || ""} onChange={(e) => setTop({ signatories: sig.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })} />
            <button type="button" aria-label="Remove" className="px-2 text-slate-400 hover:text-rose-600" onClick={() => setTop({ signatories: sig.filter((_, j) => j !== i) })}><Trash2 size={16} /></button>
          </div>
        ))}
        {sig.length < 8 && <button type="button" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-600" onClick={() => setTop({ signatories: [...sig, { role: "", name: "" }] })}><Plus size={14} /> Add signature</button>}
      </div>
      <SaveBtn busy={busy} onClick={() => save({ signatories: sig })} />
      <div className="mt-4">{strip(null, null, "More photos (gallery)")}</div>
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
  // The caption prints under the photo in the file; saved when the box loses focus.
  const caption = (p, text) => (text || "") !== (p.caption || "") &&
    run(() => wem.patch(`/events/${ev.id}/photos/${p.id}`, { caption: text }), { ok: "Caption saved", onDone: onChange });
  return (
    <div className="mb-3">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="text-sm font-medium">{label} <span className="text-slate-400">({photos.length})</span></span>
        {canAdd && (
          <label className={`inline-flex items-center gap-1 text-sm font-semibold text-brand-600 cursor-pointer ${busy ? "opacity-50 pointer-events-none" : ""}`}>
            <ImagePlus size={16} /> Add photos
            <input type="file" multiple accept="image/png,image/jpeg" className="hidden" onChange={(e) => { const f = [...e.target.files]; e.target.value = ""; f.length && add(f); }} />
          </label>
        )}
      </div>
      {photos.length === 0 ? <p className="text-sm text-slate-400 mb-2">None yet. PNG or JPEG, up to 3 MB each. These photos go only into this event's file.</p> : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 mb-2">
          {photos.map((p) => (
            <figure key={p.id} className="relative min-w-0">
              <img src={p.data_url} alt={p.caption || label} className="rounded-md w-full aspect-video object-cover bg-slate-100" />
              {canDelete && <button type="button" aria-label="Delete photo" className="absolute top-1 right-1 bg-white/80 rounded p-1" onClick={() => window.confirm("Delete this photo?") && remove(p)}><Trash2 size={12} /></button>}
              <input key={p.caption || ""} defaultValue={p.caption || ""} maxLength={255} placeholder="Caption" aria-label="Photo caption"
                     disabled={!canAdd} onBlur={(e) => caption(p, e.target.value.trim())}
                     onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
                     className="mt-1 w-full rounded-md border border-slate-200 bg-surface px-2 py-1 text-xs focus:outline-none focus:ring-1 focus:ring-brand-500" />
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


function Verify({ ev, d, onDone }) {
  const { busy, msg, run } = useAction();
  const v = d.verified;
  if (!v && !d.can_verify) return null;
  const act = (verified) => {
    const note = verified ? "" : window.prompt("Why is the verification being withdrawn?");
    if (!verified && !note) return;
    run(() => wem.post(`/events/${ev.id}/dossier/verify`, { verified, note: note || undefined }), { onDone });
  };
  return (
    <div className={`mb-3 rounded-lg px-3 py-2 text-sm flex flex-wrap items-center gap-x-3 gap-y-1 ${v ? "bg-teal-50 text-teal-800" : "bg-amber-50 text-amber-800"}`}>
      {v ? <><CheckCircle2 size={15} /> Verified by IQAC{v.by ? ` · ${v.by}` : ""} · {new Date(v.at).toLocaleDateString()}</>
         : <><Circle size={15} /> Not verified by IQAC yet{d.verify_note ? ` · ${d.verify_note}` : ""}</>}
      {d.can_verify && (
        <Button size="sm" variant={v ? "secondary" : "primary"} disabled={busy} className="ml-auto" onClick={() => act(!v)}>
          {v ? "Withdraw verification" : "Mark verified"}
        </Button>
      )}
      <Note msg={msg} />
    </div>
  );
}
