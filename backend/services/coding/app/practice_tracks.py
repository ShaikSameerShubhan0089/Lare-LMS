"""Coding practice tracks: topic sheets, company question sets, complexity
feedback and external profile ratings.

* Sheets: trainers build ordered lists of practice problems, either a topic
  sheet or a company set. Every practice skill also gets an automatic sheet, so
  the page is useful before anyone curates one. Progress counts a problem as
  solved once all its hidden cases have passed.
* Complexity feedback: a static estimate of the time complexity of a
  submission (loop nesting, recursion, sorting, halving loops), compared with
  the editorial's stated complexity.
* External profiles: a student links public handles; ratings are read from the
  sites' public pages or APIs. Only the handle is sent.
"""
from __future__ import annotations

import ast
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound

from .models import CodingSession, CodingSheet, CodingSubmission, Editorial, ExternalProfile, Problem

PLATFORM = ("super_admin", "company_admin")
SHEET_STAFF = ("super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod")
PLATFORMS = ("codeforces", "codechef", "leetcode")
HANDLE = re.compile(r"^[A-Za-z0-9_.\-]{2,40}$")
REFRESH_EVERY = timedelta(minutes=30)
ORDER = ["O(1)", "O(log n)", "O(n)", "O(n log n)", "O(n^2)", "O(n^3)", "O(2^n)"]


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _aware(d):
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- solved
def solved_ids(s: Session, user_id: str) -> set[str]:
    rows = s.execute(select(CodingSession.problem_id).join(
        CodingSubmission, CodingSubmission.coding_session_id == CodingSession.id).where(
        CodingSession.candidate_id == user_id, CodingSession.kind == "practice",
        CodingSubmission.total_cases > 0, CodingSubmission.cases_passed == CodingSubmission.total_cases)).scalars()
    return set(rows)


def _bank(s: Session) -> dict[str, Problem]:
    return {p.id: p for p in s.execute(select(Problem).where(
        Problem.practice.is_(True), Problem.contest_only.is_not(True))).scalars()}


def _visible(sh: CodingSheet, ident) -> bool:
    return sh.college_id is None or ident.has_role(*PLATFORM) or sh.college_id in (ident.college_ids or [])


def _can_edit(sh: CodingSheet, ident) -> bool:
    if ident.has_role(*PLATFORM):
        return True
    return ident.has_role(*SHEET_STAFF) and sh.college_id is not None and sh.college_id in (ident.college_ids or [])


def _card(p: Problem, solved: set[str]) -> dict:
    return {"id": p.id, "title": p.title, "skill": p.skill, "difficulty": p.difficulty, "solved": p.id in solved}


def _summary(sid: str, kind: str, title: str, company, description, ids: list[str], bank, solved, extra=None) -> dict:
    live = [i for i in ids if i in bank]
    return {"id": sid, "kind": kind, "title": title, "company": company, "description": description,
            "problems": len(live), "solved": sum(1 for i in live if i in solved), **(extra or {})}


def list_sheets(s: Session, ident) -> dict:
    bank = _bank(s)
    solved = solved_ids(s, ident.user_id)
    curated = [x for x in s.execute(select(CodingSheet).order_by(CodingSheet.kind, CodingSheet.title)).scalars()
               if _visible(x, ident)]
    out = [_summary(x.id, x.kind, x.title, x.company, x.description, x.problem_ids or [], bank, solved,
                    {"can_edit": _can_edit(x, ident), "college_id": x.college_id}) for x in curated]
    by_skill: dict[str, list[Problem]] = {}
    for p in bank.values():
        by_skill.setdefault(p.skill or "General", []).append(p)
    rank = {"easy": 0, "medium": 1, "hard": 2}
    for skill, ps in sorted(by_skill.items()):
        ps.sort(key=lambda p: (rank.get(p.difficulty, 1), p.title))
        out.append(_summary(f"auto-{skill}", "auto", f"{skill} practice", None,
                            f"Every {skill} problem in the bank, easy to hard.", [p.id for p in ps], bank, solved,
                            {"can_edit": False}))
    return {"sheets": out, "can_create": ident.has_role(*SHEET_STAFF)}


def get_sheet(s: Session, ident, sid: str) -> dict:
    bank = _bank(s)
    solved = solved_ids(s, ident.user_id)
    if sid.startswith("auto-"):
        skill = sid[5:]
        rank = {"easy": 0, "medium": 1, "hard": 2}
        ps = sorted([p for p in bank.values() if (p.skill or "General") == skill],
                    key=lambda p: (rank.get(p.difficulty, 1), p.title))
        if not ps:
            raise NotFound("Sheet not found", code="sheet_not_found")
        base = _summary(sid, "auto", f"{skill} practice", None, None, [p.id for p in ps], bank, solved,
                        {"can_edit": False})
        return {**base, "items": [_card(p, solved) for p in ps]}
    sh = s.get(CodingSheet, sid)
    if not sh or not _visible(sh, ident):
        raise NotFound("Sheet not found", code="sheet_not_found")
    base = _summary(sh.id, sh.kind, sh.title, sh.company, sh.description, sh.problem_ids or [], bank, solved,
                    {"can_edit": _can_edit(sh, ident), "college_id": sh.college_id})
    return {**base, "items": [_card(bank[i], solved) for i in sh.problem_ids or [] if i in bank]}


def _clean_ids(s: Session, ids: list[str]) -> list[str]:
    bank = _bank(s)
    out = []
    for i in ids:
        if i not in bank:
            raise BadRequest("Only practice problems can go on a sheet", code="not_practice_problem",
                             details={"problem_id": i})
        if i not in out:
            out.append(i)
    return out


def create_sheet(s: Session, ident, data) -> dict:
    if not ident.has_role(*SHEET_STAFF):
        raise Forbidden("Only trainers and staff can create sheets", code="forbidden")
    if data.kind == "company" and not (data.company or "").strip():
        raise BadRequest("Name the company for a company set", code="company_required")
    platform = ident.has_role(*PLATFORM)
    college = None if (platform and data.all_colleges) else (ident.college_ids[0] if ident.college_ids else None)
    if college is None and not platform:
        raise Forbidden("You are not linked to a college", code="no_college")
    sh = CodingSheet(kind=data.kind, title=data.title.strip(), company=(data.company or "").strip() or None,
                     description=(data.description or "").strip() or None,
                     problem_ids=_clean_ids(s, data.problem_ids), college_id=college, created_by=ident.user_id)
    s.add(sh)
    s.flush()
    return get_sheet(s, ident, sh.id)


def patch_sheet(s: Session, ident, sid: str, data) -> dict:
    sh = s.get(CodingSheet, sid)
    if not sh or not _visible(sh, ident):
        raise NotFound("Sheet not found", code="sheet_not_found")
    if not _can_edit(sh, ident):
        raise Forbidden("You cannot edit this sheet", code="forbidden")
    sent = data.model_fields_set
    if "title" in sent and data.title:
        sh.title = data.title.strip()
    if "company" in sent:
        sh.company = (data.company or "").strip() or None
    if "description" in sent:
        sh.description = (data.description or "").strip() or None
    if "problem_ids" in sent and data.problem_ids is not None:
        sh.problem_ids = _clean_ids(s, data.problem_ids)
    s.flush()
    return get_sheet(s, ident, sh.id)


def delete_sheet(s: Session, ident, sid: str) -> None:
    sh = s.get(CodingSheet, sid)
    if not sh or not _visible(sh, ident):
        raise NotFound("Sheet not found", code="sheet_not_found")
    if not _can_edit(sh, ident):
        raise Forbidden("You cannot delete this sheet", code="forbidden")
    s.delete(sh)


# ---------------------------------------------------------------- complexity
def _norm_big_o(text: str | None) -> str | None:
    if not text:
        return None
    m = re.search(r"O\(([^)]*)\)", text.replace(" ", "").replace("²", "^2").replace("³", "^3"))
    if not m:
        return None
    t = m.group(1).lower().replace("*", "").replace("logn", "log n").replace("nlog n", "n log n")
    t = t.replace("n^1", "n").replace("nn", "n^2")
    for o in ORDER:
        if o[2:-1].replace(" ", "") == t.replace(" ", ""):
            return o
    if t in ("n+m", "v+e", "m+n"):
        return "O(n)"
    if "2^" in t or "!" in t:
        return "O(2^n)"
    return None


class _PyVisitor(ast.NodeVisitor):
    def __init__(self):
        self.depth = 0
        self.max_depth = 0
        self.halving = False
        self.sorts = 0
        self.fn_stack: list[str] = []
        self.recursion_calls: dict[str, int] = {}
        self.memo = False

    def _loop(self, node, halving=False):
        self.depth += 1
        self.max_depth = max(self.max_depth, self.depth)
        if halving:
            self.halving = True
        self.generic_visit(node)
        self.depth -= 1

    def visit_For(self, node):
        self._loop(node)

    def visit_While(self, node):
        src = ast.dump(node)
        halving = ("FloorDiv" in src or "RShift" in src or "Div" in src) and ("Constant(value=2)" in src or "RShift" in src)
        if halving and self.depth == 0:
            # a halving loop alone is logarithmic; count it as no extra depth
            self.halving = True
            self.generic_visit(node)
            return
        self._loop(node, halving)

    def visit_ListComp(self, node):
        self.depth += len(node.generators)
        self.max_depth = max(self.max_depth, self.depth)
        self.generic_visit(node)
        self.depth -= len(node.generators)

    visit_SetComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp
    visit_DictComp = visit_ListComp

    def visit_FunctionDef(self, node):
        for d in node.decorator_list:
            if "cache" in ast.dump(d):
                self.memo = True
        self.fn_stack.append(node.name)
        outer = self.depth
        self.depth = 0
        self.generic_visit(node)
        self.depth = outer
        self.fn_stack.pop()

    def visit_Call(self, node):
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        if name in ("sorted", "sort"):
            self.sorts += 1
        if name in ("bisect_left", "bisect_right", "bisect", "heappush", "heappop"):
            self.halving = True
        if self.fn_stack and name == self.fn_stack[-1]:
            self.recursion_calls[name] = self.recursion_calls.get(name, 0) + 1
        self.generic_visit(node)


def _estimate_python(code: str) -> tuple[str | None, list[str]]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None, ["The code could not be parsed."]
    v = _PyVisitor()
    v.visit(tree)
    why = []
    if any(n >= 2 for n in v.recursion_calls.values()) and not v.memo and "memo" not in code and "dp" not in code:
        why.append("A function calls itself more than once per call without memoisation.")
        return "O(2^n)", why
    d = v.max_depth
    if v.recursion_calls and d == 0:
        why.append("Recursion with one call per level.")
        d = 1
    if d >= 3:
        est = "O(n^3)"
    elif d == 2:
        est = "O(n^2)"
    elif d == 1:
        est = "O(n log n)" if (v.halving or v.sorts) else "O(n)"
    else:
        est = "O(n log n)" if v.sorts else "O(log n)" if v.halving else "O(1)"
    if d:
        why.append(f"Loops are nested {d} deep.")
    if v.sorts:
        why.append("Sorting costs O(n log n).")
        if ORDER.index(est) < ORDER.index("O(n log n)"):
            est = "O(n log n)"
    if v.halving:
        why.append("A loop halves its range (binary search or a heap).")
    return est, why


_LOOP_RX = re.compile(r"\b(for|while)\s*\(")


def _estimate_braces(code: str) -> tuple[str | None, list[str]]:
    """C, C++, Java, JavaScript: track loop nesting through braces."""
    depth_stack: list[bool] = []
    pending = False
    cur = best = 0
    halving = bool(re.search(r"(/=\s*2|>>=\s*1|mid\s*=)", code))
    sorts = bool(re.search(r"\b(sort|Arrays\.sort|Collections\.sort|qsort)\s*\(", code))
    clean = re.sub(r"//[^\n]*|/\*.*?\*/|\"(\\.|[^\"])*\"", "", code, flags=re.S)
    i = 0
    while i < len(clean):
        m = _LOOP_RX.match(clean, i)
        if m:
            pending = True
            i = m.end()
            continue
        ch = clean[i]
        if ch == "{":
            depth_stack.append(pending)
            if pending:
                cur += 1
                best = max(best, cur)
            pending = False
        elif ch == "}":
            if depth_stack and depth_stack.pop():
                cur -= 1
        i += 1
    why = [f"Loops are nested {best} deep."] if best else []
    est = {0: "O(1)", 1: "O(n)", 2: "O(n^2)"}.get(best, "O(n^3)")
    if best <= 1 and (sorts or (halving and best == 1)):
        est = "O(n log n)"
        why.append("Sorting or a halving loop adds a log factor.")
    elif best == 0 and halving:
        est = "O(log n)"
        why.append("A loop halves its range.")
    return est, why


def complexity(s: Session, user_id: str, sid: str) -> dict:
    cs = s.get(CodingSession, sid)
    if not cs or cs.candidate_id != user_id or cs.kind != "practice":
        raise NotFound("Practice session not found", code="session_not_found")
    sub = s.execute(select(CodingSubmission).where(CodingSubmission.coding_session_id == sid)
                    .order_by(CodingSubmission.submitted_at.desc())).scalars().first()
    code = sub.code if sub else cs.draft_code
    if not (code or "").strip():
        raise Conflict("Write or submit code first", code="no_code")
    if cs.language == "python":
        est, why = _estimate_python(code)
    else:
        est, why = _estimate_braces(code)
    ed = s.get(Editorial, cs.problem_id)
    expected = _norm_big_o(ed.complexity) if ed else None
    verdict, tip = "unknown", None
    if est and expected:
        a, b = ORDER.index(est), ORDER.index(expected)
        verdict = "matches" if a == b else "slower" if a > b else "faster"
        if verdict == "slower":
            tip = f"The editorial solution runs in {expected}. Look for a way to drop one level of looping, " \
                  "for example with a hash map, two pointers, sorting first or prefix sums."
        elif verdict == "faster":
            tip = "Your estimate is lower than the editorial's; check that the solution handles every case."
    elif est in ("O(n^2)", "O(n^3)", "O(2^n)"):
        tip = "For inputs of 10^5 or more, aim for O(n log n) or better."
    return {"session_id": sid, "language": cs.language, "estimate": est, "reasons": why,
            "expected": expected, "verdict": verdict, "tip": tip,
            "note": "A static estimate from the code's structure, not a measurement."}


# ---------------------------------------------------------------- external profiles
def http_json(url: str, body: dict | None = None) -> dict:
    """Replaceable in tests. Sends only the public handle in the URL or body."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "LARE-LMS/1.0", "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310 — fixed https hosts
        return json.loads(r.read(400_000).decode("utf-8", "replace"))


def http_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "LARE-LMS/1.0"})
    with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310
        return r.read(800_000).decode("utf-8", "replace")


def _fetch(platform: str, handle: str) -> dict:
    if platform == "codeforces":
        d = http_json(f"https://codeforces.com/api/user.info?handles={handle}")
        if d.get("status") != "OK" or not d.get("result"):
            raise ValueError("Handle not found on Codeforces")
        u = d["result"][0]
        return {"rating": u.get("rating"), "max_rating": u.get("maxRating"), "rank": u.get("rank"), "solved": None}
    if platform == "leetcode":
        q = ("query p($u:String!){matchedUser(username:$u){submitStats{acSubmissionNum{difficulty count}}}"
             " userContestRanking(username:$u){rating topPercentage}}")
        d = http_json("https://leetcode.com/graphql", {"query": q, "variables": {"u": handle}})
        data = d.get("data") or {}
        mu = data.get("matchedUser")
        if not mu:
            raise ValueError("Handle not found on LeetCode")
        solved = next((x.get("count") for x in (mu.get("submitStats") or {}).get("acSubmissionNum") or []
                       if x.get("difficulty") == "All"), None)
        cr = data.get("userContestRanking") or {}
        rating = round(cr["rating"]) if cr.get("rating") else None
        top = cr.get("topPercentage")
        return {"rating": rating, "max_rating": None, "rank": f"top {top}%" if top else None, "solved": solved}
    if platform == "codechef":
        html = http_text(f"https://www.codechef.com/users/{handle}")
        m = re.search(r'class="rating-number"[^>]*>\s*(\d{3,4})', html)
        if not m:
            raise ValueError("Handle not found on CodeChef")
        mx = re.search(r"Highest Rating\s*(\d{3,4})", html)
        stars = re.search(r'class="rating-star"[^>]*>(.*?)</div>', html, re.S)
        return {"rating": int(m.group(1)), "max_rating": int(mx.group(1)) if mx else None,
                "rank": f"{stars.group(1).count('&#9733;') or stars.group(1).count('★')}★" if stars else None,
                "solved": None}
    raise BadRequest("Unknown platform", code="bad_platform")


def _profile_out(p: ExternalProfile) -> dict:
    links = {"codeforces": "https://codeforces.com/profile/", "codechef": "https://www.codechef.com/users/",
             "leetcode": "https://leetcode.com/u/"}
    return {"platform": p.platform, "handle": p.handle, "url": links[p.platform] + p.handle, "rating": p.rating,
            "max_rating": p.max_rating, "rank": p.rank, "solved": p.solved,
            "fetched_at": _aware(p.fetched_at).isoformat() if p.fetched_at else None, "error": p.error}


def profiles(s: Session, user_id: str) -> list[dict]:
    rows = {p.platform: p for p in s.execute(select(ExternalProfile).where(ExternalProfile.user_id == user_id)).scalars()}
    return [_profile_out(rows[k]) for k in PLATFORMS if k in rows]


def set_handles(s: Session, user_id: str, data) -> list[dict]:
    sent = data.model_fields_set
    for platform in PLATFORMS:
        if platform not in sent:
            continue
        h = (getattr(data, platform) or "").strip().lstrip("@")
        row = s.execute(select(ExternalProfile).where(ExternalProfile.user_id == user_id,
                                                      ExternalProfile.platform == platform)).scalars().first()
        if not h:
            if row:
                s.delete(row)
            continue
        if not HANDLE.match(h):
            raise BadRequest(f"That does not look like a {platform} handle", code="bad_handle")
        if row and row.handle == h:
            continue
        if row:
            row.handle, row.rating, row.max_rating, row.rank, row.solved, row.fetched_at, row.error = h, None, None, None, None, None, None
        else:
            s.add(ExternalProfile(user_id=user_id, platform=platform, handle=h))
    s.flush()
    return refresh(s, user_id, force=True)


def refresh(s: Session, user_id: str, force: bool = False) -> list[dict]:
    rows = list(s.execute(select(ExternalProfile).where(ExternalProfile.user_id == user_id)).scalars())
    now = _now()
    if not force and rows and all(p.fetched_at and now - _aware(p.fetched_at) < REFRESH_EVERY for p in rows):
        raise Conflict("Ratings were updated in the last 30 minutes", code="refresh_too_soon")
    for p in rows:
        if p.fetched_at and now - _aware(p.fetched_at) < REFRESH_EVERY:
            continue   # changed handles have no fetched_at, so they are always read
        try:
            got = _fetch(p.platform, p.handle)
            p.rating, p.max_rating, p.rank, p.solved = got["rating"], got["max_rating"], got["rank"], got["solved"]
            p.error = None
        except ValueError as e:
            p.error = str(e)[:255]
        except Exception:  # noqa: BLE001 — site down or changed; keep the last rating
            p.error = "Could not reach the site; showing the last rating"
        p.fetched_at = now
    s.flush()
    return profiles(s, user_id)
