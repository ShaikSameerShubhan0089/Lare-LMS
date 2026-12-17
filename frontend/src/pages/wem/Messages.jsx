// Event messaging (FR-MSG): channels, team chat, direct messages, threads, pins,
// attachments, @mentions, search, alerts and browser notifications. New messages
// arrive by polling every few seconds.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Bell, EyeOff, Hash, Languages, Lock, Megaphone, MessageCircle, Paperclip, Pin, Search, Send, User, X,
} from "lucide-react";
import { wem } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { Badge, Button, Card, Input } from "../../components/ui/primitives.jsx";
import { Loading, PageHeader } from "../../components/ui/states.jsx";
import { Note, Select, fmtDate, useAction, useLoad } from "./kit.jsx";
import { uploadFile } from "./Workspace.jsx";

const ICON = { announcements: Megaphone, general: Hash, team: Lock, direct: User };
const POLL_MS = 5000;

export default function Messages() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const events = useLoad(() => wem.get("/events"));
  const eventId = params.get("event") || events.data?.[0]?.id || "";
  const chans = useLoad(() => (eventId ? wem.get(`/me/channels?event_id=${eventId}`) : Promise.resolve([])), [eventId], { poll: 10000 });
  const channelId = params.get("c") || chans.data?.[0]?.id;
  const [q, setQ] = useState("");
  const [found, setFound] = useState(null);
  const [te, setTe] = useState(() => localStorage.getItem("wem_te") === "1");
  const ev = events.data?.find((e) => e.id === eventId);
  const moderator = (ev?.my_roles || []).some((r) => r === "admin" || r === "event_coordinator");
  useBrowserNotifications();

  const go = (patch) => setParams({ event: eventId, ...(channelId ? { c: channelId } : {}), ...patch });
  const search = async (e) => {
    e.preventDefault();
    if (q.trim().length < 2) return setFound(null);
    setFound(await wem.get(`/messages/search?q=${encodeURIComponent(q)}&event_id=${eventId}`).catch(() => []));
  };

  return (
    <div>
      <PageHeader
        title="Messages"
        right={
          <div className="flex items-center gap-2">
            <button type="button" title="Show Telugu text" onClick={() => { localStorage.setItem("wem_te", te ? "0" : "1"); setTe(!te); }} className={`inline-flex items-center gap-1 text-sm px-2 py-1 rounded ${te ? "bg-brand-500/10 text-brand-600" : "text-slate-500"}`}><Languages size={16} /> తెలుగు</button>
            <Alerts />
            {events.data?.length > 1 && (
              <Select aria-label="Event" value={eventId} onChange={(e) => setParams({ event: e.target.value })} className="h-9">
                {events.data.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
              </Select>
            )}
          </div>
        }
      />
      <div className="grid gap-4 md:grid-cols-[260px_1fr] h-[calc(100vh-190px)] min-h-[420px]">
        <Card className="p-3 overflow-y-auto">
          <form onSubmit={search} className="relative mb-3">
            <Search size={14} className="absolute left-2.5 top-3 text-slate-500" />
            <Input className="h-9 pl-8" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search messages" />
          </form>
          {chans.loading ? <Loading /> : (chans.data || []).map((c) => {
            const Icon = ICON[c.type] || Hash;
            return (
              <button key={c.id} type="button" onClick={() => { setFound(null); go({ c: c.id }); }} className={`w-full flex items-center gap-2 px-2 py-1.5 rounded text-sm text-left ${c.id === channelId ? "bg-brand-500/10 text-brand-700 font-semibold" : "hover:bg-slate-50"}`}>
                <Icon size={14} className="shrink-0" />
                <span className={`truncate flex-1 ${c.unread ? "font-semibold text-ink-900" : ""}`}>{c.title}</span>
                {c.mentions > 0 && <Badge tone="rose">@{c.mentions}</Badge>}
                {c.unread > 0 && !c.mentions && <Badge tone="brand">{c.unread}</Badge>}
              </button>
            );
          })}
          {eventId && <NewDm eventId={eventId} channels={chans.data || []} onOpen={(id) => { chans.reload(); go({ c: id }); }} />}
        </Card>
        <Card className="flex flex-col overflow-hidden">
          {found ? (
            <div className="p-4 overflow-y-auto">
              <div className="flex justify-between mb-3"><h2 className="font-semibold">Results for “{q}”</h2><button type="button" onClick={() => setFound(null)}><X size={16} /></button></div>
              {!found.length && <p className="text-slate-500 text-sm">Nothing found.</p>}
              {found.map((m) => (
                <button key={m.id} type="button" className="block w-full text-left py-2 border-t border-slate-100" onClick={() => { setFound(null); go({ c: m.channel_id }); }}>
                  <p className="text-xs text-slate-500">{m.channel_title} · {m.sender_name} · {fmtDate(m.created_at)}</p>
                  <p className="text-sm">{m.body}</p>
                </button>
              ))}
            </div>
          ) : channelId ? (
            <Channel key={channelId} id={channelId} me={user?.id} te={te} moderator={moderator} onRead={chans.reload} eventId={eventId} />
          ) : (
            <div className="p-6 text-slate-500">No channels yet. Channels appear when you join an event.</div>
          )}
        </Card>
      </div>
    </div>
  );
}

function Channel({ id, me, te, moderator, onRead, eventId, parent = null, onClose }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  const [thread, setThread] = useState(null);
  const bottom = useRef(null);
  const base = `/channels/${id}/messages${parent ? `?parent=${parent.id}` : ""}`;

  const load = useCallback(async () => {
    try {
      const r = await wem.get(base);
      setData((old) => ({ ...r, messages: r.messages.slice().reverse(), older: old?.older || [] }));
      setErr(null);
    } catch (e) { setErr(e); }
  }, [base]);

  useEffect(() => {
    load().then(() => {
      if (!parent) wem.post(`/channels/${id}/read`).then(onRead).catch(() => {});
    });
    const t = setInterval(() => { if (!document.hidden) load(); }, POLL_MS);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, parent?.id]);

  const count = data?.messages?.length || 0;
  useEffect(() => { bottom.current?.scrollIntoView({ block: "end" }); }, [count]);

  const loadOlder = async () => {
    const first = (data.older[0] || data.messages[0]);
    if (!first) return;
    const r = await wem.get(`${base}${parent ? "&" : "?"}before=${encodeURIComponent(first.created_at)}`);
    setData((d) => ({ ...d, older: [...r.messages.slice().reverse(), ...d.older], has_more: r.has_more }));
  };

  if (err) return <div className="p-4"><Note msg={{ ok: false, text: err.message }} /></div>;
  if (!data) return <Loading />;
  const all = [...data.older, ...data.messages];
  return (
    <div className="flex h-full">
      <div className="flex flex-col flex-1 min-w-0">
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="font-semibold">{parent ? "Thread" : data.channel.title}</h2>
            {!parent && <p className="text-xs text-slate-500">{data.channel.members} members{data.channel.can_post ? "" : " · read only"}</p>}
          </div>
          {onClose && <button type="button" onClick={onClose}><X size={16} /></button>}
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
          {parent && <MessageRow m={parent} te={te} />}
          {data.has_more && <button type="button" className="text-sm text-brand-600" onClick={loadOlder}>Load older</button>}
          {all.map((m) => (
            <MessageRow key={m.id} m={m} te={te} mine={m.sender_user_id === me} moderator={moderator} onThread={parent ? null : () => setThread(m)} reload={load} />
          ))}
          <div ref={bottom} />
        </div>
        {data.channel.can_post || parent ? <Composer channelId={id} parentId={parent?.id} eventId={eventId} staff={moderator} onSent={load} /> : (
          <p className="px-4 py-3 text-sm text-slate-500 border-t border-slate-100">Only staff post here.</p>
        )}
      </div>
      {thread && (
        <div className="w-80 border-l border-slate-100 hidden lg:flex">
          <Channel id={id} me={me} te={te} moderator={moderator} parent={thread} onClose={() => setThread(null)} eventId={eventId} onRead={() => {}} />
        </div>
      )}
    </div>
  );
}

function MessageRow({ m, te, mine, moderator, onThread, reload }) {
  const { run, msg } = useAction();
  const body = te && m.body_te ? m.body_te : m.body;
  return (
    <div className={`group ${m.hidden ? "opacity-60" : ""}`}>
      <div className="flex items-baseline gap-2">
        <span className={`font-semibold text-sm ${m.is_system ? "text-amber-700" : mine ? "text-brand-700" : ""}`}>{m.sender_name}</span>
        <span className="text-xs text-slate-500">{fmtDate(m.created_at)}</span>
        {m.pinned && <Pin size={12} className="text-amber-500" />}
        {m.read_count != null && <span className="text-xs text-slate-500">read by {m.read_count}</span>}
        <span className="ml-auto hidden group-hover:flex gap-2 text-slate-500">
          {onThread && <button type="button" title="Reply in thread" onClick={onThread}><MessageCircle size={14} /></button>}
          {moderator && <button type="button" title={m.pinned ? "Unpin" : "Pin"} onClick={() => run(() => wem.post(`/messages/${m.id}/pin`, { on: !m.pinned }), { onDone: reload })}><Pin size={14} /></button>}
          {moderator && !m.hidden && <button type="button" title="Hide" onClick={() => { const reason = window.prompt("Why hide this message?"); if (reason) run(() => wem.post(`/messages/${m.id}/hide`, { reason }), { onDone: reload }); }}><EyeOff size={14} /></button>}
        </span>
      </div>
      {m.hidden && !m.body ? <p className="text-sm italic text-slate-500">Message hidden by a moderator.</p> : (
        <>
          <p className="text-sm whitespace-pre-line break-words">{body}</p>
          {m.hidden && <p className="text-xs text-rose-600">Hidden: {m.hide_reason}</p>}
        </>
      )}
      {m.attachments?.map((a) => (
        <button key={a.file_id} type="button" className="text-xs text-brand-600 inline-flex items-center gap-1 mr-3" onClick={() => run(async () => { const r = await wem.get(`/messages/${m.id}/attachments/${a.file_id}`); window.open(r.url, "_blank", "noopener"); return r; })}>
          <Paperclip size={12} /> {a.name}
        </button>
      ))}
      {onThread && m.reply_count > 0 && <button type="button" className="text-xs text-brand-600 block" onClick={onThread}>{m.reply_count} repl{m.reply_count === 1 ? "y" : "ies"}</button>}
      <Note msg={msg} />
    </div>
  );
}

function Composer({ channelId, parentId, eventId, staff, onSent }) {
  const [body, setBody] = useState("");
  const [bodyTe, setBodyTe] = useState("");
  const [showTe, setShowTe] = useState(false);
  const [files, setFiles] = useState([]);
  const { busy, msg, run } = useAction();
  const templates = useLoad(() => (staff ? wem.get(`/events/${eventId}/templates`) : Promise.resolve([])), [eventId, staff]);
  const send = (e) => {
    e?.preventDefault();
    if (!body.trim()) return;
    const mentions = [...new Set((body.match(/@(all|team)\b/g) || []))];
    run(() => wem.post(`/channels/${channelId}/messages`, {
      body, body_te: bodyTe || null, parent_message_id: parentId || null, attachments: files, mentions,
    }), { onDone: () => { setBody(""); setBodyTe(""); setFiles([]); onSent(); } });
  };
  const attach = (file) => run(async () => {
    if (file.size > 10 * 1024 * 1024) throw new Error("Files must be 10 MB or smaller");
    const file_id = await uploadFile(file);
    setFiles((f) => [...f, { file_id, name: file.name, size: file.size, mime: file.type || "application/octet-stream" }]);
    return file_id;
  });
  return (
    <form onSubmit={send} className="border-t border-slate-100 p-3">
      {files.length > 0 && <div className="flex flex-wrap gap-2 mb-2 text-xs">{files.map((f) => <span key={f.file_id} className="bg-slate-100 rounded px-2 py-1">{f.name} <button type="button" onClick={() => setFiles(files.filter((x) => x !== f))}>×</button></span>)}</div>}
      <textarea
        value={body}
        onChange={(e) => setBody(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
        rows={2}
        placeholder="Write a message (Enter to send, Shift+Enter for a new line). Use @team or @all to notify."
        className="w-full px-3 py-2 rounded-md border border-slate-200 text-sm resize-none"
      />
      {showTe && <textarea value={bodyTe} onChange={(e) => setBodyTe(e.target.value)} rows={2} placeholder="Telugu version (optional)" className="w-full mt-1 px-3 py-2 rounded-md border border-slate-200 text-sm resize-none" />}
      <div className="flex items-center gap-2 mt-1">
        <label className="cursor-pointer text-slate-500" title="Attach a file (10 MB max)"><Paperclip size={16} /><input type="file" className="hidden" onChange={(e) => e.target.files[0] && attach(e.target.files[0])} /></label>
        <button type="button" className="text-slate-500" title="Add Telugu text" onClick={() => setShowTe(!showTe)}><Languages size={16} /></button>
        {templates.data?.length > 0 && (
          <select className="text-sm border border-slate-200 rounded px-1 py-0.5" value="" onChange={(e) => { const t = templates.data.find((x) => x.id === e.target.value); if (t) setBody(t.body); }}>
            <option value="">Templates…</option>
            {templates.data.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        )}
        <Button size="sm" className="ml-auto" disabled={busy || !body.trim()}><Send size={14} /> Send</Button>
      </div>
      <Note msg={msg} />
    </form>
  );
}

function NewDm({ eventId, channels, onOpen }) {
  const general = channels.find((c) => c.type === "general") || channels.find((c) => c.type === "announcements");
  const [open, setOpen] = useState(false);
  const members = useLoad(() => (open && general ? wem.get(`/channels/${general.id}/members`) : Promise.resolve([])), [open, general?.id]);
  const [q, setQ] = useState("");
  const { msg, run } = useAction();
  const list = useMemo(() => (members.data || []).filter((m) => (m.name || "").toLowerCase().includes(q.toLowerCase())).slice(0, 30), [members.data, q]);
  return (
    <div className="mt-3 border-t border-slate-100 pt-3">
      <button type="button" className="text-sm text-brand-600" onClick={() => setOpen(!open)}>+ Direct message</button>
      {open && (
        <div className="mt-2">
          <Input className="h-8" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a person" />
          <ul className="max-h-48 overflow-y-auto text-sm mt-1">
            {list.map((m) => (
              <li key={m.user_id}><button type="button" className="w-full text-left px-1 py-1 hover:bg-slate-50" onClick={() => run(async () => { const r = await wem.post("/dm", { event_id: eventId, user_id: m.user_id }); setOpen(false); onOpen(r.id || r.channel_id); return r; })}>{m.name}</button></li>
            ))}
          </ul>
          <Note msg={msg} />
        </div>
      )}
    </div>
  );
}

function Alerts() {
  const a = useLoad(() => wem.get("/me/alerts"), [], { poll: 30000 });
  const [open, setOpen] = useState(false);
  const unread = a.data?.unread || 0;
  return (
    <div className="relative">
      <button type="button" aria-label="Alerts" className="relative p-1.5 text-slate-600" onClick={() => { setOpen(!open); if (!open && unread) wem.post("/me/alerts/read", {}).then(() => a.reload(true)); }}>
        <Bell size={18} />
        {unread > 0 && <span className="absolute -top-0.5 -right-0.5 bg-rose-500 text-white text-[10px] rounded-full px-1">{unread}</span>}
      </button>
      {open && (
        <Card className="absolute right-0 mt-2 w-80 max-h-96 overflow-y-auto p-2 z-20">
          {!a.data?.items?.length && <p className="text-sm text-slate-500 p-2">No alerts.</p>}
          {a.data?.items?.map((x) => (
            <a key={x.id} href={x.link || "#"} className="block p-2 rounded hover:bg-slate-50">
              <p className="text-sm font-semibold">{x.title}</p>
              {x.body && <p className="text-xs text-slate-500">{x.body}</p>}
              <p className="text-xs text-slate-500">{fmtDate(x.at)}</p>
            </a>
          ))}
        </Card>
      )}
    </div>
  );
}

// Shows a browser notification when unread messages or mentions go up while the
// tab is in the background (asks for permission once).
export function useBrowserNotifications() {
  const last = useRef(null);
  useEffect(() => {
    if (!("Notification" in window)) return undefined;
    if (Notification.permission === "default") Notification.requestPermission().catch(() => {});
    const t = setInterval(async () => {
      try {
        const u = await wem.get("/me/unread");
        const prev = last.current;
        last.current = u;
        if (prev && document.hidden && Notification.permission === "granted") {
          if (u.mentions > prev.mentions) new Notification("LARE: you were mentioned", { body: `${u.mentions} unread mention(s)` });
          else if (u.messages > prev.messages) new Notification("LARE: new messages", { body: `${u.messages} unread message(s)` });
          else if (u.alerts > prev.alerts) new Notification("LARE: new alert", { body: "Open LARE to see it" });
        }
      } catch { /* offline: try again next time */ }
    }, 20000);
    return () => clearInterval(t);
  }, []);
}
