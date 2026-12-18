import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Mic, MicOff, Volume2, Video, VideoOff, Play, SkipForward, Flag, RotateCcw, Users, ExternalLink, MapPin, Send, Shuffle,
} from "lucide-react";
import { Card, Button, Badge, Field, Input } from "../components/ui/primitives.jsx";
import { PageHeader, Loading, EmptyState } from "../components/ui/states.jsx";
import { MasteryBar } from "../components/charts.jsx";
import { api } from "../lib/api.js";
import { useDictation, speak, stopSpeaking, speechSupported, fmtSec, scoreTone } from "../lib/speech.js";
import { Tabs, Note, Select, Section, useLoad, useAction, fmtDate, ErrorBox } from "./wem/kit.jsx";

const DIM_LABEL = { content: "Content", clarity: "Clarity", confidence: "Confidence", pace: "Pace", fillers: "Few filler words",
  pronunciation: "Pronunciation", fluency: "Fluency", grammar: "Grammar", participation: "Participation", communication: "Communication" };

function Score({ value, label = "Score" }) {
  return (
    <div className="text-center">
      <div className="font-display text-3xl font-bold tabular-nums text-ink-900">{value == null ? "–" : Math.round(value)}</div>
      <div className="text-xs text-slate-500">{label}</div>
    </div>
  );
}

function Dims({ scores }) {
  const rows = Object.entries(scores || {}).filter(([, v]) => v != null && typeof v === "number");
  if (!rows.length) return null;
  return (
    <div className="grid gap-2.5 sm:grid-cols-2">
      {rows.map(([k, v]) => <MasteryBar key={k} label={DIM_LABEL[k] || k} pct={Math.round(v)} small />)}
    </div>
  );
}

function Fillers({ fillers }) {
  const list = Object.entries(fillers || {});
  if (!list.length) return null;
  return (
    <div className="flex flex-wrap gap-1.5">
      {list.map(([w, n]) => <Badge key={w} tone="rose">“{w}” ×{n}</Badge>)}
    </div>
  );
}

// Speak or type. The transcript stays editable so a misheard word can be fixed.
function SpeechBox({ d, voice, placeholder, rows = 6 }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {voice && (d.listening
          ? <Button size="sm" variant="secondary" onClick={d.stop}><MicOff size={15} /> Stop</Button>
          : <Button size="sm" onClick={d.start}><Mic size={15} /> {d.text ? "Continue speaking" : "Start speaking"}</Button>)}
        <span className={`inline-flex items-center gap-1.5 text-sm tabular-nums ${d.listening ? "text-rose-600" : "text-slate-500"}`}>
          {d.listening && <span className="h-2 w-2 animate-pulse rounded-full bg-rose-500" />}{fmtSec(d.seconds)}
        </span>
        {voice && !speechSupported && <span className="text-xs text-amber-700">Voice needs Chrome or Edge. Type instead.</span>}
      </div>
      <textarea
        aria-label="Your answer"
        value={d.text + (d.interim ? ` ${d.interim}` : "")}
        onChange={(e) => { if (!d.listening) d.setText(e.target.value); }}
        readOnly={d.listening}
        rows={rows}
        placeholder={placeholder || (voice ? "Your words appear here as you speak. You can also type." : "Type your answer.")}
        className="w-full rounded-xl border border-slate-200 bg-surface px-4 py-3 text-sm text-ink-900 placeholder:text-slate-400"
      />
      {d.error && <p className="text-xs text-amber-700">{d.error}</p>}
    </div>
  );
}

// Optional camera self-view so students can watch their own body language.
// Nothing is recorded or uploaded.
function SelfView() {
  const [on, setOn] = useState(false);
  const [err, setErr] = useState("");
  const vid = useRef(null);
  const stream = useRef(null);
  useEffect(() => {
    if (!on) return undefined;
    let alive = true;
    navigator.mediaDevices?.getUserMedia({ video: true, audio: false })
      .then((st) => {
        if (!alive) { st.getTracks().forEach((t) => t.stop()); return; }
        stream.current = st;
        if (vid.current) vid.current.srcObject = st;
      })
      .catch(() => { setErr("Camera not available."); setOn(false); });
    return () => { alive = false; stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; };
  }, [on]);
  return (
    <div>
      <Button size="sm" variant="ghost" onClick={() => { setErr(""); setOn((v) => !v); }}>
        {on ? <VideoOff size={15} /> : <Video size={15} />} {on ? "Hide camera" : "Camera self-view"}
      </Button>
      {err && <p className="text-xs text-amber-700 mt-1">{err}</p>}
      {on && (
        <div className="mt-2">
          <video ref={vid} autoPlay muted playsInline className="w-full max-w-[260px] rounded-xl bg-navy-950 -scale-x-100" />
          <p className="mt-1 text-[11px] text-slate-500">Only you see this. Nothing is recorded.</p>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ mock interview
function AnswerCard({ a, i }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-xs text-slate-500">Question {i + 1}</div>
          <div className="font-medium text-ink-900">{a.question}</div>
        </div>
        <Badge tone={a.skipped ? "slate" : scoreTone(a.overall)}>{a.skipped ? "Skipped" : Math.round(a.overall)}</Badge>
      </div>
      {!a.skipped && (
        <div className="mt-3 space-y-3">
          <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-ink-800 dark:bg-white/5">{a.transcript}</p>
          <Dims scores={a.scores} />
          {a.metrics?.wpm ? <p className="text-xs text-slate-500">{a.metrics.words} words, {a.metrics.wpm} words a minute</p> : null}
          <Fillers fillers={a.metrics?.fillers} />
          {a.feedback && <p className="text-sm text-ink-800 whitespace-pre-line">{a.feedback}</p>}
          {a.better?.length > 0 && (
            <ul className="list-disc pl-5 text-sm text-slate-600">{a.better.map((b, j) => <li key={j}>{b}</li>)}</ul>
          )}
        </div>
      )}
    </Card>
  );
}

function Report({ iv, onAgain }) {
  const r = iv.report || {};
  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
          <Score value={iv.overall} label="Overall" />
          <div className="min-w-[200px] flex-1">
            <div className="font-display font-semibold text-ink-900">{iv.kind_label} interview{iv.role ? ` · ${iv.role}` : ""}</div>
            <div className="text-sm text-slate-500">
              {iv.answered} of {iv.questions_total} answered{r.skipped ? `, ${r.skipped} skipped` : ""}{r.avg_wpm ? ` · ${r.avg_wpm} words a minute` : ""}
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(r.strengths || []).map((s) => <Badge key={s} tone="teal">Strong: {s}</Badge>)}
              {(r.improve || []).map((s) => <Badge key={s} tone="amber">Work on: {s}</Badge>)}
            </div>
          </div>
          <Button onClick={onAgain}><RotateCcw size={15} /> Practise again</Button>
        </div>
        <div className="mt-5"><Dims scores={r.dimensions} /></div>
        {Object.keys(r.filler_words || {}).length > 0 && (
          <div className="mt-4"><div className="mb-1.5 text-xs font-medium text-slate-500">Filler words you used most</div><Fillers fillers={r.filler_words} /></div>
        )}
      </Card>
      {(iv.answers || []).map((a, i) => <AnswerCard key={i} a={a} i={i} />)}
    </div>
  );
}

function ActiveInterview({ iv, setIv, reloadList }) {
  const d = useDictation();
  const { busy, msg, run } = useAction();
  const voice = iv.mode === "voice";
  const [last, setLast] = useState(null);
  const q = iv.current;

  useEffect(() => {
    if (q && voice) speak(q.q);
    return () => stopSpeaking();
  }, [q?.index]); // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(skip) {
    d.stop();
    const body = { index: q.index, transcript: skip ? "" : d.text.trim(), duration_sec: d.seconds };
    const r = await run(() => api.answerInterview(iv.id, body));
    if (r) {
      setLast(r.answers[r.answers.length - 1]);
      d.reset();
      setIv(r);
      if (r.status === "done") reloadList();
    }
  }
  async function finish() {
    d.stop();
    const r = await run(() => api.finishInterview(iv.id));
    if (r) { setIv(r); reloadList(); }
  }

  if (!q) return null;
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_280px]">
      <div className="space-y-4 min-w-0">
        <Card className="p-5">
          <div className="flex items-center justify-between gap-2">
            <Badge tone="brand">Question {q.index + 1} of {iv.questions_total}</Badge>
            <span className="text-xs text-slate-500">{iv.kind_label}{iv.role ? ` · ${iv.role}` : ""}</span>
          </div>
          <h3 className="mt-3 font-display text-lg font-semibold text-ink-900">{q.q}</h3>
          <div className="mt-2 flex gap-2">
            <Button size="sm" variant="ghost" onClick={() => speak(q.q)}><Volume2 size={15} /> Read aloud</Button>
          </div>
          <div className="mt-4">
            <SpeechBox d={d} voice={voice} />
          </div>
          <Note msg={msg} />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button disabled={busy || !d.text.trim()} onClick={() => submit(false)}><Send size={15} /> Submit answer</Button>
            <Button variant="secondary" disabled={busy} onClick={() => submit(true)}><SkipForward size={15} /> Skip</Button>
            <Button variant="ghost" disabled={busy} onClick={finish}><Flag size={15} /> End interview</Button>
          </div>
        </Card>
        {last && <AnswerCard a={last} i={last.index} />}
      </div>
      <div className="space-y-3">
        <Card className="p-4 text-sm text-slate-600 space-y-2">
          <div className="font-medium text-ink-900">Tips</div>
          <p>Answer in 45 to 90 seconds. State the main point first, give one example, then sum up.</p>
          <p>Pause instead of saying “um” or “like”.</p>
        </Card>
        {voice && <Card className="p-4"><SelfView /></Card>}
      </div>
    </div>
  );
}

function MockTab() {
  const list = useLoad(() => api.mockInterviews(), []);
  const packs = useLoad(() => api.packs().catch(() => []), []);
  const [sp] = useSearchParams();
  const [form, setForm] = useState({ kind: "technical", role: "", pack_id: sp.get("pack") || "", mode: speechSupported ? "voice" : "text" });
  const [iv, setIv] = useState(null);
  const { busy, msg, run } = useAction();

  async function start() {
    const body = { ...form, role: form.role.trim() || null, pack_id: form.pack_id || null };
    const r = await run(() => api.startInterview(body));
    if (r) setIv(r);
  }
  async function open(id) {
    const r = await run(() => api.mockInterview(id));
    if (r) setIv(r);
  }

  if (iv && iv.status === "in_progress") return <ActiveInterview iv={iv} setIv={setIv} reloadList={() => list.reload(true)} />;
  if (iv && iv.status === "done") return <Report iv={iv} onAgain={() => setIv(null)} />;

  const items = list.data?.items || [];
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
      <Card className="p-5">
        <h3 className="font-display font-semibold text-ink-900">Start a mock interview</h3>
        <p className="mt-1 text-sm text-slate-500">Five questions. Each answer is scored on content, clarity, confidence, pace and filler words.</p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <Field label="Interview type">
            <Select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} className="w-full">
              <option value="technical">Technical</option>
              <option value="hr">HR</option>
              <option value="managerial">Managerial</option>
            </Select>
          </Field>
          <Field label="Answer by">
            <Select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })} className="w-full">
              <option value="voice">Voice</option>
              <option value="text">Typing</option>
            </Select>
          </Field>
          <Field label="Role (optional)">
            <Input value={form.role} maxLength={128} placeholder="e.g. Software engineer" onChange={(e) => setForm({ ...form, role: e.target.value })} />
          </Field>
          <Field label="Company (optional)">
            <Select value={form.pack_id} onChange={(e) => setForm({ ...form, pack_id: e.target.value })} className="w-full">
              <option value="">Any company</option>
              {(packs.data || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </Field>
        </div>
        {form.mode === "voice" && !speechSupported && (
          <p className="mt-2 text-xs text-amber-700">This browser has no voice input. Use Chrome or Edge, or answer by typing.</p>
        )}
        <Note msg={msg} />
        <Button className="mt-4" disabled={busy} onClick={start}><Play size={15} /> Start interview</Button>
        <p className="mt-3 text-xs text-slate-500">Your voice is turned into text in the browser. Only the text is saved.</p>
      </Card>
      <Card className="p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-display font-semibold text-ink-900">Your interviews</h3>
          {list.data?.average != null && <Badge tone={scoreTone(list.data.average)}>Recent avg {Math.round(list.data.average)}</Badge>}
        </div>
        {list.loading ? <Loading /> : items.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">None yet.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {items.map((x) => (
              <li key={x.id}>
                <button type="button" onClick={() => open(x.id)} className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-100 px-3 py-2 text-left text-sm hover:bg-slate-50 dark:border-white/5 dark:hover:bg-white/5">
                  <span className="min-w-0">
                    <span className="block font-medium text-ink-900">{x.kind_label}{x.role ? ` · ${x.role}` : ""}</span>
                    <span className="block text-xs text-slate-500">{fmtDate(x.started_at)}</span>
                  </span>
                  {x.status === "done" ? <Badge tone={scoreTone(x.overall)}>{Math.round(x.overall)}</Badge> : <Badge tone="amber">Resume</Badge>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ communication lab
const EX_ORDER = ["intro", "read", "jam"];

function CommTab() {
  const ex = useLoad(() => api.commExercises(), []);
  const hist = useLoad(() => api.commAttempts(), []);
  const [kind, setKind] = useState("intro");
  const [pid, setPid] = useState("");
  const [result, setResult] = useState(null);
  const d = useDictation();
  const { busy, msg, run } = useAction();

  const e = ex.data?.[kind];
  const prompts = e?.prompts || [];
  const prompt = prompts.find((p) => p.id === pid) || prompts[0];

  function pick(k) { setKind(k); setPid(""); setResult(null); d.reset(); }
  function shuffle() {
    if (prompts.length < 2) return;
    const others = prompts.filter((p) => p.id !== prompt?.id);
    setPid(others[Math.floor(Math.random() * others.length)].id);
    setResult(null); d.reset();
  }
  async function submit() {
    d.stop();
    const r = await run(() => api.commAttempt({ exercise: kind, prompt_id: prompt?.id || null, transcript: d.text.trim(), duration_sec: d.seconds }));
    if (r) { setResult(r); hist.reload(true); }
  }

  if (ex.loading) return <Loading />;
  if (ex.err) return <ErrorBox err={ex.err} />;
  const h = hist.data;
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_300px]">
      <div className="space-y-4 min-w-0">
        <div className="grid gap-2 sm:grid-cols-3">
          {EX_ORDER.map((k) => (
            <button key={k} type="button" onClick={() => pick(k)}
              className={`rounded-xl border px-4 py-3 text-left transition ${kind === k ? "border-brand-400 bg-brand-500/5" : "border-slate-200 hover:bg-slate-50 dark:border-white/10 dark:hover:bg-white/5"}`}>
              <div className="font-medium text-ink-900">{ex.data[k].title}</div>
              <div className="text-xs text-slate-500">{h?.summary?.[k] ? `Best ${Math.round(h.summary[k].best)}` : "Not tried yet"}</div>
            </button>
          ))}
        </div>
        <Card className="p-5">
          <p className="text-sm text-slate-600">{e.about}{e.seconds ? ` Aim for ${e.seconds[0]}${e.seconds[1] !== e.seconds[0] ? `–${e.seconds[1]}` : ""} seconds.` : ""}</p>
          {kind === "intro" && (
            <div className="mt-3 flex flex-wrap gap-1.5">{(e.checklist || []).map((c) => <Badge key={c.key || c.label || c} tone="slate">{c.label || c}</Badge>)}</div>
          )}
          {prompt && (
            <div className="mt-3 rounded-xl bg-slate-50 p-4 dark:bg-white/5">
              <div className="flex items-start justify-between gap-2">
                <p className={kind === "read" ? "text-[15px] leading-relaxed text-ink-900" : "font-display font-semibold text-ink-900"}>{prompt.text}</p>
                <Button size="sm" variant="ghost" aria-label="Another prompt" onClick={shuffle}><Shuffle size={15} /></Button>
              </div>
            </div>
          )}
          <div className="mt-4"><SpeechBox d={d} voice rows={5} placeholder={kind === "read" ? "Read the passage aloud. Your words appear here." : undefined} /></div>
          <Note msg={msg} />
          <div className="mt-3 flex gap-2">
            <Button disabled={busy || !d.text.trim()} onClick={submit}><Send size={15} /> Get my score</Button>
            <Button variant="ghost" onClick={() => { d.reset(); setResult(null); }}><RotateCcw size={15} /> Reset</Button>
          </div>
        </Card>
        {result && (
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-6">
              <Score value={result.overall} />
              <div className="min-w-0 flex-1"><Dims scores={result.scores} /></div>
            </div>
            <Fillers fillers={result.metrics?.fillers} />
            <ul className="mt-3 list-disc pl-5 text-sm text-ink-800 space-y-1">{(result.feedback || []).map((f, i) => <li key={i}>{f}</li>)}</ul>
          </Card>
        )}
      </div>
      <Card className="p-5 h-fit">
        <div className="flex items-center justify-between">
          <h3 className="font-display font-semibold text-ink-900">Progress</h3>
          {h?.score != null && <Badge tone={scoreTone(h.score)}>{Math.round(h.score)}</Badge>}
        </div>
        {!h || !h.attempts.length ? <p className="mt-3 text-sm text-slate-500">Your attempts will show here.</p> : (
          <>
            <div className="mt-3 space-y-2 text-sm">
              {EX_ORDER.filter((k) => h.summary[k]).map((k) => {
                const s = h.summary[k];
                return (
                  <div key={k} className="flex items-center justify-between gap-2">
                    <span className="text-ink-900">{ex.data[k].title}</span>
                    <span className="text-xs text-slate-500">{s.attempts} tries · best {Math.round(s.best)}{s.trend ? ` · ${s.trend > 0 ? "+" : ""}${s.trend}` : ""}</span>
                  </div>
                );
              })}
            </div>
            <ul className="mt-4 space-y-1.5 border-t border-slate-100 pt-3 text-xs dark:border-white/5">
              {h.attempts.slice(0, 8).map((a) => (
                <li key={a.id} className="flex justify-between gap-2"><span className="text-slate-600">{ex.data[a.exercise]?.title} · {fmtDate(a.at)}</span><span className="tabular-nums font-semibold text-ink-900">{Math.round(a.overall)}</span></li>
              ))}
            </ul>
          </>
        )}
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ group discussion
const PHASE_TONE = { upcoming: "brand", live: "rose", ended: "amber", done: "teal", cancelled: "slate" };
const PHASE_LABEL = { upcoming: "Upcoming", live: "Live now", ended: "Awaiting scores", done: "Scored", cancelled: "Cancelled" };

function GdLive({ g, reload }) {
  const d = useDictation();
  const { busy, msg, run } = useAction();
  async function send() {
    d.stop();
    await run(() => api.gdTranscript(g.id, { transcript: d.text.trim(), speaking_sec: d.seconds }), { ok: "Sent. You can keep speaking and send again; the latest copy is kept." });
    reload();
  }
  return (
    <div className="mt-3 rounded-xl border border-rose-200 bg-rose-500/5 p-3 dark:border-rose-500/20">
      <p className="mb-2 text-xs text-slate-600">Turn the mic on only while you speak, so the AI scores your points. Send before the GD ends (or within 30 minutes after).</p>
      <SpeechBox d={d} voice rows={4} placeholder="Your points appear here as you speak." />
      <Note msg={msg} />
      <Button size="sm" className="mt-2" disabled={busy || !d.text.trim()} onClick={send}><Send size={14} /> Send my points</Button>
    </div>
  );
}

function GdTab() {
  const list = useLoad(() => api.gds(), [], { poll: 30000 });
  const { busy, msg, run } = useAction();
  if (list.loading) return <Loading />;
  if (list.err) return <ErrorBox err={list.err} />;
  const items = list.data || [];
  if (!items.length) return <EmptyState title="No group discussions scheduled" hint="Your placement cell schedules GD rooms. They will appear here." />;
  return (
    <div className="space-y-3">
      <Note msg={msg} />
      {items.map((g) => {
        const me = g.me;
        return (
          <Card key={g.id} className="p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={PHASE_TONE[g.phase]}>{PHASE_LABEL[g.phase]}</Badge>
                  <span className="text-xs text-slate-500">{fmtDate(g.starts_at)} · {g.minutes} min</span>
                </div>
                <h3 className="mt-2 font-display font-semibold text-ink-900">{g.topic}</h3>
                {g.brief && <p className="mt-1 text-sm text-slate-600">{g.brief}</p>}
                <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1"><Users size={13} /> {g.joined}/{g.capacity}</span>
                  {g.venue && <span className="inline-flex items-center gap-1"><MapPin size={13} /> {g.venue}</span>}
                  {g.participants?.length > 0 && <span className="truncate">{g.participants.map((p) => p.name).join(", ")}</span>}
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {g.meet_link && <Button size="sm" as="a" href={g.meet_link} target="_blank" rel="noreferrer"><ExternalLink size={14} /> Open room</Button>}
                {g.phase === "upcoming" && !me && (
                  <Button size="sm" disabled={busy || g.joined >= g.capacity} onClick={() => run(() => api.joinGd(g.id)).then(() => list.reload(true))}>
                    {g.joined >= g.capacity ? "Full" : "Join"}
                  </Button>
                )}
                {g.phase === "upcoming" && me && (
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => run(() => api.leaveGd(g.id)).then(() => list.reload(true))}>Leave</Button>
                )}
              </div>
            </div>
            {me && (g.phase === "live" || g.phase === "ended") && <GdLive g={g} reload={() => list.reload(true)} />}
            {me && g.phase === "done" && (
              <div className="mt-4 border-t border-slate-100 pt-4 dark:border-white/5">
                {me.attended === false ? <p className="text-sm text-slate-500">Marked absent.</p> : (
                  <div className="flex flex-wrap items-start gap-6">
                    <Score value={me.total} label="Your GD score" />
                    <div className="min-w-0 flex-1 space-y-3">
                      <Dims scores={Object.fromEntries(Object.entries(me.ai_scores || {}).filter(([k]) => k !== "overall"))} />
                      {me.ai_feedback && <p className="text-sm text-ink-800">{me.ai_feedback}</p>}
                      {me.mod_feedback && <p className="text-sm text-ink-800"><span className="font-medium">Moderator:</span> {me.mod_feedback}</p>}
                    </div>
                  </div>
                )}
              </div>
            )}
          </Card>
        );
      })}
    </div>
  );
}

const TABS = [["mock", "Mock interview"], ["comm", "Communication lab"], ["gd", "Group discussion"]];

export default function InterviewPrep() {
  const [sp, setSp] = useSearchParams();
  const tab = TABS.some(([k]) => k === sp.get("tab")) ? sp.get("tab") : "mock";
  return (
    <div>
      <PageHeader eyebrow="Placement" title="Interview Prep" subtitle="Practise interviews, spoken English and group discussions, with instant feedback." />
      <Tabs tabs={TABS} value={tab} onChange={(k) => setSp((prev) => { const n = new URLSearchParams(prev); n.set("tab", k); return n; }, { replace: true })} />
      {tab === "mock" && <MockTab />}
      {tab === "comm" && <Section title="Communication lab"><CommTab /></Section>}
      {tab === "gd" && <Section title="Group discussions"><GdTab /></Section>}
    </div>
  );
}
