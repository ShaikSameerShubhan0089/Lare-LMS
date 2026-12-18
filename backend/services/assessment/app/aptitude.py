"""Aptitude ladder: placement aptitude in three sections (quantitative,
logical reasoning, verbal), each split into topics with three levels.

A level is practised as a 10-question adaptive drill that starts at that
level's difficulty. Finishing all ten questions with 80% or more clears the
level and unlocks the next. Questions come from the drill engine: AI-generated
when the AI service is up, otherwise authored MCQs whose assessment lists the
topic name as an objective."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.auth_context import Identity
from lare_common.errors import BadRequest, Forbidden, NotFound

from . import assignments as _asg
from .models import AptitudeProgress, AptitudeRun

PASS_PCT = 80.0
DRILL_SIZE = 10
LEVELS = {1: "Foundation", 2: "Placement", 3: "Advanced"}
STAFF = ("super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod", "tpo")

SECTIONS = {
    "quant": ("Quantitative aptitude", [
        "Number System", "HCF and LCM", "Percentages", "Profit and Loss",
        "Simple and Compound Interest", "Ratio and Proportion", "Averages",
        "Mixtures and Alligations", "Time and Work", "Pipes and Cisterns",
        "Time, Speed and Distance", "Boats and Streams", "Permutations and Combinations",
        "Probability", "Data Interpretation", "Mensuration",
    ]),
    "logical": ("Logical reasoning", [
        "Number Series", "Coding-Decoding", "Blood Relations", "Direction Sense",
        "Seating Arrangement", "Syllogisms", "Puzzles", "Clocks and Calendars",
        "Statement and Assumptions", "Data Sufficiency", "Cubes and Dice",
        "Ranking and Order", "Analogies",
    ]),
    "verbal": ("Verbal ability", [
        "Reading Comprehension", "Sentence Correction", "Fill in the Blanks",
        "Para Jumbles", "Synonyms and Antonyms", "Idioms and Phrases", "Error Spotting",
        "Vocabulary in Context", "Active and Passive Voice", "Direct and Indirect Speech",
        "Critical Reasoning",
    ]),
}


def _key(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-").replace("--", "-")


TOPICS = {_key(n): {"key": _key(n), "name": n, "section": sec}
          for sec, (_, names) in SECTIONS.items() for n in names}


def _topic(key: str) -> dict:
    t = TOPICS.get(key)
    if not t:
        raise NotFound("Unknown aptitude topic", code="aptitude_topic_not_found")
    return t


def _row(s: Session, learner_id: str, key: str) -> AptitudeProgress | None:
    return s.execute(select(AptitudeProgress).where(
        AptitudeProgress.learner_id == learner_id,
        AptitudeProgress.topic_key == key)).scalars().first()


def _cleared(row: AptitudeProgress | None) -> int:
    return (row.unlocked_level - 1) if row else 0


def ladder(s: Session, learner_id: str) -> dict:
    rows = {r.topic_key: r for r in s.execute(select(AptitudeProgress).where(
        AptitudeProgress.learner_id == learner_id)).scalars().all()}
    sections = []
    for sec, (label, names) in SECTIONS.items():
        topics = []
        for n in names:
            r = rows.get(_key(n))
            topics.append({"key": _key(n), "name": n,
                           "unlocked_level": r.unlocked_level if r else 1,
                           "cleared": _cleared(r), "best": (r.best or {}) if r else {},
                           "attempts": r.attempts if r else 0})
        done = sum(t["cleared"] for t in topics)
        sections.append({"key": sec, "label": label, "topics": topics,
                         "levels_cleared": done, "levels_total": len(topics) * 3})
    total = sum(x["levels_total"] for x in sections)
    cleared = sum(x["levels_cleared"] for x in sections)
    return {"pass_pct": PASS_PCT, "drill_size": DRILL_SIZE, "levels": LEVELS,
            "sections": sections, "levels_cleared": cleared, "levels_total": total,
            "readiness_pct": round(cleared * 100.0 / total, 1) if total else 0.0}


def start(s: Session, svc, ident: Identity, key: str, level: int) -> dict:
    t = _topic(key)
    if level not in LEVELS:
        raise BadRequest("Level must be 1, 2 or 3", code="bad_level")
    row = _row(s, ident.user_id, key)
    unlocked = row.unlocked_level if row else 1
    if level > unlocked:
        raise Forbidden(f"Clear level {level - 1} first", code="level_locked")
    if row is None:
        sl = _asg.learner_slice(ident.user_id) or {}
        row = AptitudeProgress(learner_id=ident.user_id, topic_key=key, unlocked_level=1,
                               best={}, attempts=0, college_id=sl.get("college_id")
                               or (ident.college_ids[0] if ident.college_ids else None))
        s.add(row)
        s.flush()
    out = svc.start_drill(s, ident.user_id, t["name"], DRILL_SIZE, level=level - 1)
    if out.get("item"):
        s.add(AptitudeRun(drill_id=out["drill_id"], learner_id=ident.user_id,
                          topic_key=key, level=level))
        s.flush()
    out.update({"topic_key": key, "topic_name": t["name"], "ladder_level": level})
    return out


def answer(s: Session, svc, ident: Identity, drill_id: str, item_id: str,
           option: str, elapsed_ms: int) -> dict:
    run = s.get(AptitudeRun, drill_id)
    if run is None or run.learner_id != ident.user_id:
        raise NotFound("Aptitude drill not found", code="aptitude_drill_not_found")
    res = svc.answer_drill(s, ident.user_id, drill_id, item_id, option, elapsed_ms)
    if res.get("done") and not run.recorded:
        res["ladder"] = _record(s, run, res.get("summary") or {})
    return res


def _record(s: Session, run: AptitudeRun, summary: dict) -> dict:
    run.recorded = True
    row = _row(s, run.learner_id, run.topic_key)
    if row is None:  # progress row is created at start; guard anyway
        row = AptitudeProgress(learner_id=run.learner_id, topic_key=run.topic_key,
                               unlocked_level=1, best={}, attempts=0)
        s.add(row)
    acc = float(summary.get("accuracy") or 0.0)
    full = int(summary.get("answered") or 0) >= DRILL_SIZE
    best = dict(row.best or {})
    lv = str(run.level)
    if acc > float(best.get(lv, -1)):
        best[lv] = acc
    row.best = best
    row.attempts = (row.attempts or 0) + 1
    passed = full and acc >= PASS_PCT
    if passed and row.unlocked_level == run.level:
        row.unlocked_level = run.level + 1
    row.updated_at = datetime.now(tz=timezone.utc)
    s.flush()
    return {"passed": passed, "full_drill": full, "accuracy": acc, "level": run.level,
            "unlocked_level": row.unlocked_level, "topic_key": run.topic_key}


def summary(s: Session, ident: Identity) -> dict:
    """For staff: how far students in their colleges have climbed, per topic."""
    q = select(AptitudeProgress)
    if not ident.has_role(*_asg.PLATFORM):
        mine = ident.college_ids or []
        if not mine:
            return {"students": 0, "topics": []}
        q = q.where(AptitudeProgress.college_id.in_(mine))
    rows = s.execute(q).scalars().all()
    per = {}
    for r in rows:
        d = per.setdefault(r.topic_key, {"started": 0, "l1": 0, "l2": 0, "l3": 0, "acc": []})
        d["started"] += 1
        for lv in (1, 2, 3):
            if r.unlocked_level > lv:
                d[f"l{lv}"] += 1
        if (r.best or {}).get("1") is not None:
            d["acc"].append(float(r.best["1"]))
    topics = []
    for key, d in per.items():
        t = TOPICS.get(key)
        if not t:
            continue
        topics.append({"key": key, "name": t["name"], "section": t["section"],
                       "started": d["started"], "cleared_l1": d["l1"], "cleared_l2": d["l2"],
                       "cleared_l3": d["l3"],
                       "avg_best_l1": round(sum(d["acc"]) / len(d["acc"]), 1) if d["acc"] else None})
    topics.sort(key=lambda x: (x["section"], -x["started"]))
    return {"students": len({r.learner_id for r in rows}), "topics": topics}
