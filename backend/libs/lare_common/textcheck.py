"""Checks a report or paper before submission: text copied from other documents
on the platform, and signals that text may be AI-generated.

Both are indicators for the student and the guide, not proof. The AI-text
score combines signals known to separate machine text from student writing:
uniform sentence lengths (low "burstiness"), stock phrases common in model
output, few personal or concrete details, and low vocabulary variety.
"""
from __future__ import annotations

import re
import statistics

_WORD = re.compile(r"[a-z0-9']+")
_SENT = re.compile(r"(?<=[.!?])\s+")
STOCK = [
    "delve", "delves", "delving", "tapestry", "in today's fast-paced", "in today's digital", "it is important to note",
    "it is worth noting", "plays a crucial role", "plays a pivotal role", "a testament to", "furthermore,", "moreover,",
    "in conclusion,", "in summary,", "overall,", "seamless", "seamlessly", "robust", "leverage", "leveraging",
    "harness the power", "unlock the potential", "navigate the complexities", "ever-evolving", "landscape of",
    "realm of", "embark on", "game-changer", "holistic", "paramount", "multifaceted", "underscores",
    "foster", "fostering", "streamline", "cutting-edge", "a myriad of", "plethora", "not only", "additionally,",
]


def _words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def shingles(text: str, n: int = 8) -> set[tuple[str, ...]]:
    w = _words(text)
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def overlap(text: str, others: list[tuple[str, str]], n: int = 8, limit: int = 5) -> dict:
    """Share of this text's 8-word runs that also appear in each other document."""
    mine = shingles(text, n)
    if not mine:
        return {"max_pct": 0.0, "matches": []}
    out = []
    for label, other in others:
        common = mine & shingles(other, n)
        if not common:
            continue
        pct = round(100 * len(common) / len(mine), 1)
        if pct >= 3:
            sample = " ".join(next(iter(sorted(common))))
            out.append({"source": label, "pct": pct, "sample": sample})
    out.sort(key=lambda x: -x["pct"])
    return {"max_pct": out[0]["pct"] if out else 0.0, "matches": out[:limit]}


def ai_signals(text: str) -> dict:
    text = (text or "").strip()
    words = _words(text)
    if len(words) < 80:
        return {"score": None, "level": "too_short", "signals": ["Write at least 80 words for an AI-text estimate."]}
    sents = [s for s in _SENT.split(text) if len(_words(s)) >= 3]
    lens = [len(_words(s)) for s in sents]
    signals, score = [], 0.0
    if len(lens) >= 5:
        mean = statistics.mean(lens)
        cv = statistics.pstdev(lens) / mean if mean else 0
        if cv < 0.35:
            score += 30
            signals.append("Sentence lengths are very even; people usually mix short and long sentences.")
        elif cv < 0.5:
            score += 12
    low = text.lower()
    hits = sorted({p for p in STOCK if p in low})
    per_k = len(hits) * 1000 / len(words)
    if per_k >= 6:
        score += 35
    elif per_k >= 3:
        score += 20
    elif hits:
        score += 8
    if hits:
        signals.append("Stock phrases often produced by AI: " + ", ".join(hits[:8]) + ".")
    ttr = len(set(words[:400])) / min(len(words), 400)
    if ttr < 0.42:
        score += 10
        signals.append("Low variety of words.")
    personal = re.search(r"\b(we|our|i|my)\b", low) is not None
    concrete = len(re.findall(r"\b\d+(\.\d+)?\b", text)) >= 2
    if not personal and not concrete:
        score += 15
        signals.append("No first-person account or specific numbers from your own work.")
    if re.search(r"(?m)^\s*(\*\*|#{1,3} )", text):
        score += 5
        signals.append("Markdown headings or bold markers pasted from a chat tool.")
    score = min(100.0, score)
    level = "high" if score >= 60 else "medium" if score >= 35 else "low"
    if not signals:
        signals.append("No strong signs of AI-generated text.")
    return {"score": round(score), "level": level, "signals": signals}


def check(text: str, others: list[tuple[str, str]]) -> dict:
    o = overlap(text, others)
    a = ai_signals(text)
    return {"words": len(_words(text)), "copied": o, "ai": a,
            "note": "These are indicators to review, not proof. Rewrite flagged parts in your own words "
                    "and cite every source you used."}
