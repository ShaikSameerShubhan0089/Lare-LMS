"""AI mock interviews and the communication lab.

Mock interview: technical, HR or managerial. Five questions, asked one at a
time (read aloud by the browser in voice mode). The student answers by voice
(the browser transcribes) or by typing. Each answer gets scores for content,
clarity, confidence, pace and filler words, plus feedback; the end report
averages them. Questions come from the company pack's past questions, then AI
(tailored to the student's resume and target role) when configured, then the
built-in bank.

Communication lab: self-introduction, read-aloud and just-a-minute exercises,
scored for fluency, filler words, pronunciation (read-aloud: how much of the
passage the speech recogniser heard as written), content and grammar (AI).

No audio or video is stored: only the transcript and the measures."""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound

from . import speech
from .models import CommAttempt, CompanyPack, Learner, MockInterview, Project, Skill

KINDS = {"technical": "Technical", "hr": "HR", "managerial": "Managerial"}
N_QUESTIONS = 5
DAILY_INTERVIEWS = 8
DAILY_COMM = 40


def _q(q: str, *points: str) -> dict:
    return {"q": q, "points": list(points)}


BANK = {
    "technical": [
        _q("Explain the difference between a process and a thread.", "memory space shared or separate",
           "context switching cost", "communication between them", "an example"),
        _q("What is normalisation in databases? Why is it needed?", "removing redundancy", "normal forms 1NF 2NF 3NF",
           "update anomalies", "trade-off with joins"),
        _q("What happens when you type a URL into a browser and press Enter?", "DNS lookup", "TCP connection and TLS",
           "HTTP request and response", "rendering the page"),
        _q("Explain the four pillars of object-oriented programming.", "encapsulation", "inheritance",
           "polymorphism", "abstraction", "an example of each"),
        _q("How does a hash map work, and what is its time complexity?", "hash function", "buckets",
           "collisions chaining or probing", "average O(1) worst O(n)"),
        _q("What is the difference between an array and a linked list? When would you use each?",
           "contiguous memory", "random access", "insertion and deletion cost", "use cases"),
        _q("Explain indexing in a database and its trade-offs.", "faster reads", "B-tree", "slower writes",
           "extra storage"),
        _q("What is a deadlock? How can it be prevented?", "four conditions", "mutual exclusion hold and wait",
           "resource ordering", "timeouts or detection"),
        _q("Explain the difference between TCP and UDP.", "connection-oriented", "reliability and ordering",
           "speed and overhead", "use cases like streaming"),
        _q("What is the difference between SQL joins: inner, left and full?", "matching rows", "all rows from left",
           "nulls for missing", "an example"),
        _q("Explain recursion with an example. What are its risks?", "base case", "recursive case",
           "stack overflow", "memoisation or iteration"),
        _q("What is the difference between stack and queue? Give real uses.", "LIFO", "FIFO",
           "function calls or undo", "scheduling or buffering"),
        _q("What is REST? What makes an API RESTful?", "resources and URLs", "HTTP methods", "stateless",
           "status codes"),
        _q("Explain binary search and its complexity.", "sorted input", "halving the range", "O(log n)",
           "edge cases"),
        _q("What are ACID properties?", "atomicity", "consistency", "isolation", "durability"),
        _q("Walk me through the project you are most proud of. What was your role?", "problem",
           "your contribution", "technology choices", "a challenge and how you solved it", "result"),
        _q("How would you find and fix a slow page or slow query in an application?", "measure first",
           "profiling or explain plan", "index or caching", "verify the fix"),
        _q("What is version control and how do you use Git in a team?", "commits and branches", "pull requests",
           "merge conflicts", "code review"),
    ],
    "hr": [
        _q("Tell me about yourself.", "education", "skills", "a project or achievement", "career goal"),
        _q("Why do you want to join our company?", "what you know about the company", "role fit",
           "what you will contribute", "growth"),
        _q("What are your strengths? Give an example.", "a specific strength", "an example from experience",
           "how it helps the role"),
        _q("What is your biggest weakness?", "an honest weakness", "what you are doing to improve",
           "progress so far"),
        _q("Where do you see yourself in five years?", "skills you want to build", "role growth",
           "commitment to the company"),
        _q("Tell me about a time you failed. What did you learn?", "the situation", "what went wrong",
           "what you learned", "what you do differently now"),
        _q("Are you willing to relocate or work in shifts?", "a clear answer", "flexibility", "any constraints"),
        _q("Describe a conflict in a team and how you handled it.", "the situation", "your action",
           "listening to the other side", "the outcome"),
        _q("Why should we hire you?", "skills matching the role", "proof from projects", "attitude",
           "value you add"),
        _q("How do you handle pressure and deadlines?", "planning and prioritising", "an example",
           "staying calm", "result"),
        _q("What motivates you?", "a genuine motivator", "an example", "link to the role"),
        _q("Tell me about a time you showed leadership.", "the situation", "what you led", "how you involved others",
           "result"),
        _q("What do you know about our products or services?", "research done", "specific products",
           "how you relate to them"),
        _q("Do you have any questions for us?", "a thoughtful question", "about the role or team",
           "about learning or growth"),
    ],
    "managerial": [
        _q("Your team is behind schedule a week before a release. What do you do?", "assess what is left",
           "prioritise must-haves", "communicate with stakeholders", "re-plan or add help"),
        _q("A teammate is not contributing. How do you handle it?", "talk privately", "understand the reason",
           "offer help or redistribute", "escalate if needed"),
        _q("How would you explain a technical delay to a non-technical client?", "simple language",
           "impact and new date", "what you are doing about it", "honesty"),
        _q("You disagree with your manager's decision. What do you do?", "understand their reasoning",
           "share your view with data", "respect the final call", "commit"),
        _q("How do you prioritise when everything seems urgent?", "impact and urgency", "a framework",
           "agree with stakeholders", "an example"),
        _q("Tell me about a decision you made with incomplete information.", "the situation", "how you decided",
           "risk you accepted", "outcome"),
        _q("A customer reports a critical bug in production at night. What are your steps?", "assess impact",
           "communicate", "mitigate or roll back", "root cause later"),
        _q("How would you onboard a new member into your project?", "documentation", "a buddy",
           "small first tasks", "regular check-ins"),
        _q("What would you do if you made a mistake that affected the team?", "own it quickly", "fix it",
           "inform people", "prevent a repeat"),
        _q("How do you make sure work you hand over is of good quality?", "testing", "reviews",
           "clear acceptance criteria", "documentation"),
    ],
}

INTRO_POINTS = ["your name", "college and branch", "skills or technologies", "a project or internship",
                "a strength or achievement", "your career goal"]
READ_PASSAGES = {
    "r1": "Technology has changed the way we learn and work. Today, a student in a small town can attend a "
          "lecture from a top university, practise coding problems online and collaborate with a team across "
          "the country. The real advantage, however, belongs to those who stay curious and keep learning.",
    "r2": "Good communication is not about using difficult words. It is about being clear, organised and "
          "confident. When you explain an idea, start with the main point, give one example, and finish with "
          "what you want the listener to remember.",
    "r3": "Cloud computing allows companies to rent computing power instead of buying their own servers. This "
          "reduces cost and lets them grow quickly. Security, reliability and the skills to manage these "
          "systems are now among the most valuable in the industry.",
    "r4": "Teamwork means more than dividing tasks. A strong team listens, shares responsibility, and helps "
          "members who are stuck. When a project fails, a good team looks for the reason instead of someone to "
          "blame, and improves the next time.",
    "r5": "Artificial intelligence can recognise images, translate languages and answer questions. But every "
          "system learns from data, and poor data leads to poor decisions. Engineers must therefore test their "
          "models carefully and think about fairness and privacy.",
    "r6": "Time management is a skill that can be learned. Make a short list of the three most important tasks "
          "for the day, finish the hardest one first, and avoid checking your phone every few minutes. Small "
          "habits, repeated daily, create large results.",
}
JAM_TOPICS = {
    "j1": "Should mobile phones be allowed in classrooms?",
    "j2": "The most useful invention of the last twenty years",
    "j3": "Is online learning better than classroom learning?",
    "j4": "Why every engineer should learn to communicate well",
    "j5": "My favourite book or film and what it taught me",
    "j6": "Should college attendance be compulsory?",
    "j7": "The role of startups in India's growth",
    "j8": "Social media: connecting or isolating us?",
    "j9": "What I would change about my college",
    "j10": "Electric vehicles: the future of transport?",
    "j11": "Work from home or work from office?",
    "j12": "A person who inspires me",
}


# ---------------------------------------------------------------- helpers
def _learner(s: Session, user_id: str) -> Learner:
    lr = s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()
    if not lr:
        raise NotFound("No learner profile for this account", code="learner_not_found")
    return lr


def _today_count(s: Session, model, user_id: str, col) -> int:
    since = datetime.now(tz=timezone.utc) - timedelta(days=1)
    return s.execute(select(func.count(model.id)).where(model.user_id == user_id, col >= since)).scalar_one()


def _pick(items: list, seed: str, k: int, avoid: set[str]) -> list:
    order = sorted(items, key=lambda x: hashlib.md5((seed + x["q"]).encode()).hexdigest())
    fresh = [x for x in order if x["q"] not in avoid]
    return (fresh + [x for x in order if x["q"] in avoid])[:k]


def _visible_pack(s: Session, lr: Learner, pack_id: str | None) -> CompanyPack | None:
    if not pack_id:
        return None
    p = s.get(CompanyPack, pack_id)
    if not p or p.status != "published" or (p.college_id and p.college_id != lr.college_id):
        raise NotFound("Company pack not found", code="pack_not_found")
    return p


def _ai_questions(kind: str, role: str | None, lr: Learner, skills: list[str], projects: list[str],
                  pack: CompanyPack | None, k: int) -> list[dict]:
    if k <= 0:
        return []
    system = ("You are an experienced campus interviewer. Write interview questions for a final-year "
              "engineering student. Each question is one sentence. For each, list 3-5 short points a strong "
              "answer covers. No answers, only points.")
    prompt = (f"Interview type: {KINDS[kind]}\nTarget role: {role or 'Software Engineer'}\n"
              f"Company: {pack.name if pack else 'any IT company'}\n"
              f"Student skills: {', '.join(skills[:12]) or 'not listed'}\n"
              f"Student projects: {'; '.join(projects[:4]) or 'not listed'}\n"
              f"Write {k} questions; at least one about the student's own project or skills when listed.\n"
              'Return JSON only: {"questions": [{"q": "...", "points": ["..."]}]}')
    data = speech.ai_json(system, prompt, 900) or {}
    out = []
    for x in data.get("questions") or []:
        q = str((x or {}).get("q") or "").strip()
        if 10 <= len(q) <= 400:
            out.append({"q": q, "points": [str(p).strip()[:160] for p in (x.get("points") or [])][:6],
                        "source": "ai"})
    return out[:k]


# ---------------------------------------------------------------- mock interviews
def interview_out(m: MockInterview, full: bool = True) -> dict:
    d = {"id": m.id, "kind": m.kind, "kind_label": KINDS.get(m.kind, m.kind), "role": m.role,
         "pack_id": m.pack_id, "mode": m.mode, "status": m.status, "overall": m.overall,
         "questions_total": len(m.questions or []), "answered": len(m.answers or []),
         "started_at": m.started_at.isoformat() if m.started_at else None,
         "finished_at": m.finished_at.isoformat() if m.finished_at else None}
    if full:
        qs = m.questions or []
        d["answers"] = [dict(a, question=qs[a["index"]]["q"] if a["index"] < len(qs) else "") for a in (m.answers or [])]
        nxt = len(m.answers or [])
        d["current"] = ({"index": nxt, "q": qs[nxt]["q"]} if m.status == "in_progress" and nxt < len(qs) else None)
        d["report"] = m.report or {}
    return d


def start_interview(s: Session, user_id: str, data) -> dict:
    lr = _learner(s, user_id)
    if data.kind not in KINDS:
        raise BadRequest("Interview type must be technical, hr or managerial", code="bad_kind")
    if _today_count(s, MockInterview, user_id, MockInterview.started_at) >= DAILY_INTERVIEWS:
        raise Conflict(f"You can start {DAILY_INTERVIEWS} mock interviews a day. Try again tomorrow.",
                       code="daily_limit")
    pack = _visible_pack(s, lr, data.pack_id)
    skills = [k.skill for k in s.execute(select(Skill).where(Skill.learner_id == lr.id)).scalars()]
    projects = [f"{p.title}: {(p.description or '')[:120]}"
                for p in s.execute(select(Project).where(Project.learner_id == lr.id)).scalars()]
    recent = s.execute(select(MockInterview.questions).where(MockInterview.user_id == user_id)
                       .order_by(MockInterview.started_at.desc()).limit(3)).scalars().all()
    avoid = {q["q"] for qs in recent for q in (qs or [])}

    chosen: list[dict] = []
    if pack:
        for x in pack.past_questions or []:
            rnd = (x.get("round") or "").lower()
            if x.get("question") and (not rnd or data.kind in rnd):
                chosen.append({"q": x["question"], "points": [x["hint"]] if x.get("hint") else [],
                               "source": "pack"})
        chosen = chosen[:2]
    ai = _ai_questions(data.kind, data.role, lr, skills, projects, pack, N_QUESTIONS - len(chosen))
    chosen += ai
    seed = f"{user_id}{datetime.now(tz=timezone.utc).isoformat()}"
    if len(chosen) < N_QUESTIONS:
        have = {x["q"] for x in chosen}
        bank = [dict(x, source="bank") for x in BANK[data.kind] if x["q"] not in have]
        if data.kind == "hr" and not chosen:
            first = bank[0]  # "Tell me about yourself" opens most HR rounds
            chosen.append(first)
            bank = bank[1:]
        chosen += _pick(bank, seed, N_QUESTIONS - len(chosen), avoid)
    m = MockInterview(user_id=user_id, kind=data.kind, role=(data.role or "").strip() or None,
                      pack_id=pack.id if pack else None, mode=data.mode, questions=chosen[:N_QUESTIONS],
                      answers=[], ai_generated=bool(ai))
    s.add(m)
    s.flush()
    return interview_out(m)


def _mine(s: Session, user_id: str, mid: str) -> MockInterview:
    m = s.get(MockInterview, mid)
    if not m or m.user_id != user_id:
        raise NotFound("Mock interview not found", code="interview_not_found")
    return m


def _score_answer(kind: str, q: dict, transcript: str, seconds: float, mode: str) -> dict:
    m = speech.metrics(transcript, seconds)
    target = 120 if kind == "technical" else 90
    measured = {
        "pace": speech.pace_score(m["wpm"]) if mode == "voice" else None,
        "fillers": speech.filler_score(m["fillers_per_100"]),
        "confidence": speech.confidence_score(m, target),
    }
    content = speech.coverage(transcript, q.get("points") or [])
    if m["words"] < 15:
        content = min(content, 20.0)
    clarity = 55 + min(25, m["connectors"] * 6) - max(0, m["avg_sentence_words"] - 30) * 1.5
    if m["words"] < 25:
        clarity -= 25
    scores = {"content": content, "clarity": round(max(0, min(100, clarity)), 1), **measured}
    feedback, better, ai = None, [], False
    if m["words"] >= 5:
        judged = speech.ai_json(
            "You are a fair campus interviewer. Score the candidate's answer from 0 to 100 on content (correct, "
            "complete, specific), clarity (structured, easy to follow) and confidence (as it reads in the "
            "transcript). Give two or three sentences of feedback addressed to the candidate, and up to four "
            "points a stronger answer would add. Speech-to-text may contain small recognition errors: ignore them.",
            f"Interview type: {KINDS[kind]}\nQuestion: {q['q']}\nPoints a good answer covers: "
            f"{'; '.join(q.get('points') or []) or 'use your judgement'}\nCandidate's answer: {transcript[:4000]}\n"
            'Return JSON only: {"content": 0, "clarity": 0, "confidence": 0, "feedback": "...", "better": ["..."]}')
        if judged:
            ai = True
            for k in ("content", "clarity"):
                v = speech.num(judged.get(k))
                if v is not None:
                    scores[k] = v
            v = speech.num(judged.get("confidence"))
            if v is not None:  # blend: AI reads the wording, the measures read hedges and fillers
                scores["confidence"] = round((v + measured["confidence"]) / 2, 1)
            feedback = str(judged.get("feedback") or "").strip()[:800] or None
            better = [str(x).strip()[:200] for x in (judged.get("better") or []) if str(x).strip()][:4]
    if not feedback:
        feedback, better = _rule_feedback(m, scores, q, transcript, mode)
    parts = [(scores["content"], 0.4), (scores["clarity"], 0.2), (scores["confidence"], 0.2)]
    delivery = [x for x in (scores["pace"], scores["fillers"]) if x is not None]
    parts.append((sum(delivery) / len(delivery), 0.2))
    overall = round(sum(v * w for v, w in parts), 1)
    return {"metrics": m, "scores": scores, "overall": overall, "feedback": feedback, "better": better, "ai": ai}


def _rule_feedback(m: dict, sc: dict, q: dict, transcript: str, mode: str) -> tuple[str, list[str]]:
    tips = []
    if m["words"] < 25:
        tips.append("Your answer was very short. Aim for 45 to 90 seconds with one example.")
    if sc["content"] < 60 and q.get("points"):
        tips.append("Cover the key points the question expects (listed below).")
    if m["connectors"] == 0 and m["words"] >= 25:
        tips.append("Structure the answer: start with the main point, then 'for example', then a short conclusion.")
    if m["fillers_per_100"] > 4:
        top = sorted(m["fillers"].items(), key=lambda kv: -kv[1])[:3]
        tips.append("Cut filler words (" + ", ".join(f"'{k}' x{v}" for k, v in top) + "): pause silently instead.")
    if mode == "voice" and m["wpm"]:
        if m["wpm"] > 170:
            tips.append(f"You spoke fast ({m['wpm']} words a minute). Slow down to about 130-150.")
        elif m["wpm"] < 100:
            tips.append(f"You spoke slowly ({m['wpm']} words a minute). Aim for about 130-150.")
    if m["hedges"] >= 2:
        tips.append("Avoid 'I think maybe' and 'I guess': state what you know plainly.")
    if not tips:
        tips.append("Good answer. Make it even stronger with one concrete example or number.")
    have = set(speech.words(transcript))
    missing = [p for p in (q.get("points") or [])
               if not any(k in have for k in speech.words(p) if len(k) > 3)]
    return " ".join(tips), missing[:4]


def answer(s: Session, user_id: str, mid: str, data) -> dict:
    m = _mine(s, user_id, mid)
    if m.status != "in_progress":
        raise Conflict("This interview is finished", code="interview_done")
    nxt = len(m.answers or [])
    if data.index != nxt:
        raise Conflict("Answer the current question", code="wrong_question", details={"current": nxt})
    if nxt >= len(m.questions or []):
        raise Conflict("All questions are answered", code="no_more_questions")
    text = (data.transcript or "").strip()
    res = _score_answer(m.kind, m.questions[nxt], text, data.duration_sec or 0, m.mode) if text else {
        "metrics": speech.metrics("", 0), "overall": 0.0, "ai": False, "better": m.questions[nxt].get("points", [])[:4],
        "scores": {"content": 0.0, "clarity": 0.0, "confidence": 0.0, "pace": None, "fillers": None},
        "feedback": "Skipped. In a real interview, say what you do know and how you would find the rest."}
    m.answers = [*(m.answers or []), {"index": nxt, "transcript": text[:6000], "skipped": not text, **res}]
    if len(m.answers) >= len(m.questions):
        _finish(m)
    s.flush()
    return interview_out(m)


def _finish(m: MockInterview) -> None:
    ans = m.answers or []
    n = len(m.questions or []) or 1
    dims = {}
    for k in ("content", "clarity", "confidence", "pace", "fillers"):
        vals = [a["scores"].get(k) for a in ans if a["scores"].get(k) is not None]
        dims[k] = round(sum(vals) / len(vals), 1) if vals else None
    overall = round(sum(a["overall"] for a in ans) / n, 1)   # unanswered questions count as zero
    fill: dict[str, int] = {}
    for a in ans:
        for w, c in (a["metrics"].get("fillers") or {}).items():
            fill[w] = fill.get(w, 0) + c
    wpms = [a["metrics"]["wpm"] for a in ans if a["metrics"].get("wpm")]
    labels = {"content": "Content", "clarity": "Clarity", "confidence": "Confidence", "pace": "Pace",
              "fillers": "Few filler words"}
    ranked = sorted([(v, k) for k, v in dims.items() if v is not None], reverse=True)
    m.report = {
        "dimensions": dims, "filler_words": dict(sorted(fill.items(), key=lambda kv: -kv[1])[:6]),
        "avg_wpm": round(sum(wpms) / len(wpms)) if wpms else None,
        "strengths": [labels[k] for v, k in ranked[:2] if v >= 60],
        "improve": [labels[k] for v, k in ranked[::-1][:2] if v < 70],
        "skipped": sum(1 for a in ans if a.get("skipped")),
    }
    m.overall = overall
    m.status = "done"
    m.finished_at = datetime.now(tz=timezone.utc)


def finish_interview(s: Session, user_id: str, mid: str) -> dict:
    """End early: unanswered questions count as zero."""
    m = _mine(s, user_id, mid)
    if m.status == "in_progress":
        _finish(m)
        s.flush()
    return interview_out(m)


def list_interviews(s: Session, user_id: str) -> dict:
    rows = s.execute(select(MockInterview).where(MockInterview.user_id == user_id)
                     .order_by(MockInterview.started_at.desc()).limit(50)).scalars().all()
    done = [r for r in rows if r.status == "done"]
    return {"items": [interview_out(r, full=False) for r in rows],
            "average": round(sum(r.overall or 0 for r in done[:3]) / len(done[:3]), 1) if done else None,
            "kinds": KINDS}


def get_interview(s: Session, user_id: str, mid: str) -> dict:
    return interview_out(_mine(s, user_id, mid))


# ---------------------------------------------------------------- communication lab
def exercises() -> dict:
    return {
        "intro": {"title": "Self-introduction", "seconds": [60, 90],
                  "about": "Introduce yourself as you would to an interviewer.", "checklist": INTRO_POINTS},
        "read": {"title": "Read aloud", "about": "Read the passage clearly at a steady pace.",
                 "prompts": [{"id": k, "text": v} for k, v in READ_PASSAGES.items()]},
        "jam": {"title": "Just a minute", "seconds": [60, 60],
                "about": "Speak on the topic for one minute without long pauses or filler words.",
                "prompts": [{"id": k, "text": v} for k, v in JAM_TOPICS.items()]},
    }


def comm_out(a: CommAttempt) -> dict:
    return {"id": a.id, "exercise": a.exercise, "prompt_id": a.prompt_id, "prompt": a.prompt,
            "transcript": a.transcript, "duration_sec": a.duration_sec, "metrics": a.metrics,
            "scores": a.scores, "overall": a.overall, "feedback": a.feedback, "ai": a.ai_generated,
            "at": a.created_at.isoformat() if a.created_at else None}


def comm_attempt(s: Session, user_id: str, data) -> dict:
    _learner(s, user_id)
    if data.exercise not in ("intro", "read", "jam"):
        raise BadRequest("Unknown exercise", code="bad_exercise")
    if _today_count(s, CommAttempt, user_id, CommAttempt.created_at) >= DAILY_COMM:
        raise Conflict("That's enough practice for today. Come back tomorrow.", code="daily_limit")
    text = (data.transcript or "").strip()
    if len(speech.words(text)) < 5:
        raise BadRequest("We could not hear enough. Speak for longer, or check your microphone.",
                         code="too_short")
    secs = data.duration_sec or 0
    prompt = None
    if data.exercise == "read":
        prompt = READ_PASSAGES.get(data.prompt_id or "")
        if not prompt:
            raise BadRequest("Choose a passage", code="bad_prompt")
    elif data.exercise == "jam":
        prompt = JAM_TOPICS.get(data.prompt_id or "")
        if not prompt:
            raise BadRequest("Choose a topic", code="bad_prompt")
    m = speech.metrics(text, secs)
    sc: dict = {"fluency": speech.pace_score(m["wpm"]), "fillers": speech.filler_score(m["fillers_per_100"]),
                "confidence": speech.confidence_score(m, 120 if data.exercise != "read" else 40)}
    fb: list[str] = []
    ai = False
    if data.exercise == "read":
        sc["pronunciation"] = speech.read_accuracy(prompt, text)
        miss = speech.missed_words(prompt, text)
        if miss:
            fb.append("Words the recogniser did not catch clearly: " + ", ".join(miss) +
                      ". Practise saying them slowly, then at normal speed.")
        weights = {"pronunciation": 0.5, "fluency": 0.3, "fillers": 0.2}
    else:
        pts = INTRO_POINTS if data.exercise == "intro" else []
        sc["content"] = speech.coverage(text, pts) if pts else round(min(100, m["words"] / 1.3), 1)
        judged = speech.ai_json(
            "You are a spoken-English coach for engineering students. Judge the transcript of a spoken "
            "exercise. Score content (relevant, organised, specific) and grammar from 0 to 100, and give "
            "three short, specific tips. Speech-to-text may contain small recognition errors: ignore them.",
            f"Exercise: {'self-introduction for a job interview' if data.exercise == 'intro' else 'speak for one minute on: ' + prompt}\n"
            f"{'A good introduction covers: ' + '; '.join(INTRO_POINTS) if data.exercise == 'intro' else ''}\n"
            f"Transcript: {text[:4000]}\n"
            'Return JSON only: {"content": 0, "grammar": 0, "tips": ["..."]}')
        if judged:
            ai = True
            v = speech.num(judged.get("content"))
            if v is not None:
                sc["content"] = v
            sc["grammar"] = speech.num(judged.get("grammar"))
            fb += [str(x).strip()[:300] for x in (judged.get("tips") or []) if str(x).strip()][:3]
        lo, hi = (60, 90) if data.exercise == "intro" else (55, 75)
        if secs and secs < lo:
            fb.append(f"You spoke for {round(secs)} seconds. Aim for {lo}-{hi}.")
        elif secs and secs > hi + 30:
            fb.append(f"You spoke for {round(secs)} seconds. Keep it under {hi}.")
        if data.exercise == "intro":
            have = set(speech.words(text))
            missing = [p for p in INTRO_POINTS if not any(k in have for k in speech.words(p) if len(k) > 3)]
            if missing and not ai:
                fb.append("Add: " + ", ".join(missing) + ".")
        weights = {"content": 0.35, "fluency": 0.2, "fillers": 0.2, "confidence": 0.1, "grammar": 0.15}
    if m["fillers_per_100"] > 4:
        top = sorted(m["fillers"].items(), key=lambda kv: -kv[1])[:3]
        fb.append("Filler words: " + ", ".join(f"'{k}' x{v}" for k, v in top) + ". Pause silently instead.")
    if m["wpm"] and (m["wpm"] > 170 or m["wpm"] < 100):
        fb.append(f"Pace was {m['wpm']} words a minute; about 130-150 is easiest to follow.")
    use = {k: w for k, w in weights.items() if sc.get(k) is not None}
    overall = round(sum(sc[k] * w for k, w in use.items()) / sum(use.values()), 1)
    if not fb:
        fb.append("Clear and steady. Try a harder topic or a longer passage next.")
    a = CommAttempt(user_id=user_id, exercise=data.exercise, prompt_id=data.prompt_id, prompt=prompt,
                    transcript=text[:6000], duration_sec=secs, metrics=m, scores=sc, overall=overall,
                    feedback=fb, ai_generated=ai)
    s.add(a)
    s.flush()
    return comm_out(a)


def comm_history(s: Session, user_id: str) -> dict:
    rows = s.execute(select(CommAttempt).where(CommAttempt.user_id == user_id)
                     .order_by(CommAttempt.created_at.desc()).limit(60)).scalars().all()
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r.exercise, []).append(r.overall)
    summary = {k: {"attempts": len(v), "best": max(v), "last": v[0],
                   "trend": round(v[0] - v[min(len(v) - 1, 4)], 1) if len(v) > 1 else 0} for k, v in by.items()}
    recent = [r.overall for r in rows[:5]]
    return {"attempts": [comm_out(r) for r in rows[:20]], "summary": summary,
            "score": round(sum(recent) / len(recent), 1) if recent else None}


def require_student(ident) -> str:
    if not ident.has_role("student"):
        raise Forbidden("Only students practise here", code="students_only")
    return ident.user_id
