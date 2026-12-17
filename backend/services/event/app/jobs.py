"""Background upkeep, every few minutes, one worker at a time (Redis lock):

* move events forward at their configured times (§3);
* close sessions left open long after they ended (absentees are marked);
* post deadline reminders to the students and teams with the task pending (FR-COM-8);
* once a day, anonymise data past its retention period (NFR-11).
"""
from __future__ import annotations

import logging
import os
import threading
import time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from lare_common.redis_helper import get_redis

from .core import advance_due, aware, now, parse_dt, rules_of
from .models import Event, EventSession, ReminderSent

log = logging.getLogger("lare-wem")
INTERVAL = int(os.getenv("WEM_TICK_SEC", "120"))
REMINDERS = [
    ("team_lock_at", "not_in_team", "Teams lock {when}. You are not in a team yet — create or join one."),
    ("project_lock_at", "teams_no_project", "Projects lock {when}. Your team has not submitted a project."),
    ("project_lock_at", "projects_returned", "Projects lock {when}. Your project was returned — please resubmit."),
    ("submission_deadline", "no_submission", "Final submissions close {when}. Your team has not submitted yet."),
]
LEADS = [(24, "in 24 hours"), (2, "in 2 hours")]


def tick(db, actor: str = "system") -> dict:
    stats = {"advanced": 0, "closed_sessions": 0, "reminders": 0}
    from . import attendance, messaging
    from .core import Ctx
    with db.session() as s:
        events = list(s.execute(select(Event).where(Event.deleted_at.is_(None),
                                                    Event.state.notin_(("draft", "closed")))).scalars())
        for ev in events:
            if advance_due(s, ev):
                stats["advanced"] += 1
            # sessions open 2 h past their end are closed automatically
            for se in s.execute(select(EventSession).where(EventSession.event_id == ev.id,
                                                           EventSession.status == "open")).scalars():
                if aware(se.ends_at) + timedelta(hours=2) < now():
                    c = Ctx(event=ev, user_id="system", platform_roles=[], roles={"admin"})
                    attendance.close_session(s, c, se.id)
                    stats["closed_sessions"] += 1
            r = rules_of(ev)
            for field, group, text in REMINDERS:
                due = parse_dt(r.get(field))
                if not due or due < now():
                    continue
                for hours, when in LEADS:
                    if not (due - timedelta(hours=hours) <= now() < due):
                        continue
                    key = f"{ev.id}:{field}:{group}:{hours}"
                    try:
                        with s.begin_nested():
                            s.add(ReminderSent(key=key))
                            s.flush()
                    except IntegrityError:
                        continue
                    users = messaging.group_user_ids(s, ev, group)
                    stats["reminders"] += messaging.system_dm(
                        s, ev, users, text.format(when=when), sender=f"{ev.name} (reminder)")
                    break
    return stats


def daily(db) -> int:
    from .reports import purge_expired
    with db.session() as s:
        return purge_expired(s)


def start(app, db) -> None:
    if os.getenv("WEM_JOBS", "1") != "1":
        return
    cfg = app.config["LARE"]

    def loop():
        last_daily = 0.0
        time.sleep(15)
        while True:
            try:
                r = get_redis(getattr(cfg, "REDIS_URL", None) or os.getenv("REDIS_URL"))
                mine = True
                if r is not None:
                    mine = bool(r.set("wem:tick:lock", str(os.getpid()), nx=True, ex=max(30, INTERVAL - 10)))
                if mine:
                    with app.app_context():
                        tick(db)
                        if time.time() - last_daily > 86400:
                            daily(db)
                            last_daily = time.time()
            except Exception:  # noqa: BLE001 — never let upkeep kill the worker
                log.warning("wem tick failed", exc_info=True)
            time.sleep(INTERVAL)

    threading.Thread(target=loop, name="wem-jobs", daemon=True).start()
