"""Aptitude practice beyond the ladder.

* Speed trainer: a timed set from one topic; each question has a target time,
  and the result shows seconds per question against it.
* Company-pattern mocks: section counts, time and cut-off modelled on publicly
  reported campus test patterns; the best score per pattern gives a readiness
  view against that company's cut-off.
* Weekly test: the same questions for everyone in an ISO week, one attempt;
  national and college leaderboards rank by score, then time.
* Error log: every wrong answer is kept and comes back in retries until it is
  answered correctly.
* Concepts: a short summary and shortcuts per topic, plus video links added by
  trainers.
* Writing practice: email and paragraph tasks graded by AI, or by rules when
  AI is off.

Questions come from authored MCQs tagged with the topic and from the built-in
generator (``aptitude_gen``), so every feature works without AI.
"""
from __future__ import annotations

import hashlib
import random
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound

from . import aptitude_gen as gen
from . import assignments as _asg
from .aptitude import SECTIONS, STAFF, TOPICS, _key
from .models import AptitudeError, AptitudeTest, TopicVideo, WritingAttempt

GRACE_S = 60
TARGET_S = {"quant": 60, "logical": 45, "verbal": 35}
WEEKLY = {"count": 20, "minutes": 25}
SECTION_TOPICS = {sec: [_key(n) for n in names if gen.has_template(_key(n))] for sec, (_l, names) in SECTIONS.items()}

# Modelled on publicly reported patterns; the company pack has the latest details.
PATTERNS = {
    "general": {"name": "General campus aptitude", "minutes": 40, "cutoff": 60,
                "sections": {"quant": 10, "logical": 10, "verbal": 10}},
    "tcs-nqt": {"name": "TCS NQT style", "minutes": 50, "cutoff": 65,
                "sections": {"quant": 10, "logical": 10, "verbal": 10}},
    "infosys": {"name": "Infosys style", "minutes": 55, "cutoff": 65,
                "sections": {"quant": 10, "logical": 12, "verbal": 12}},
    "wipro": {"name": "Wipro style", "minutes": 45, "cutoff": 60,
              "sections": {"quant": 8, "logical": 8, "verbal": 10}},
    "accenture": {"name": "Accenture style", "minutes": 45, "cutoff": 60,
                  "sections": {"quant": 10, "logical": 10, "verbal": 10}},
    "cognizant": {"name": "Cognizant style", "minutes": 45, "cutoff": 60,
                  "sections": {"quant": 10, "logical": 10, "verbal": 8}},
    "capgemini": {"name": "Capgemini style", "minutes": 50, "cutoff": 60,
                  "sections": {"quant": 10, "logical": 10, "verbal": 10}},
}

CONCEPTS = {
    "percentages": ("x% of y equals y% of x. A rise of a% then a fall of b% gives a net change of a - b - ab/100.",
                    ["10% is a shift of the decimal point; build 15% as 10% + 5%.",
                     "Successive changes: a + b + ab/100 (use minus signs for falls).",
                     "If A is r% more than B, B is r/(100 + r) x 100% less than A."]),
    "profit-and-loss": ("Profit and loss are percentages of the cost price; discount is a percentage of the marked price.",
                        ["SP = CP x (100 + P%)/100.", "Marked price = SP x 100/(100 - discount%).",
                         "Same SP, x% profit on one and x% loss on the other: always a loss of x²/100 %."]),
    "simple-and-compound-interest": ("SI = PRT/100. CI = P(1 + R/100)^T - P.",
                                     ["For two years, CI - SI = P(R/100)².", "Money doubles in SI in 100/R years.",
                                      "Rule of 72: CI doubles money in about 72/R years."]),
    "ratio-and-proportion": ("Split a total in a:b by giving each share total x part/(a + b).",
                             ["Combine a:b and b:c by making the b terms equal.", "If a/b = c/d then ad = bc."]),
    "averages": ("Average = sum / count. Adding a number changes the sum, then divide by the new count.",
                 ["New average = old + (new value - old average)/(n + 1).",
                  "Average of consecutive numbers is the middle number."]),
    "mixtures-and-alligations": ("Alligation gives the ratio in which two strengths mix to reach a mean strength.",
                                 ["Ratio = (higher - mean) : (mean - lower).", "Works for prices and speeds too."]),
    "time-and-work": ("Work per day is 1/days. Add rates for people working together.",
                      ["Two people: ab/(a + b) days.", "Use the LCM of the days as total work to avoid fractions."]),
    "pipes-and-cisterns": ("Filling pipes add rate, emptying pipes subtract it.",
                           ["Net time = 1/(1/a + 1/b - 1/c).", "Use the LCM of the hours as tank capacity."]),
    "time-speed-and-distance": ("Distance = speed x time. Convert km/h to m/s by multiplying by 5/18.",
                                ["Average speed for equal distances: 2ab/(a + b).",
                                 "A train crossing a pole covers its own length; a platform adds its length."]),
    "boats-and-streams": ("Downstream speed = boat + stream; upstream = boat - stream.",
                          ["Boat speed = (down + up)/2; stream speed = (down - up)/2."]),
    "permutations-and-combinations": ("Arrangements (order matters) use nPr; selections use nCr.",
                                      ["nCr = nC(n - r).", "Circular arrangements of n: (n - 1)!."]),
    "probability": ("Probability = favourable outcomes / total outcomes.",
                    ["Two dice: 36 outcomes; sum 7 is the most likely (6 ways).",
                     "P(at least one) = 1 - P(none)."]),
    "mensuration": ("Know the formulas for perimeter, area and volume of the common shapes.",
                    ["Circle area pi r², cylinder volume pi r²h, cone one third of that.",
                     "Use pi = 22/7 when the radius is a multiple of 7."]),
    "number-system": ("Divisibility rules and cycles of unit digits solve most questions.",
                      ["Unit digits of powers repeat every 4.", "Divisible by 9: digit sum divisible by 9.",
                       "Divisible by 11: alternating digit sum divisible by 11."]),
    "hcf-and-lcm": ("HCF x LCM = product of the two numbers.",
                    ["HCF of fractions = HCF of numerators / LCM of denominators."]),
    "data-interpretation": ("Read the units first, then compute only what the question asks.",
                            ["Percent change = (new - old)/old x 100.", "Round early to compare options quickly."]),
    "number-series": ("Look at differences, then ratios, then squares and cubes.",
                      ["If differences are not constant, take differences of differences.",
                       "Alternate terms may follow two separate series."]),
    "coding-decoding": ("Find how each letter moves; usually a fixed shift or a reversal.",
                        ["Write A=1 ... Z=26 to see shifts quickly.", "EJOTY marks 5, 10, 15, 20, 25."]),
    "direction-sense": ("Draw the path. Left of north is west; right of north is east.",
                        ["Straight-line distance uses Pythagoras.", "Shadows in the morning fall to the west."]),
    "clocks-and-calendars": ("Hands angle = |30H - 5.5M|. Days move on by (days mod 7).",
                             ["An ordinary year adds 1 odd day, a leap year 2.",
                              "The hands overlap 11 times in 12 hours."]),
    "ranking-and-order": ("Position from right = total - position from left + 1.",
                          ["Total = left position + right position - 1."]),
    "blood-relations": ("Draw a family tree: generations up and down, spouses side by side.",
                        ["Mark gender with + and - to avoid mistakes."]),
    "syllogisms": ("Draw Venn diagrams; a conclusion follows only if it is true in every diagram.",
                   ["'All A are B' does not mean 'All B are A'.", "Two 'some' statements give no definite conclusion."]),
}

_DATE_RX = r"\b(\d{1,2}(st|nd|rd|th)?|monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december|tomorrow)\b"
WRITING_TASKS = {
    "leave-email": {"title": "Email: ask your manager for two days of leave",
                    "kind": "email", "min_words": 60, "max_words": 180,
                    "points": [("the reason", r"\b(because|due to|reason|as i)\b"), ("the dates", _DATE_RX),
                               ("who covers your work", r"\b(hand ?over|cover|colleague|pending|complete|reachable)\b")]},
    "follow-up-email": {"title": "Email: follow up with a recruiter after an interview",
                        "kind": "email", "min_words": 60, "max_words": 180,
                        "points": [("thanks for the interview", r"\b(thank|grateful|appreciate)"),
                                   ("the role name", r"\b(role|position|engineer|developer|analyst)\b"),
                                   ("your interest", r"\b(interest|excited|keen|look forward)")]},
    "complaint-email": {"title": "Email: report a delayed laptop delivery to a vendor",
                        "kind": "email", "min_words": 70, "max_words": 200,
                        "points": [("the order details", r"\b(order|invoice|number|no\.|#)"),
                                   ("what went wrong", r"\b(delay|late|not (yet )?(received|delivered))"),
                                   ("what you want done", r"\b(please|request|refund|replace|deliver by|expect)\b")]},
    "self-paragraph": {"title": "Paragraph: why you want to work in software",
                       "kind": "paragraph", "min_words": 80, "max_words": 200,
                       "points": [("a specific example", r"\b(for example|for instance|when i|project|built)\b"),
                                  ("what you will bring", r"\b(i can|i will|bring|contribute|skills?)\b"),
                                  ("a conclusion", r"\b(therefore|so |in short|that is why|this is why|overall)")]},
}


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _aware(d: datetime | None) -> datetime | None:
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


def week_key(d: datetime | None = None) -> str:
    y, w, _ = (d or _now()).isocalendar()
    return f"{y}-W{w:02d}"


def _qkey(q: dict) -> str:
    ans = next((o["text"] for o in q["options"] if o["id"] == q["answer"]), "")
    return hashlib.sha1(f"{q['question']}|{ans}".encode()).hexdigest()[:40]


# ---------------------------------------------------------------- questions
def _authored(s: Session, svc, topic_key: str, difficulty: str) -> list[dict]:
    t = TOPICS.get(topic_key)
    if not t or svc is None:
        return []
    out = []
    for it in sorted(svc._drill_pool(s, t["name"], difficulty, set()), key=lambda x: x.id):
        correct = (it.correct or {}).get("option")
        opts = [{"id": o.get("id"), "text": o.get("text")} for o in (it.options or [])]
        if correct and len(opts) >= 2:
            out.append({"question": it.prompt, "options": opts, "answer": correct, "explain": ""})
    return out


def _pick(s: Session, svc, topic_keys: list[str], n: int, rng: random.Random, difficulty: str = "medium") -> list[dict]:
    """n questions spread over the topics: up to half authored, the rest generated."""
    pools = {k: _authored(s, svc, k, difficulty) for k in topic_keys}
    for p in pools.values():
        rng.shuffle(p)
    out, seen = [], set()
    tries = 0
    while len(out) < n and tries < n * 20:
        tries += 1
        k = topic_keys[len(out) % len(topic_keys)] if tries <= n else rng.choice(topic_keys)
        q = None
        if pools[k] and (rng.random() < 0.5 or not gen.has_template(k)):
            q = pools[k].pop()
        elif gen.has_template(k):
            q = gen.generate(k, rng, difficulty)
        if not q or q["question"] in seen:
            continue
        seen.add(q["question"])
        sec = TOPICS.get(k, {}).get("section", "quant")
        out.append({**q, "id": f"q{len(out) + 1}", "topic": k, "section": sec,
                    "target_s": int(TARGET_S.get(sec, 45) * (1.3 if difficulty == "hard" else 1))})
    return out


def _public(t: AptitudeTest) -> dict:
    return {"id": t.id, "kind": t.kind, "ref": t.ref, "deadline": _aware(t.deadline).isoformat(),
            "started_at": _aware(t.started_at).isoformat(),
            "seconds_left": max(0, int((_aware(t.deadline) - _now()).total_seconds())),
            "questions": [{"id": q["id"], "prompt": q["question"], "options": q["options"], "topic": q.get("topic"),
                           "section": q.get("section"), "target_s": q.get("target_s")} for q in t.questions]}


def _new(s: Session, ident: Identity, kind: str, ref: str, questions: list[dict], minutes: float) -> AptitudeTest:
    if not questions:
        raise Conflict("No questions are available for this yet", code="no_questions")
    sl = _asg.learner_slice(ident.user_id) or {}
    t = AptitudeTest(learner_id=ident.user_id, kind=kind, ref=ref, questions=questions, answers={},
                     college_id=sl.get("college_id") or (ident.college_ids[0] if ident.college_ids else None),
                     name=sl.get("full_name"), total=len(questions),
                     deadline=_now() + timedelta(seconds=int(minutes * 60)))
    s.add(t)
    s.flush()
    return t


def _open_test(s: Session, ident: Identity, kind: str, ref: str | None = None) -> AptitudeTest | None:
    q = select(AptitudeTest).where(AptitudeTest.learner_id == ident.user_id, AptitudeTest.kind == kind,
                                   AptitudeTest.finished_at.is_(None))
    if ref:
        q = q.where(AptitudeTest.ref == ref)
    for t in s.execute(q.order_by(AptitudeTest.started_at.desc())).scalars():
        if _aware(t.deadline) + timedelta(seconds=GRACE_S) > _now():
            return t
    return None


def start_speed(s: Session, svc, ident: Identity, topic_key: str, count: int, difficulty: str) -> dict:
    if topic_key not in TOPICS:
        raise NotFound("Unknown aptitude topic", code="aptitude_topic_not_found")
    if difficulty not in ("easy", "medium", "hard"):
        raise BadRequest("Difficulty must be easy, medium or hard", code="bad_difficulty")
    count = max(5, min(int(count or 10), 20))
    qs = _pick(s, svc, [topic_key], count, random.Random(), difficulty)
    minutes = sum(q["target_s"] for q in qs) * 1.5 / 60
    return _public(_new(s, ident, "speed", topic_key, qs, minutes))


def start_mock(s: Session, svc, ident: Identity, pattern: str) -> dict:
    p = PATTERNS.get(pattern)
    if not p:
        raise NotFound("Unknown test pattern", code="pattern_not_found")
    existing = _open_test(s, ident, "mock", pattern)
    if existing:
        return _public(existing)
    rng = random.Random()
    qs = []
    for sec, n in p["sections"].items():
        qs += _pick(s, svc, SECTION_TOPICS[sec], n, rng)
    for i, q in enumerate(qs):
        q["id"] = f"q{i + 1}"
    return _public(_new(s, ident, "mock", pattern, qs, p["minutes"]))


def start_weekly(s: Session, svc, ident: Identity) -> dict:
    wk = week_key()
    done = s.execute(select(AptitudeTest).where(AptitudeTest.learner_id == ident.user_id,
                                                AptitudeTest.kind == "weekly", AptitudeTest.ref == wk)).scalars().first()
    if done and done.finished_at:
        raise Conflict("You have already taken this week's test", code="weekly_done")
    if done:
        if _aware(done.deadline) + timedelta(seconds=GRACE_S) > _now():
            return _public(done)
        raise Conflict("Your time for this week's test is over", code="weekly_expired")
    # Same questions for everyone this week: seeded by the week, generated only.
    rng = random.Random(f"weekly-{wk}")
    topics = [k for sec in ("quant", "logical", "verbal") for k in SECTION_TOPICS[sec]]
    qs = _pick(s, None, topics, WEEKLY["count"], rng)
    return _public(_new(s, ident, "weekly", wk, qs, WEEKLY["minutes"]))


def start_errors(s: Session, ident: Identity, topic_key: str | None = None) -> dict:
    q = select(AptitudeError).where(AptitudeError.learner_id == ident.user_id, AptitudeError.solved_at.is_(None))
    if topic_key:
        q = q.where(AptitudeError.topic_key == topic_key)
    rows = list(s.execute(q.order_by(AptitudeError.last_wrong_at).limit(10)).scalars())
    if not rows:
        raise Conflict("Your error log is clear", code="no_errors")
    qs = [{**r.question, "id": f"q{i + 1}", "qkey": r.qkey} for i, r in enumerate(rows)]
    return _public(_new(s, ident, "errors", topic_key or "all", qs, sum(q.get("target_s", 45) for q in qs) * 2 / 60))


def get_test(s: Session, ident: Identity, tid: str) -> dict:
    t = _mine(s, ident, tid)
    return result(t) if t.finished_at else _public(t)


def _mine(s: Session, ident: Identity, tid: str) -> AptitudeTest:
    t = s.get(AptitudeTest, tid)
    if not t or t.learner_id != ident.user_id:
        raise NotFound("Test not found", code="aptitude_test_not_found")
    return t


def submit(s: Session, ident: Identity, tid: str, answers: dict) -> dict:
    t = _mine(s, ident, tid)
    if t.finished_at:
        raise Conflict("This test is already submitted", code="already_submitted")
    now = _now()
    late = now > _aware(t.deadline) + timedelta(seconds=GRACE_S)
    elapsed = max(1, int((min(now, _aware(t.deadline)) - _aware(t.started_at)).total_seconds()))
    clean = {}
    if not late:
        for q in t.questions:
            a = answers.get(q["id"]) if isinstance(answers, dict) else None
            if not isinstance(a, dict):
                continue
            opt = a.get("option")
            ms = a.get("ms")
            clean[q["id"]] = {"option": opt if opt in [o["id"] for o in q["options"]] else None,
                              "ms": int(ms) if isinstance(ms, (int, float)) and 0 <= ms <= 3_600_000 else None}
        total_ms = sum(v["ms"] or 0 for v in clean.values())
        if total_ms > (elapsed + 5) * 1000:   # per-question times cannot add up to more than the test took
            f = (elapsed * 1000) / total_ms
            for v in clean.values():
                if v["ms"]:
                    v["ms"] = int(v["ms"] * f)
    t.answers = clean
    t.finished_at = now
    t.seconds = elapsed
    correct, sections = 0, {}
    for q in t.questions:
        a = clean.get(q["id"]) or {}
        ok = a.get("option") == q["answer"]
        correct += ok
        sec = sections.setdefault(q.get("section", "quant"), {"correct": 0, "total": 0})
        sec["total"] += 1
        sec["correct"] += ok
        _log_error(s, ident.user_id, q, ok, answered=a.get("option") is not None, retry=t.kind == "errors")
    for v in sections.values():
        v["pct"] = round(100 * v["correct"] / v["total"], 1)
    t.correct, t.sections = correct, sections
    t.score_pct = round(100 * correct / t.total, 1) if t.total else 0.0
    s.flush()
    return result(t)


def _log_error(s: Session, learner_id: str, q: dict, ok: bool, answered: bool, retry: bool) -> None:
    key = q.get("qkey") or _qkey(q)
    row = s.execute(select(AptitudeError).where(AptitudeError.learner_id == learner_id,
                                                AptitudeError.qkey == key)).scalars().first()
    if ok:
        if row and not row.solved_at:
            row.solved_at = _now()
        return
    if not answered and not retry:
        return   # skipped questions are not errors
    keep = {k: q[k] for k in ("question", "options", "answer", "explain", "topic", "section", "target_s") if k in q}
    if row:
        row.wrong_count += 1
        row.last_wrong_at = _now()
        row.solved_at = None
    else:
        s.add(AptitudeError(learner_id=learner_id, qkey=key, topic_key=q.get("topic"), question=keep))


def result(t: AptitudeTest) -> dict:
    qs = []
    times = []
    for q in t.questions:
        a = (t.answers or {}).get(q["id"]) or {}
        ms = a.get("ms")
        if ms:
            times.append(ms / 1000)
        qs.append({"id": q["id"], "prompt": q["question"], "options": q["options"], "answer": q["answer"],
                   "explain": q.get("explain", ""), "topic": q.get("topic"), "section": q.get("section"),
                   "my_option": a.get("option"), "correct": a.get("option") == q["answer"],
                   "seconds": round(ms / 1000, 1) if ms else None, "target_s": q.get("target_s"),
                   "fast": bool(ms and q.get("target_s") and ms / 1000 <= q["target_s"])})
    out = {"id": t.id, "kind": t.kind, "ref": t.ref, "finished": True, "correct": t.correct, "total": t.total,
           "score_pct": t.score_pct, "seconds": t.seconds, "sections": t.sections or {},
           "avg_seconds": round(sum(times) / len(times), 1) if times else None,
           "fast_and_right": sum(1 for q in qs if q["fast"] and q["correct"]), "questions": qs}
    if t.kind == "mock" and t.ref in PATTERNS:
        out["cutoff"] = PATTERNS[t.ref]["cutoff"]
        out["cleared"] = (t.score_pct or 0) >= PATTERNS[t.ref]["cutoff"]
    return out


def history(s: Session, ident: Identity, kind: str | None) -> list[dict]:
    q = select(AptitudeTest).where(AptitudeTest.learner_id == ident.user_id, AptitudeTest.finished_at.is_not(None))
    if kind:
        q = q.where(AptitudeTest.kind == kind)
    return [{"id": t.id, "kind": t.kind, "ref": t.ref, "score_pct": t.score_pct, "correct": t.correct,
             "total": t.total, "seconds": t.seconds, "finished_at": _aware(t.finished_at).isoformat()}
            for t in s.execute(q.order_by(AptitudeTest.finished_at.desc()).limit(50)).scalars()]


# ---------------------------------------------------------------- error log
def error_log(s: Session, ident: Identity) -> dict:
    rows = list(s.execute(select(AptitudeError).where(AptitudeError.learner_id == ident.user_id)
                          .order_by(AptitudeError.last_wrong_at.desc())).scalars())
    open_rows = [r for r in rows if not r.solved_at]
    by_topic: dict[str, int] = {}
    for r in open_rows:
        by_topic[r.topic_key or "other"] = by_topic.get(r.topic_key or "other", 0) + 1
    return {"open": len(open_rows), "solved": len(rows) - len(open_rows),
            "by_topic": [{"topic": k, "name": TOPICS.get(k, {}).get("name", k), "open": v}
                         for k, v in sorted(by_topic.items(), key=lambda x: -x[1])],
            "items": [{"id": r.id, "topic": r.topic_key, "prompt": r.question.get("question"),
                       "wrong_count": r.wrong_count, "last_wrong_at": _aware(r.last_wrong_at).isoformat()}
                      for r in open_rows[:50]]}


# ---------------------------------------------------------------- leaderboards
def leaderboard(s: Session, ident: Identity, week: str | None, scope: str) -> dict:
    wk = week or week_key()
    if not re.fullmatch(r"\d{4}-W\d{2}", wk):
        raise BadRequest("Week must look like 2026-W51", code="bad_week")
    q = select(AptitudeTest).where(AptitudeTest.kind == "weekly", AptitudeTest.ref == wk,
                                   AptitudeTest.finished_at.is_not(None))
    my_college = None
    mine = s.execute(select(AptitudeTest.college_id).where(AptitudeTest.learner_id == ident.user_id,
                                                           AptitudeTest.college_id.is_not(None))
                     .order_by(AptitudeTest.started_at.desc())).scalars().first()
    my_college = mine or (ident.college_ids[0] if ident.college_ids else None)
    if scope == "college":
        if not my_college:
            return {"week": wk, "scope": scope, "rows": [], "me": None, "participants": 0}
        q = q.where(AptitudeTest.college_id == my_college)
    rows = sorted(s.execute(q).scalars(), key=lambda t: (-(t.score_pct or 0), t.seconds or 10 ** 9, t.finished_at))
    out, me = [], None
    for i, t in enumerate(rows, 1):
        r = {"rank": i, "name": t.name or "Student", "score_pct": t.score_pct, "seconds": t.seconds,
             "me": t.learner_id == ident.user_id}
        if r["me"]:
            me = r
        if i <= 50:
            out.append(r)
    return {"week": wk, "scope": scope, "rows": out, "me": me, "participants": len(rows),
            "current_week": week_key()}


# ---------------------------------------------------------------- company readiness
def company_readiness(s: Session, ident: Identity) -> list[dict]:
    best: dict[str, AptitudeTest] = {}
    for t in s.execute(select(AptitudeTest).where(AptitudeTest.learner_id == ident.user_id, AptitudeTest.kind == "mock",
                                                  AptitudeTest.finished_at.is_not(None))).scalars():
        if t.ref not in best or (t.score_pct or 0) > (best[t.ref].score_pct or 0):
            best[t.ref] = t
    out = []
    for k, p in PATTERNS.items():
        b = best.get(k)
        weak = None
        if b and b.sections:
            weak = min(b.sections.items(), key=lambda x: x[1].get("pct", 0))[0]
        out.append({"pattern": k, "name": p["name"], "cutoff": p["cutoff"], "minutes": p["minutes"],
                    "questions": sum(p["sections"].values()), "sections": p["sections"],
                    "best": b.score_pct if b else None, "cleared": bool(b and (b.score_pct or 0) >= p["cutoff"]),
                    "gap": round(p["cutoff"] - (b.score_pct or 0), 1) if b else None, "weakest_section": weak})
    return out


# ---------------------------------------------------------------- concepts
def catalog() -> dict:
    return {
        "sections": [{"key": sec, "label": label,
                      "topics": [{"key": _key(n), "name": n, "generated": gen.has_template(_key(n)),
                                  "has_concept": _key(n) in CONCEPTS} for n in names]}
                     for sec, (label, names) in SECTIONS.items()],
        "patterns": [{"key": k, **{x: p[x] for x in ("name", "minutes", "cutoff", "sections")}} for k, p in PATTERNS.items()],
        "weekly": {**WEEKLY, "week": week_key()},
        "writing": [{"key": k, "title": v["title"], "kind": v["kind"], "min_words": v["min_words"],
                     "max_words": v["max_words"], "points": [p[0] for p in v["points"]]}
                    for k, v in WRITING_TASKS.items()],
    }


def concept(s: Session, ident: Identity, topic_key: str) -> dict:
    t = TOPICS.get(topic_key)
    if not t:
        raise NotFound("Unknown aptitude topic", code="aptitude_topic_not_found")
    summary, tips = CONCEPTS.get(topic_key, ("", []))
    q = select(TopicVideo).where(TopicVideo.topic_key == topic_key)
    colleges = ident.college_ids or []
    vids = [v for v in s.execute(q.order_by(TopicVideo.created_at)).scalars()
            if v.college_id is None or v.college_id in colleges or ident.has_role("super_admin", "company_admin")]
    example = gen.generate(topic_key, random.Random(topic_key), "medium") if gen.has_template(topic_key) else None
    return {"key": topic_key, "name": t["name"], "section": t["section"], "summary": summary, "shortcuts": tips,
            "example": example,
            "videos": [{"id": v.id, "title": v.title, "url": v.url, "college_id": v.college_id} for v in vids]}


def add_video(s: Session, ident: Identity, topic_key: str, data) -> dict:
    if not ident.has_role(*STAFF):
        raise Forbidden("Only trainers and staff can add videos", code="forbidden")
    if topic_key not in TOPICS:
        raise NotFound("Unknown aptitude topic", code="aptitude_topic_not_found")
    url = data.url.strip()
    if not re.match(r"^https://\S+$", url):
        raise BadRequest("Give a full https:// link", code="bad_url")
    college = None if ident.has_role("super_admin", "company_admin") else (ident.college_ids[0] if ident.college_ids else None)
    v = TopicVideo(topic_key=topic_key, title=data.title.strip()[:255], url=url[:1000], college_id=college,
                   added_by=ident.user_id)
    s.add(v)
    s.flush()
    return {"id": v.id, "title": v.title, "url": v.url, "college_id": v.college_id}


def delete_video(s: Session, ident: Identity, vid: str) -> None:
    v = s.get(TopicVideo, vid)
    if not v:
        raise NotFound("Video not found", code="not_found")
    platform = ident.has_role("super_admin", "company_admin")
    if not (platform or (ident.has_role(*STAFF) and v.college_id and v.college_id in (ident.college_ids or []))):
        raise Forbidden("You cannot remove this video", code="forbidden")
    s.delete(v)


# ---------------------------------------------------------------- writing
_GREET = re.compile(r"^\s*(dear|hello|hi|respected|good (morning|afternoon|evening))\b", re.I | re.M)
_CLOSE = re.compile(r"\b(regards|sincerely|thank you|thanks|best wishes|yours (truly|faithfully))\b", re.I)
_SUBJECT = re.compile(r"^\s*subject\s*:", re.I | re.M)
_SLANG = re.compile(r"\b(u|ur|pls|plz|thx|gonna|wanna|btw|asap)\b", re.I)


def rule_grade(task: dict, text: str) -> dict:
    words = re.findall(r"[A-Za-z']+", text)
    n = len(words)
    sentences = [x for x in re.split(r"[.!?]+", text) if x.strip()]
    avg_len = n / len(sentences) if sentences else n
    issues, good = [], []
    score = 100.0
    if n < task["min_words"]:
        issues.append(f"Too short: {n} words; aim for at least {task['min_words']}.")
        score -= min(30, (task["min_words"] - n) * 0.6)
    elif n > task["max_words"]:
        issues.append(f"Too long: {n} words; keep it under {task['max_words']}.")
        score -= min(20, (n - task["max_words"]) * 0.3)
    else:
        good.append("Length is right.")
    if task["kind"] == "email":
        for rx, ok_msg, bad_msg, cost in (
                (_SUBJECT, "Has a subject line.", "Add a subject line (Subject: ...).", 10),
                (_GREET, "Opens with a greeting.", "Open with a greeting such as 'Dear Ms Rao,'.", 10),
                (_CLOSE, "Closes politely.", "Close with 'Regards' or 'Thank you' and your name.", 10)):
            if rx.search(text):
                good.append(ok_msg)
            else:
                issues.append(bad_msg)
                score -= cost
    if re.search(r"(^|[.!?]\s+|\s)i\s", text):
        issues.append("Write 'I' as a capital letter.")
        score -= 5
    slang = sorted({m.group(0).lower() for m in _SLANG.finditer(text)})
    if slang:
        issues.append("Avoid chat words in formal writing: " + ", ".join(slang) + ".")
        score -= 5 * min(len(slang), 3)
    if avg_len > 28:
        issues.append("Some sentences are very long; split them.")
        score -= 8
    lower = [w.lower() for w in words if len(w) > 4]
    rep = sorted({w for w in lower if lower.count(w) >= 4})
    if rep:
        issues.append("Repeated words: " + ", ".join(rep[:5]) + ".")
        score -= 5
    if "!!" in text or text.isupper():
        issues.append("Keep the tone calm: no shouting or repeated exclamation marks.")
        score -= 5
    missing = [label for label, rx in task["points"] if not re.search(rx, text, re.I)]
    if missing:
        issues.append("Make sure you cover: " + ", ".join(missing) + ".")
        score -= 4 * len(missing)
    return {"score": max(0.0, round(score, 1)), "good": good, "issues": issues, "words": n,
            "rewrite": None}


def _ai_grade(task: dict, text: str) -> dict | None:
    try:
        from lare_common.ai import build_client_from_env
        client = build_client_from_env()
        parsed, res = client.complete_json(
            system="You grade workplace writing by Indian engineering students for placement practice. "
                   "Be specific and kind. Score 0 to 100 for clarity, grammar, tone and task coverage.",
            messages=[{"role": "user", "content":
                       f"Task: {task['title']}\nPoints to cover: {', '.join(p[0] for p in task['points'])}\n"
                       f"Student's text:\n{text[:4000]}\n\n"
                       'Return JSON only: {"score": 0-100, "good": ["..."], "issues": ["..."], '
                       '"rewrite": "a corrected version of their text, same length"}'}],
            fallback={}, max_tokens=900)
        if not parsed or getattr(res, "stub", True):
            return None
        sc = float(parsed.get("score"))
        if not 0 <= sc <= 100:
            return None
        return {"score": round(sc, 1), "good": [str(x) for x in parsed.get("good") or []][:6],
                "issues": [str(x) for x in parsed.get("issues") or []][:8],
                "rewrite": str(parsed.get("rewrite") or "")[:5000] or None}
    except Exception:  # noqa: BLE001
        return None


def grade_writing(s: Session, ident: Identity, task_key: str, text: str) -> dict:
    task = WRITING_TASKS.get(task_key)
    if not task:
        raise NotFound("Unknown writing task", code="task_not_found")
    text = (text or "").strip()
    if len(text) < 20:
        raise BadRequest("Write a little more before asking for feedback", code="too_short")
    recent = s.execute(select(func.count(WritingAttempt.id)).where(
        WritingAttempt.learner_id == ident.user_id,
        WritingAttempt.created_at >= _now() - timedelta(hours=1))).scalar_one()
    if recent >= 20:
        raise Conflict("You have sent 20 pieces this hour; try again later", code="rate_limited")
    rules = rule_grade(task, text)
    ai = _ai_grade(task, text)
    fb = {**rules, **ai, "words": rules["words"]} if ai else rules
    a = WritingAttempt(learner_id=ident.user_id, task_key=task_key, text=text[:10000], score=fb["score"],
                       feedback=fb, graded_by="ai" if ai else "rules")
    s.add(a)
    s.flush()
    return {"id": a.id, "task_key": task_key, "score": a.score, "graded_by": a.graded_by, **fb}


def writing_history(s: Session, ident: Identity) -> list[dict]:
    return [{"id": a.id, "task_key": a.task_key, "score": a.score, "graded_by": a.graded_by,
             "created_at": _aware(a.created_at).isoformat()}
            for a in s.execute(select(WritingAttempt).where(WritingAttempt.learner_id == ident.user_id)
                               .order_by(WritingAttempt.created_at.desc()).limit(30)).scalars()]
