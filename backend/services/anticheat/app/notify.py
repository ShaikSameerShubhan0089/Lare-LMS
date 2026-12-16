"""Deliver the auto-submit signal to the Exam Engine (east-west).

Uses stdlib urllib (no extra dependency), best-effort with a short timeout. In
production this would publish to the Redis Streams event bus and the Exam Engine
would consume it; the direct call is the synchronous equivalent for v1. Internal
call on the private network sets trusted service headers (the Gateway strips
these on inbound public traffic, so they cannot be spoofed from outside)."""
from __future__ import annotations

import logging

from lare_common.service_client import ServiceClient

log = logging.getLogger("lare-anticheat")

# Internal service context; in the monolith this is an in-process call.
_EXAM = ServiceClient("drive-anticheat", default_roles=["company_admin"], timeout=3)


def make_exam_autosubmit_trigger(exam_engine_url: str | None = None):
    # exam_engine_url is kept for compatibility; the Exam Engine is resolved by
    # its internal service key (EXAM_URL still overrides the HTTP address).
    def trigger(exam_session_id: str) -> None:
        try:
            _EXAM.post("drive-exam",
                       f"/drive/v1/exam-sessions/{exam_session_id}/force-submit",
                       {"reason": "anticheat"}, user_id="svc-anticheat")
            log.info("auto-submit delivered to exam engine: %s", exam_session_id)
        except Exception as exc:  # noqa: BLE001 — best-effort
            log.warning("auto-submit delivery failed for %s: %s", exam_session_id, exc)

    return trigger
