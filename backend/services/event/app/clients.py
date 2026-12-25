"""Calls to the shared platform services (auth, notification, files, AI,
assessment). All LMS-side or platform keys — never a Hire service.

Each call is a module-level function so tests can replace it."""
from __future__ import annotations

import logging
import os
import urllib.error

from lare_common.file_client import FileClient
from lare_common.service_client import ServiceClient

log = logging.getLogger("lare-wem")

_C = ServiceClient("lms-event", default_roles=["super_admin"], timeout=10)
_FILES = FileClient("lms-event")
APP_URL = os.getenv("APP_URL", os.getenv("PUBLIC_APP_URL", "")).rstrip("/")


def _data(resp):
    return (resp or {}).get("data") if isinstance(resp, dict) else None


# ---------------------------------------------------------------- auth
def ensure_staff_account(email: str, full_name: str, role: str, college_id: str,
                         branch_id: str | None = None) -> str | None:
    """Get-or-create the LMS (learn) account of a college staff member and give it
    its platform role (hod / faculty) bound to the college and, when the staff
    directory names one, to that department. Returns user id."""
    import secrets
    body = {"email": email, "full_name": full_name, "product": "learn",
            "password": secrets.token_urlsafe(24), "role": role, "college_id": college_id,
            "branch_id": branch_id}
    try:
        return (_data(_C.post("auth", "/auth/v1/admin/users", body)) or {}).get("id")
    except urllib.error.HTTPError as e:
        if e.code != 409:
            log.warning("staff account create failed: HTTP %s", e.code)
            return None
    except Exception:  # noqa: BLE001
        log.warning("staff account create failed", exc_info=True)
        return None
    # Already has an account: make sure it holds the role, without touching
    # anything else it holds.
    u = _find_user_row(email)
    if not u:
        return None
    _sync_role(u, role, college_id, branch_id, drop_hod=False)
    return u.get("id")


def sync_staff_role(email: str, college_id: str, is_hod: bool, branch_id: str | None) -> None:
    """Keep the sign-in role in step with the staff directory: an HOD holds
    `hod` bound to their department; when the HOD tick is removed the `hod`
    grant at this college goes and they keep `faculty` in their department."""
    u = _find_user_row(email)
    if u:
        _sync_role(u, "hod" if is_hod else "faculty", college_id, branch_id, drop_hod=not is_hod)


def _sync_role(u: dict, role: str, college_id: str, branch_id: str | None, *, drop_hod: bool) -> None:
    here = [x for x in u.get("assignments") or [] if x.get("college_id") == college_id]
    cur = next((x for x in here if x.get("role") == role), None)
    # Assign when missing, or re-bind to the directory's department. Never
    # re-assign without a department: that would clear an existing binding and
    # widen an HOD's or faculty member's reach to the whole college.
    if cur is None or (branch_id and cur.get("branch_id") != branch_id):
        try:
            _C.post("auth", "/auth/v1/roles/assign",
                    {"user_id": u["id"], "role": role, "college_id": college_id, "branch_id": branch_id})
        except Exception:  # noqa: BLE001
            log.warning("could not assign %s to %s", role, u.get("id"))
    if drop_hod and any(x.get("role") == "hod" for x in here):
        try:
            _C.post("auth", "/auth/v1/roles/unassign",
                    {"user_id": u["id"], "role": "hod", "college_id": college_id})
        except Exception:  # noqa: BLE001
            log.warning("could not remove hod from %s", u.get("id"))


def college_branches(college_id: str) -> list[dict] | None:
    """The college's departments (id, name, code) from the institution records,
    or None when they cannot be read."""
    try:
        rows = _data(_C.get("lms-institution", f"/lms/v1/colleges/{college_id}/branches"))
    except Exception:  # noqa: BLE001
        return None
    return rows if isinstance(rows, list) else None


def adopt_college(college_id: str, name: str, address: str | None, mou_ref: str | None,
                  branches: list[dict]) -> dict:
    """Create the partner college (same id, same department ids) when a college
    without an MOU signs it. Raises when the institution service refuses."""
    return _data(_C.post("lms-institution", "/lms/v1/internal/colleges/adopt",
                         {"id": college_id, "name": name, "address": address, "mou_ref": mou_ref,
                          "branches": branches})) or {}


def _find_user_row(email: str, product: str = "learn") -> dict | None:
    from urllib.parse import quote
    try:
        rows = _data(_C.get("auth", f"/auth/v1/admin/users?q={quote(email)}&product={product}")) or []
    except Exception:  # noqa: BLE001
        return None
    if isinstance(rows, dict):
        rows = rows.get("items") or rows.get("users") or []
    for u in rows:
        if (u.get("email") or "").lower() == email.lower():
            return u
    return None


def find_user(email: str, product: str = "learn") -> str | None:
    u = _find_user_row(email, product)
    return u.get("id") if u else None


def set_account_status(user_id: str, status: str) -> None:
    try:
        _C.post("auth", f"/auth/v1/admin/users/{user_id}/status", {"status": status})
    except Exception:  # noqa: BLE001
        log.warning("could not set account status for %s", user_id)


def student_session(email: str, full_name: str) -> dict:
    """Sign a student in after they proved the roster mailbox with our OTP:
    get-or-create their Learn account (student role) and return tokens."""
    return _data(_C.post("auth", "/auth/v1/internal/student-session",
                         {"email": email, "full_name": full_name})) or {}


# ---------------------------------------------------------------- email
def send_email(to: str, template_key: str, variables: dict) -> bool:
    try:
        _C.post("lare-notify", "/notify/v1/send", {
            "user_id": to, "template_key": template_key, "channel": "email",
            "variables": variables})
        return True
    except Exception:  # noqa: BLE001 — email is best effort; the action stands
        log.warning("email %s to recipient failed", template_key)
        return False


# ---------------------------------------------------------------- files
def file_meta(file_id: str, owner_id: str) -> dict | None:
    return _FILES.meta(file_id, requester_id=owner_id)


def file_download_url(file_id: str, owner_id: str) -> str | None:
    return _FILES.download_url(file_id, requester_id=owner_id)


# ---------------------------------------------------------------- AI
def ai_json(system: str, prompt: str, max_tokens: int = 800) -> dict | None:
    """One JSON reply from the configured AI, or None when AI is off or fails.
    Module-level so tests can replace it."""
    try:
        from lare_common.ai import build_client_from_env
        parsed, res = build_client_from_env().complete_json(
            system=system, messages=[{"role": "user", "content": prompt}], fallback=None, max_tokens=max_tokens)
        if parsed is None or getattr(res, "stub", True) or not isinstance(parsed, dict):
            return None
        return parsed
    except Exception:  # noqa: BLE001
        return None


def ai_project_focuses(title: str, problem: str, others: list[str]) -> list[str] | None:
    try:
        out = _data(_C.post("platform-ai", "/ai/v1/complete", {
            "prompt_key": "wem_project_focus", "purpose": "wem",
            "variables": {"title": title, "problem": problem, "others": "; ".join(others[:10])},
            "want_json": True, "json_fallback": {"focuses": []}}, roles=["super_admin"])) or {}
    except Exception:  # noqa: BLE001
        return None
    j = out.get("json") or out.get("data") or out
    focuses = j.get("focuses") if isinstance(j, dict) else None
    return [str(f) for f in focuses][:6] if focuses else None


# ---------------------------------------------------------------- quiz (assessment)
def quiz_start(assessment_id: str, user_id: str) -> dict:
    start = _data(_C.post("lms-assessment", f"/lms/v1/assessments/{assessment_id}/attempts",
                          {}, roles=["student"], user_id=user_id)) or {}
    try:  # shuffled per student (FR-EVAL-1 randomised order)
        full = _data(_C.get("lms-assessment", f"/lms/v1/assessments/{assessment_id}",
                            roles=["student"], user_id=user_id)) or {}
        if full.get("items"):
            start["items"] = full["items"]
    except Exception:  # noqa: BLE001
        pass
    return start


def quiz_submit(attempt_id: str, user_id: str, answers: dict) -> dict:
    return _data(_C.post("lms-assessment", f"/lms/v1/attempts/{attempt_id}/submit",
                         {"answers": answers}, roles=["student"], user_id=user_id)) or {}


def quiz_list() -> list:
    try:
        return _data(_C.get("lms-assessment", "/lms/v1/assessments")) or []
    except Exception:  # noqa: BLE001
        return []
