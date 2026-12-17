// Director signatures printed on every certificate (super admin only, §9.2).
import { useState } from "react";
import { Trash2 } from "lucide-react";
import { wem } from "../../lib/api.js";
import { Button, Card, Field, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, readFile, useAction, useLoad } from "./kit.jsx";

export default function Signatures() {
  const list = useLoad(() => wem.get("/cert-assets"));
  const [f, setF] = useState({ name: "", title: "Director", file: null, sort_order: 0 });
  const { busy, msg, run } = useAction();
  const add = () => run(async () => {
    if (f.file.size > 1024 * 1024) throw new Error("Signature images must be 1 MB or smaller");
    return wem.post("/cert-assets", { name: f.name, title: f.title, sort_order: Number(f.sort_order) || 0, data_url: await readFile(f.file) });
  }, { onDone: () => { setF({ name: "", title: "Director", file: null, sort_order: 0 }); list.reload(); }, ok: "Added" });
  return (
    <div>
      <PageHeader title="Certificate signatures" subtitle="Up to three LARE directors sign every certificate. Use a PNG with a transparent background." />
      <Card className="p-5 mb-6 grid gap-3 md:grid-cols-4 items-end">
        <Field label="Name"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Title"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        <Field label="Order"><Input type="number" value={f.sort_order} onChange={(e) => setF({ ...f, sort_order: e.target.value })} /></Field>
        <Field label="Signature image"><input type="file" accept="image/png,image/jpeg" onChange={(e) => setF({ ...f, file: e.target.files[0] })} /></Field>
        <div className="md:col-span-4"><Button size="sm" disabled={busy || !f.name || !f.file} onClick={add}>Add signature</Button><Note msg={msg} /></div>
      </Card>
      {list.loading ? <Loading /> : (
        <div className="grid gap-4 md:grid-cols-3">
          {(list.data || []).map((a) => (
            <Card key={a.id} className="p-4">
              {a.data_url && <img src={a.data_url} alt={a.name} className="h-20 object-contain mb-2" />}
              <p className="font-semibold">{a.name}</p>
              <p className="text-sm text-slate-500">{a.title}</p>
              <button type="button" className="text-rose-600 text-sm mt-2 inline-flex items-center gap-1" onClick={() => window.confirm("Remove this signature?") && run(() => wem.del(`/cert-assets/${a.id}`), { onDone: list.reload })}><Trash2 size={12} /> Remove</button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
