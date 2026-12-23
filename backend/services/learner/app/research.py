"""Research track (LARE Learn, Phase 4): literature search, reading library,
paper workspace with guide review, and the publication path.

Literature search asks OpenAlex (open scholarly index, no key) and falls back
to Crossref. Only the search words, year and page go to those services: never
the student's name or account. Results are cached for six hours.

A paper belongs to its owner and co-authors (students of the same college).
They write it section by section on a template (IEEE, Springer, review
paper), keep numbered references, and submit it for review. Any guide of the
college (faculty, HOD, trainer, college admin) can take it up, comment on
sections, ask for changes or approve it. Every submission keeps a version.

After approval the authors track publication attempts at venues (journals,
conferences) through planned -> submitted -> under review -> revision ->
accepted -> published, or rejected / withdrawn. Only one attempt per paper
can be active at a time. Published entries feed the NAAC/NBA export."""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Conflict, Forbidden, NotFound, ServiceUnavailable, TooManyRequests

from lare_common.security import new_id
from lare_common import textcheck

from . import speech
from .models import LibraryItem, Learner, PaperComment, PaperVersion, Publication, ResearchPaper, Venue

log = logging.getLogger("lare-learner")

PLATFORM = ("super_admin", "company_admin")
GUIDES = ("super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer")
STAFF_VIEW = (*GUIDES, "tpo")

TEMPLATES = {
    "ieee": {"label": "IEEE conference paper", "sections": [
        ("introduction", "Introduction", 300), ("related_work", "Related work", 300),
        ("methodology", "Proposed method", 400), ("results", "Results and discussion", 400),
        ("conclusion", "Conclusion and future work", 120)]},
    "springer": {"label": "Springer (LNCS) paper", "sections": [
        ("introduction", "Introduction", 300), ("related_work", "Related work", 300),
        ("methodology", "Methodology", 400), ("experiments", "Experiments", 300),
        ("discussion", "Discussion", 200), ("conclusion", "Conclusion", 120)]},
    "review": {"label": "Review / survey paper", "sections": [
        ("introduction", "Introduction", 300), ("method", "Survey method", 200),
        ("taxonomy", "Taxonomy of approaches", 500), ("comparison", "Comparison", 400),
        ("challenges", "Open challenges", 250), ("conclusion", "Conclusion", 120)]},
}
EDITABLE = ("draft", "changes_requested")
MAX_AUTHORS = 6
MAX_PAPERS = 10
PUB_STATUSES = ("planned", "submitted", "under_review", "revision", "accepted", "published", "rejected", "withdrawn")
PUB_CLOSED = ("published", "rejected", "withdrawn")
PUB_NEXT = {
    "planned": ("submitted", "withdrawn"),
    "submitted": ("under_review", "accepted", "rejected", "withdrawn"),
    "under_review": ("revision", "accepted", "rejected", "withdrawn"),
    "revision": ("under_review", "submitted", "accepted", "rejected", "withdrawn"),
    "accepted": ("published", "withdrawn"),
    "published": (), "rejected": (), "withdrawn": (),
}
INDEXING = ("Scopus", "Web of Science", "UGC-CARE", "IEEE Xplore", "Springer", "ACM DL", "Google Scholar", "DOAJ")


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _iso(d: datetime | None) -> str | None:
    if not d:
        return None
    return (d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d).isoformat()


def _learner(s: Session, user_id: str) -> Learner:
    lr = s.execute(select(Learner).where(Learner.user_id == user_id)).scalars().first()
    if not lr:
        raise NotFound("No learner profile for this account", code="learner_not_found")
    return lr


def _clean(v: str | None, n: int) -> str | None:
    v = (v or "").strip()
    return v[:n] or None


# ================================================================ literature search
def fetch_json(url: str, timeout: int = 12) -> dict:
    """GET a JSON document. Module-level so tests can replace it."""
    req = urllib.request.Request(url, headers={"User-Agent": "LARE-LMS/1.0 (literature search)",
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https hosts below
        return json.loads(r.read().decode("utf-8"))


_CACHE: dict[str, tuple[float, dict]] = {}
_HITS: dict[str, list[float]] = {}
CACHE_TTL = 6 * 3600
SEARCHES_PER_HOUR = 60


def _limit(user_id: str) -> None:
    now = time.time()
    hits = [t for t in _HITS.get(user_id, []) if now - t < 3600]
    if len(hits) >= SEARCHES_PER_HOUR:
        raise TooManyRequests("Search limit reached. Try again in a while.", code="search_limit")
    hits.append(now)
    _HITS[user_id] = hits


def _abstract(inv: dict | None) -> str | None:
    if not inv:
        return None
    pos = [(i, w) for w, idx in inv.items() for i in idx]
    return " ".join(w for _, w in sorted(pos))[:3000] or None


def _doi(v: str | None) -> str | None:
    if not v:
        return None
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", v.strip(), flags=re.I) or None


def _openalex(q: str, year_from: int | None, oa: bool, page: int) -> dict:
    filters = []
    if year_from:
        filters.append(f"from_publication_date:{year_from}-01-01")
    if oa:
        filters.append("is_oa:true")
    params = {"search": q, "per-page": "20", "page": str(page),
              "select": "id,doi,title,publication_year,authorships,primary_location,cited_by_count,"
                        "abstract_inverted_index,open_access,type"}
    if filters:
        params["filter"] = ",".join(filters)
    data = fetch_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
    items = []
    for w in data.get("results") or []:
        loc = w.get("primary_location") or {}
        src = (loc.get("source") or {}).get("display_name")
        doi = _doi(w.get("doi"))
        items.append({
            "external_id": doi or (w.get("id") or "").rsplit("/", 1)[-1],
            "title": (w.get("title") or "Untitled")[:1000],
            "authors": [((a.get("author") or {}).get("display_name") or "")[:120]
                        for a in (w.get("authorships") or [])[:12] if a.get("author")],
            "year": w.get("publication_year"), "venue": src, "doi": doi,
            "url": (f"https://doi.org/{doi}" if doi else loc.get("landing_page_url") or w.get("id")),
            "oa_url": (w.get("open_access") or {}).get("oa_url"),
            "abstract": _abstract(w.get("abstract_inverted_index")),
            "citations": w.get("cited_by_count"), "kind": w.get("type")})
    return {"source": "OpenAlex", "total": (data.get("meta") or {}).get("count"), "items": items}


def _crossref(q: str, year_from: int | None, page: int) -> dict:
    params = {"query": q, "rows": "20", "offset": str((page - 1) * 20),
              "select": "DOI,title,author,issued,container-title,is-referenced-by-count,type,URL,abstract"}
    if year_from:
        params["filter"] = f"from-pub-date:{year_from}"
    data = fetch_json("https://api.crossref.org/works?" + urllib.parse.urlencode(params))
    msg = data.get("message") or {}
    items = []
    for w in msg.get("items") or []:
        doi = _doi(w.get("DOI"))
        parts = ((w.get("issued") or {}).get("date-parts") or [[None]])[0]
        abstract = re.sub(r"<[^>]+>", " ", w.get("abstract") or "").strip() or None
        items.append({
            "external_id": doi or new_id(), "title": ((w.get("title") or ["Untitled"])[0])[:1000],
            "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip()[:120]
                        for a in (w.get("author") or [])[:12]],
            "year": parts[0] if parts else None, "venue": ((w.get("container-title") or [None])[0]),
            "doi": doi, "url": w.get("URL"), "oa_url": None, "abstract": abstract[:3000] if abstract else None,
            "citations": w.get("is-referenced-by-count"), "kind": w.get("type")})
    return {"source": "Crossref", "total": msg.get("total-results"), "items": items}


def search(s: Session, user_id: str, q: str, year_from: int | None, oa: bool, page: int) -> dict:
    q = re.sub(r"\s+", " ", (q or "").strip())[:200]
    if len(q) < 3:
        raise BadRequest("Type at least 3 characters to search", code="query_too_short")
    page = max(1, min(page or 1, 10))
    key = json.dumps([q.lower(), year_from, oa, page])
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        res = hit[1]
    else:
        _limit(user_id)
        try:
            res = _openalex(q, year_from, oa, page)
        except Exception:  # noqa: BLE001
            log.warning("OpenAlex search failed; trying Crossref")
            try:
                res = _crossref(q, year_from, page)
            except Exception:  # noqa: BLE001
                log.warning("Crossref search failed too")
                raise ServiceUnavailable("Literature search is not reachable right now. Try again soon.",
                                         code="search_unavailable") from None
        if len(_CACHE) > 500:
            _CACHE.clear()
        _CACHE[key] = (time.time(), res)
    saved = set(s.execute(select(LibraryItem.external_id).where(LibraryItem.user_id == user_id)).scalars())
    return {**res, "page": page, "query": q,
            "items": [dict(x, saved=x["external_id"] in saved) for x in res["items"]]}


# ================================================================ library
def cite(item: dict, style: str = "ieee", n: int | None = None) -> str:
    authors = [a for a in (item.get("authors") or []) if a]

    def initials(name: str) -> str:
        bits = name.split()
        if len(bits) < 2:
            return name
        return " ".join(f"{b[0]}." for b in bits[:-1]) + " " + bits[-1]

    title, venue, year, doi = item.get("title") or "", item.get("venue"), item.get("year"), item.get("doi")
    if style == "apa":
        def apa(name: str) -> str:
            bits = name.split()
            return f"{bits[-1]}, {' '.join(b[0] + '.' for b in bits[:-1])}" if len(bits) > 1 else name
        ns = [apa(a) for a in authors[:20]]
        names = (", ".join(ns[:-1]) + ", & " + ns[-1]) if len(ns) > 1 else (ns[0] if ns else "Anonymous")
        out = f"{names} ({year or 'n.d.'}). {title}."
        if venue:
            out += f" {venue}."
        if doi:
            out += f" https://doi.org/{doi}"
        return out
    names = [initials(a) for a in authors]
    if len(names) > 6:
        who = f"{names[0]} et al."
    elif len(names) == 2:
        who = f"{names[0]} and {names[1]}"
    elif len(names) > 2:
        who = ", ".join(names[:-1]) + ", and " + names[-1]
    else:
        who = names[0] if names else "Anonymous"
    out = f"{who}, \u201c{title},\u201d"
    if venue:
        out += f" {venue},"
    out += f" {year}." if year else " n.d."
    if doi:
        out += f" doi: {doi}."
    return (f"[{n}] " if n else "") + out


def bibtex(items: list[dict]) -> str:
    out = []
    for i, x in enumerate(items, 1):
        first = ((x.get("authors") or ["anon"])[0].split() or ["anon"])[-1]
        key = re.sub(r"\W", "", f"{first}{x.get('year') or ''}{i}").lower()
        kind = "inproceedings" if "proceed" in (x.get("venue") or "").lower() or x.get("kind") == "proceedings-article" \
            else "article"
        fields = {"title": x.get("title"), "author": " and ".join(x.get("authors") or []),
                  "year": x.get("year"), ("booktitle" if kind == "inproceedings" else "journal"): x.get("venue"),
                  "doi": x.get("doi"), "url": x.get("url")}
        body = ",\n".join(f"  {k} = {{{str(v).replace('{', '').replace('}', '')}}}" for k, v in fields.items() if v)
        out.append(f"@{kind}{{{key},\n{body}\n}}")
    return "\n\n".join(out) + "\n"


def lib_out(x: LibraryItem) -> dict:
    d = {"id": x.id, "external_id": x.external_id, "title": x.title, "authors": x.authors or [], "year": x.year,
         "venue": x.venue, "doi": x.doi, "url": x.url, "abstract": x.abstract, "citations": x.citations,
         "kind": x.kind, "tags": x.tags or [], "notes": x.notes, "summary": x.summary,
         "read_status": x.read_status, "added_at": _iso(x.created_at)}
    d["cite_ieee"] = cite(d, "ieee")
    d["cite_apa"] = cite(d, "apa")
    return d


def library(s: Session, user_id: str, q: str | None, tag: str | None) -> dict:
    rows = s.execute(select(LibraryItem).where(LibraryItem.user_id == user_id)
                     .order_by(LibraryItem.created_at.desc())).scalars().all()
    items = [lib_out(x) for x in rows]
    if tag:
        items = [x for x in items if tag in x["tags"]]
    if q:
        ql = q.lower()
        items = [x for x in items if ql in (x["title"] or "").lower() or ql in (x["notes"] or "").lower()
                 or any(ql in a.lower() for a in x["authors"])]
    tags = sorted({t for x in rows for t in (x.tags or [])})
    return {"items": items, "tags": tags, "count": len(rows)}


def save_item(s: Session, user_id: str, data) -> dict:
    ext = _clean(data.external_id, 255) or (f"doi:{_doi(data.doi)}" if data.doi else f"manual:{new_id()}")
    x = s.execute(select(LibraryItem).where(LibraryItem.user_id == user_id,
                                            LibraryItem.external_id == ext)).scalars().first()
    if not x:
        if s.execute(select(func.count()).select_from(LibraryItem).where(
                LibraryItem.user_id == user_id)).scalar_one() >= 500:
            raise Conflict("Your library is full (500 papers). Remove some first.", code="library_full")
        x = LibraryItem(user_id=user_id, external_id=ext, title=data.title.strip()[:1000])
        s.add(x)
    x.title = data.title.strip()[:1000]
    x.authors = [a.strip()[:120] for a in data.authors if a.strip()][:30]
    x.year, x.venue, x.doi = data.year, _clean(data.venue, 512), _doi(data.doi)
    x.url = data.url if data.url and data.url.lower().startswith(("https://", "http://")) else None
    x.abstract, x.citations, x.kind = _clean(data.abstract, 3000), data.citations, _clean(data.kind, 32)
    if data.tags is not None:
        x.tags = sorted({t.strip()[:40] for t in data.tags if t.strip()})[:12]
    if data.notes is not None:
        x.notes = _clean(data.notes, 20000)
    s.flush()
    return lib_out(x)


def _item(s: Session, user_id: str, iid: str) -> LibraryItem:
    x = s.get(LibraryItem, iid)
    if not x or x.user_id != user_id:
        raise NotFound("Not in your library", code="library_item_not_found")
    return x


def patch_item(s: Session, user_id: str, iid: str, data) -> dict:
    x = _item(s, user_id, iid)
    sent = data.model_fields_set
    if "notes" in sent:
        x.notes = _clean(data.notes, 20000)
    if "tags" in sent and data.tags is not None:
        x.tags = sorted({t.strip()[:40] for t in data.tags if t.strip()})[:12]
    if "read_status" in sent and data.read_status:
        x.read_status = data.read_status
    s.flush()
    return lib_out(x)


def delete_item(s: Session, user_id: str, iid: str) -> dict:
    s.delete(_item(s, user_id, iid))
    return {"deleted": iid}


def summarise_item(s: Session, user_id: str, iid: str) -> dict:
    x = _item(s, user_id, iid)
    if not x.abstract:
        raise BadRequest("This paper has no abstract to summarise. Add your own notes instead.", code="no_abstract")
    data = speech.ai_json(
        "You help undergraduate students read research papers. Be concrete and short.",
        f"Title: {x.title}\nAbstract: {x.abstract}\n\nGive 3 to 5 key points as short bullet sentences covering: the "
        'problem, the method, the main result, and one limitation if stated. Return JSON only: {"points": ["..."]}',
        400)
    pts = [str(p)[:300] for p in (data or {}).get("points") or [] if str(p).strip()][:5]
    if not pts:   # no AI: the abstract's first sentences
        sents = re.split(r"(?<=[.!?])\s+", x.abstract)
        pts = [t.strip()[:300] for t in sents[:4] if len(t.split()) >= 3] or [x.abstract[:300]]
    x.summary = pts
    s.flush()
    return lib_out(x)


# ================================================================ papers
def _blank_sections(template: str) -> list[dict]:
    return [{"key": k, "title": t, "body": ""} for k, t, _ in TEMPLATES[template]["sections"]]


def _role(p: ResearchPaper, ident) -> str | None:
    if p.owner_id == ident.user_id:
        return "owner"
    if any(a.get("user_id") == ident.user_id for a in p.authors or []):
        return "author"
    if ident.has_role(*PLATFORM):
        return "staff"
    if ident.has_role(*STAFF_VIEW) and p.college_id in (ident.college_ids or []):
        return "staff"
    return None


def _paper(s: Session, ident, pid: str) -> tuple[ResearchPaper, str]:
    p = s.get(ResearchPaper, pid)
    role = _role(p, ident) if p else None
    if not p or not role:
        raise NotFound("Paper not found", code="paper_not_found")
    return p, role


def _can_guide(p: ResearchPaper, ident) -> bool:
    return ident.has_role(*PLATFORM) or (ident.has_role(*GUIDES) and p.college_id in (ident.college_ids or []))


def _words(t: str | None) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", t or ""))


def citation_check(p: ResearchPaper) -> dict:
    text = " ".join([p.abstract or ""] + [x.get("body") or "" for x in p.sections or []])
    used: set[int] = set()
    for grp in re.findall(r"\[(\d+(?:\s*[-,\u2013]\s*\d+)*)\]", text):
        for part in re.split(r"\s*,\s*", grp):
            m = re.match(r"(\d+)\s*[-\u2013]\s*(\d+)", part)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                used.update(range(min(a, b), min(max(a, b), min(a, b) + 50) + 1))
            elif part.strip().isdigit():
                used.add(int(part))
    n = len(p.references or [])
    return {"missing": sorted(i for i in used if i < 1 or i > n),
            "uncited": [i for i in range(1, n + 1) if i not in used], "cited": len([i for i in used if 1 <= i <= n])}


def paper_out(s: Session, p: ResearchPaper, ident, role: str, full: bool = True) -> dict:
    tpl = TEMPLATES.get(p.template, TEMPLATES["ieee"])
    targets = {k: w for k, _, w in tpl["sections"]}
    words = _words(p.abstract) + sum(_words(x.get("body")) for x in p.sections or [])
    d = {"id": p.id, "title": p.title, "template": p.template, "template_label": tpl["label"], "area": p.area,
         "status": p.status, "version": p.version, "words": words, "authors": p.authors or [],
         "guide_id": p.guide_id, "guide_name": p.guide_name, "college_id": p.college_id,
         "updated_at": _iso(p.updated_at), "role": role,
         "can_edit": role in ("owner", "author") and p.status in EDITABLE,
         "can_review": _can_guide(p, ident) and role == "staff",
         "references": len(p.references or [])}
    active = s.execute(select(Publication).where(Publication.paper_id == p.id).order_by(
        Publication.created_at.desc())).scalars().all()
    d["publication"] = next(({"status": x.status, "venue": x.venue_name} for x in active), None)
    if full:
        d.update(abstract=p.abstract, keywords=p.keywords or [], affiliation=p.affiliation,
                 sections=[dict(x, target_words=targets.get(x.get("key")), words=_words(x.get("body")))
                           for x in p.sections or []],
                 references=[dict(r, n=i + 1, text=cite(r, "ieee")) for i, r in enumerate(p.references or [])],
                 review_note=p.review_note, citations=citation_check(p),
                 comments=[comment_out(c) for c in s.execute(select(PaperComment).where(
                     PaperComment.paper_id == p.id).order_by(PaperComment.created_at)).scalars()],
                 versions=[{"version": v.version, "note": v.note, "at": _iso(v.created_at)}
                           for v in s.execute(select(PaperVersion).where(PaperVersion.paper_id == p.id)
                                              .order_by(PaperVersion.version.desc())).scalars()],
                 publications=[pub_out(x) for x in active])
    return d


def create_paper(s: Session, ident, data) -> dict:
    lr = _learner(s, ident.user_id)
    n = s.execute(select(func.count()).select_from(ResearchPaper).where(
        ResearchPaper.owner_id == ident.user_id)).scalar_one()
    if n >= MAX_PAPERS:
        raise Conflict(f"You can have at most {MAX_PAPERS} papers", code="paper_limit")
    tpl = data.template if data.template in TEMPLATES else "ieee"
    p = ResearchPaper(college_id=lr.college_id, owner_id=ident.user_id, title=data.title.strip()[:500],
                      template=tpl, area=_clean(data.area, 255), sections=_blank_sections(tpl),
                      authors=[{"user_id": lr.user_id, "name": lr.full_name or lr.roll_no, "roll_no": lr.roll_no}],
                      affiliation=_clean(data.affiliation, 500))
    s.add(p)
    s.flush()
    return paper_out(s, p, ident, "owner")


def list_papers(s: Session, ident, status: str | None) -> list[dict]:
    if ident.has_role("student"):
        rows = s.execute(select(ResearchPaper).order_by(ResearchPaper.updated_at.desc())).scalars().all()
        rows = [p for p in rows if p.owner_id == ident.user_id
                or any(a.get("user_id") == ident.user_id for a in p.authors or [])]
    else:
        q = select(ResearchPaper).order_by(ResearchPaper.updated_at.desc())
        if not ident.has_role(*PLATFORM):
            q = q.where(ResearchPaper.college_id.in_(ident.college_ids or [""]))
        if status:
            q = q.where(ResearchPaper.status == status)
        else:
            q = q.where(ResearchPaper.status != "draft")
        rows = s.execute(q.limit(500)).scalars().all()
    return [paper_out(s, p, ident, _role(p, ident) or "staff", full=False) for p in rows]


def get_paper(s: Session, ident, pid: str) -> dict:
    p, role = _paper(s, ident, pid)
    return paper_out(s, p, ident, role)


def _editable(p: ResearchPaper, role: str) -> None:
    if role not in ("owner", "author"):
        raise Forbidden("Only the paper's authors can edit it", code="not_author")
    if p.status not in EDITABLE:
        raise Conflict("The paper is with the guide. Edit it after they review it.", code="paper_locked")


def save_paper(s: Session, ident, pid: str, data) -> dict:
    p, role = _paper(s, ident, pid)
    _editable(p, role)
    sent = data.model_fields_set
    if "title" in sent and data.title:
        p.title = data.title.strip()[:500]
    if "area" in sent:
        p.area = _clean(data.area, 255)
    if "affiliation" in sent:
        p.affiliation = _clean(data.affiliation, 500)
    if "abstract" in sent:
        p.abstract = _clean(data.abstract, 5000)
    if "keywords" in sent and data.keywords is not None:
        p.keywords = [k.strip()[:60] for k in data.keywords if k.strip()][:10]
    if "sections" in sent and data.sections is not None:
        seen, out = set(), []
        for x in data.sections[:20]:
            key = re.sub(r"[^a-z0-9_]", "", str(x.get("key") or "").lower())[:40] or f"s{len(out) + 1}"
            if key in seen:
                continue
            seen.add(key)
            out.append({"key": key, "title": str(x.get("title") or "Section").strip()[:120],
                        "body": str(x.get("body") or "")[:60000]})
        p.sections = out
    if "references" in sent and data.references is not None:
        refs = []
        for r in data.references[:150]:
            title = str(r.get("title") or "").strip()
            if not title:
                continue
            refs.append({"id": str(r.get("id") or new_id())[:64], "title": title[:1000],
                         "authors": [str(a).strip()[:120] for a in (r.get("authors") or []) if str(a).strip()][:30],
                         "year": r.get("year") if isinstance(r.get("year"), int) else None,
                         "venue": (str(r.get("venue") or "").strip()[:512] or None),
                         "doi": _doi(str(r.get("doi") or "")) or None,
                         "url": r.get("url") if str(r.get("url") or "").lower().startswith(("https://", "http://"))
                         else None})
        p.references = refs
    p.updated_at = _now()
    s.flush()
    return paper_out(s, p, ident, role)


def add_from_library(s: Session, ident, pid: str, item_ids: list[str]) -> dict:
    p, role = _paper(s, ident, pid)
    _editable(p, role)
    refs = list(p.references or [])
    have = {(r.get("doi") or r.get("title", "").lower()) for r in refs}
    for iid in item_ids[:50]:
        x = _item(s, ident.user_id, iid)
        key = x.doi or x.title.lower()
        if key in have:
            continue
        have.add(key)
        refs.append({"id": x.id, "title": x.title, "authors": x.authors or [], "year": x.year, "venue": x.venue,
                     "doi": x.doi, "url": x.url})
    p.references = refs[:150]
    p.updated_at = _now()
    s.flush()
    return paper_out(s, p, ident, role)


def add_author(s: Session, ident, pid: str, roll_no: str) -> dict:
    p, role = _paper(s, ident, pid)
    if role != "owner":
        raise Forbidden("Only the paper's owner can add authors", code="not_owner")
    if len(p.authors or []) >= MAX_AUTHORS:
        raise Conflict(f"A paper can have at most {MAX_AUTHORS} student authors", code="author_limit")
    lr = s.execute(select(Learner).where(Learner.college_id == p.college_id,
                                         func.lower(Learner.roll_no) == roll_no.strip().lower())).scalars().first()
    if not lr or not lr.user_id:
        raise NotFound("No student with that roll number in your college has an account", code="student_not_found")
    if any(a.get("user_id") == lr.user_id for a in p.authors or []):
        raise Conflict("Already an author", code="already_author")
    p.authors = [*(p.authors or []), {"user_id": lr.user_id, "name": lr.full_name or lr.roll_no, "roll_no": lr.roll_no}]
    s.flush()
    return paper_out(s, p, ident, role)


def remove_author(s: Session, ident, pid: str, user_id: str) -> dict:
    p, role = _paper(s, ident, pid)
    if role != "owner" and user_id != ident.user_id:
        raise Forbidden("Only the owner can remove other authors", code="not_owner")
    if user_id == p.owner_id:
        raise BadRequest("The owner cannot be removed", code="owner_required")
    p.authors = [a for a in p.authors or [] if a.get("user_id") != user_id]
    s.flush()
    return paper_out(s, p, ident, role)


def delete_paper(s: Session, ident, pid: str) -> dict:
    p, role = _paper(s, ident, pid)
    if role != "owner":
        raise Forbidden("Only the owner can delete the paper", code="not_owner")
    if s.execute(select(Publication).where(Publication.paper_id == p.id,
                                           Publication.status == "published")).scalars().first():
        raise Conflict("A published paper cannot be deleted", code="paper_published")
    s.delete(p)
    return {"deleted": pid}


def _snapshot(p: ResearchPaper) -> dict:
    return {"title": p.title, "abstract": p.abstract, "keywords": p.keywords, "sections": p.sections,
            "references": p.references, "authors": p.authors}


def submit_paper(s: Session, ident, pid: str, note: str | None) -> dict:
    p, role = _paper(s, ident, pid)
    _editable(p, role)
    if _words(p.abstract) < 50:
        raise BadRequest("Write an abstract of at least 50 words before submitting", code="abstract_short")
    empty = [x["title"] for x in p.sections or [] if _words(x.get("body")) < 30]
    if empty:
        raise BadRequest("Some sections are still empty: " + ", ".join(empty[:4]), code="sections_empty")
    if not p.references:
        raise BadRequest("Add at least one reference", code="no_references")
    p.version += 1
    s.add(PaperVersion(paper_id=p.id, version=p.version, snapshot=_snapshot(p), note=_clean(note, 1000),
                       created_by=ident.user_id))
    p.status, p.updated_at = "submitted", _now()
    s.flush()
    return paper_out(s, p, ident, role)


def take_up(s: Session, ident, pid: str, name: str | None) -> dict:
    p, role = _paper(s, ident, pid)
    if not _can_guide(p, ident):
        raise Forbidden("Only a guide of this college can review", code="not_guide")
    if p.guide_id and p.guide_id != ident.user_id and not ident.has_role(*PLATFORM, "college_admin", "hod"):
        raise Conflict(f"{p.guide_name or 'Another guide'} already guides this paper", code="has_guide")
    p.guide_id, p.guide_name = ident.user_id, _clean(name, 255) or "Guide"
    s.flush()
    return paper_out(s, p, ident, role)


def review_paper(s: Session, ident, pid: str, decision: str, note: str | None, name: str | None) -> dict:
    p, role = _paper(s, ident, pid)
    if not _can_guide(p, ident):
        raise Forbidden("Only a guide of this college can review", code="not_guide")
    if p.status != "submitted":
        raise Conflict("Only a submitted paper can be reviewed", code="not_submitted")
    if p.guide_id and p.guide_id != ident.user_id and not ident.has_role(*PLATFORM, "college_admin", "hod"):
        raise Conflict(f"{p.guide_name or 'Another guide'} guides this paper", code="has_guide")
    if not p.guide_id:
        p.guide_id, p.guide_name = ident.user_id, _clean(name, 255) or "Guide"
    if decision == "changes_requested" and not (note or "").strip():
        raise BadRequest("Say what to change", code="note_required")
    p.status, p.review_note, p.updated_at = decision, _clean(note, 5000), _now()
    s.flush()
    return paper_out(s, p, ident, role)


def reopen_paper(s: Session, ident, pid: str) -> dict:
    """Authors take an approved paper back to draft (e.g. after reviewers at a venue ask for changes)."""
    p, role = _paper(s, ident, pid)
    if role not in ("owner", "author"):
        raise Forbidden("Only the paper's authors can reopen it", code="not_author")
    if p.status != "approved":
        raise Conflict("Only an approved paper can be reopened", code="not_approved")
    p.status, p.updated_at = "draft", _now()
    s.flush()
    return paper_out(s, p, ident, role)


def comment_out(c: PaperComment) -> dict:
    return {"id": c.id, "section_key": c.section_key, "quote": c.quote, "text": c.text,
            "author_id": c.author_id, "author_name": c.author_name, "resolved": c.resolved, "at": _iso(c.created_at)}


def add_comment(s: Session, ident, pid: str, data) -> dict:
    p, role = _paper(s, ident, pid)
    name = data.name
    if role in ("owner", "author"):
        name = next((a.get("name") for a in p.authors or [] if a.get("user_id") == ident.user_id), name)
    c = PaperComment(paper_id=p.id, section_key=_clean(data.section_key, 64), quote=_clean(data.quote, 1000),
                     text=data.text.strip()[:4000], author_id=ident.user_id, author_name=_clean(name, 255) or "Reviewer")
    s.add(c)
    s.flush()
    return comment_out(c)


def resolve_comment(s: Session, ident, pid: str, cid: str, resolved: bool) -> dict:
    p, _ = _paper(s, ident, pid)
    c = s.get(PaperComment, cid)
    if not c or c.paper_id != p.id:
        raise NotFound("Comment not found", code="comment_not_found")
    c.resolved = resolved
    s.flush()
    return comment_out(c)


def version(s: Session, ident, pid: str, n: int) -> dict:
    p, _ = _paper(s, ident, pid)
    v = s.execute(select(PaperVersion).where(PaperVersion.paper_id == p.id, PaperVersion.version == n)).scalars().first()
    if not v:
        raise NotFound("Version not found", code="version_not_found")
    return {"version": v.version, "note": v.note, "at": _iso(v.created_at), **(v.snapshot or {})}


INFORMAL = ("very", "really", "lots of", "a lot of", "things", "stuff", "got", "basically", "obviously", "nowadays")


def ai_review(s: Session, ident, pid: str, section_key: str) -> dict:
    p, _ = _paper(s, ident, pid)
    if section_key == "abstract":
        title, body, target = "Abstract", p.abstract or "", 150
    else:
        sec = next((x for x in p.sections or [] if x.get("key") == section_key), None)
        if not sec:
            raise NotFound("Section not found", code="section_not_found")
        tpl = {k: w for k, _, w in TEMPLATES.get(p.template, TEMPLATES["ieee"])["sections"]}
        title, body, target = sec.get("title"), sec.get("body") or "", tpl.get(section_key, 250)
    n = _words(body)
    if n < 20:
        raise BadRequest("Write a little more before asking for a review", code="section_short")
    points = []
    if n < target * 0.6:
        points.append(f"This section has {n} words; papers usually give it about {target}. Add depth or evidence.")
    sents = [x for x in re.split(r"(?<=[.!?])\s+", body) if x.strip()]
    long = [x for x in sents if _words(x) > 35]
    if long:
        points.append(f"{len(long)} sentence(s) run over 35 words. Split them for clarity.")
    low = f" {body.lower()} "
    used = [w for w in INFORMAL if f" {w} " in low]
    if used:
        points.append("Replace informal words: " + ", ".join(f"'{w}'" for w in used[:5]) + ".")
    if re.search(r"\bI\b|\bmy\b", body):
        points.append("Avoid 'I' and 'my'. Use 'we' or the passive voice.")
    if section_key in ("introduction", "related_work", "taxonomy", "comparison") and not re.search(r"\[\d+", body):
        points.append("Cite earlier work here with reference numbers such as [1].")
    if section_key in ("results", "experiments", "comparison") and not re.search(r"\d", body):
        points.append("Report numbers: accuracy, time, dataset size or a comparison with a baseline.")
    ai = speech.ai_json(
        "You are a research guide reviewing an undergraduate paper. Give specific, kind, actionable advice.",
        f"Paper title: {p.title}\nSection: {title}\n\n{body[:6000]}\n\nGive up to 4 specific suggestions to improve "
        'structure, clarity, evidence and academic tone. Return JSON only: {"points": ["..."]}', 500)
    ai_pts = [str(x)[:400] for x in (ai or {}).get("points") or [] if str(x).strip()][:4]
    if not points and not ai_pts:
        points.append("Reads well. Check every claim has a citation or a result behind it.")
    return {"section_key": section_key, "words": n, "target_words": target, "points": points + ai_pts,
            "ai": bool(ai_pts)}


# ================================================================ exports
def _x(t: str | None) -> str:
    from xml.sax.saxutils import escape
    return escape(t or "")


ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV",
         "XVI", "XVII", "XVIII", "XIX", "XX"]


def export_docx(s: Session, ident, pid: str) -> tuple[bytes, str]:
    import io
    import zipfile
    p, _ = _paper(s, ident, pid)

    def run(t: str, bold=False, italic=False, size=None) -> str:
        pr = ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "") + (f'<w:sz w:val="{size}"/>' if size else "")
        return f'<w:r>{"<w:rPr>" + pr + "</w:rPr>" if pr else ""}<w:t xml:space="preserve">{_x(t)}</w:t></w:r>'

    def para(runs: str, align="both", after=80, style=None) -> str:
        st = f'<w:pStyle w:val="{style}"/>' if style else ""
        return f'<w:p><w:pPr>{st}<w:spacing w:after="{after}"/><w:jc w:val="{align}"/></w:pPr>{runs}</w:p>'

    body = [para(run(p.title, bold=True, size=48), "center", 200)]
    names = ", ".join(a.get("name") or "" for a in p.authors or [])
    body.append(para(run(names, size=22), "center", 40))
    if p.affiliation:
        body.append(para(run(p.affiliation, italic=True, size=20), "center", 40))
    if p.guide_name:
        body.append(para(run(f"Guide: {p.guide_name}", italic=True, size=20), "center", 200))
    # continuous break: title block in one column, the rest in two (IEEE layout)
    body.append('<w:p><w:pPr><w:sectPr><w:type w:val="continuous"/><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1080" w:right="890" w:bottom="1440" w:left="890" w:header="720" w:footer="720" w:gutter="0"/>'
                '<w:cols w:space="360"/></w:sectPr></w:pPr></w:p>')
    body.append(para(run("Abstract\u2014", bold=True, italic=True, size=18) + run(p.abstract or "", bold=True, size=18)))
    if p.keywords:
        body.append(para(run("Index Terms\u2014", bold=True, italic=True, size=18) + run(", ".join(p.keywords), bold=True, italic=True, size=18), after=160))
    for i, sec in enumerate(p.sections or []):
        body.append(para(run(f"{ROMAN[i] if i < len(ROMAN) else i + 1}. {(sec.get('title') or '').upper()}", size=20),
                         "center", 80, "Heading1"))
        for chunk in re.split(r"\n\s*\n", sec.get("body") or ""):
            if chunk.strip():
                body.append(para(run(re.sub(r"\s*\n\s*", " ", chunk.strip()), size=20)))
    body.append(para(run("REFERENCES", size=20), "center", 80, "Heading1"))
    for i, r in enumerate(p.references or [], 1):
        body.append(para(run(cite(r, "ieee", i), size=16), "left", 40))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body)
           + '<w:sectPr><w:type w:val="continuous"/><w:pgSz w:w="11906" w:h="16838"/>'
             '<w:pgMar w:top="1080" w:right="890" w:bottom="1440" w:left="890" w:header="720" w:footer="720" w:gutter="0"/>'
             '<w:cols w:num="2" w:space="360"/></w:sectPr></w:body></w:document>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
              '<w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
              '<w:pPr><w:keepNext/><w:spacing w:before="160"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:smallCaps/></w:rPr></w:style>'
              '</w:styles>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
             '</Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/_rels/document.xml.rels", drels)
        z.writestr("word/styles.xml", styles)
    return buf.getvalue(), _fname(p.title, "docx")


def _tex(t: str | None) -> str:
    t = t or ""
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"),
                 ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")):
        t = t.replace(a, b)
    t = re.sub(r"\\\{", r"\{", t)
    return re.sub(r"\[(\d+(?:\s*[,\u2013-]\s*\d+)*)\]",
                  lambda m: "\\cite{" + ",".join(f"ref{x}" for x in _expand(m.group(1))) + "}", t)


def _expand(grp: str) -> list[int]:
    out: list[int] = []
    for part in re.split(r"\s*,\s*", grp):
        m = re.match(r"(\d+)\s*[\u2013-]\s*(\d+)", part)
        if m:
            a, b = sorted((int(m.group(1)), int(m.group(2))))
            out.extend(range(a, min(b, a + 50) + 1))
        elif part.strip().isdigit():
            out.append(int(part))
    return out


def export_latex(s: Session, ident, pid: str) -> tuple[bytes, str]:
    p, _ = _paper(s, ident, pid)
    authors = "\n\\and\n".join(
        f"\\IEEEauthorblockN{{{_tex(a.get('name'))}}}\n\\IEEEauthorblockA{{{_tex(p.affiliation or '')}}}"
        for a in p.authors or [])
    lines = ["\\documentclass[conference]{IEEEtran}", "\\usepackage{cite}", "\\usepackage{amsmath,amssymb}",
             "\\usepackage{graphicx}", "\\begin{document}", f"\\title{{{_tex(p.title)}}}",
             f"\\author{{{authors}}}", "\\maketitle",
             f"\\begin{{abstract}}\n{_tex(p.abstract)}\n\\end{{abstract}}"]
    if p.keywords:
        lines.append(f"\\begin{{IEEEkeywords}}\n{_tex(', '.join(p.keywords))}\n\\end{{IEEEkeywords}}")
    for sec in p.sections or []:
        lines.append(f"\\section{{{_tex(sec.get('title'))}}}")
        lines.append(_tex(sec.get("body")).strip())
    lines.append("\\begin{thebibliography}{" + str(max(9, len(p.references or []))) + "}")
    for i, r in enumerate(p.references or [], 1):
        lines.append(f"\\bibitem{{ref{i}}} {_tex(cite(r, 'ieee'))}")
    lines += ["\\end{thebibliography}", "\\end{document}", ""]
    return "\n\n".join(lines).encode("utf-8"), _fname(p.title, "tex")


def _fname(title: str, ext: str) -> str:
    return (re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:60] or "paper") + "." + ext


# ================================================================ venues & publications
def venue_out(v: Venue, ident=None) -> dict:
    return {"id": v.id, "college_id": v.college_id, "name": v.name, "kind": v.kind, "publisher": v.publisher,
            "indexing": v.indexing or [], "issn": v.issn, "url": v.url, "deadline": v.deadline, "fee": v.fee,
            "areas": v.areas or [], "notes": v.notes,
            "can_edit": bool(ident) and (ident.has_role(*PLATFORM) or (
                ident.has_role(*GUIDES) and v.college_id and v.college_id in (ident.college_ids or [])))}


def list_venues(s: Session, ident, q: str | None) -> list[dict]:
    if ident.has_role(*PLATFORM):
        stmt = select(Venue)
    else:
        if ident.has_role("student"):
            colleges = [_learner(s, ident.user_id).college_id]
        else:
            colleges = list(ident.college_ids or [])
        stmt = select(Venue).where(or_(Venue.college_id.is_(None), Venue.college_id.in_(colleges or [""])))
    rows = s.execute(stmt.order_by(Venue.deadline.is_(None), Venue.deadline, Venue.name)).scalars().all()
    out = [venue_out(v, ident) for v in rows]
    if q:
        ql = q.lower()
        out = [v for v in out if ql in v["name"].lower() or any(ql in a.lower() for a in v["areas"])
               or ql in (v["publisher"] or "").lower()]
    return out


def _check_date(v: str | None, field: str) -> str | None:
    if not v:
        return None
    try:
        datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise BadRequest(f"{field} must be a date (YYYY-MM-DD)", code="bad_date") from None
    return v


def _apply_venue(v: Venue, data, sent: set[str]) -> None:
    if "name" in sent and data.name:
        v.name = data.name.strip()[:500]
    for k, n in (("publisher", 255), ("issn", 64), ("fee", 128), ("notes", 4000)):
        if k in sent:
            setattr(v, k, _clean(getattr(data, k), n))
    if "kind" in sent and data.kind:
        v.kind = data.kind
    if "url" in sent:
        v.url = data.url if data.url and data.url.lower().startswith(("https://", "http://")) else None
    if "deadline" in sent:
        v.deadline = _check_date(data.deadline, "Deadline")
    if "indexing" in sent and data.indexing is not None:
        v.indexing = [i.strip()[:40] for i in data.indexing if i.strip()][:10]
    if "areas" in sent and data.areas is not None:
        v.areas = [a.strip()[:60] for a in data.areas if a.strip()][:12]


def create_venue(s: Session, ident, data) -> dict:
    if ident.has_role(*PLATFORM):
        college = data.college_id or None
    else:
        mine = list(ident.college_ids or [])
        if data.college_id and data.college_id not in mine:
            raise Forbidden("You can add venues only for your own college", code="college_out_of_scope")
        college = data.college_id or (mine[0] if mine else None)
        if not college:
            raise Forbidden("Your account is not linked to a college", code="no_college")
    v = Venue(college_id=college, name=data.name.strip()[:500], created_by=ident.user_id)
    _apply_venue(v, data, data.model_fields_set | {"name"})
    s.add(v)
    s.flush()
    return venue_out(v, ident)


def _venue_edit(s: Session, ident, vid: str) -> Venue:
    v = s.get(Venue, vid)
    if not v:
        raise NotFound("Venue not found", code="venue_not_found")
    if not venue_out(v, ident)["can_edit"]:
        raise Forbidden("You cannot change this venue", code="venue_forbidden")
    return v


def patch_venue(s: Session, ident, vid: str, data) -> dict:
    v = _venue_edit(s, ident, vid)
    _apply_venue(v, data, data.model_fields_set)
    s.flush()
    return venue_out(v, ident)


def delete_venue(s: Session, ident, vid: str) -> dict:
    s.delete(_venue_edit(s, ident, vid))
    return {"deleted": vid}


def pub_out(x: Publication) -> dict:
    return {"id": x.id, "paper_id": x.paper_id, "venue_id": x.venue_id, "venue_name": x.venue_name, "kind": x.kind,
            "indexing": x.indexing or [], "status": x.status, "submitted_on": x.submitted_on,
            "decision_on": x.decision_on, "published_on": x.published_on, "doi": x.doi, "url": x.url,
            "issn": x.issn, "history": x.history or [], "next": list(PUB_NEXT.get(x.status, ())),
            "updated_at": _iso(x.updated_at)}


def add_publication(s: Session, ident, pid: str, data) -> dict:
    p, role = _paper(s, ident, pid)
    if role not in ("owner", "author") and not _can_guide(p, ident):
        raise Forbidden("Only the authors or a guide can do this", code="not_author")
    if p.status != "approved":
        raise Conflict("Get the paper approved by a guide before sending it to a venue", code="not_approved")
    active = s.execute(select(Publication).where(Publication.paper_id == p.id,
                                                 Publication.status.notin_(PUB_CLOSED))).scalars().first()
    if active:
        raise Conflict(f"This paper is already in progress at {active.venue_name}. Close that first.",
                       code="publication_active")
    v = s.get(Venue, data.venue_id) if data.venue_id else None
    if data.venue_id and not v:
        raise NotFound("Venue not found", code="venue_not_found")
    name = v.name if v else _clean(data.venue_name, 500)
    if not name:
        raise BadRequest("Choose a venue or type its name", code="venue_required")
    status = data.status if data.status in ("planned", "submitted") else "planned"
    x = Publication(paper_id=p.id, college_id=p.college_id, venue_id=v.id if v else None, venue_name=name,
                    kind=(v.kind if v else data.kind) or "conference", indexing=(v.indexing if v else
                    [i.strip()[:40] for i in data.indexing or [] if i.strip()][:10]),
                    issn=v.issn if v else _clean(data.issn, 64), status=status,
                    submitted_on=_check_date(data.submitted_on, "Submitted on") if status == "submitted" else None,
                    history=[{"status": status, "at": _now().isoformat(), "note": _clean(data.note, 1000),
                              "by": ident.user_id}], created_by=ident.user_id)
    s.add(x)
    s.flush()
    return pub_out(x)


def update_publication(s: Session, ident, xid: str, data) -> dict:
    x = s.get(Publication, xid)
    if not x:
        raise NotFound("Publication not found", code="publication_not_found")
    p, role = _paper(s, ident, x.paper_id)
    if role not in ("owner", "author") and not _can_guide(p, ident):
        raise Forbidden("Only the authors or a guide can do this", code="not_author")
    sent = data.model_fields_set
    if "status" in sent and data.status and data.status != x.status:
        if data.status not in PUB_NEXT.get(x.status, ()):
            raise Conflict(f"Cannot go from {x.status.replace('_', ' ')} to {data.status.replace('_', ' ')}",
                           code="bad_transition")
        when = _check_date(data.on, "Date") or _now().date().isoformat()
        if data.status == "submitted":
            x.submitted_on = when
        elif data.status in ("accepted", "rejected"):
            x.decision_on = when
        elif data.status == "published":
            x.published_on = when
        x.status = data.status
        x.history = [*(x.history or []), {"status": data.status, "at": _now().isoformat(),
                                          "note": _clean(data.note, 1000), "by": ident.user_id}]
    for k, n in (("doi", 255), ("issn", 64)):
        if k in sent:
            setattr(x, k, _doi(getattr(data, k)) if k == "doi" else _clean(getattr(data, k), n))
    if "url" in sent:
        x.url = data.url if data.url and data.url.lower().startswith(("https://", "http://")) else None
    if x.status == "published" and not (x.doi or x.url):
        raise BadRequest("Add the DOI or the link to the published paper", code="proof_required")
    x.updated_at = _now()
    s.flush()
    return pub_out(x)


# ================================================================ staff overview
def overview(s: Session, ident, college_id: str | None) -> dict:
    q = select(ResearchPaper)
    if ident.has_role(*PLATFORM):
        if college_id:
            q = q.where(ResearchPaper.college_id == college_id)
    else:
        mine = list(ident.college_ids or [])
        if college_id and college_id not in mine:
            raise Forbidden("Outside your college", code="college_out_of_scope")
        q = q.where(ResearchPaper.college_id.in_([college_id] if college_id else mine or [""]))
    papers = s.execute(q).scalars().all()
    ids = [p.id for p in papers]
    pubs = s.execute(select(Publication).where(Publication.paper_id.in_(ids or [""]))).scalars().all() if ids else []
    by_paper = {p.id: p for p in papers}
    by_status: dict[str, int] = {}
    for p in papers:
        by_status[p.status] = by_status.get(p.status, 0) + 1
    pub_status: dict[str, int] = {}
    for x in pubs:
        pub_status[x.status] = pub_status.get(x.status, 0) + 1
    published = [dict(pub_out(x), title=by_paper[x.paper_id].title,
                      authors=[a.get("name") for a in by_paper[x.paper_id].authors or []],
                      guide=by_paper[x.paper_id].guide_name)
                 for x in pubs if x.status == "published"]
    published.sort(key=lambda r: r["published_on"] or "", reverse=True)
    queue = [paper_out(s, p, ident, "staff", full=False) for p in papers if p.status == "submitted"]
    return {"papers": len(papers), "by_status": by_status, "publications": pub_status,
            "students": len({a.get("user_id") for p in papers for a in p.authors or []}),
            "published": published, "queue": queue}


# ---------------------------------------------------------------- originality check
def originality(s: Session, ident, pid: str) -> dict:
    """Copy overlap with other papers from the same college and with the
    abstracts of saved references, plus AI-writing indicators."""
    p, _role_ = _paper(s, ident, pid)
    text = "\n\n".join([p.abstract or ""] + [x.get("body") or "" for x in p.sections or []])
    if _words(text) < 30:
        raise Conflict("Write more of the paper before checking it", code="paper_too_short")
    others: list[tuple[str, str]] = []
    rows = s.execute(select(ResearchPaper).where(ResearchPaper.college_id == p.college_id,
                                                 ResearchPaper.id != p.id).limit(300)).scalars()
    for o in rows:
        body = "\n\n".join([o.abstract or ""] + [x.get("body") or "" for x in o.sections or []])
        if body.strip():
            others.append((f"Another paper: {o.title[:80]}", body))
    ids = [r.get("id") for r in p.references or [] if r.get("id")]
    if ids:
        for li in s.execute(select(LibraryItem).where(LibraryItem.id.in_(ids))).scalars():
            if li.abstract:
                others.append((f"Reference abstract: {li.title[:80]}", li.abstract))
    return textcheck.check(text, others)
