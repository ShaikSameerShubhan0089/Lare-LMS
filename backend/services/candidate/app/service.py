"""Candidate business logic: profile, portfolio, résumé parsing, applications.

LARE Drive is a standalone application — candidate data is created here and never
imported from the LMS."""
from __future__ import annotations

import secrets
import urllib.error
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import (
    BadRequest, Conflict, NotFound, TooManyRequests, Unauthorized,
)
from lare_common.security import new_id
from lare_common.service_client import ServiceClient

from .models import Application, Candidate, Education, Project, Skill

_COMPLETE_FIELDS = ("full_name", "email", "phone", "branch", "cgpa", "resume_file_id")

# East-west: Auth mints the passwordless student identity; Drive supplies the
# active drive to attend. Roles let the drive-list guard accept the call.
_AUTH = ServiceClient("drive-candidate", default_roles=["student"], timeout=10)
_DRIVE = ServiceClient("drive-candidate", default_roles=["company_admin"], timeout=10)

# Student ID suffix alphabet: no 0/O or 1/I, so IDs read back unambiguously.
_SID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class CandidateService:
    # ---------- public "Attend Drive" registration ----------
    def _active_drive(self) -> dict:
        """The single currently-open drive students attend. If several are open,
        the most recently created one wins; if none, registration is closed."""
        resp = _DRIVE.get("drive-core", "/drive/v1/drives?status=open&limit=50")
        drives = (resp or {}).get("data") or []
        if not drives:
            raise Conflict("No drive is open for registration right now.",
                           code="no_active_drive")
        return drives[0]

    def _next_student_id(self, s: Session) -> str:
        """Readable but unguessable Student ID: LARE-<year>-<6 random chars>.

        IDs are random, not sequential, so one cannot be derived from another.
        (Signing back in also needs a code emailed to the registered address.)"""
        year = datetime.now(tz=timezone.utc).year
        for _ in range(10):
            suffix = "".join(secrets.choice(_SID_ALPHABET) for _ in range(6))
            sid = f"LARE-{year}-{suffix}"
            if s.execute(select(Candidate.id).where(
                    Candidate.student_id == sid)).scalar_one_or_none() is None:
                return sid
        raise Conflict("Could not allocate a Student ID; please retry.",
                       code="student_id_alloc")

    # ---------- walk-in sign-in (no emailed code) ----------
    # Identity check: a NEW email registers straight away; an email that is
    # already registered must give the same phone number as before; signing
    # back in needs Student ID + that phone number. No email is sent at any
    # step — the only drive email a student gets is the shortlist one.
    _BAD_RESUME = "Student ID and phone number don't match our records."

    @staticmethod
    def _auth_call(path: str, payload: dict) -> dict:
        """Call Auth and turn its 4xx into a clean error for our caller, instead
        of a 500 from the raw urllib HTTPError."""
        try:
            resp = _AUTH.post("auth", path, payload)
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                raise Conflict(
                    "This email already has a LARE Hire account. Sign in at "
                    "/hire/login with your password instead.", code="account_exists") from exc
            if exc.code == 429:
                raise TooManyRequests("Too many code attempts. Wait 15 minutes and try again.",
                                      code="otp_attempts_exceeded") from exc
            if exc.code in (400, 401, 403):
                raise Unauthorized("This email can't be used for drive registration.",
                                   code="identity_rejected") from exc
            raise
        return (resp or {}).get("data") or {}

    @staticmethod
    def _phone10(v: str | None) -> str:
        """Canonical mobile number: the last 10 digits, so "+91 98765 43210",
        "919876543210" and "9876543210" are the same phone."""
        return "".join(ch for ch in (v or "") if ch.isdigit())[-10:]

    @classmethod
    def _same_phone(cls, a: str | None, b: str | None) -> bool:
        pa = cls._phone10(a)
        return len(pa) == 10 and pa == cls._phone10(b)

    @staticmethod
    def _drive_out(drive: dict | None) -> dict | None:
        if not drive:
            return None
        return {"id": drive.get("id"), "title": drive.get("title"),
                "company_name": drive.get("company_name")}

    def attend(self, s: Session, data) -> dict:
        """Register a walk-in student for the active drive and issue a Student ID."""
        drive = self._active_drive()
        full_name = f"{data.first_name} {data.last_name}".strip()
        email = data.email.strip().lower()

        existing = s.execute(select(Candidate).where(
            func.lower(Candidate.email) == email)).scalars().first()
        if existing is not None:
            # Returning walk-in (e.g. a new drive): the phone on file proves it's them.
            if not self._same_phone(existing.phone, data.phone):
                raise Conflict(
                    "This email is already registered with a different phone number. "
                    "Use the phone number you registered with.", code="phone_mismatch")
            try:
                ident = self._auth_call("/auth/v1/internal/drive-session",
                                        {"user_id": existing.user_id, "code": data.code})
            except Unauthorized as exc:
                if data.code:
                    raise Unauthorized("That code is wrong or has expired. Check the latest "
                                       "email, or ask for a new code.", code="invalid_code") from exc
                raise
            if ident.get("code_required"):
                # Email + phone are not proof enough: the code emailed to the
                # account is. Nothing changes until it is entered.
                return self._code_step(ident), None, {}
        else:
            ident = self._auth_call("/auth/v1/internal/drive-register",
                                    {"email": email, "full_name": full_name})
        user_id = ident.get("user_id")
        if not user_id:
            raise BadRequest("Could not create your registration identity.",
                             code="identity_failed")
        # Store the candidate record (idempotent on the auth user).
        cand = self.get_or_create(s, user_id)
        cand.first_name, cand.last_name = data.first_name, data.last_name
        cand.full_name, cand.email = full_name, email
        cand.roll_number = data.roll_number
        # A phone number identifies one candidate (matched on its last 10
        # digits, so older records stored with a country code still count).
        phone = self._phone10(data.phone)
        dup = s.execute(
            select(Candidate).where(Candidate.phone.like(f"%{phone}"),
                                    Candidate.user_id != user_id)
        ).scalars().first()
        if dup:
            raise Conflict("This phone number is already registered.", code="phone_taken")
        cand.phone = phone
        if not cand.student_id:
            cand.student_id = self._next_student_id(s)
        s.flush()
        return {
            "student_id": cand.student_id, "user_id": user_id,
            "full_name": full_name, "email": email,
            "roll_number": cand.roll_number,
            "drive": self._drive_out(drive),
            "access_token": ident.get("access_token"),
            "refresh_token": ident.get("refresh_token"),
            "expires_in": ident.get("expires_in"),
        }, user_id, drive

    @staticmethod
    def _code_step(ident: dict) -> dict:
        out = {"code_required": True, "email_hint": ident.get("email_hint")}
        if ident.get("dev_code"):
            out["dev_code"] = ident["dev_code"]
        return out

    def resume(self, s: Session, student_id: str, phone: str, code: str | None = None) -> dict:
        """Sign back in with Student ID + the registered phone number."""
        cand = s.execute(select(Candidate).where(
            Candidate.student_id == student_id.strip().upper())).scalar_one_or_none()
        # Same error whether the ID is unknown or the phone is wrong.
        if not cand or not self._same_phone(cand.phone, phone):
            raise Unauthorized(self._BAD_RESUME, code="invalid_resume")
        try:
            ident = self._auth_call("/auth/v1/internal/drive-session",
                                    {"user_id": cand.user_id, "code": code})
        except Unauthorized as exc:
            if code:
                raise Unauthorized("That code is wrong or has expired. Check the latest email, "
                                   "or ask for a new code.", code="invalid_code") from exc
            raise Unauthorized(self._BAD_RESUME, code="invalid_resume") from exc
        if ident.get("code_required"):
            return self._code_step(ident)
        drive = None
        try:
            drive = self._active_drive()
        except Conflict:
            pass
        return {
            "student_id": cand.student_id, "user_id": cand.user_id,
            "full_name": cand.full_name, "email": cand.email,
            "roll_number": cand.roll_number,
            "drive": self._drive_out(drive),
            "access_token": ident.get("access_token"),
            "refresh_token": ident.get("refresh_token"),
            "expires_in": ident.get("expires_in"),
        }

    def get_or_create(self, s: Session, user_id: str) -> Candidate:
        cand = s.execute(
            select(Candidate).where(Candidate.user_id == user_id)
        ).scalar_one_or_none()
        if cand is None:
            cand = Candidate(id=new_id(), user_id=user_id)
            s.add(cand)
            s.flush()
        return cand

    def resolve(self, s: Session, user_ids: list[str]) -> dict:
        """Batch user_id -> {full_name, email, roll_number} for the recruiter UI,
        so drive marks sheets show real people instead of UUIDs."""
        ids = [i for i in dict.fromkeys(user_ids) if i]
        if not ids:
            return {}
        rows = s.execute(select(Candidate).where(Candidate.user_id.in_(ids))).scalars().all()
        out = {}
        for c in rows:
            name = c.full_name or (f"{c.first_name or ''} {c.last_name or ''}".strip() or None)
            out[c.user_id] = {"full_name": name, "email": c.email,
                              "roll_number": c.roll_number,
                              "phone": c.phone, "student_id": c.student_id}
        return out

    def get_by_id(self, s: Session, cid: str) -> Candidate:
        cand = s.get(Candidate, cid)
        if not cand:
            raise NotFound("Candidate not found", code="candidate_not_found")
        return cand

    def update_profile(self, s: Session, user_id: str, data) -> Candidate:
        cand = self.get_or_create(s, user_id)
        for f in ("full_name", "email", "phone", "branch", "cgpa"):
            v = getattr(data, f)
            if v is not None:
                setattr(cand, f, v)
        s.flush()
        return cand

    def set_resume(self, s: Session, user_id: str, resume_file_id: str) -> Candidate:
        cand = self.get_or_create(s, user_id)
        cand.resume_file_id = resume_file_id
        s.flush()
        return cand

    def apply_parsed(self, s: Session, user_id: str, parsed: dict) -> Candidate:
        """Apply AI-parsed resume fields onto the candidate profile."""
        cand = self.get_or_create(s, user_id)
        if parsed.get("cgpa") is not None:
            try:
                cand.cgpa = float(parsed["cgpa"])
            except (TypeError, ValueError):
                pass
        skills = parsed.get("skills") or []
        if skills:
            for sk in s.execute(select(Skill).where(Skill.candidate_id == cand.id)).scalars().all():
                s.delete(sk)
            for name in skills:
                if name:
                    s.add(Skill(id=new_id(), candidate_id=cand.id, skill=str(name), level="parsed"))
        s.flush()
        return cand

    def search(self, s: Session, q: str, limit: int = 10) -> list[dict]:
        from sqlalchemy import func
        like = f"%{q.lower()}%"
        rows = s.execute(
            select(Candidate).where(
                func.lower(Candidate.full_name).like(like)
                | func.lower(Candidate.branch).like(like)
            ).limit(limit)
        ).scalars().all()
        return [{"type": "candidate", "id": c.user_id, "title": c.full_name or c.user_id,
                 "subtitle": c.branch or "", "status": c.college_id or ""} for c in rows]

    def set_photo(self, s: Session, user_id: str, photo_file_id: str) -> Candidate:
        cand = self.get_or_create(s, user_id)
        cand.photo_file_id = photo_file_id
        s.flush()
        return cand

    def add_education(self, s: Session, user_id: str, data) -> Education:
        cand = self.get_or_create(s, user_id)
        e = Education(id=new_id(), candidate_id=cand.id, degree=data.degree,
                      institution=data.institution, year=data.year, score=data.score)
        s.add(e)
        s.flush()
        return e

    def add_project(self, s: Session, user_id: str, data) -> Project:
        cand = self.get_or_create(s, user_id)
        p = Project(id=new_id(), candidate_id=cand.id, title=data.title,
                    description=data.description, repo_url=data.repo_url)
        s.add(p)
        s.flush()
        return p

    def apply(self, s: Session, user_id: str, data) -> Application:
        cand = self.get_or_create(s, user_id)
        dup = s.execute(
            select(Application).where(
                Application.candidate_id == cand.id, Application.drive_id == data.drive_id)
        ).scalar_one_or_none()
        if dup:
            raise Conflict("Already applied to this drive", code="already_applied")
        snapshot = {"branch": cand.branch, "cgpa": cand.cgpa,
                    "completeness": self._completeness(cand)}
        app = Application(id=new_id(), candidate_id=cand.id, drive_id=data.drive_id,
                          drive_role_id=data.drive_role_id, eligibility_snapshot=snapshot)
        s.add(app)
        s.flush()
        return app

    def applications(self, s: Session, user_id: str) -> list[dict]:
        cand = self.get_or_create(s, user_id)
        rows = s.execute(
            select(Application).where(Application.candidate_id == cand.id)
        ).scalars().all()
        return [{"id": a.id, "drive_id": a.drive_id, "drive_role_id": a.drive_role_id,
                 "status": a.status, "applied_at": a.applied_at.isoformat()} for a in rows]

    def _completeness(self, cand: Candidate) -> int:
        filled = sum(1 for f in _COMPLETE_FIELDS if getattr(cand, f) not in (None, ""))
        return round(filled * 100 / len(_COMPLETE_FIELDS))

    def profile_out(self, s: Session, cand: Candidate) -> dict:
        edu = s.execute(select(Education).where(Education.candidate_id == cand.id)).scalars().all()
        skills = s.execute(select(Skill).where(Skill.candidate_id == cand.id)).scalars().all()
        projects = s.execute(select(Project).where(Project.candidate_id == cand.id)).scalars().all()
        return {
            "id": cand.id, "user_id": cand.user_id, "learner_id": cand.learner_id,
            "full_name": cand.full_name, "email": cand.email, "phone": cand.phone,
            "branch": cand.branch, "cgpa": cand.cgpa, "college_id": cand.college_id,
            "resume_file_id": cand.resume_file_id, "photo_file_id": cand.photo_file_id,
            "completeness": self._completeness(cand),
            "education": [{"degree": e.degree, "institution": e.institution,
                           "year": e.year, "score": e.score} for e in edu],
            "skills": [{"skill": sk.skill, "level": sk.level} for sk in skills],
            "projects": [{"title": p.title, "description": p.description,
                          "repo_url": p.repo_url} for p in projects],
        }
