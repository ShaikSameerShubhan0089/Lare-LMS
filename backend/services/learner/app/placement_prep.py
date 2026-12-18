"""Company prep packs (with seniors' interview experiences) and group discussion sessions.

Packs: the placement cell writes one per company (selection process, aptitude
pattern, coding level, past questions, eligibility and readiness bar) and
publishes it for its college; platform staff can publish a pack for every
college. Seniors add interview experiences; staff approve them before others see them.

Group discussions: staff schedule a session on a topic (meeting link or room).
Students join up to the capacity. During the GD each student's browser
transcribes their own speech and sends it; afterwards AI scores every
participant's contribution and the moderator scores a rubric. The final mark is
70% moderator and 30% AI (either alone if only one exists)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound

from . import readiness, speech
from .models import CompanyPack, GdParticipant, GdSession, InterviewExperience, Learner

PLATFORM = ("super_admin", "company_admin")
PACK_STAFF = ("super_admin", "company_admin", "college_admin", "tpo", "trainer")
GD_STAFF = ("super_admin", "company_admin", "college_admin", "tpo", "trainer", "faculty", "hod")
RUBRIC = [("initiation", "Initiation"), ("content", "Content and ideas"), ("communication", "Communication"),
          ("listening", "Listening and building on others"), ("leadership", "Leadership and summarising")]
GD_TOPICS = [
    "Is artificial intelligence a threat to jobs?", "Work from home: boon or bane?",
    "Should India focus on manufacturing or services?", "Social media does more harm than good",
    "Cryptocurrency: future of money or a bubble?", "Is a college degree still necessary for a tech career?",
    "Electric vehicles in India: ready or not?", "Should coding be compulsory in schools?",
    "Startups vs. established companies for freshers", "Online education will replace classrooms",
    "Privacy vs. security in the digital age", "Is four-day work week practical in India?",
]


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _aware(d: datetime | None) -> datetime | None:
    return d.replace(tzinfo=timezone.utc) if d and d.tzinfo is None else d


def _learner(s: Session, user_id: str) -> Learner:
    lr = s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()
    if not lr:
        raise NotFound("No learner profile for this account", code="learner_not_found")
    return lr


def _staff_college(ident, wanted: str | None) -> str | None:
    """Platform staff choose any college (or none = every college); others only their own."""
    if ident.has_role(*PLATFORM):
        return wanted or None
    mine = list(ident.college_ids or [])
    if wanted and wanted not in mine:
        raise Forbidden("You can only do this for your own college", code="college_out_of_scope")
    if not (wanted or mine):
        raise Forbidden("Your account is not linked to a college", code="no_college")
    return wanted or mine[0]


def _staff_can(ident, college_id: str | None, created_by: str | None = None) -> bool:
    if ident.has_role(*PLATFORM):
        return True
    return bool(college_id and college_id in (ident.college_ids or [])) or created_by == ident.user_id


def _clean_list(items, keys: tuple[str, ...], limit: int = 40) -> list[dict]:
    out = []
    for x in (items or [])[:limit]:
        d = {k: (str(x.get(k)).strip()[:2000] if x.get(k) not in (None, "") else None) for k in keys}
        if any(d.values()):
            out.append(d)
    return out


# ---------------------------------------------------------------- packs
def pack_out(p: CompanyPack, full: bool = False) -> dict:
    d = {"id": p.id, "name": p.name, "college_id": p.college_id, "roles": p.roles or [], "package": p.package,
         "min_cgpa": p.min_cgpa, "branches": p.branches or [], "coding_level": p.coding_level,
         "status": p.status, "rounds": len(p.process or []), "questions": len(p.past_questions or []),
         "updated_at": p.updated_at.isoformat() if p.updated_at else None}
    if full:
        d.update(about=p.about, process=p.process or [], aptitude_pattern=p.aptitude_pattern or [],
                 coding_notes=p.coding_notes, past_questions=p.past_questions or [],
                 thresholds=p.thresholds or {})
    return d


def _apply_pack(p: CompanyPack, data, sent: set[str]) -> None:
    if "name" in sent and data.name:
        p.name = data.name.strip()
    for k in ("about", "package", "coding_notes"):
        if k in sent:
            setattr(p, k, (getattr(data, k) or "").strip() or None)
    if "coding_level" in sent:
        p.coding_level = data.coding_level
    if "min_cgpa" in sent:
        p.min_cgpa = data.min_cgpa
    if "roles" in sent:
        p.roles = [r.strip()[:128] for r in data.roles or [] if r.strip()][:20]
    if "branches" in sent:
        p.branches = sorted({b.strip().upper()[:16] for b in data.branches or [] if b.strip()})
    if "process" in sent:
        p.process = _clean_list(data.process, ("name", "detail"))
    if "aptitude_pattern" in sent:
        p.aptitude_pattern = [{"section": str(x.get("section") or "").strip()[:80],
                               "questions": int(x.get("questions") or 0), "minutes": int(x.get("minutes") or 0)}
                              for x in (data.aptitude_pattern or [])[:12] if str(x.get("section") or "").strip()]
    if "past_questions" in sent:
        p.past_questions = _clean_list(data.past_questions, ("round", "question", "hint"), 200)
    if "thresholds" in sent:
        keys = {"overall", *readiness.WEIGHTS}
        p.thresholds = {k: max(0, min(100, int(v))) for k, v in (data.thresholds or {}).items()
                        if k in keys and v not in (None, "")}
    if "status" in sent and data.status:
        p.status = data.status


def create_pack(s: Session, ident, data) -> dict:
    p = CompanyPack(college_id=_staff_college(ident, data.college_id), name=data.name.strip(),
                    created_by=ident.user_id, status="draft")
    _apply_pack(p, data, data.model_fields_set - {"name", "college_id"})
    s.add(p)
    s.flush()
    return pack_out(p, True)


def _pack(s: Session, pid: str) -> CompanyPack:
    p = s.get(CompanyPack, pid)
    if not p:
        raise NotFound("Company pack not found", code="pack_not_found")
    return p


def patch_pack(s: Session, ident, pid: str, data) -> dict:
    p = _pack(s, pid)
    if not _staff_can(ident, p.college_id, p.created_by):
        raise Forbidden("Not your college's pack", code="college_out_of_scope")
    _apply_pack(p, data, data.model_fields_set)
    s.flush()
    return pack_out(p, True)


def delete_pack(s: Session, ident, pid: str) -> None:
    p = _pack(s, pid)
    if not _staff_can(ident, p.college_id, p.created_by):
        raise Forbidden("Not your college's pack", code="college_out_of_scope")
    s.delete(p)


def list_packs(s: Session, ident) -> list[dict]:
    if ident.has_role("student") and not ident.has_role(*PACK_STAFF):
        lr = _learner(s, ident.user_id)
        rows = s.execute(select(CompanyPack).where(CompanyPack.status == "published")
                         .order_by(CompanyPack.name)).scalars().all()
        rows = [p for p in rows if not p.college_id or p.college_id == lr.college_id]
        r = readiness.compute_many(s, [lr]).get(lr.user_id)
        code = readiness.branch_codes(s, [lr]).get(lr.branch_id or "")
        return [dict(pack_out(p), me=readiness.against(p, lr, code, r) if r else None) for p in rows]
    rows = s.execute(select(CompanyPack).order_by(CompanyPack.name)).scalars().all()
    exp = dict(s.execute(select(InterviewExperience.pack_id, func.count(InterviewExperience.id)).where(
        InterviewExperience.status == "pending").group_by(InterviewExperience.pack_id)).all())
    return [dict(pack_out(p), pending_experiences=exp.get(p.id, 0), can_edit=_staff_can(ident, p.college_id, p.created_by))
            for p in rows if ident.has_role(*PLATFORM) or not p.college_id or p.college_id in (ident.college_ids or [])]


def exp_out(x: InterviewExperience, staff: bool) -> dict:
    return {"id": x.id, "pack_id": x.pack_id, "author": None if x.anonymous and not staff else x.author_name,
            "anonymous": x.anonymous, "year": x.year, "role": x.role, "result": x.result, "rounds": x.rounds or [],
            "tips": x.tips, "status": x.status, "at": x.created_at.isoformat() if x.created_at else None}


def get_pack(s: Session, ident, pid: str) -> dict:
    p = _pack(s, pid)
    staff = ident.has_role(*PACK_STAFF)
    if staff:
        if not (ident.has_role(*PLATFORM) or not p.college_id or p.college_id in (ident.college_ids or [])):
            raise NotFound("Company pack not found", code="pack_not_found")
        exps = s.execute(select(InterviewExperience).where(InterviewExperience.pack_id == p.id)
                         .order_by(InterviewExperience.created_at.desc())).scalars().all()
        return dict(pack_out(p, True), experiences=[exp_out(x, True) for x in exps],
                    can_edit=_staff_can(ident, p.college_id, p.created_by))
    lr = _learner(s, ident.user_id)
    if p.status != "published" or (p.college_id and p.college_id != lr.college_id):
        raise NotFound("Company pack not found", code="pack_not_found")
    exps = s.execute(select(InterviewExperience).where(
        InterviewExperience.pack_id == p.id,
        (InterviewExperience.status == "approved") | (InterviewExperience.user_id == ident.user_id))
        .order_by(InterviewExperience.created_at.desc())).scalars().all()
    r = readiness.compute_many(s, [lr]).get(lr.user_id)
    code = readiness.branch_codes(s, [lr]).get(lr.branch_id or "")
    return dict(pack_out(p, True), experiences=[exp_out(x, False) for x in exps],
                me=readiness.against(p, lr, code, r) if r else None, readiness=r)


def add_experience(s: Session, ident, pid: str, data) -> dict:
    lr = _learner(s, ident.user_id)
    p = _pack(s, pid)
    if p.status != "published" or (p.college_id and p.college_id != lr.college_id):
        raise NotFound("Company pack not found", code="pack_not_found")
    if s.execute(select(func.count(InterviewExperience.id)).where(
            InterviewExperience.user_id == ident.user_id, InterviewExperience.pack_id == pid)).scalar_one() >= 3:
        raise Conflict("You have already shared experiences for this company", code="too_many")
    x = InterviewExperience(pack_id=pid, user_id=ident.user_id, author_name=lr.full_name, anonymous=data.anonymous,
                            year=data.year, role=(data.role or "").strip() or None, result=data.result,
                            rounds=_clean_list(data.rounds, ("name", "detail"), 12),
                            tips=(data.tips or "").strip() or None, status="pending")
    s.add(x)
    s.flush()
    return exp_out(x, False)


def pending_experiences(s: Session, ident) -> list[dict]:
    rows = s.execute(select(InterviewExperience, CompanyPack).join(
        CompanyPack, CompanyPack.id == InterviewExperience.pack_id).where(
        InterviewExperience.status == "pending").order_by(InterviewExperience.created_at)).all()
    return [dict(exp_out(x, True), company=p.name) for x, p in rows
            if ident.has_role(*PLATFORM) or (p.college_id and p.college_id in (ident.college_ids or []))
            or not p.college_id]


def decide_experience(s: Session, ident, eid: str, decision: str) -> dict:
    x = s.get(InterviewExperience, eid)
    if not x:
        raise NotFound("Experience not found", code="experience_not_found")
    p = _pack(s, x.pack_id)
    if not (ident.has_role(*PLATFORM) or not p.college_id or p.college_id in (ident.college_ids or [])):
        raise Forbidden("Not your college's pack", code="college_out_of_scope")
    x.status, x.decided_by = decision, ident.user_id
    s.flush()
    return exp_out(x, True)


# ---------------------------------------------------------------- group discussions
def _end(g: GdSession) -> datetime:
    return _aware(g.starts_at) + timedelta(minutes=g.minutes)


def _phase(g: GdSession) -> str:
    if g.status in ("done", "cancelled"):
        return g.status
    now = _now()
    if now < _aware(g.starts_at):
        return "upcoming"
    return "live" if now < _end(g) else "ended"


def part_out(x: GdParticipant, staff: bool, done: bool) -> dict:
    d = {"id": x.id, "user_id": x.user_id, "name": x.name, "roll_no": x.roll_no,
         "speaking_sec": x.speaking_sec, "has_transcript": bool(x.transcript)}
    if staff or done:
        d.update(ai_scores=x.ai_scores or {}, ai_feedback=x.ai_feedback, mod_scores=x.mod_scores or {},
                 mod_feedback=x.mod_feedback, total=x.total, attended=x.attended)
    if staff:
        d["transcript"] = x.transcript
    return d


def gd_out(s: Session, g: GdSession, ident, staff: bool) -> dict:
    parts = s.execute(select(GdParticipant).where(GdParticipant.session_id == g.id)
                      .order_by(GdParticipant.joined_at)).scalars().all()
    mine = next((x for x in parts if x.user_id == ident.user_id), None)
    d = {"id": g.id, "topic": g.topic, "brief": g.brief, "college_id": g.college_id,
         "starts_at": _aware(g.starts_at).isoformat(), "ends_at": _end(g).isoformat(), "minutes": g.minutes,
         "capacity": g.capacity, "venue": g.venue, "status": g.status, "phase": _phase(g),
         "joined": len(parts), "moderator_id": g.moderator_id, "rubric": RUBRIC}
    show_link = staff or (mine and _phase(g) in ("upcoming", "live"))
    d["meet_link"] = g.meet_link if show_link else None
    if staff:
        d["participants"] = [part_out(x, True, g.status == "done") for x in parts]
        d["can_manage"] = _staff_can(ident, g.college_id, g.created_by) or g.moderator_id == ident.user_id
    else:
        d["me"] = part_out(mine, False, g.status == "done") if mine else None
        d["participants"] = [{"name": x.name} for x in parts]
    return d


def create_gd(s: Session, ident, data) -> dict:
    college = _staff_college(ident, data.college_id)
    starts = _aware(datetime.fromisoformat(data.starts_at.replace("Z", "+00:00")))
    if starts < _now() - timedelta(minutes=5):
        raise BadRequest("Pick a time in the future", code="bad_time")
    if data.meet_link and not data.meet_link.lower().startswith(("https://", "http://")):
        raise BadRequest("The meeting link must start with https://", code="bad_link")
    g = GdSession(college_id=college, topic=data.topic.strip(), brief=(data.brief or "").strip() or None,
                  starts_at=starts, minutes=data.minutes, capacity=data.capacity,
                  meet_link=(data.meet_link or "").strip() or None, venue=(data.venue or "").strip() or None,
                  moderator_id=data.moderator_id or ident.user_id, created_by=ident.user_id)
    s.add(g)
    s.flush()
    return gd_out(s, g, ident, True)


def _gd(s: Session, gid: str) -> GdSession:
    g = s.get(GdSession, gid)
    if not g:
        raise NotFound("Group discussion not found", code="gd_not_found")
    return g


def _must_manage(ident, g: GdSession) -> None:
    if not (_staff_can(ident, g.college_id, g.created_by) or g.moderator_id == ident.user_id):
        raise Forbidden("Only the moderator or the college's staff manage this GD", code="not_moderator")


def patch_gd(s: Session, ident, gid: str, data) -> dict:
    g = _gd(s, gid)
    _must_manage(ident, g)
    sent = data.model_fields_set
    if g.status == "done":
        raise Conflict("This GD is finished", code="gd_done")
    if "status" in sent and data.status == "cancelled":
        g.status = "cancelled"
    for k in ("topic", "brief", "venue", "meet_link"):
        if k in sent:
            v = (getattr(data, k) or "").strip() or None
            if k == "meet_link" and v and not v.lower().startswith(("https://", "http://")):
                raise BadRequest("The meeting link must start with https://", code="bad_link")
            if k == "topic" and not v:
                continue
            setattr(g, k, v)
    if "starts_at" in sent and data.starts_at:
        g.starts_at = _aware(datetime.fromisoformat(data.starts_at.replace("Z", "+00:00")))
    for k in ("minutes", "capacity"):
        if k in sent and getattr(data, k):
            setattr(g, k, getattr(data, k))
    s.flush()
    return gd_out(s, g, ident, True)


def list_gd(s: Session, ident) -> list[dict]:
    staff = ident.has_role(*GD_STAFF)
    rows = s.execute(select(GdSession).order_by(GdSession.starts_at.desc()).limit(300)).scalars().all()
    if staff:
        rows = [g for g in rows if ident.has_role(*PLATFORM) or g.moderator_id == ident.user_id
                or not g.college_id or g.college_id in (ident.college_ids or [])]
        return [gd_out(s, g, ident, True) for g in rows]
    lr = _learner(s, ident.user_id)
    joined = set(s.execute(select(GdParticipant.session_id).where(GdParticipant.user_id == ident.user_id)).scalars())
    out = []
    for g in rows:
        if g.college_id and g.college_id != lr.college_id:
            continue
        if g.id in joined or (g.status == "scheduled" and _end(g) > _now()):
            out.append(gd_out(s, g, ident, False))
    return out


def join_gd(s: Session, ident, gid: str) -> dict:
    lr = _learner(s, ident.user_id)
    g = _gd(s, gid)
    if g.college_id and g.college_id != lr.college_id:
        raise NotFound("Group discussion not found", code="gd_not_found")
    if _phase(g) != "upcoming":
        raise Conflict("Joining closes when the GD starts", code="gd_started")
    n = s.execute(select(func.count(GdParticipant.id)).where(GdParticipant.session_id == g.id)).scalar_one()
    if s.execute(select(GdParticipant.id).where(GdParticipant.session_id == g.id,
                                                GdParticipant.user_id == ident.user_id)).first():
        return gd_out(s, g, ident, False)
    if n >= g.capacity:
        raise Conflict("This GD is full", code="gd_full")
    s.add(GdParticipant(session_id=g.id, user_id=ident.user_id, name=lr.full_name, roll_no=lr.roll_no))
    s.flush()
    return gd_out(s, g, ident, False)


def leave_gd(s: Session, ident, gid: str) -> dict:
    g = _gd(s, gid)
    if _phase(g) != "upcoming":
        raise Conflict("You can leave only before the GD starts", code="gd_started")
    x = s.execute(select(GdParticipant).where(GdParticipant.session_id == g.id,
                                              GdParticipant.user_id == ident.user_id)).scalars().first()
    if x:
        s.delete(x)
        s.flush()
    return gd_out(s, g, ident, False)


def post_transcript(s: Session, ident, gid: str, data) -> dict:
    g = _gd(s, gid)
    x = s.execute(select(GdParticipant).where(GdParticipant.session_id == g.id,
                                              GdParticipant.user_id == ident.user_id)).scalars().first()
    if not x:
        raise Forbidden("Join the GD first", code="not_joined")
    now = _now()
    if now < _aware(g.starts_at) or now > _end(g) + timedelta(minutes=30) or g.status != "scheduled":
        raise Conflict("Your speech can be sent only during the GD", code="gd_not_live")
    x.transcript = (data.transcript or "").strip()[:20000]
    x.speaking_sec = max(0.0, min(float(g.minutes * 60), data.speaking_sec or 0))
    s.flush()
    return gd_out(s, g, ident, False)


def ai_score_gd(s: Session, ident, gid: str) -> dict:
    """Score every participant's contribution: AI when configured, measures otherwise."""
    g = _gd(s, gid)
    _must_manage(ident, g)
    parts = s.execute(select(GdParticipant).where(GdParticipant.session_id == g.id)).scalars().all()
    spoke = [x for x in parts if x.transcript]
    if not spoke:
        raise Conflict("No one has sent their speech yet", code="no_transcripts")
    total_words = sum(len(speech.words(x.transcript)) for x in spoke) or 1
    judged = speech.ai_json(
        "You assess a campus group discussion. For each participant, score from 0 to 100: content (relevant "
        "ideas, facts, examples), communication (clear, concise, polite) and teamwork (builds on others, "
        "invites views, summarises). Add one or two sentences of feedback each. Transcripts come from "
        "speech recognition and may have small errors: ignore them.",
        f"Topic: {g.topic}\n" + "\n".join(f"[{x.id}] {x.name}: {x.transcript[:3000]}" for x in spoke) +
        '\nReturn JSON only: {"participants": [{"id": "...", "content": 0, "communication": 0, '
        '"teamwork": 0, "feedback": "..."}]}', 1500) or {}
    by_id = {str(p.get("id")): p for p in judged.get("participants") or [] if isinstance(p, dict)}
    for x in spoke:
        m = speech.metrics(x.transcript, x.speaking_sec)
        share = len(speech.words(x.transcript)) / total_words
        fair = 1 / len(spoke)
        measured = {"participation": round(max(0, min(100, 100 * min(share, fair * 1.6) / (fair * 1.6))), 1),
                    "fillers": speech.filler_score(m["fillers_per_100"])}
        j = by_id.get(x.id)
        if j:
            sc = {k: speech.num(j.get(k)) for k in ("content", "communication", "teamwork")}
            sc = {k: v for k, v in sc.items() if v is not None}
            x.ai_feedback = str(j.get("feedback") or "").strip()[:800] or None
        else:
            sc = {"content": round(min(100, m["words"] / 3), 1),
                  "communication": round((measured["fillers"] + (speech.pace_score(m["wpm"]) or 70)) / 2, 1)}
            x.ai_feedback = None
        sc.update(measured)
        sc["overall"] = round(sum(sc.values()) / len(sc), 1)
        sc["ai"] = bool(j)
        x.ai_scores = sc
    s.flush()
    return gd_out(s, g, ident, True)


def score_participant(s: Session, ident, gid: str, pid: str, data) -> dict:
    g = _gd(s, gid)
    _must_manage(ident, g)
    x = s.get(GdParticipant, pid)
    if not x or x.session_id != g.id:
        raise NotFound("Participant not found", code="participant_not_found")
    keys = {k for k, _ in RUBRIC}
    x.mod_scores = {k: max(0, min(10, int(v))) for k, v in (data.scores or {}).items() if k in keys}
    x.mod_feedback = (data.feedback or "").strip() or None
    x.attended = data.attended
    s.flush()
    return gd_out(s, g, ident, True)


def complete_gd(s: Session, ident, gid: str) -> dict:
    g = _gd(s, gid)
    _must_manage(ident, g)
    if _phase(g) == "upcoming":
        raise Conflict("The GD has not started yet", code="gd_not_started")
    for x in s.execute(select(GdParticipant).where(GdParticipant.session_id == g.id)).scalars():
        if x.attended is False:
            x.total = None
            continue
        mod = (100 * sum(x.mod_scores.values()) / (10 * len(RUBRIC))) if x.mod_scores else None
        ai = (x.ai_scores or {}).get("overall")
        if mod is not None and ai is not None:
            x.total = round(0.7 * mod + 0.3 * ai, 1)
        else:
            x.total = round(mod if mod is not None else ai, 1) if (mod is not None or ai is not None) else None
    g.status = "done"
    s.flush()
    return gd_out(s, g, ident, True)


def topics() -> list[str]:
    return GD_TOPICS
