// Project idea bank: industry, government and social problem statements,
// AI (or template) refinement into a semester plan, and "use this idea" which
// pre-fills the team's project proposal in the event workspace.
import { useState } from "react";
import { Lightbulb, Plus, Sparkles, Trash2 } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Badge, Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { ErrorBox, IDEA_DRAFT_KEY, Note, Section, Select, SmallBtn, TextArea, useAction, useLoad } from "./kit.jsx";
const SOURCE = { industry: "Industry", government: "Government", social: "Social", lare: "LARE" };
const DIFF_TONE = { easy: "teal", medium: "amber", hard: "rose" };

export default function IdeaBank() {
  const [flt, setFlt] = useState({ q: "", domain: "", difficulty: "", source: "" });
  const qs = new URLSearchParams(Object.entries(flt).filter(([, v]) => v)).toString();
  const list = useLoad(() => wem.get(`/ideas${qs ? `?${qs}` : ""}`), [qs]);
  const [plan, setPlan] = useState(null);
  const [adding, setAdding] = useState(false);
  const [own, setOwn] = useState("");
  const [interests, setInterests] = useState("");
  const a = useAction();
  const set = (k) => (e) => setFlt({ ...flt, [k]: e.target.value });

  const refine = async (idea) => {
    const r = await a.run(() => wem.post("/ideas/refine", idea ? { idea_id: idea.id, interests: interests || null } : { text: own, interests: interests || null }));
    if (r) setPlan(r);
  };
  const adopt = async (idea) => {
    const r = await a.run(() => wem.post(`/ideas/${idea.id}/adopt`));
    if (r) {
      sessionStorage.setItem(IDEA_DRAFT_KEY, JSON.stringify(r));
      a.setMsg({ ok: true, text: "Saved. Open your event's Project & workspace tab: the proposal form is pre-filled with this idea." });
    }
  };

  return (
    <div>
      <PageHeader title="Project idea bank" subtitle="Real problems from industry, government and society, ready to shape into a final-year project." />
      <Card className="p-4 grid gap-3 md:grid-cols-4">
        <Input value={flt.q} onChange={set("q")} placeholder="Search ideas" aria-label="Search" />
        <Select value={flt.domain} onChange={set("domain")} aria-label="Domain">
          <option value="">All domains</option>
          {(list.data?.domains || []).map((d) => <option key={d} value={d}>{d}</option>)}
        </Select>
        <Select value={flt.difficulty} onChange={set("difficulty")} aria-label="Difficulty">
          <option value="">Any difficulty</option>
          {["easy", "medium", "hard"].map((d) => <option key={d} value={d}>{d}</option>)}
        </Select>
        <Select value={flt.source} onChange={set("source")} aria-label="Source">
          <option value="">Any source</option>
          {Object.entries(SOURCE).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </Select>
      </Card>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_380px]">
        <div className="space-y-3">
          <Note msg={a.msg} />
          {list.loading ? <Loading /> : list.err ? <ErrorBox err={list.err} /> : list.data.ideas.length === 0 ? (
            <Card className="p-6 text-slate-600">No ideas match.</Card>
          ) : list.data.ideas.map((x) => (
            <Card key={x.id} className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="font-semibold text-ink-900">{x.title}</h3>
                <div className="flex gap-1">
                  <Badge tone={DIFF_TONE[x.difficulty]}>{x.difficulty}</Badge>
                  <Badge tone="slate">{x.domain}</Badge>
                </div>
              </div>
              <p className="mt-2 text-sm text-slate-700">{x.problem}</p>
              <p className="mt-2 text-xs text-slate-500">{SOURCE[x.source] || x.source}{x.source_name ? ` · ${x.source_name}` : ""}{x.adopted ? ` · used by ${x.adopted} team${x.adopted === 1 ? "" : "s"}` : ""}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <SmallBtn disabled={a.busy} onClick={() => refine(x)}><Sparkles size={14} /> Plan this project</SmallBtn>
                <SmallBtn variant="primary" disabled={a.busy} onClick={() => adopt(x)}><Lightbulb size={14} /> Use this idea</SmallBtn>
                {x.can_edit && (
                  <SmallBtn disabled={a.busy} onClick={() => { if (window.confirm("Remove this idea?")) a.run(() => wem.del(`/ideas/${x.id}`), { onDone: () => list.reload(true) }); }}>
                    <Trash2 size={14} />
                  </SmallBtn>
                )}
              </div>
            </Card>
          ))}
        </div>

        <div className="space-y-4">
          <Section title="Have your own idea?">
            <Card className="p-4 space-y-3">
              <TextArea rows={4} value={own} onChange={(e) => setOwn(e.target.value)} placeholder="Describe the problem in a sentence or two" maxLength={3000} />
              <Input value={interests} onChange={(e) => setInterests(e.target.value)} placeholder="Team interests (optional): web, ML, IoT…" maxLength={300} />
              <Button disabled={a.busy || own.trim().length < 20} onClick={() => refine(null)}><Sparkles size={14} /> Turn into a plan</Button>
            </Card>
          </Section>
          {plan && <PlanCard p={plan} />}
          {list.data?.can_create && (
            adding ? <NewIdea onDone={() => { setAdding(false); list.reload(true); }} domains={list.data.domains} />
              : <Button variant="secondary" onClick={() => setAdding(true)}><Plus size={14} /> Add a problem statement</Button>
          )}
        </div>
      </div>
    </div>
  );
}

function PlanCard({ p }) {
  const L = ({ items }) => <ul className="list-disc pl-5 space-y-0.5">{(items || []).map((x, i) => <li key={i}>{x}</li>)}</ul>;
  return (
    <Card className="p-4 space-y-2 text-sm text-slate-700">
      <div className="flex items-center justify-between gap-2">
        <b className="text-ink-900">{p.title}</b>
        <Badge tone={p.by_ai ? "brand" : "slate"}>{p.by_ai ? "AI plan" : "Template plan"}</Badge>
      </div>
      <p><b>Scope:</b> {p.scope}</p>
      <p><b>Users:</b> {p.users}</p>
      <div><b>Features</b><L items={p.features} /></div>
      <div><b>Stack</b><L items={p.stack} /></div>
      <div><b>Week by week</b><L items={p.mvp} /></div>
      <div><b>Risks</b><L items={p.risks} /></div>
      {p.data && <p><b>Data:</b> {p.data}</p>}
    </Card>
  );
}

function NewIdea({ onDone, domains }) {
  const [f, setF] = useState({ title: "", problem: "", domain: domains[0] || "", difficulty: "medium", source: "industry", source_name: "", tags: "", all_colleges: false });
  const a = useAction();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const save = () => a.run(() => wem.post("/ideas", {
    ...f, source_name: f.source_name || null, tags: f.tags.split(",").map((x) => x.trim()).filter(Boolean),
  }), { onDone });
  return (
    <Card className="p-4 space-y-3">
      <Field label="Title"><Input value={f.title} onChange={set("title")} /></Field>
      <Field label="Problem statement"><TextArea rows={4} value={f.problem} onChange={set("problem")} /></Field>
      <div className="grid grid-cols-2 gap-2">
        <Field label="Domain">
          <Select value={f.domain} onChange={set("domain")}>{domains.map((d) => <option key={d} value={d}>{d}</option>)}</Select>
        </Field>
        <Field label="Difficulty">
          <Select value={f.difficulty} onChange={set("difficulty")}>{["easy", "medium", "hard"].map((d) => <option key={d} value={d}>{d}</option>)}</Select>
        </Field>
        <Field label="Source">
          <Select value={f.source} onChange={set("source")}>{Object.entries(SOURCE).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
        </Field>
        <Field label="From (company or body)"><Input value={f.source_name} onChange={set("source_name")} /></Field>
      </div>
      <Field label="Tags, separated by commas"><Input value={f.tags} onChange={set("tags")} /></Field>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.all_colleges} onChange={set("all_colleges")} /> Visible to all colleges (platform admins only)</label>
      <div className="flex gap-2">
        <Button disabled={a.busy || f.title.length < 4 || f.problem.length < 20} onClick={save}>Add idea</Button>
        <Button variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
      <Note msg={a.msg} />
    </Card>
  );
}
