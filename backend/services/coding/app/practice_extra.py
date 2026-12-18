"""Practice extras: editorials, step-by-step AI hints, and the judge the LMS
contest service calls.

Hints come one level at a time and in order: 1 the idea, 2 the approach,
3 pseudo-code. They never contain runnable code. When the AI is unavailable,
hints are cut from the problem's editorial, or fall back to general advice for
the problem's skill.

A student sees a problem's editorial once they have submitted at least once
on it. Contest-only problems have no hints or editorials until a setter
releases them to the practice bank."""
from __future__ import annotations

import logging
import re

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound

from .models import CodingSession, CodingSubmission, Editorial, HintUse, Problem

log = logging.getLogger("lare-coding")

LEVELS = {1: "idea", 2: "approach", 3: "pseudo-code"}

_SKILL_HINTS = {
    "arrays": ["Think about what you need to remember as you walk the array once.",
               "A single pass with a running value (sum, max, count) or two pointers often avoids a nested loop.",
               "1. Initialise the running value\n2. For each element, update it\n3. Output the result"],
    "strings": ["Look at the characters one at a time and decide what each one changes.",
                "A frequency count (dictionary or array of 26) or two pointers usually solves it in one pass.",
                "1. Build a count or pointer state\n2. Walk the string updating it\n3. Read the answer from the state"],
    "dp": ["Can the answer for size n be built from answers for smaller sizes?",
           "Define dp[i] as the best answer for the first i items and find how dp[i] depends on earlier entries.",
           "1. dp[0] = base case\n2. For i in 1..n: dp[i] = best over choices using dp[j < i]\n3. Answer is dp[n]"],
}
_GENERIC = ["Work through the sample input by hand and notice what you repeat.",
            "Write the brute-force approach first, then look for repeated work you can store and reuse.",
            "1. Read the input\n2. Compute the answer step by step, storing what you reuse\n3. Print the result"]


# ---------------------------------------------------------------- judge (contest service)
def run_case(executor, language: str, code: str, stdin: str, timeout: int, mem_mb: int):
    try:
        return executor.run(language, code, stdin, timeout, mem_mb=mem_mb)
    except TypeError:  # an executor without memory limits
        return executor.run(language, code, stdin, timeout)


def judge(svc, s: Session, problem_id: str, language: str, code: str) -> dict:
    from .service import _norm

    p = svc.get_problem(s, problem_id)
    if language not in (p.languages or ["python"]):
        raise BadRequest("Language not allowed for this problem", code="language_not_allowed")
    passed, max_ms, detail = 0, 0, []
    for i, case in enumerate(p.hidden_cases or []):
        r = run_case(svc.executor, language, code, case.get("input", ""),
                     min(svc.timeout, p.time_limit_sec), getattr(p, "memory_limit_mb", 256))
        ok = (not r.timed_out and r.exit_code == 0
              and _norm(r.stdout) == _norm(case.get("expected", "")))
        passed += ok
        max_ms = max(max_ms, int(r.time_ms or 0))
        detail.append({"case": i + 1, "passed": ok, "timed_out": r.timed_out, "time_ms": r.time_ms})
    total = len(p.hidden_cases or [])
    score = round(p.max_score * passed / total, 2) if total else 0.0
    verdict = "accepted" if total and passed == total else ("partial" if passed else "wrong")
    return {"score": score, "max_score": p.max_score, "cases_passed": passed, "total_cases": total,
            "max_time_ms": max_ms, "time_limit_ms": p.time_limit_sec * 1000,
            "verdict": verdict, "detail": detail}


def bank(s: Session, q: str) -> list[dict]:
    stmt = select(Problem).where(or_(Problem.practice.is_(True), Problem.contest_only.is_(True)))
    if q.strip():
        stmt = stmt.where(Problem.title.ilike(f"%{q.strip()}%"))
    rows = s.execute(stmt.order_by(Problem.difficulty, Problem.title).limit(100)).scalars().all()
    return [{"id": p.id, "title": p.title, "skill": p.skill, "difficulty": p.difficulty,
             "languages": p.languages, "max_score": p.max_score,
             "contest_only": bool(p.contest_only),
             "has_editorial": s.get(Editorial, p.id) is not None} for p in rows]


def statements(svc, s: Session, ids: list[str]) -> list[dict]:
    out = []
    for pid in ids[:20]:
        p = s.get(Problem, pid)
        if p and (p.practice or p.contest_only):
            d = svc.problem_for_candidate(p)
            d.update(skill=p.skill, difficulty=p.difficulty)
            out.append(d)
    return out


def set_contest_only(s: Session, pid: str, flag: bool) -> dict:
    p = s.get(Problem, pid)
    if not p or not (p.practice or p.contest_only):
        raise NotFound("Practice problem not found", code="problem_not_found")
    p.contest_only = flag
    s.flush()
    return {"id": p.id, "contest_only": p.contest_only}


# ---------------------------------------------------------------- editorials
def editorial_out(e: Editorial) -> dict:
    return {"problem_id": e.problem_id, "approach": e.approach, "complexity": e.complexity,
            "solution_code": e.solution_code, "language": e.language, "video_url": e.video_url,
            "updated_at": e.updated_at.isoformat() if e.updated_at else None}


def put_editorial(s: Session, user_id: str, pid: str, data) -> dict:
    p = s.get(Problem, pid)
    if not p or not (p.practice or p.contest_only):
        raise NotFound("Practice problem not found", code="problem_not_found")
    video = (data.video_url or "").strip() or None
    if video and not re.match(r"^https?://", video, re.I):
        raise BadRequest("Video link must start with http:// or https://", code="bad_video_url")
    e = s.get(Editorial, pid) or Editorial(problem_id=pid)
    e.approach, e.complexity = data.approach.strip(), (data.complexity or "").strip() or None
    e.solution_code, e.language = data.solution_code or None, data.language or None
    e.video_url, e.updated_by = video, user_id
    from datetime import datetime, timezone
    e.updated_at = datetime.now(tz=timezone.utc)
    s.add(e)
    s.flush()
    return editorial_out(e)


def _has_submitted(s: Session, user_id: str, pid: str) -> bool:
    return s.execute(select(CodingSubmission.id).join(
        CodingSession, CodingSession.id == CodingSubmission.coding_session_id).where(
        CodingSession.candidate_id == user_id, CodingSession.problem_id == pid,
        CodingSession.kind == "practice").limit(1)).first() is not None


def get_editorial(s: Session, user_id: str, pid: str, staff: bool) -> dict:
    p = s.get(Problem, pid)
    e = s.get(Editorial, pid)
    if not p or not e:
        raise NotFound("No editorial for this problem yet", code="editorial_not_found")
    if not staff:
        if p.contest_only:
            raise NotFound("No editorial for this problem yet", code="editorial_not_found")
        if not _has_submitted(s, user_id, pid):
            raise Forbidden("Submit an attempt first to unlock the editorial", code="editorial_locked")
    return editorial_out(e)


# ---------------------------------------------------------------- hints
def hints(s: Session, pid: str, user_id: str) -> list[dict]:
    rows = s.execute(select(HintUse).where(HintUse.user_id == user_id, HintUse.problem_id == pid)
                     .order_by(HintUse.level)).scalars().all()
    return [{"level": h.level, "label": LEVELS[h.level], "text": h.text} for h in rows]


def _fallback_hint(s: Session, p: Problem, level: int) -> str:
    e = s.get(Editorial, p.id)
    if e and e.approach:
        sentences = re.split(r"(?<=[.!?])\s+", e.approach.strip())
        if level == 1:
            return sentences[0]
        if level == 2:
            return " ".join(sentences[:3]) + (f" Target complexity: {e.complexity}." if e.complexity else "")
    return _SKILL_HINTS.get((p.skill or "").strip().lower(), _GENERIC)[level - 1]


def _ai_hint(p: Problem, level: int, code: str, language: str, earlier: list[str]) -> str | None:
    what = {1: "the key idea or observation only, in one or two sentences",
            2: "the approach: the algorithm and data structure, and the target time complexity, in a short paragraph",
            3: "language-neutral pseudo-code as numbered steps (no real code in any language)"}[level]
    system = ("You are a coding mentor. Give ONE hint at the requested level. Never give a full "
              "solution, never write runnable code, and do not repeat earlier hints.")
    prompt = (f"Problem: {p.statement[:3000]}\n\nStudent's current {language} code:\n{(code or '')[:1500]}\n\n"
              f"Earlier hints: {earlier or 'none'}\n\nGive {what}. Return JSON only: {{\"hint\": \"...\"}}")
    try:
        from lare_common.ai import build_client_from_env
        client = build_client_from_env()
        parsed, res = client.complete_json(system=system, messages=[{"role": "user", "content": prompt}],
                                           fallback={}, max_tokens=350)
        hint = (parsed or {}).get("hint")
        if not hint or getattr(res, "stub", True):
            return None
        return str(hint).strip()[:3500]
    except Exception:  # noqa: BLE001
        log.warning("AI hint failed; using fallback")
        return None


def hint(svc, s: Session, sid: str, user_id: str, level: int, code: str) -> dict:
    if level not in LEVELS:
        raise BadRequest("Hint level must be 1, 2 or 3", code="bad_hint_level")
    cs = s.get(CodingSession, sid)
    if not cs or cs.candidate_id != user_id:
        raise NotFound("Coding session not found", code="coding_session_not_found")
    if cs.kind != "practice":
        raise Forbidden("Hints are for practice only", code="hints_practice_only")
    p = svc.get_problem(s, cs.problem_id)
    if p.contest_only:
        raise Forbidden("Hints are not available for contest problems", code="hints_contest_problem")
    have = {h.level: h for h in s.execute(select(HintUse).where(
        HintUse.user_id == user_id, HintUse.problem_id == p.id)).scalars()}
    if level in have:
        h = have[level]
        return {"level": level, "label": LEVELS[level], "text": h.text, "ai": h.ai_generated}
    if level > 1 and (level - 1) not in have:
        raise Conflict("Take the earlier hint first", code="hint_out_of_order")
    earlier = [have[k].text for k in sorted(have)]
    text = _ai_hint(p, level, code or cs.draft_code, cs.language, earlier)
    ai = text is not None
    text = text or _fallback_hint(s, p, level)
    s.add(HintUse(coding_session_id=sid, user_id=user_id, problem_id=p.id, level=level,
                  text=text, ai_generated=ai))
    s.flush()
    return {"level": level, "label": LEVELS[level], "text": text, "ai": ai}
