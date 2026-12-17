"""Internal messaging, like Slack (FR-COM). No WhatsApp, no SMS.

Channels per event: #announcements (staff post, everyone reads), #general
(everyone posts), one private channel per team (members + mentor + Event
Coordinators) and direct messages. Live updates are by short polling — the app
server runs threaded WSGI workers, where long-lived WebSockets would pin a
worker per open tab.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients
from .core import (
    Ctx, audit, build_ctx, conflict, iso, need_reason, now, settings_of, student_name,
    team_members, user_label,
)
from .models import (
    Alert, Channel, ChannelMember, Enrollment, Event, EventRole, Message, MessageRead,
    MessageTemplate, Student, Team, UserPref,
)

POSTERS = ("admin", "event_coordinator", "trainer")   # may post in #announcements
MODERATORS = ("admin", "event_coordinator")


# ---------------------------------------------------------------- membership upkeep
def ensure_event_channels(s: Session, ev: Event) -> tuple[Channel, Channel]:
    ann = s.execute(select(Channel).where(Channel.event_id == ev.id,
                                          Channel.type == "announcements")).scalar_one_or_none()
    if not ann:
        ann = Channel(event_id=ev.id, type="announcements", name="announcements")
        s.add(ann)
    gen = s.execute(select(Channel).where(Channel.event_id == ev.id,
                                          Channel.type == "general")).scalar_one_or_none()
    if not gen:
        gen = Channel(event_id=ev.id, type="general", name="general")
        s.add(gen)
    s.flush()
    return ann, gen


def _member(s: Session, ch: Channel, user_id: str) -> ChannelMember | None:
    return s.execute(select(ChannelMember).where(ChannelMember.channel_id == ch.id,
                                                 ChannelMember.user_id == user_id)).scalar_one_or_none()


def add_member(s: Session, ch: Channel, user_id: str, name: str | None, can_post: bool) -> None:
    m = _member(s, ch, user_id)
    if m:
        m.can_post = m.can_post or can_post
        if name:
            m.display_name = name
        return
    s.add(ChannelMember(channel_id=ch.id, user_id=user_id, display_name=name, can_post=can_post))
    s.flush()


def remove_member(s: Session, ch: Channel, user_id: str) -> None:
    m = _member(s, ch, user_id)
    if m:
        s.delete(m)


def on_student_enrolled(s: Session, ev: Event, st: Student) -> None:
    if not st.user_id:
        return
    ann, gen = ensure_event_channels(s, ev)
    add_member(s, ann, st.user_id, student_name(st), can_post=False)
    add_member(s, gen, st.user_id, student_name(st), can_post=True)


def on_staff_role(s: Session, ev: Event, user_id: str, name: str | None, role: str) -> None:
    ann, gen = ensure_event_channels(s, ev)
    add_member(s, ann, user_id, name, can_post=role in POSTERS)
    add_member(s, gen, user_id, name, can_post=True)
    if role == "event_coordinator":
        for t in s.execute(select(Team).where(Team.event_id == ev.id, Team.deleted_at.is_(None))).scalars():
            sync_team_channel(s, ev, t)


def on_staff_removed(s: Session, ev: Event, user_id: str) -> None:
    left = {r for (r,) in s.execute(select(EventRole.role).where(
        EventRole.event_id == ev.id, EventRole.user_id == user_id))}
    if left:
        if not left.intersection(POSTERS):
            ann = ensure_event_channels(s, ev)[0]
            m = _member(s, ann, user_id)
            if m:
                m.can_post = False
        return
    for ch in s.execute(select(Channel).where(Channel.event_id == ev.id,
                                              Channel.type != "direct")).scalars():
        remove_member(s, ch, user_id)


def sync_team_channel(s: Session, ev: Event, team: Team) -> Channel:
    ch = s.execute(select(Channel).where(Channel.event_id == ev.id, Channel.team_id == team.id,
                                         Channel.type == "team")).scalar_one_or_none()
    if not ch:
        ch = Channel(event_id=ev.id, team_id=team.id, type="team", name=f"team-{team.code.lower()}")
        s.add(ch)
        s.flush()
    want: dict[str, str | None] = {}
    if team.status != "dissolved" and not team.deleted_at:
        for m in team_members(s, team.id):
            st = s.get(Student, m.student_id)
            if st and st.user_id:
                want[st.user_id] = student_name(st)
        if team.mentor_user_id:
            want[team.mentor_user_id] = user_label(s, ev.id, team.mentor_user_id)
        for r in s.execute(select(EventRole).where(EventRole.event_id == ev.id,
                                                   EventRole.role == "event_coordinator")).scalars():
            want[r.user_id] = r.display_name
    have = {m.user_id: m for m in s.execute(select(ChannelMember).where(
        ChannelMember.channel_id == ch.id)).scalars()}
    for uid, name in want.items():
        if uid not in have:
            s.add(ChannelMember(channel_id=ch.id, user_id=uid, display_name=name, can_post=True))
    for uid, m in have.items():
        if uid not in want:
            s.delete(m)
    s.flush()
    return ch


# ---------------------------------------------------------------- reading
def _channel_title(s: Session, ch: Channel, user_id: str) -> str:
    if ch.type == "direct":
        if ch.dm_key and ch.dm_key.startswith("event:"):
            ev = s.get(Event, ch.event_id)
            return ev.name if ev else "Event"
        other = s.execute(select(ChannelMember).where(ChannelMember.channel_id == ch.id,
                                                      ChannelMember.user_id != user_id)).scalars().first()
        return (other.display_name if other and other.display_name else "Direct message")
    if ch.type == "team" and ch.team_id:
        t = s.get(Team, ch.team_id)
        return f"{t.code}{' · ' + t.name if t and t.name else ''}" if t else ch.name
    return f"#{ch.name}"


def my_channels(s: Session, user_id: str, event_id: str | None = None) -> list[dict]:
    q = (select(Channel, ChannelMember).join(ChannelMember, ChannelMember.channel_id == Channel.id)
         .where(ChannelMember.user_id == user_id))
    if event_id:
        q = q.where(Channel.event_id == event_id)
    rows = s.execute(q).all()
    out = []
    for ch, m in rows:
        cond = [Message.channel_id == ch.id, Message.sender_user_id != user_id,
                Message.hidden_at.is_(None)]
        if m.last_read_at:
            cond.append(Message.created_at > m.last_read_at)
        unread = s.execute(select(func.count(Message.id)).where(*cond)).scalar_one()
        mentioned = 0
        if unread:
            mentioned = sum(1 for (mm,) in s.execute(select(Message.mentions).where(*cond))
                            if mm and (user_id in mm or "@all" in mm or "@team" in mm))
        last = s.execute(select(Message.created_at).where(Message.channel_id == ch.id)
                         .order_by(Message.created_at.desc()).limit(1)).scalar_one_or_none()
        out.append({"id": ch.id, "event_id": ch.event_id, "team_id": ch.team_id, "type": ch.type,
                    "name": ch.name, "title": _channel_title(s, ch, user_id),
                    "can_post": m.can_post, "unread": unread, "mentions": mentioned,
                    "last_message_at": iso(last)})
    order = {"announcements": 0, "general": 1, "team": 2, "direct": 3}
    out.sort(key=lambda c: (order.get(c["type"], 9), -(0 if not c["last_message_at"] else 1), c["title"]))
    return out


def _channel_for(s: Session, channel_id: str, user_id: str, platform_roles: list[str]) -> tuple[Channel, ChannelMember | None, Ctx]:
    ch = s.get(Channel, channel_id)
    if not ch:
        raise NotFound("Channel not found", code="CHANNEL_NOT_FOUND")
    c = build_ctx(s, ch.event_id, user_id, platform_roles, advance=False)
    m = _member(s, ch, user_id)
    if m is None:
        # Moderators may open any non-DM channel of their event (to act on reports).
        if not (c.has(*MODERATORS) and ch.type != "direct"):
            raise Forbidden("You are not a member of this channel", code="NOT_CHANNEL_MEMBER")
    return ch, m, c


def message_out(s: Session, msg: Message, viewer: Ctx | None, *, with_reads: bool = False) -> dict:
    hidden = msg.hidden_at is not None
    mod = bool(viewer and viewer.has(*MODERATORS))
    d = {"id": msg.id, "channel_id": msg.channel_id, "sender_user_id": msg.sender_user_id,
         "sender_name": msg.sender_name, "created_at": iso(msg.created_at),
         "parent_message_id": msg.parent_message_id, "is_system": msg.is_system,
         "hidden": hidden, "pinned": msg.pinned_at is not None,
         "body": None if hidden and not mod else msg.body,
         "body_te": None if hidden and not mod else msg.body_te,
         "attachments": [] if hidden and not mod else (msg.attachments or []),
         "mentions": msg.mentions or [],
         "hide_reason": msg.hide_reason if mod else None}
    d["reply_count"] = s.execute(select(func.count(Message.id)).where(
        Message.parent_message_id == msg.id)).scalar_one() if not msg.parent_message_id else 0
    if with_reads:
        d["read_count"] = s.execute(select(func.count(MessageRead.id)).where(
            MessageRead.message_id == msg.id)).scalar_one()
    return d


def list_messages(s: Session, channel_id: str, user_id: str, platform_roles: list[str], *,
                  before: str | None = None, after: str | None = None, parent: str | None = None,
                  limit: int = 50, pinned: bool = False) -> dict:
    ch, m, c = _channel_for(s, channel_id, user_id, platform_roles)
    q = select(Message).where(Message.channel_id == ch.id)
    if parent:
        q = q.where(Message.parent_message_id == parent)
    else:
        q = q.where(Message.parent_message_id.is_(None))
    if pinned:
        q = q.where(Message.pinned_at.is_not(None))
    from .core import parse_dt
    if before:
        q = q.where(Message.created_at < parse_dt(before))
    if after:
        q = q.where(Message.created_at > parse_dt(after))
    limit = max(1, min(int(limit or 50), 200))
    rows = list(s.execute(q.order_by(Message.created_at.desc()).limit(limit)).scalars())
    reads = ch.type == "announcements" and c.has(*POSTERS)
    members = s.execute(select(func.count(ChannelMember.id)).where(
        ChannelMember.channel_id == ch.id)).scalar_one()
    return {"channel": {"id": ch.id, "type": ch.type, "title": _channel_title(s, ch, user_id),
                        "can_post": bool(m and m.can_post), "members": members,
                        "event_id": ch.event_id},
            "messages": [message_out(s, x, c, with_reads=reads) for x in rows],
            "has_more": len(rows) == limit}


def channel_members(s: Session, channel_id: str, user_id: str, platform_roles: list[str]) -> list[dict]:
    ch, _, _ = _channel_for(s, channel_id, user_id, platform_roles)
    return [{"user_id": m.user_id, "name": m.display_name, "can_post": m.can_post}
            for m in s.execute(select(ChannelMember).where(ChannelMember.channel_id == ch.id)
                               .order_by(ChannelMember.display_name)).scalars()]


# ---------------------------------------------------------------- writing
def _alert(s: Session, user_id: str, event_id: str | None, kind: str, title: str,
           body: str | None, link: str | None) -> None:
    s.add(Alert(user_id=user_id, event_id=event_id, kind=kind, title=title[:255],
                body=(body or "")[:500], link=link))


def _signature(s: Session, user_id: str) -> str | None:
    p = s.execute(select(UserPref).where(UserPref.user_id == user_id)).scalar_one_or_none()
    return p.signature if p and p.signature else None


def post(s: Session, channel_id: str, user_id: str, platform_roles: list[str], data) -> dict:
    ch, m, c = _channel_for(s, channel_id, user_id, platform_roles)
    if not m or not m.can_post:
        raise Forbidden("You cannot post in this channel", code="CANNOT_POST")
    if c.event.state == "closed" and not c.is_admin:
        raise conflict("EVENT_CLOSED", "The event is closed and read-only")
    if data.parent_message_id:
        parent = s.get(Message, data.parent_message_id)
        if not parent or parent.channel_id != ch.id or parent.parent_message_id:
            raise BadRequest("Reply target not found in this channel", code="BAD_PARENT")
    mentions = list(dict.fromkeys(data.mentions or []))
    if "@all" in mentions and not (ch.type == "announcements" and c.has(*POSTERS)):
        raise Forbidden("@all is only for announcements", code="MENTION_ALL_FORBIDDEN")
    if "@team" in mentions and ch.type != "team":
        mentions.remove("@team")
    attachments = []
    for a in data.attachments or []:
        meta = clients.file_meta(a.file_id, user_id)
        if meta is not None and int(meta.get("size") or 0) > 10 * 1024 * 1024:
            raise BadRequest("Files must be 10 MB or smaller", code="FILE_TOO_LARGE")
        attachments.append({"file_id": a.file_id, "name": a.name, "size": a.size, "mime": a.mime,
                            "owner": user_id})
    body = data.body
    if getattr(data, "template_id", None):
        sig = _signature(s, user_id)
        if sig and sig not in body:
            body = f"{body}\n\n{sig}"
    msg = Message(channel_id=ch.id, sender_user_id=user_id,
                  sender_name=m.display_name or user_label(s, ch.event_id, user_id),
                  body=body, body_te=data.body_te, parent_message_id=data.parent_message_id,
                  attachments=attachments, mentions=mentions)
    s.add(msg)
    m.last_read_at = now()
    s.flush()
    _notify_mentions(s, ch, msg, user_id)
    return message_out(s, msg, c)


def _notify_mentions(s: Session, ch: Channel, msg: Message, sender: str) -> None:
    targets: set[str] = set()
    ms = msg.mentions or []
    members = [x.user_id for x in s.execute(select(ChannelMember).where(
        ChannelMember.channel_id == ch.id)).scalars()]
    if "@all" in ms or "@team" in ms:
        targets.update(members)
    targets.update(u for u in ms if not u.startswith("@") and u in members)
    if ch.type == "direct":
        targets.update(members)
    targets.discard(sender)
    title = f"{msg.sender_name or 'Someone'} " + ("messaged you" if ch.type == "direct" else "mentioned you")
    if ch.type == "announcements":
        title = f"New announcement from {msg.sender_name or 'the event'}"
    for uid in targets:
        _alert(s, uid, ch.event_id, "message", title, msg.body[:200], f"/wem/messages?c={ch.id}")


def start_dm(s: Session, user_id: str, platform_roles: list[str], event_id: str, other: str) -> dict:
    if other == user_id:
        raise BadRequest("You cannot message yourself", code="DM_SELF")
    c = build_ctx(s, event_id, user_id, platform_roles, advance=False)
    o = build_ctx(s, event_id, other, [], advance=False)
    if not (c.is_staff or c.is_student) or not (o.is_staff or o.is_student or o.roles):
        raise Forbidden("Both people must belong to this event", code="DM_NOT_IN_EVENT")
    if c.is_student and not c.is_staff and o.is_student and not o.is_staff \
            and not settings_of(c.event).get("student_dm", True):
        raise Forbidden("Student-to-student messages are turned off for this event",
                        code="STUDENT_DM_DISABLED")
    a, b = sorted([user_id, other])
    key = f"{event_id}:{a}:{b}"
    ch = s.execute(select(Channel).where(Channel.dm_key == key)).scalar_one_or_none()
    if not ch:
        ch = Channel(event_id=event_id, type="direct", name="dm", dm_key=key)
        s.add(ch)
        s.flush()
        add_member(s, ch, user_id, user_label(s, event_id, user_id), True)
        add_member(s, ch, other, user_label(s, event_id, other), True)
    return {"id": ch.id, "title": _channel_title(s, ch, user_id)}


def mark_channel_read(s: Session, channel_id: str, user_id: str, platform_roles: list[str]) -> dict:
    ch, m, _ = _channel_for(s, channel_id, user_id, platform_roles)
    t = now()
    if ch.type == "announcements":
        since = m.last_read_at if m and m.last_read_at else t - timedelta(days=60)
        ids = [i for (i,) in s.execute(select(Message.id).where(
            Message.channel_id == ch.id, Message.created_at > since,
            Message.sender_user_id != user_id).limit(500))]
        have = {i for (i,) in s.execute(select(MessageRead.message_id).where(
            MessageRead.user_id == user_id, MessageRead.message_id.in_(ids)))} if ids else set()
        for i in ids:
            if i not in have:
                s.add(MessageRead(message_id=i, user_id=user_id, read_at=t))
    if m:
        m.last_read_at = t
    return {"read_at": iso(t)}


def mark_message_read(s: Session, message_id: str, user_id: str, platform_roles: list[str]) -> dict:
    msg = s.get(Message, message_id)
    if not msg:
        raise NotFound("Message not found", code="MESSAGE_NOT_FOUND")
    _channel_for(s, msg.channel_id, user_id, platform_roles)
    if not s.execute(select(MessageRead.id).where(MessageRead.message_id == msg.id,
                                                  MessageRead.user_id == user_id)).first():
        s.add(MessageRead(message_id=msg.id, user_id=user_id))
    return {"read": True}


def hide(s: Session, message_id: str, user_id: str, platform_roles: list[str], reason: str | None) -> dict:
    msg = s.get(Message, message_id)
    if not msg:
        raise NotFound("Message not found", code="MESSAGE_NOT_FOUND")
    ch, _, c = _channel_for(s, msg.channel_id, user_id, platform_roles)
    c.require(*MODERATORS)
    r = need_reason(reason)
    before = {"body": msg.body, "body_te": msg.body_te, "attachments": msg.attachments,
              "sender_user_id": msg.sender_user_id}
    msg.hidden_at, msg.hidden_by, msg.hide_reason = now(), user_id, r
    audit(s, user_id, ch.event_id, "message", msg.id, "hide", before, {"hidden": True}, r)
    return message_out(s, msg, c)


def pin(s: Session, message_id: str, user_id: str, platform_roles: list[str], on: bool) -> dict:
    msg = s.get(Message, message_id)
    if not msg:
        raise NotFound("Message not found", code="MESSAGE_NOT_FOUND")
    ch, m, c = _channel_for(s, msg.channel_id, user_id, platform_roles)
    allowed = c.has(*POSTERS)
    if not allowed and ch.type == "team" and c.student:
        t = s.get(Team, ch.team_id)
        allowed = bool(t and t.leader_student_id == c.student.id)
    if not allowed and ch.type == "direct" and m:
        allowed = True
    if not allowed:
        raise Forbidden("You cannot pin messages here", code="CANNOT_PIN")
    msg.pinned_at, msg.pinned_by = (now(), user_id) if on else (None, None)
    return message_out(s, msg, c)


def search(s: Session, user_id: str, q: str, event_id: str | None = None, limit: int = 50) -> list[dict]:
    q = (q or "").strip()
    if len(q) < 2:
        return []
    chans = select(ChannelMember.channel_id).where(ChannelMember.user_id == user_id)
    cond = [Message.channel_id.in_(chans), Message.hidden_at.is_(None),
            or_(Message.body.ilike(f"%{q}%"), Message.body_te.ilike(f"%{q}%"))]
    if event_id:
        cond.append(Message.channel_id.in_(select(Channel.id).where(Channel.event_id == event_id)))
    rows = s.execute(select(Message).where(and_(*cond)).order_by(Message.created_at.desc())
                     .limit(min(limit, 100))).scalars()
    out = []
    for msg in rows:
        ch = s.get(Channel, msg.channel_id)
        out.append({**message_out(s, msg, None), "channel_title": _channel_title(s, ch, user_id)})
    return out


def attachment_url(s: Session, message_id: str, file_id: str, user_id: str,
                   platform_roles: list[str]) -> dict:
    """Channel members download a message attachment (the files service only
    serves the uploader, so the link is minted here after the membership check)."""
    msg = s.get(Message, message_id)
    if not msg:
        raise NotFound("Message not found", code="MESSAGE_NOT_FOUND")
    ch, m, c = _channel_for(s, msg.channel_id, user_id, platform_roles)
    if (msg.hidden_at and not c.has(*MODERATORS)) or not any(
            a.get("file_id") == file_id for a in (msg.attachments or [])):
        raise NotFound("Attachment not found", code="ATTACHMENT_NOT_FOUND")
    url = clients.file_download_url(file_id, msg.sender_user_id)
    if not url:
        raise conflict("FILE_UNAVAILABLE", "The file is not available")
    return {"url": url}


# ---------------------------------------------------------------- templates & prefs
def templates(s: Session, c: Ctx) -> list[dict]:
    c.require(*POSTERS)
    rows = s.execute(select(MessageTemplate).where(or_(MessageTemplate.event_id == c.event.id,
                                                       MessageTemplate.event_id.is_(None)))
                     .order_by(MessageTemplate.name)).scalars()
    return [{"id": t.id, "name": t.name, "body": t.body, "global": t.event_id is None} for t in rows]


def save_template(s: Session, c: Ctx, data, template_id: str | None = None) -> dict:
    c.require(*POSTERS)
    if template_id:
        t = s.get(MessageTemplate, template_id)
        if not t or t.event_id not in (c.event.id, None):
            raise NotFound("Template not found", code="TEMPLATE_NOT_FOUND")
        t.name, t.body = data.name, data.body
    else:
        t = MessageTemplate(event_id=c.event.id, name=data.name, body=data.body, created_by=c.user_id)
        s.add(t)
    s.flush()
    return {"id": t.id, "name": t.name, "body": t.body}


def delete_template(s: Session, c: Ctx, template_id: str) -> None:
    c.require(*POSTERS)
    t = s.get(MessageTemplate, template_id)
    if t and t.event_id == c.event.id:
        s.delete(t)


def get_prefs(s: Session, user_id: str) -> dict:
    p = s.execute(select(UserPref).where(UserPref.user_id == user_id)).scalar_one_or_none()
    return {"display_name": p.display_name if p else None, "signature": p.signature if p else None}


def set_prefs(s: Session, user_id: str, data) -> dict:
    p = s.execute(select(UserPref).where(UserPref.user_id == user_id)).scalar_one_or_none()
    if not p:
        p = UserPref(user_id=user_id)
        s.add(p)
    if data.display_name is not None:
        p.display_name = data.display_name.strip() or None
    if data.signature is not None:
        p.signature = data.signature.strip() or None
    return get_prefs(s, user_id)


# ---------------------------------------------------------------- announcements & groups
GROUPS = {
    "not_in_team": "Students not in a team",
    "teams_no_project": "Teams with no project",
    "projects_returned": "Teams whose project was returned",
    "below_attendance": "Students below the attendance minimum",
    "no_tracker_today": "Teams with no tracker update today",
    "no_submission": "Teams that have not submitted",
    "all_students": "All enrolled students",
    "team_leaders": "All Team Leaders",
}


def group_user_ids(s: Session, ev: Event, group: str) -> list[str]:
    from . import reports
    from .models import Project, Submission, TrackerEntry, TeamMember
    enrolled = list(s.execute(select(Student).join(Enrollment, Enrollment.student_id == Student.id)
                              .where(Enrollment.event_id == ev.id,
                                     Enrollment.status.in_(("claimed", "active")),
                                     Student.user_id.is_not(None))).scalars())
    teams = list(s.execute(select(Team).where(Team.event_id == ev.id, Team.deleted_at.is_(None),
                                              Team.status != "dissolved")).scalars())

    def team_users(team_ids: set[str]) -> list[str]:
        ids = []
        for t in teams:
            if t.id in team_ids:
                for m in team_members(s, t.id):
                    st = s.get(Student, m.student_id)
                    if st and st.user_id:
                        ids.append(st.user_id)
        return ids

    if group == "all_students":
        return [st.user_id for st in enrolled]
    if group == "not_in_team":
        in_team = {sid for (sid,) in s.execute(select(TeamMember.student_id).where(
            TeamMember.event_id == ev.id, TeamMember.left_at.is_(None)))}
        return [st.user_id for st in enrolled if st.id not in in_team]
    if group == "team_leaders":
        lead = {t.leader_student_id for t in teams}
        return [st.user_id for st in enrolled if st.id in lead]
    if group in ("teams_no_project", "projects_returned"):
        proj = {p.team_id: p.status for p in s.execute(select(Project).where(
            Project.event_id == ev.id)).scalars()}
        if group == "teams_no_project":
            ids = {t.id for t in teams if proj.get(t.id) in (None, "draft")}
        else:
            ids = {t.id for t in teams if proj.get(t.id) == "returned"}
        return team_users(ids)
    if group == "no_tracker_today":
        day = reports.event_day_no(ev)
        done = {tid for (tid,) in s.execute(select(TrackerEntry.team_id).where(
            TrackerEntry.day_no == day, TrackerEntry.team_id.in_([t.id for t in teams])))} if teams else set()
        return team_users({t.id for t in teams} - done)
    if group == "no_submission":
        done = {tid for (tid,) in s.execute(select(Submission.team_id).where(Submission.event_id == ev.id))}
        return team_users({t.id for t in teams} - done)
    if group == "below_attendance":
        pct = reports.attendance_percentages(s, ev)
        minimum = float(ev.rules.get("min_attendance_pct", 75) if ev.rules else 75)
        return [st.user_id for st in enrolled
                if pct.get(st.id, {}).get("held", 0) and pct[st.id]["pct"] < minimum]
    raise BadRequest("Unknown group", code="UNKNOWN_GROUP", details={"groups": list(GROUPS)})


def event_dm(s: Session, ev: Event, user_id: str, name: str | None) -> Channel:
    """The per-student channel 'from the event' used for targeted messages."""
    key = f"event:{ev.id}:{user_id}"
    ch = s.execute(select(Channel).where(Channel.dm_key == key)).scalar_one_or_none()
    if not ch:
        ch = Channel(event_id=ev.id, type="direct", name="event", dm_key=key)
        s.add(ch)
        s.flush()
        add_member(s, ch, user_id, name, True)
    return ch


def announce(s: Session, c: Ctx, data) -> dict:
    c.require(*POSTERS)
    ev = c.event
    sender = user_label(s, ev.id, c.user_id)
    if not data.group:
        ann, _ = ensure_event_channels(s, ev)
        add_member(s, ann, c.user_id, sender, True)
        from types import SimpleNamespace
        out = post(s, ann.id, c.user_id, c.platform_roles, SimpleNamespace(
            body=data.body, body_te=data.body_te, parent_message_id=None,
            attachments=data.attachments, mentions=data.mentions or ["@all"], template_id=None))
        return {"channel_id": ann.id, "message": out, "recipients": None}
    users = list(dict.fromkeys(u for u in group_user_ids(s, ev, data.group) if u))
    n = system_dm(s, ev, users, data.body, sender=f"{ev.name} (from {sender})",
                  sender_id=c.user_id, body_te=data.body_te)
    audit(s, c.user_id, ev.id, "announcement", None, "group_send", None,
          {"group": data.group, "recipients": n}, None)
    return {"group": data.group, "recipients": n}


def system_dm(s: Session, ev: Event, user_ids: list[str], body: str, *, sender: str,
              sender_id: str = "system", body_te: str | None = None) -> int:
    n = 0
    for uid in user_ids:
        ch = event_dm(s, ev, uid, None)
        s.add(Message(channel_id=ch.id, sender_user_id=sender_id, sender_name=sender, body=body,
                      body_te=body_te, is_system=True, attachments=[], mentions=[uid]))
        _alert(s, uid, ev.id, "announcement", sender, body[:200], f"/wem/messages?c={ch.id}")
        n += 1
    s.flush()
    return n


# ---------------------------------------------------------------- bell
def alerts(s: Session, user_id: str, limit: int = 30) -> dict:
    rows = list(s.execute(select(Alert).where(Alert.user_id == user_id)
                          .order_by(Alert.created_at.desc()).limit(limit)).scalars())
    unread = s.execute(select(func.count(Alert.id)).where(Alert.user_id == user_id,
                                                          Alert.read_at.is_(None))).scalar_one()
    return {"unread": unread, "items": [
        {"id": a.id, "kind": a.kind, "title": a.title, "body": a.body, "link": a.link,
         "event_id": a.event_id, "read": a.read_at is not None, "at": iso(a.created_at)} for a in rows]}


def alerts_read(s: Session, user_id: str, ids: list[str] | None) -> None:
    q = select(Alert).where(Alert.user_id == user_id, Alert.read_at.is_(None))
    if ids:
        q = q.where(Alert.id.in_(ids))
    t = now()
    for a in s.execute(q).scalars():
        a.read_at = t


def notify(s: Session, user_id: str | None, event_id: str, title: str, body: str | None = None,
           link: str | None = None, kind: str = "info") -> None:
    if user_id:
        _alert(s, user_id, event_id, kind, title, body, link)


def unread_summary(s: Session, user_id: str) -> dict:
    chans = my_channels(s, user_id)
    a = s.execute(select(func.count(Alert.id)).where(Alert.user_id == user_id,
                                                     Alert.read_at.is_(None))).scalar_one()
    return {"messages": sum(c["unread"] for c in chans), "mentions": sum(c["mentions"] for c in chans),
            "alerts": a}
