"""Measures taken from a spoken answer's transcript and its length in seconds.

The browser turns speech into text (Web Speech API) or the student types; no
audio or video reaches the server. Everything here is plain arithmetic on that
text, so it works without AI and gives the same numbers every time:

  pace         words per minute (about 110-160 reads as clear and unhurried)
  fillers      um, uh, like, basically, you know ... per 100 words
  hedges       "I think maybe", "sort of", "I guess" ... (sound unsure)
  read-aloud   how many words of a passage the recogniser heard as written

AI, when configured, adds judgement of content, clarity and grammar on top."""
from __future__ import annotations

import json
import logging
import re
from difflib import SequenceMatcher

log = logging.getLogger("lare-learner")

FILLERS = ["um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "like", "basically", "actually",
           "literally", "you know", "i mean", "kind of", "so yeah", "okay so", "right so"]
HEDGES = ["i think maybe", "i guess", "sort of", "kind of", "probably", "not sure", "i don't know",
          "maybe", "i suppose", "perhaps"]
CONNECTORS = ["first", "second", "then", "finally", "because", "therefore", "for example", "for instance",
              "however", "so that", "as a result", "in short", "to sum up", "which means", "also"]


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (text or "").lower())


def _count(text: str, phrases: list[str]) -> dict[str, int]:
    low = " " + " ".join(words(text)) + " "
    out = {}
    for p in phrases:
        n = low.count(" " + p + " ")
        if n:
            out[p] = n
    return out


def metrics(transcript: str, duration_sec: float) -> dict:
    w = words(transcript)
    n = len(w)
    mins = max(duration_sec or 0, 1) / 60
    fill = _count(transcript, FILLERS)
    # "like" and "actually" are often real words; count them at half weight.
    fill_n = sum(v * (0.5 if k in ("like", "actually", "literally") else 1) for k, v in fill.items())
    hedge = _count(transcript, HEDGES)
    sentences = [x for x in re.split(r"[.!?]+", transcript or "") if x.strip()]
    return {
        "words": n,
        "seconds": round(duration_sec or 0, 1),
        "wpm": round(n / mins) if duration_sec else None,
        "fillers": fill, "filler_count": round(fill_n, 1),
        "fillers_per_100": round(100 * fill_n / n, 1) if n else 0,
        "hedges": sum(hedge.values()),
        "connectors": sum(_count(transcript, CONNECTORS).values()),
        "avg_sentence_words": round(n / len(sentences), 1) if sentences else n,
        "unique_ratio": round(len(set(w)) / n, 2) if n else 0,
    }


def _clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


def pace_score(wpm: float | None) -> float | None:
    if not wpm:
        return None
    if 110 <= wpm <= 160:
        return 100.0
    gap = 110 - wpm if wpm < 110 else wpm - 160
    return _clamp(100 - gap * 1.6)


def filler_score(per_100: float) -> float:
    return _clamp(100 - per_100 * 12)


def confidence_score(m: dict, target_words: int) -> float:
    """Unsure language, fillers and a very short answer all read as low confidence."""
    s = 100 - m["hedges"] * 8 - m["fillers_per_100"] * 5
    if m["words"] < target_words * 0.4:
        s -= 25
    return round(_clamp(s), 1)


def read_accuracy(reference: str, transcript: str) -> float:
    """Share of the passage's words heard in order: a pronunciation proxy."""
    ref, got = words(reference), words(transcript)
    if not ref:
        return 0.0
    sm = SequenceMatcher(a=ref, b=got, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    return round(100 * matched / len(ref), 1)


def missed_words(reference: str, transcript: str, limit: int = 12) -> list[str]:
    ref, got = words(reference), words(transcript)
    sm = SequenceMatcher(a=ref, b=got, autojunk=False)
    out = []
    for tag, i1, i2, _j1, _j2 in sm.get_opcodes():
        if tag in ("replace", "delete"):
            out.extend(ref[i1:i2])
    seen, uniq = set(), []
    for x in out:
        if x not in seen and len(x) > 2:
            seen.add(x)
            uniq.append(x)
    return uniq[:limit]


def coverage(transcript: str, points: list[str]) -> float:
    """Rough content check without AI: how many expected points have a keyword in the answer."""
    if not points:
        return 60.0
    have = set(words(transcript))
    hit = 0
    for p in points:
        keys = [k for k in words(p) if len(k) > 3]
        if keys and any(k in have or k.rstrip("s") in have for k in keys):
            hit += 1
    return round(100 * hit / len(points), 1)


def ai_json(system: str, prompt: str, max_tokens: int = 700) -> dict | None:
    """One JSON reply from the configured AI, or None (not configured, stubbed or failed)."""
    try:
        from lare_common.ai import build_client_from_env
        parsed, res = build_client_from_env().complete_json(
            system=system, messages=[{"role": "user", "content": prompt}], fallback=None,
            max_tokens=max_tokens)
        if parsed is None or getattr(res, "stub", True):
            return None
        return parsed if isinstance(parsed, dict) else json.loads(parsed)
    except Exception:  # noqa: BLE001
        log.warning("AI scoring unavailable; using measured scores only")
        return None


def num(v, lo=0.0, hi=100.0) -> float | None:
    try:
        return round(max(lo, min(hi, float(v))), 1)
    except (TypeError, ValueError):
        return None
