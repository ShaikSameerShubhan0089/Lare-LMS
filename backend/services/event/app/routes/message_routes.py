"""Messaging (FR-MSG), alerts, reports and dashboards (FR-ADM), bulk undo, my data, jobs."""
from __future__ import annotations

from flask import current_app, request

from lare_common.errors import BadRequest, Forbidden
from lare_common.responses import created, ok

from .. import bulk, jobs, messaging, reports
from ..schemas import AnnouncementIn, DmIn, HideIn, MessageIn, PrefIn, TemplateIn
from ._common import P, body, bp, ctx, file_response, ident, parse, session


def _int(name: str, default: int, hi: int) -> int:
    try:
        return max(1, min(hi, int(request.args.get(name, default))))
    except ValueError:
        return default


# ---------------------------------------------------------------- channels and messages
@bp.get(P + "/me/channels")
def my_channels():
    i = ident()
    with session() as s:
        return ok(messaging.my_channels(s, i.user_id, request.args.get("event_id")))


@bp.get(P + "/me/unread")
def unread():
    i = ident()
    with session() as s:
        return ok(messaging.unread_summary(s, i.user_id))


@bp.get(P + "/channels/<chid>/messages")
def list_messages(chid):
    i = ident()
    a = request.args
    with session() as s:
        return ok(messaging.list_messages(
            s, chid, i.user_id, i.roles, before=a.get("before"), after=a.get("after"),
            parent=a.get("parent"), limit=_int("limit", 50, 200), pinned=a.get("pinned") in ("1", "true")))


@bp.post(P + "/channels/<chid>/messages")
def post_message(chid):
    i = ident()
    data = parse(MessageIn)
    with session() as s:
        return created(messaging.post(s, chid, i.user_id, i.roles, data))


@bp.get(P + "/channels/<chid>/members")
def channel_members(chid):
    i = ident()
    with session() as s:
        return ok(messaging.channel_members(s, chid, i.user_id, i.roles))


@bp.post(P + "/channels/<chid>/read")
def channel_read(chid):
    i = ident()
    with session() as s:
        return ok(messaging.mark_channel_read(s, chid, i.user_id, i.roles))


@bp.post(P + "/dm")
def start_dm():
    i = ident()
    data = parse(DmIn)
    with session() as s:
        return ok(messaging.start_dm(s, i.user_id, i.roles, data.event_id, data.user_id))


@bp.post(P + "/messages/<mid>/read")
def message_read(mid):
    i = ident()
    with session() as s:
        return ok(messaging.mark_message_read(s, mid, i.user_id, i.roles))


@bp.post(P + "/messages/<mid>/hide")
def hide_message(mid):
    i = ident()
    data = parse(HideIn)
    with session() as s:
        return ok(messaging.hide(s, mid, i.user_id, i.roles, data.reason))


@bp.post(P + "/messages/<mid>/pin")
def pin_message(mid):
    i = ident()
    with session() as s:
        return ok(messaging.pin(s, mid, i.user_id, i.roles, body().get("on", True) is not False))


@bp.get(P + "/messages/<mid>/attachments/<fid>")
def attachment(mid, fid):
    i = ident()
    with session() as s:
        return ok(messaging.attachment_url(s, mid, fid, i.user_id, i.roles))


@bp.get(P + "/messages/search")
def search_messages():
    i = ident()
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        raise BadRequest("Type at least 2 characters", code="QUERY_TOO_SHORT")
    with session() as s:
        return ok(messaging.search(s, i.user_id, q, request.args.get("event_id"), _int("limit", 50, 100)))


@bp.post(P + "/events/<eid>/announcements")
def announce(eid):
    data = parse(AnnouncementIn)
    with session() as s:
        return created(messaging.announce(s, ctx(s, eid), data))


@bp.get(P + "/events/<eid>/groups")
def groups(eid):
    with session() as s:
        c = ctx(s, eid)
        c.require("admin", "event_coordinator", "trainer", "hod")
        return ok([{"key": k, "label": v} for k, v in messaging.GROUPS.items()])


@bp.get(P + "/events/<eid>/templates")
def list_templates(eid):
    with session() as s:
        return ok(messaging.templates(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/templates")
def add_template(eid):
    data = parse(TemplateIn)
    with session() as s:
        return created(messaging.save_template(s, ctx(s, eid), data))


@bp.put(P + "/events/<eid>/templates/<tid>")
def edit_template(eid, tid):
    data = parse(TemplateIn)
    with session() as s:
        return ok(messaging.save_template(s, ctx(s, eid), data, tid))


@bp.delete(P + "/events/<eid>/templates/<tid>")
def delete_template(eid, tid):
    with session() as s:
        messaging.delete_template(s, ctx(s, eid), tid)
        return ok({"deleted": True})


@bp.get(P + "/me/prefs")
def get_prefs():
    i = ident()
    with session() as s:
        return ok(messaging.get_prefs(s, i.user_id))


@bp.put(P + "/me/prefs")
def set_prefs():
    i = ident()
    data = parse(PrefIn)
    with session() as s:
        return ok(messaging.set_prefs(s, i.user_id, data))


@bp.get(P + "/me/alerts")
def my_alerts():
    i = ident()
    with session() as s:
        return ok(messaging.alerts(s, i.user_id, _int("limit", 30, 100)))


@bp.post(P + "/me/alerts/read")
def alerts_read():
    i = ident()
    ids = body().get("ids")
    with session() as s:
        return ok(messaging.alerts_read(s, i.user_id, ids if isinstance(ids, list) else None))


# ---------------------------------------------------------------- dashboards and reports
@bp.get(P + "/events/<eid>/dashboard")
def dashboard(eid):
    with session() as s:
        return ok(reports.dashboard(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/coordinator")
def coordinator_dashboard(eid):
    with session() as s:
        return ok(reports.coordinator_dashboard(s, ctx(s, eid)))


@bp.get(P + "/events/<eid>/exports/<kind>")
def export(eid, kind):
    fmt = request.args.get("format", "xlsx")
    if fmt not in ("xlsx", "pdf"):
        raise BadRequest("format must be xlsx or pdf", code="BAD_FORMAT")
    with session() as s:
        data, name, mime = reports.export(s, ctx(s, eid), kind, fmt)
        return file_response(data, name, mime)


@bp.get(P + "/events/<eid>/final-report")
def final_report(eid):
    with session() as s:
        data, name = reports.final_report(s, ctx(s, eid))
        return file_response(data, name, "application/pdf")


@bp.get(P + "/events/<eid>/audit")
def audit_log(eid):
    a = request.args
    with session() as s:
        return ok(reports.audit_log(s, ctx(s, eid), a.get("entity"), _int("limit", 200, 1000), a.get("before")))


@bp.get(P + "/events/<eid>/bulk-ops")
def bulk_ops(eid):
    with session() as s:
        return ok(bulk.list_ops(s, ctx(s, eid)))


@bp.post(P + "/events/<eid>/bulk-ops/<oid>/undo")
def bulk_undo(eid, oid):
    with session() as s:
        return ok(bulk.undo(s, ctx(s, eid), oid))


@bp.get(P + "/me/data")
def my_data():
    i = ident()
    with session() as s:
        return ok(reports.my_data(s, i.user_id))


@bp.post(P + "/admin/tick")
def run_tick():
    """Super admin: run the scheduled jobs now (state changes, reminders, auto-close)."""
    i = ident()
    if "super_admin" not in i.roles:
        raise Forbidden("Super admin only", code="FORBIDDEN_ROLE")
    out = jobs.tick(current_app.extensions["db"], actor=i.user_id)
    if body().get("purge"):
        jobs.daily(current_app.extensions["db"])
    return ok(out or {"ran": True})
