"""Domain event bus — one abstraction, two interchangeable backends.

Backends
--------
* **redis**  ``XADD`` to a single stream; each subscribing service runs a
  consumer-group reader (``start_consumer``) that dispatches to its handlers.
* **http**   synchronous best-effort fan-out: the publisher POSTs the event to
  each subscriber's ``/events/v1/ingest`` webhook (stdlib, no broker needed).
* **memory** in-process dispatch to locally registered handlers (tests).

``EVENT_BUS_BACKEND=auto`` (default) picks redis when ``REDIS_URL`` is reachable,
otherwise http. Handlers are written once and work under every backend.

The publish/subscribe topology lives in ``SUBSCRIBERS`` below so it is auditable
in one place. Analytics and Audit are wildcard sinks — they receive every event.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

from flask import Blueprint, g, request

from .redis_helper import get_redis
from .responses import ok, error_payload
from .service_client import ServiceClient
from .internal import verify_service_token

log = logging.getLogger("lare-events")


# --- topology: event type -> subscribing service names ------------------------
SUBSCRIBERS: dict[str, list[str]] = {
    "exam.submitted":       ["drive-evaluation"],
    "submission.finalized": ["drive-evaluation"],
    # Auto-graded written-test result flows back to the drive's round marks.
    "evaluation.completed": ["drive-core"],
    "assessment.scored":    ["lms-progress", "lms-gamification"],
    "content.completed":    ["lms-progress", "lms-gamification"],
    "year.completed":       ["lms-certification", "lare-notify"],
    "certificate.issued":   ["lare-notify"],
    "result.published":     ["lare-notify"],
    "round.shortlisted":    ["lare-notify"],
    "offer.created":        ["lare-notify"],
    "badge.earned":         ["lare-notify"],
    "coach.nudge":          ["lare-notify"],
    "drive.registered":     [],
    # Drive registers the applicant so they appear in Candidates + Round 1.
    "candidate.registered": ["drive-core", "lare-notify"],
    "interview.decided":    ["lare-notify"],
}
# Sinks that receive EVERY event.
WILDCARD_SUBSCRIBERS: list[str] = ["lare-analytics", "lare-audit"]


def subscribers_for(event_type: str) -> list[str]:
    seen: list[str] = []
    for name in SUBSCRIBERS.get(event_type, []) + WILDCARD_SUBSCRIBERS:
        if name not in seen:
            seen.append(name)
    return seen


@dataclass
class Event:
    type: str
    payload: dict
    source: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ts: float = field(default_factory=time.time)

    def as_dict(self) -> dict:
        return asdict(self)


# Redis stream retention (approximate; trimmed on every XADD). Consumers ack
# within seconds, so this is days of history, never unbounded growth.
STREAM_MAXLEN = int(os.getenv("EVENT_STREAM_MAXLEN", "100000"))
# A message whose handler keeps failing is retried this many times, then moved
# to the dead-letter stream (inspect with XRANGE lare:events:dead - +).
MAX_DELIVERIES = int(os.getenv("EVENT_MAX_DELIVERIES", "5"))
# Idle time before another consumer reclaims an unacked (failed/crashed) message.
RECLAIM_IDLE_MS = int(os.getenv("EVENT_RECLAIM_IDLE_MS", "60000"))
# Handlers run in parallel per service, so one slow event (e.g. grading a coding
# answer) does not hold up every event behind it.
EVENT_WORKERS = int(os.getenv("EVENT_WORKERS", "4"))

# HTTP fan-out runs off the request thread: a slow or dead subscriber must not
# add seconds to the publishing request.
_FANOUT = ThreadPoolExecutor(max_workers=int(os.getenv("EVENT_FANOUT_WORKERS", "4")),
                             thread_name_prefix="evbus-fanout")


class EventBus:
    def __init__(self, service_name: str, cfg):
        self.service = service_name
        self.cfg = cfg
        self.stream = getattr(cfg, "EVENT_STREAM", "lare:events")
        self.dead_stream = f"{self.stream}:dead"
        # Internal event delivery acts with broad internal roles so downstream
        # require_roles guards on any east-west follow-ups pass.
        self.client = ServiceClient(
            service_name, default_roles=["super_admin", "company_admin"], timeout=4
        )
        self._handlers: dict[str, list] = {}
        self._recorder: deque[Event] = deque(maxlen=200)  # test hook (bounded)

        want = getattr(cfg, "EVENT_BUS_BACKEND", "auto")
        self.redis = get_redis(getattr(cfg, "REDIS_URL", "")) if want in ("auto", "redis") else None
        if want == "redis":
            self.backend = "redis"
        elif want == "http":
            self.backend = "http"
        elif want == "memory":
            self.backend = "memory"
        else:  # auto
            self.backend = "redis" if self.redis is not None else "http"
        log.info("event bus for %s using backend=%s", service_name, self.backend)

    # --- subscription (handlers live in the subscribing service) --------------
    def on(self, event_type: str, handler) -> None:
        self._handlers.setdefault(event_type, []).append(handler)

    def _handlers_for(self, event: Event) -> list:
        return self._handlers.get(event.type, []) + self._handlers.get("*", [])

    def dispatch(self, event: Event, *, done: set[int] | None = None) -> set[int]:
        """Run local handlers for an incoming event; return the indices of the
        handlers that have now succeeded. Handlers in ``done`` already succeeded
        on an earlier delivery and are skipped, so a retry never re-applies them."""
        ok_idx = set(done or ())
        for i, h in enumerate(self._handlers_for(event)):
            if i in ok_idx:
                continue
            try:
                h(event.payload, event)
                ok_idx.add(i)
            except Exception:  # noqa: BLE001 — one bad handler must not kill others
                log.exception("handler error for %s", event.type)
        return ok_idx

    # --- publication ----------------------------------------------------------
    def publish(self, event_type: str, payload: dict, *, key: str | None = None) -> Event:
        event = Event(type=event_type, payload=payload, source=self.service)
        self._recorder.append(event)
        if self.backend == "memory":
            self.dispatch(event)
            return event
        if self.backend == "redis" and self.redis is not None:
            try:
                self.redis.xadd(self.stream, {"e": json.dumps(event.as_dict())},
                                maxlen=STREAM_MAXLEN, approximate=True)
                return event
            except Exception:  # noqa: BLE001 — fall back to http fan-out
                log.warning("redis publish failed; falling back to http fan-out")
        # http fan-out, in the background
        body = event.as_dict()
        for svc in subscribers_for(event_type):
            _FANOUT.submit(self._deliver_http, svc, body)
        return event

    def _deliver_http(self, svc: str, body: dict) -> None:
        if not self.client.try_post(svc, "/events/v1/ingest", body):
            log.warning("event %s not delivered to %s", body.get("type"), svc)

    # --- redis consumer (prod) ------------------------------------------------
    def start_consumer(self) -> None:
        """Spawn a daemon consumer-group reader (no-op without Redis).

        Delivery is at-least-once: a message is acked only once every handler
        has succeeded. Failed or orphaned messages are reclaimed after
        RECLAIM_IDLE_MS and retried (skipping handlers that already succeeded);
        after MAX_DELIVERIES they go to the dead-letter stream."""
        if self.backend != "redis" or self.redis is None or not self._handlers:
            return
        group = f"cg-{self.service}"
        try:
            self.redis.xgroup_create(self.stream, group, id="$", mkstream=True)
        except Exception:  # noqa: BLE001 — group already exists
            pass
        consumer = f"{self.service}-{os.getpid()}-{uuid.uuid4().hex[:4]}"
        pool = ThreadPoolExecutor(max_workers=EVENT_WORKERS,
                                  thread_name_prefix=f"evbus-{self.service}")

        def _process(msg_id: str, fields: dict) -> None:
            done_key = f"evdone:{group}:{msg_id}"
            try:
                event = Event(**json.loads(fields["e"]))
            except Exception:  # noqa: BLE001 — malformed: retrying cannot help
                log.exception("malformed event %s", msg_id)
                self._dead_letter(group, msg_id, fields, "malformed")
                return
            done = {int(x) for x in (self.redis.smembers(done_key) or ())}
            ok_idx = self.dispatch(event, done=done)
            if len(ok_idx) == len(self._handlers_for(event)):
                self.redis.xack(self.stream, group, msg_id)
                self.redis.delete(done_key)
            else:  # leave pending; remember which handlers already succeeded
                if ok_idx:
                    self.redis.sadd(done_key, *ok_idx)
                    self.redis.expire(done_key, 86400)

        def _run_batch(entries) -> None:
            list(pool.map(lambda e: _process(*e), entries))

        def _reclaim() -> None:
            """Retry messages left pending (handler failed, or consumer died)."""
            pending = self.redis.xpending_range(self.stream, group, min="-", max="+",
                                                count=50, idle=RECLAIM_IDLE_MS)
            if not pending:
                return
            retry = []
            for p in pending:
                if p["times_delivered"] >= MAX_DELIVERIES:
                    entry = self.redis.xrange(self.stream, p["message_id"], p["message_id"])
                    fields = entry[0][1] if entry else {}
                    self._dead_letter(group, p["message_id"], fields, "max_deliveries")
                else:
                    retry.append(p["message_id"])
            if retry:
                claimed = self.redis.xclaim(self.stream, group, consumer,
                                            min_idle_time=RECLAIM_IDLE_MS, message_ids=retry)
                _run_batch([(mid, f) for mid, f in claimed if f])

        def _loop():
            last_reclaim = 0.0
            while True:
                try:
                    if time.time() - last_reclaim > RECLAIM_IDLE_MS / 1000:
                        last_reclaim = time.time()
                        _reclaim()
                    resp = self.redis.xreadgroup(
                        group, consumer, {self.stream: ">"}, count=16,
                        block=min(5000, RECLAIM_IDLE_MS)
                    )
                    for _stream, entries in resp or []:
                        _run_batch(entries)
                except Exception:  # noqa: BLE001
                    log.exception("consumer loop error")
                    time.sleep(1)

        threading.Thread(target=_loop, daemon=True, name=f"evbus-{self.service}").start()
        log.info("event consumer started for %s", self.service)

    def _dead_letter(self, group: str, msg_id: str, fields: dict, reason: str) -> None:
        try:
            self.redis.xadd(self.dead_stream, {**fields, "group": group, "orig_id": msg_id,
                                               "reason": reason}, maxlen=10000, approximate=True)
            log.error("event %s moved to %s (%s, group %s)", msg_id, self.dead_stream,
                      reason, group)
        finally:
            self.redis.xack(self.stream, group, msg_id)
            self.redis.delete(f"evdone:{group}:{msg_id}")


def setup_event_publisher(app, cfg) -> EventBus:
    """Give a service an EventBus (in ``app.extensions['bus']``) for publishing."""
    bus = EventBus(cfg.SERVICE_NAME, cfg)
    app.extensions["bus"] = bus
    return bus


def setup_event_subscriber(app, cfg, db, svc, register_handlers) -> EventBus:
    """Wire a service as an event subscriber: register its handlers, mount the
    ``/events/v1/ingest`` webhook (HTTP fan-out), and start the Redis consumer
    (no-op without Redis). The returned bus can also publish (chained events)."""
    bus = EventBus(cfg.SERVICE_NAME, cfg)
    register_handlers(bus, db, svc)
    app.register_blueprint(make_events_blueprint(bus))
    app.extensions["bus"] = bus
    bus.start_consumer()
    return bus


def make_events_blueprint(bus: EventBus) -> Blueprint:
    """Mount ``POST /events/v1/ingest`` so this service can receive HTTP fan-out.

    Internal-only: authenticated by the signed service token. The Gateway has no
    ``/events/`` route, so this webhook is never publicly reachable.
    """
    bp = Blueprint("events", __name__)

    @bp.post("/events/v1/ingest")
    def ingest():
        token = request.headers.get("X-Internal-Token", "")
        try:
            verify_service_token(token)
        except Exception:  # noqa: BLE001
            return error_payload("unauthorized", "invalid internal token"), 401
        body = request.get_json(silent=True) or {}
        try:
            event = Event(
                type=body["type"], payload=body.get("payload", {}),
                source=body.get("source", "?"),
                id=body.get("id", str(uuid.uuid4())), ts=body.get("ts", time.time()),
            )
        except KeyError:
            return error_payload("bad_request", "missing event type"), 400
        g.request_id = getattr(g, "request_id", event.id)
        bus.dispatch(event)
        return ok({"received": event.type})

    return bp
