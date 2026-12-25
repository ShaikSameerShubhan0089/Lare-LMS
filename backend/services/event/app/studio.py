"""Design studio: the college's letterhead and logo, a photo library, and
posters made on a canvas, from a built-in layout, or by the AI from a
description and the college's own photos.

Scope: everything belongs to ONE college. LARE admins reach every college;
a college's staff (Principal, Dean, college admin, HOD, TPO, faculty,
trainers, and anyone in its staff directory) reach only their own. Students
never reach the studio.
"""
from __future__ import annotations

import base64
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from lare_common.errors import BadRequest, Forbidden, NotFound

from . import clients
from .core import HEAD_ROLES, PLATFORM_ADMIN, audit, iso, now
from .models import CollegeBrand, CollegeStaff, Event, Poster, StudioAsset

PRO_ROLES = {"principal", "dean", "college_admin", "hod", "tpo", "faculty", "trainer"}

SIZES = {
    "a4": ("A4 poster", 1240, 1754),
    "a4_land": ("A4 landscape", 1754, 1240),
    "square": ("Social post (square)", 1080, 1080),
    "story": ("Story / WhatsApp status", 1080, 1920),
    "screen": ("Screen / projector 16:9", 1920, 1080),
    "banner": ("Stage banner 3:1", 2400, 800),
}
STYLES = {"classic": "Classic: college band on top, photos, details box",
          "bold": "Bold: full photo background, large title",
          "split": "Split: photo on one half, details on the other",
          "minimal": "Minimal: white, serif title, accent line"}
FONTS = ("sans", "serif", "display", "mono", "rounded")
TYPES = ("text", "image", "rect", "ellipse", "qr")
HEX = re.compile(r"^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")
MAX_ELEMENTS = 120


# ---------------------------------------------------------------- access
def _staff_colleges(s: Session, user_id: str) -> set[str]:
    return {cid for (cid,) in s.execute(select(CollegeStaff.college_id).where(
        CollegeStaff.user_id == user_id, CollegeStaff.status != "deactivated"))}


def access(s: Session, user_id: str, platform_roles, college_ids, college_id: str) -> dict:
    """{'brand': may edit the letterhead, 'all': may edit every poster}, or Forbidden."""
    roles = set(platform_roles or [])
    from .core import runs_outreach
    if PLATFORM_ADMIN & roles or runs_outreach(s, roles, college_id):
        return {"brand": True, "all": True, "lare": True}
    mine = college_id in (college_ids or [])
    if not ((mine and PRO_ROLES & roles) or college_id in _staff_colleges(s, user_id)):
        raise Forbidden("The design studio is for LARE and this college's staff", code="FORBIDDEN_COLLEGE")
    head = mine and bool(HEAD_ROLES & roles)
    return {"brand": head, "all": head, "lare": False}


def colleges(s: Session, user_id: str, platform_roles, college_ids) -> dict:
    roles = set(platform_roles or [])
    if PLATFORM_ADMIN & roles:
        return {"any_college": True, "colleges": []}
    ids = set(college_ids or []) if PRO_ROLES & roles else set()
    ids |= _staff_colleges(s, user_id)
    if "outreach" in roles:
        from .core import outreach_college_ids
        ids |= outreach_college_ids(s)
    out = []
    for cid in sorted(ids):
        a = access(s, user_id, platform_roles, college_ids, cid)
        out.append({"college_id": cid, "name": _college_name(s, cid), "can_brand": a["brand"]})
    return {"any_college": False, "colleges": out}


def _college_name(s: Session, cid: str) -> str | None:
    b = s.execute(select(CollegeBrand).where(CollegeBrand.college_id == cid)).scalar_one_or_none()
    if b and b.college_name:
        return b.college_name
    from .models import OutreachCollege
    oc = s.get(OutreachCollege, cid)
    if oc:
        return oc.name
    return s.execute(select(Event.college_name).where(Event.college_id == cid, Event.college_name.is_not(None))
                     .order_by(Event.created_at.desc()).limit(1)).scalar_one_or_none()


# ---------------------------------------------------------------- images
def _image(data_url: str | None, max_bytes: int, check_pdf: bool = False) -> tuple[bytes, str, int, int]:
    from .setup import decode_image
    raw, mime, w, h = decode_image(data_url or "", max_bytes)
    if check_pdf:   # the letterhead goes into PDFs: make sure our PDF writer reads it
        from .pdfgen import Pdf
        try:
            Pdf().add_image(raw)
        except Exception as e:  # noqa: BLE001
            raise BadRequest("This image can't be used in PDFs. Save it as a JPEG and upload again.",
                             code="BAD_IMAGE") from e
    return raw, mime, w, h


def _url(mime: str | None, data: bytes | None) -> str | None:
    return f"data:{mime or 'image/png'};base64," + base64.b64encode(data).decode() if data else None


# ---------------------------------------------------------------- brand
BRAND_TEXT = ("college_name", "tagline", "accreditation", "address", "contact")


def _brand_row(s: Session, cid: str) -> CollegeBrand | None:
    return s.execute(select(CollegeBrand).where(CollegeBrand.college_id == cid)).scalar_one_or_none()


def brand_out(s: Session, cid: str, can_edit: bool = False) -> dict:
    b = _brand_row(s, cid)
    return {"college_id": cid,
            "college_name": (b.college_name if b else None) or _college_name(s, cid),
            **{k: getattr(b, k) if b else None for k in BRAND_TEXT[1:]},
            "primary_color": b.primary_color if b else "#0b1f4d",
            "accent_color": b.accent_color if b else "#f5b301",
            "use_letterhead": b.use_letterhead if b else True,
            "letterhead": _url(b.letterhead_mime, b.letterhead) if b else None,
            "logo": _url(b.logo_mime, b.logo) if b else None,
            "updated_at": iso(b.updated_at) if b else None,
            "can_edit": can_edit}


def get_brand(s: Session, user_id, platform_roles, college_ids, cid: str) -> dict:
    a = access(s, user_id, platform_roles, college_ids, cid)
    return brand_out(s, cid, a["brand"])


def save_brand(s: Session, user_id, platform_roles, college_ids, cid: str, data: dict) -> dict:
    a = access(s, user_id, platform_roles, college_ids, cid)
    if not a["brand"]:
        raise Forbidden("The Principal, Dean or college admin set the letterhead", code="FORBIDDEN_ROLE")
    b = _brand_row(s, cid)
    if b is None:
        b = CollegeBrand(college_id=cid)
        s.add(b)
    for k in BRAND_TEXT:
        if k in data:
            v = (str(data[k] or "").strip() or None)
            if v and len(v) > (512 if k == "address" else 255):
                raise BadRequest(f"{k.replace('_', ' ').capitalize()} is too long", code="TOO_LONG")
            setattr(b, k, v)
    for k in ("primary_color", "accent_color"):
        if k in data:
            if not (isinstance(data[k], str) and re.match(r"^#[0-9a-fA-F]{6}$", data[k])):
                raise BadRequest("Colours are written like #0b1f4d", code="BAD_COLOR")
            setattr(b, k, data[k].lower())
    if "use_letterhead" in data:
        b.use_letterhead = bool(data["use_letterhead"])
    for k, limit in (("letterhead", 2_000_000), ("logo", 1_000_000)):
        if k in data:
            if not data[k]:
                setattr(b, k, None)
                setattr(b, k + "_mime", None)
            else:
                raw, mime, _w, _h = _image(data[k], limit, check_pdf=True)
                setattr(b, k, raw)
                setattr(b, k + "_mime", mime)
    b.updated_by = user_id
    s.flush()
    audit(s, user_id, None, "college_brand", cid, "update", None,
          {k: (bool(data[k]) if k in ("letterhead", "logo") else data[k]) for k in data if k in
           BRAND_TEXT + ("primary_color", "accent_color", "use_letterhead", "letterhead", "logo")})
    return brand_out(s, cid, True)


def brand_for_pdf(s: Session, cid: str) -> CollegeBrand | None:
    return _brand_row(s, cid)


# ---------------------------------------------------------------- photo library
def asset_out(a: StudioAsset, data: bool = False) -> dict:
    out = {"id": a.id, "name": a.name, "width": a.width, "height": a.height,
           "thumb": _url("image/jpeg", a.thumb) if a.thumb else None, "uploaded_by": a.uploaded_by,
           "created_at": iso(a.created_at)}
    if data:
        out["data_url"] = _url(a.mime, a.data)
    return out


def list_assets(s: Session, user_id, platform_roles, college_ids, cid: str) -> list[dict]:
    access(s, user_id, platform_roles, college_ids, cid)
    rows = s.execute(select(StudioAsset).where(StudioAsset.college_id == cid, StudioAsset.deleted_at.is_(None))
                     .order_by(StudioAsset.created_at.desc()).limit(400)).scalars()
    return [asset_out(a) for a in rows]


def add_asset(s: Session, user_id, platform_roles, college_ids, cid: str, data: dict) -> dict:
    access(s, user_id, platform_roles, college_ids, cid)
    raw, mime, w, h = _image(data.get("data_url"), 4_000_000)
    thumb = None
    if data.get("thumb"):
        t_raw, _m, _tw, _th = _image(data["thumb"], 200_000)
        thumb = t_raw
    a = StudioAsset(college_id=cid, name=(str(data.get("name") or "")[:128] or None), mime=mime,
                    width=w, height=h, data=raw, thumb=thumb, uploaded_by=user_id)
    s.add(a)
    s.flush()
    return asset_out(a, data=True)


def _asset(s: Session, user_id, platform_roles, college_ids, asset_id: str) -> tuple[StudioAsset, dict]:
    a = s.get(StudioAsset, asset_id)
    if not a or a.deleted_at:
        raise NotFound("Picture not found", code="NOT_FOUND")
    try:
        acc = access(s, user_id, platform_roles, college_ids, a.college_id)
    except Forbidden:
        raise NotFound("Picture not found", code="NOT_FOUND") from None   # don't reveal other colleges
    return a, acc


def get_asset(s: Session, user_id, platform_roles, college_ids, asset_id: str) -> dict:
    a, _ = _asset(s, user_id, platform_roles, college_ids, asset_id)
    return asset_out(a, data=True)


def delete_asset(s: Session, user_id, platform_roles, college_ids, asset_id: str) -> None:
    a, acc = _asset(s, user_id, platform_roles, college_ids, asset_id)
    if not (acc["all"] or a.uploaded_by == user_id):
        raise Forbidden("Only the person who uploaded it, or the Principal, removes a picture", code="FORBIDDEN_ROLE")
    a.deleted_at = now()


# ---------------------------------------------------------------- canvas document
def _num(v, lo: float, hi: float, d: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return d
    if f != f:   # NaN
        return d
    return round(max(lo, min(hi, f)), 2)


def _color(v, d: str | None) -> str | None:
    if v in (None, "", "none"):
        return d if d != "keep-none" else None
    return v.lower() if isinstance(v, str) and HEX.match(v) else (None if d == "keep-none" else d)


def _str(v, n: int) -> str:
    return str(v if v is not None else "")[:n]


def _src_ok(src, ok_assets: set[str]) -> bool:
    if src in ("brand:logo", "brand:letterhead"):
        return True
    return isinstance(src, str) and src.startswith("asset:") and src[6:] in ok_assets


def clean_doc(s: Session, cid: str, doc, size: str) -> dict:
    """Keep only what the editor draws, inside safe ranges, and only pictures of
    this college. Anything else is dropped, not stored."""
    if size not in SIZES:
        raise BadRequest("Unknown poster size", code="BAD_SIZE")
    _l, W, H = SIZES[size]
    doc = doc if isinstance(doc, dict) else {}
    raw_els = doc.get("elements") if isinstance(doc.get("elements"), list) else []
    if len(raw_els) > MAX_ELEMENTS:
        raise BadRequest(f"A poster holds at most {MAX_ELEMENTS} items", code="TOO_MANY_ITEMS")
    wanted = set()
    for e in raw_els + [doc.get("bg") or {}]:
        src = e.get("src") if isinstance(e, dict) else None
        if isinstance(src, str) and src.startswith("asset:"):
            wanted.add(src[6:])
    ok_assets = {i for (i,) in s.execute(select(StudioAsset.id).where(
        StudioAsset.id.in_(wanted), StudioAsset.college_id == cid, StudioAsset.deleted_at.is_(None)))} if wanted else set()

    bg_in = doc.get("bg") if isinstance(doc.get("bg"), dict) else {}
    bg = {"color": _color(bg_in.get("color"), "#ffffff"), "color2": _color(bg_in.get("color2"), "keep-none"),
          "angle": _num(bg_in.get("angle"), 0, 360, 180)}
    if _src_ok(bg_in.get("src"), ok_assets):
        bg["src"] = bg_in["src"]
        bg["opacity"] = _num(bg_in.get("opacity"), 0, 1, 1)

    els, seen = [], set()
    for i, e in enumerate(raw_els):
        if not isinstance(e, dict) or e.get("type") not in TYPES:
            continue
        eid = re.sub(r"[^A-Za-z0-9_-]", "", _str(e.get("id"), 24)) or f"e{i}"
        while eid in seen:
            eid += "x"
        seen.add(eid)
        o = {"id": eid, "type": e["type"],
             "x": _num(e.get("x"), -2 * W, 3 * W, 0), "y": _num(e.get("y"), -2 * H, 3 * H, 0),
             "w": _num(e.get("w"), 4, 4 * W, W / 3), "h": _num(e.get("h"), 4, 4 * H, H / 10),
             "rotation": _num(e.get("rotation"), -360, 360, 0), "opacity": _num(e.get("opacity"), 0, 1, 1),
             "locked": bool(e.get("locked")), "name": _str(e.get("name"), 40) or None}
        t = e["type"]
        if t == "text":
            o.update(text=_str(e.get("text"), 1500), size=_num(e.get("size"), 6, 600, 48),
                     weight="bold" if e.get("weight") == "bold" else "normal", italic=bool(e.get("italic")),
                     font=e.get("font") if e.get("font") in FONTS else "sans",
                     color=_color(e.get("color"), "#111111"),
                     align=e.get("align") if e.get("align") in ("left", "center", "right") else "left",
                     lineHeight=_num(e.get("lineHeight"), 0.8, 3, 1.2),
                     letterSpacing=_num(e.get("letterSpacing"), -10, 60, 0),
                     upper=bool(e.get("upper")), shadow=bool(e.get("shadow")),
                     autoFit=e.get("autoFit", True) is not False,
                     bg=_color(e.get("bg"), "keep-none"))
        elif t == "image":
            if not _src_ok(e.get("src"), ok_assets):
                continue
            o.update(src=e["src"], fit="contain" if e.get("fit") == "contain" else "cover",
                     radius=_num(e.get("radius"), 0, 4000, 0),
                     borderColor=_color(e.get("borderColor"), "keep-none"),
                     borderWidth=_num(e.get("borderWidth"), 0, 80, 0),
                     circle=bool(e.get("circle")))
        elif t in ("rect", "ellipse"):
            o.update(fill=_color(e.get("fill"), "keep-none"), fill2=_color(e.get("fill2"), "keep-none"),
                     angle=_num(e.get("angle"), 0, 360, 180),
                     stroke=_color(e.get("stroke"), "keep-none"), strokeWidth=_num(e.get("strokeWidth"), 0, 80, 0),
                     radius=_num(e.get("radius"), 0, 4000, 0) if t == "rect" else 0)
            if not o["fill"] and not (o["stroke"] and o["strokeWidth"]):
                o["fill"] = "#dddddd"
        elif t == "qr":
            text = _str(e.get("text"), 500).strip()
            if not text:
                continue
            o.update(text=text, color=_color(e.get("color"), "#000000"), bg=_color(e.get("bg"), "#ffffff"))
            o["h"] = o["w"]
        els.append(o)
    out = {"w": W, "h": H, "bg": bg, "elements": els}
    if len(json.dumps(out)) > 400_000:
        raise BadRequest("This poster is too large to save", code="TOO_LARGE")
    return out


# ---------------------------------------------------------------- posters
def _event_of(s: Session, cid: str, event_id: str | None) -> Event | None:
    if not event_id:
        return None
    ev = s.get(Event, event_id)
    if not ev or ev.deleted_at or ev.college_id != cid:
        raise BadRequest("That activity is not of this college", code="BAD_EVENT")
    return ev


def poster_out(p: Poster, acc: dict, user_id: str, full: bool = False) -> dict:
    out = {"id": p.id, "college_id": p.college_id, "event_id": p.event_id, "title": p.title, "size": p.size,
           "source": p.source, "created_by": p.created_by, "updated_at": iso(p.updated_at),
           "thumb": _url(p.thumb_mime, p.thumb), "can_edit": acc["all"] or p.created_by == user_id}
    if full:
        out["doc"] = p.doc
    return out


def list_posters(s: Session, user_id, platform_roles, college_ids, cid: str, event_id: str | None = None) -> list[dict]:
    acc = access(s, user_id, platform_roles, college_ids, cid)
    q = select(Poster).where(Poster.college_id == cid, Poster.deleted_at.is_(None))
    if event_id:
        q = q.where(Poster.event_id == event_id)
    return [poster_out(p, acc, user_id) for p in s.execute(q.order_by(Poster.updated_at.desc()).limit(300)).scalars()]


def _set_thumb(p: Poster, thumb):
    if thumb:
        raw, mime, _w, _h = _image(thumb, 600_000)
        p.thumb, p.thumb_mime = raw, mime


def create_poster(s: Session, user_id, platform_roles, college_ids, cid: str, data: dict) -> dict:
    acc = access(s, user_id, platform_roles, college_ids, cid)
    size = data.get("size") or "a4"
    ev = _event_of(s, cid, data.get("event_id"))
    title = _str(data.get("title"), 160).strip() or (f"{ev.name} poster" if ev else "Untitled poster")
    p = Poster(college_id=cid, event_id=ev.id if ev else None, title=title, size=size,
               source=data.get("source") if data.get("source") in ("blank", "template", "ai", "copy") else "blank",
               doc=clean_doc(s, cid, data.get("doc") or {}, size), created_by=user_id, updated_by=user_id)
    _set_thumb(p, data.get("thumb"))
    s.add(p)
    s.flush()
    audit(s, user_id, ev.id if ev else None, "poster", p.id, "create", None, {"title": title, "college_id": cid})
    return poster_out(p, acc, user_id, full=True)


def _poster(s: Session, user_id, platform_roles, college_ids, pid: str) -> tuple[Poster, dict]:
    p = s.get(Poster, pid)
    if not p or p.deleted_at:
        raise NotFound("Poster not found", code="NOT_FOUND")
    try:
        acc = access(s, user_id, platform_roles, college_ids, p.college_id)
    except Forbidden:
        raise NotFound("Poster not found", code="NOT_FOUND") from None
    return p, acc


def get_poster(s: Session, user_id, platform_roles, college_ids, pid: str) -> dict:
    p, acc = _poster(s, user_id, platform_roles, college_ids, pid)
    return poster_out(p, acc, user_id, full=True)


def update_poster(s: Session, user_id, platform_roles, college_ids, pid: str, data: dict) -> dict:
    p, acc = _poster(s, user_id, platform_roles, college_ids, pid)
    if not (acc["all"] or p.created_by == user_id):
        raise Forbidden("Only the person who made it, or the Principal, edits this poster. Make a copy to change it.",
                        code="FORBIDDEN_ROLE")
    if "size" in data and data["size"] != p.size:
        if data["size"] not in SIZES:
            raise BadRequest("Unknown poster size", code="BAD_SIZE")
        p.size = data["size"]
    if "doc" in data:
        p.doc = clean_doc(s, p.college_id, data["doc"], p.size)
    if "title" in data:
        p.title = _str(data["title"], 160).strip() or p.title
    if "event_id" in data:
        ev = _event_of(s, p.college_id, data["event_id"])
        p.event_id = ev.id if ev else None
    _set_thumb(p, data.get("thumb"))
    p.updated_by = user_id
    s.flush()
    return poster_out(p, acc, user_id, full=True)


def delete_poster(s: Session, user_id, platform_roles, college_ids, pid: str) -> None:
    p, acc = _poster(s, user_id, platform_roles, college_ids, pid)
    if not (acc["all"] or p.created_by == user_id):
        raise Forbidden("Only the person who made it, or the Principal, deletes this poster", code="FORBIDDEN_ROLE")
    p.deleted_at = now()
    audit(s, user_id, p.event_id, "poster", p.id, "delete", {"title": p.title}, None)


def copy_poster(s: Session, user_id, platform_roles, college_ids, pid: str) -> dict:
    p, acc = _poster(s, user_id, platform_roles, college_ids, pid)
    q = Poster(college_id=p.college_id, event_id=p.event_id, title=f"{p.title} (copy)"[:160], size=p.size,
               source="copy", doc=p.doc, thumb=p.thumb, thumb_mime=p.thumb_mime, created_by=user_id, updated_by=user_id)
    s.add(q)
    s.flush()
    return poster_out(q, {**acc, "all": acc["all"]}, user_id, full=True)


def qr_matrix(text: str) -> dict:
    import qrcode
    text = (text or "").strip()[:500]
    if not text:
        raise BadRequest("Nothing to encode", code="BAD_TEXT")
    q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(text)
    q.make(fit=True)
    return {"rows": ["".join("1" if c else "0" for c in row) for row in q.get_matrix()]}


# ---------------------------------------------------------------- layouts and AI
def _fmt_dates(ev: Event | None, info: dict) -> str:
    if info.get("dates"):
        return info["dates"]
    if not ev:
        return ""
    from datetime import date as _d
    try:
        a, b = _d.fromisoformat(ev.start_date), _d.fromisoformat(ev.end_date)
    except (TypeError, ValueError):
        return ev.start_date or ""
    f = lambda d: f"{d.day} {d.strftime('%b %Y')}"  # noqa: E731
    if a == b:
        return f(a)
    return f"{a.day} - {f(b)}" if (a.month, a.year) == (b.month, b.year) else f"{f(a)} - {f(b)}"


def _info(s: Session, cid: str, ev: Event | None, data: dict) -> dict:
    from . import activity_types as AT
    d = data.get("details") if isinstance(data.get("details"), dict) else {}
    b = brand_out(s, cid)
    clip = lambda k, n=200: _str(d.get(k), n).strip()  # noqa: E731
    return {
        "college": b["college_name"] or (ev.college_name if ev else "") or "",
        "tagline": b["tagline"] or "", "accreditation": b["accreditation"] or "",
        "contact": b["contact"] or "", "address": b["address"] or "",
        "has_logo": bool(b["logo"]), "primary": b["primary_color"], "accent": b["accent_color"],
        "title": clip("title", 160) or (ev.name if ev else "") or "Event",
        "kind": clip("kind", 60) or (AT.get(ev.type)["label"] if ev else ""),
        "dates": clip("dates", 80) or _fmt_dates(ev, {}),
        "time": clip("time", 60), "venue": clip("venue", 120) or ((ev.venue or "") if ev else ""),
        "organiser": clip("organiser", 160) or ((f"Department of {', '.join(ev.branches)}" if ev.branches else
                                                 (ev.created_as or "")) if ev else ""),
        "guest": clip("guest", 160), "cta": clip("cta", 60) or "Register now",
        "link": clip("link", 300), "description": _str(data.get("description"), 1500).strip(),
    }


def _photo_list(s: Session, cid: str, ids) -> list[dict]:
    ids = [str(i) for i in (ids or [])][:6]
    if not ids:
        return []
    rows = {a.id: a for a in s.execute(select(StudioAsset).where(
        StudioAsset.id.in_(ids), StudioAsset.college_id == cid, StudioAsset.deleted_at.is_(None))).scalars()}
    return [{"src": f"asset:{i}", "w": rows[i].width, "h": rows[i].height} for i in ids if i in rows]


def _t(eid, x, y, w, h, text, size, color, **kw):
    return {"id": eid, "type": "text", "x": x, "y": y, "w": w, "h": h, "text": text, "size": size,
            "color": color, **kw}


def _r(eid, x, y, w, h, fill, **kw):
    return {"id": eid, "type": "rect", "x": x, "y": y, "w": w, "h": h, "fill": fill, **kw}


def _img(eid, src, x, y, w, h, **kw):
    return {"id": eid, "type": "image", "src": src, "x": x, "y": y, "w": w, "h": h, "fit": "cover", **kw}


def _photo_block(photos, x, y, w, h, gap, radius, prefix="p"):
    ph = photos[:3]
    if not ph:
        return []
    if len(ph) == 1:
        return [_img(f"{prefix}1", ph[0]["src"], x, y, w, h, radius=radius)]
    if len(ph) == 2:
        if w >= h:
            half = (w - gap) / 2
            return [_img(f"{prefix}1", ph[0]["src"], x, y, half, h, radius=radius),
                    _img(f"{prefix}2", ph[1]["src"], x + half + gap, y, half, h, radius=radius)]
        half = (h - gap) / 2
        return [_img(f"{prefix}1", ph[0]["src"], x, y, w, half, radius=radius),
                _img(f"{prefix}2", ph[1]["src"], x, y + half + gap, w, half, radius=radius)]
    if w >= h:
        big = (w - gap) * 0.62
        small_w, small_h = w - big - gap, (h - gap) / 2
        return [_img(f"{prefix}1", ph[0]["src"], x, y, big, h, radius=radius),
                _img(f"{prefix}2", ph[1]["src"], x + big + gap, y, small_w, small_h, radius=radius),
                _img(f"{prefix}3", ph[2]["src"], x + big + gap, y + small_h + gap, small_w, small_h, radius=radius)]
    big = (h - gap) * 0.6
    small_w, small_h = (w - gap) / 2, h - big - gap
    return [_img(f"{prefix}1", ph[0]["src"], x, y, w, big, radius=radius),
            _img(f"{prefix}2", ph[1]["src"], x, y + big + gap, small_w, small_h, radius=radius),
            _img(f"{prefix}3", ph[2]["src"], x + small_w + gap, y + big + gap, small_w, small_h, radius=radius)]


def _details(i: dict) -> list[tuple[str, str]]:
    rows = [("DATE", " · ".join(x for x in (i["dates"], i["time"]) if x)), ("VENUE", i["venue"]),
            ("CHIEF GUEST" if i["guest"] else "", i["guest"]), ("ORGANISED BY", i["organiser"])]
    return [(k, v) for k, v in rows if k and v][:3]


def layout(style: str, size: str, i: dict, photos: list[dict]) -> dict:
    """A finished poster from the college's brand, the activity's facts and its photos."""
    _l, W, H = SIZES[size]
    # a wide banner is read from far away: everything a size larger
    u = min(W, H) * (1.3 if W >= 2 * H else 1)
    land = W > H * 1.15
    P, A = i["primary"], i["accent"]
    M = round(u * 0.06)
    els: list[dict] = []
    head_lines = [x for x in (i["tagline"], i["accreditation"]) if x]
    sub = i["description"][:220] if i["description"] else ""
    det = _details(i)

    def brand_row(x, y, h, color, sub_color):
        out = []
        tx = x
        if i["has_logo"]:
            out.append(_img("logo", "brand:logo", x, y, h, h, fit="contain"))
            tx = x + h + u * 0.025
        out.append(_t("college", tx, y + h * 0.05, W - tx - M, h * 0.55, i["college"].upper(), u * 0.036, color,
                      weight="bold", font="sans", letterSpacing=1))
        if head_lines:
            out.append(_t("tagline", tx, y + h * 0.6, W - tx - M, h * 0.4, " · ".join(head_lines), u * 0.022, sub_color))
        return out

    def detail_cols(x, y, w, h, label_color, value_color, prefix="d"):
        out = []
        if not det:
            return out
        cw = w / len(det)
        for n, (k, v) in enumerate(det):
            out.append(_t(f"{prefix}k{n}", x + n * cw, y, cw - u * 0.02, h * 0.3, k, u * 0.02, label_color,
                          weight="bold", letterSpacing=2))
            out.append(_t(f"{prefix}v{n}", x + n * cw, y + h * 0.32, cw - u * 0.02, h * 0.68, v, u * 0.03, value_color,
                          weight="bold"))
        return out

    def qr_cta(x, y, size_, color):
        out = []
        if i["link"]:
            out.append({"id": "qr", "type": "qr", "x": x, "y": y, "w": size_, "h": size_, "text": i["link"],
                        "color": "#000000", "bg": "#ffffff"})
        return out

    if style == "bold":
        bg = {"color": P, "color2": "#05070d", "angle": 160}
        if photos:
            bg.update(src=photos[0]["src"], opacity=0.32)
        els += brand_row(M, M, u * 0.1, "#ffffff", A)
        els.append(_r("bar", M, H * (0.30 if not land else 0.28), u * 0.12, u * 0.012, A))
        if i["kind"]:
            els.append(_t("kind", M, H * 0.30 + u * 0.03, W - 2 * M, u * 0.05, i["kind"].upper(), u * 0.032, A,
                          weight="bold", letterSpacing=4))
        tw = W - 2 * M if not land else W * 0.62
        els.append(_t("title", M, H * 0.30 + u * 0.09, tw, H * (0.26 if not land else 0.36), i["title"].upper(),
                      u * 0.11, "#ffffff", weight="bold", font="display", lineHeight=1.02, shadow=True))
        if sub:
            els.append(_t("sub", M, H * (0.58 if not land else 0.72), tw, H * 0.1, sub, u * 0.032, "#e5e9f2"))
        more = photos[1:3]
        if more and not land:
            els += _photo_block(more, M, H * 0.68, W - 2 * M, H * 0.12, u * 0.02, u * 0.02)
        elif more:
            els += _photo_block(more, W * 0.68, H * 0.12, W * 0.32 - M, H * 0.6, u * 0.02, u * 0.02)
        dy = H * (0.83 if not land else 0.84)
        els.append(_r("dline", M, dy - u * 0.02, W - 2 * M, 2, "#ffffff", opacity=0.35))
        els += detail_cols(M, dy, W - 2 * M - (u * 0.14 if i["link"] else 0), H * 0.1, A, "#ffffff")
        els += qr_cta(W - M - u * 0.12, dy, u * 0.12, "#ffffff")
    elif style == "split":
        bg = {"color": P}
        if land:
            px, py, pw, ph = W * 0.52, 0, W * 0.48, H
            tx, tw = M, W * 0.52 - 2 * M
        else:
            px, py, pw, ph = 0, 0, W, H * 0.48
            tx, tw = M, W - 2 * M
        if photos:
            els += _photo_block(photos, px, py, pw, ph, u * 0.012, 0)
        else:
            els.append(_r("ph", px, py, pw, ph, A, fill2=P, angle=135))
        ty = M if land else H * 0.48 + M * 0.8
        els += brand_row(tx, ty, u * 0.085, "#ffffff", A)
        if land:   # keep the college name on the text half
            for e in els:
                if e["id"] in ("college", "tagline"):
                    e["w"] = tx + tw - e["x"]
        y2 = ty + u * 0.13
        if i["kind"]:
            els.append(_r("pill", tx, y2, u * 0.34, u * 0.05, A, radius=u * 0.025))
            els.append(_t("kind", tx, y2 + u * 0.008, u * 0.34, u * 0.035, i["kind"].upper(), u * 0.024, P,
                          weight="bold", align="center", letterSpacing=2))
            y2 += u * 0.08
        th = H * (0.16 if not land else 0.3)
        els.append(_t("title", tx, y2, tw, th, i["title"], u * 0.085, "#ffffff", weight="bold", font="display",
                      lineHeight=1.05))
        y2 += th + u * 0.02
        if sub:
            els.append(_t("sub", tx, y2, tw, u * 0.1, sub, u * 0.028, "#dbe2f0"))
            y2 += u * 0.11
        dh = u * 0.11
        els += detail_cols(tx, H - M - dh, tw - (u * 0.13 if i["link"] else 0), dh, A, "#ffffff")
        els += qr_cta(tx + tw - u * 0.11, H - M - u * 0.11, u * 0.11, "#ffffff")
    elif style == "minimal":
        bg = {"color": "#ffffff"}
        els.append(_r("edge", 0, 0, u * 0.025, H, A))
        x0 = M + u * 0.02
        els += brand_row(x0, M, u * 0.08, P, "#6b7280")
        if i["kind"]:
            els.append(_t("kind", x0, H * 0.2, W - x0 - M, u * 0.04, i["kind"].upper(), u * 0.026, A,
                          weight="bold", letterSpacing=6))
        tw = W - x0 - M if not land else W * 0.5
        els.append(_t("title", x0, H * 0.2 + u * 0.06, tw, H * (0.2 if not land else 0.35), i["title"], u * 0.09, "#111827",
                      weight="bold", font="serif", lineHeight=1.08))
        els.append(_r("rule", x0, H * (0.44 if not land else 0.66), u * 0.16, u * 0.006, P))
        if sub:
            els.append(_t("sub", x0, H * (0.46 if not land else 0.69), tw, H * 0.08, sub, u * 0.028, "#4b5563",
                          font="serif", italic=True))
        if photos:
            if land:
                els += _photo_block(photos, W * 0.6, M, W * 0.4 - M, H * 0.62, u * 0.015, u * 0.01)
            else:
                els += _photo_block(photos, x0, H * 0.56, W - x0 - M, H * 0.24, u * 0.015, u * 0.01)
        dy = H - M - u * 0.11
        els += detail_cols(x0, dy, W - x0 - M - (u * 0.13 if i["link"] else 0), u * 0.11, "#9ca3af", "#111827")
        els += qr_cta(W - M - u * 0.11, dy, u * 0.11, P)
    else:   # classic
        style = "classic"
        bg = {"color": "#ffffff"}
        band = u * 0.15 if not land else u * 0.14
        els.append(_r("band", 0, 0, W, band, P))
        els += brand_row(M, band * 0.15, band * 0.7, "#ffffff", A)
        y = band + u * 0.04
        if i["kind"]:
            els.append(_r("pill", M, y, u * 0.36, u * 0.055, A, radius=u * 0.028))
            els.append(_t("kind", M, y + u * 0.01, u * 0.36, u * 0.035, i["kind"].upper(), u * 0.025, P,
                          weight="bold", align="center", letterSpacing=2))
            y += u * 0.085
        foot = u * 0.08
        if land:
            tw = W * 0.5 - M
            els.append(_t("title", M, y, tw, H * 0.3, i["title"], u * 0.08, P, weight="bold", font="display",
                          lineHeight=1.05))
            if sub:
                els.append(_t("sub", M, y + H * 0.31, tw, H * 0.14, sub, u * 0.028, "#4b5563"))
            ph_box = (W * 0.52, band + u * 0.04, W * 0.48 - M, H - band - foot - u * 0.3)
        else:
            els.append(_t("title", M, y, W - 2 * M, H * 0.17, i["title"], u * 0.085, P, weight="bold",
                          font="display", align="center", lineHeight=1.05))
            y += H * 0.18
            if sub:
                els.append(_t("sub", M, y, W - 2 * M, H * 0.06, sub, u * 0.03, "#4b5563", align="center"))
                y += H * 0.07
            ph_box = (M, y, W - 2 * M, H - y - foot - u * 0.24)
        if photos:
            els += _photo_block(photos, *ph_box, u * 0.02, u * 0.025)
        else:
            els.append({"id": "deco1", "type": "ellipse", "x": ph_box[0] + ph_box[2] * 0.15, "y": ph_box[1],
                        "w": ph_box[3], "h": ph_box[3], "fill": A, "opacity": 0.18})
            els.append({"id": "deco2", "type": "ellipse", "x": ph_box[0] + ph_box[2] * 0.5, "y": ph_box[1] + ph_box[3] * 0.2,
                        "w": ph_box[3] * 0.8, "h": ph_box[3] * 0.8, "fill": P, "opacity": 0.12})
        dy = H - foot - u * 0.2
        els.append(_r("dbox", M, dy, W - 2 * M, u * 0.17, "#f1f4fa", radius=u * 0.02))
        els += detail_cols(M + u * 0.03, dy + u * 0.03, W - 2 * M - u * 0.06 - (u * 0.13 if i["link"] else 0),
                           u * 0.11, "#6b7280", P)
        els += qr_cta(W - M - u * 0.145, dy + u * 0.025, u * 0.12, P)
        els.append(_r("foot", 0, H - foot, W, foot, P))
        els.append(_t("contact", M, H - foot + foot * 0.28, W * 0.62, foot * 0.5,
                      " · ".join(x for x in (i["address"], i["contact"]) if x) or i["college"], u * 0.022, "#ffffff"))
        els.append(_t("cta", W * 0.6, H - foot + foot * 0.22, W * 0.4 - M, foot * 0.6, i["cta"].upper(), u * 0.03, A,
                      weight="bold", align="right", letterSpacing=2))
    return {"w": W, "h": H, "bg": bg, "elements": els, "style": style}


AI_SYSTEM = (
    "You are a senior graphic designer laying out an event poster for an Indian engineering college. "
    "You place elements on a pixel canvas and return JSON only. Use ONLY the facts given (dates, venue, names); "
    "never invent a date, venue, guest, phone number or website. You may write a short headline and a tagline "
    "from the description. Keep text inside the canvas with generous margins, high contrast, a clear hierarchy "
    "(title largest), at most 3 fonts sizes for body text, and use the college colours.")


def _ai_prompt(size: str, i: dict, photos: list[dict], style: str) -> str:
    _l, W, H = SIZES[size]
    facts = {k: v for k, v in i.items() if v and k not in ("has_logo", "primary", "accent")}
    logo = 'yes, use src "brand:logo"' if i["has_logo"] else "no"
    return (
        f"Canvas: {W} x {H} px ({SIZES[size][0]}). Style wish: {STYLES.get(style, style)}.\n"
        f"College colours: primary {i['primary']}, accent {i['accent']}.\n"
        f"College logo available: {logo}.\n"
        f"Photos (use each at most once, keep the aspect in mind): "
        f"{json.dumps([{'src': p['src'], 'aspect': round(p['w'] / max(1, p['h']), 2)} for p in photos])}\n"
        f"Facts: {json.dumps(facts, ensure_ascii=False)}\n\n"
        "Return {\"bg\": {\"color\": hex, \"color2\": hex or null (gradient), \"angle\": deg, \"src\": photo src or "
        "absent, \"opacity\": 0-1}, \"elements\": [...]} with 8 to 30 elements drawn in order (first is at the back). "
        "Element kinds:\n"
        "- {\"type\":\"text\",\"x\",\"y\",\"w\",\"h\",\"text\",\"size\" (px),\"weight\":\"bold\"|\"normal\","
        "\"font\":\"sans\"|\"serif\"|\"display\"|\"rounded\",\"color\",\"align\":\"left\"|\"center\"|\"right\","
        "\"upper\":bool,\"letterSpacing\",\"lineHeight\",\"shadow\":bool}\n"
        "- {\"type\":\"image\",\"src\",\"x\",\"y\",\"w\",\"h\",\"fit\":\"cover\"|\"contain\",\"radius\",\"circle\":bool,"
        "\"borderColor\",\"borderWidth\"}\n"
        "- {\"type\":\"rect\"|\"ellipse\",\"x\",\"y\",\"w\",\"h\",\"fill\",\"fill2\" (gradient, optional),\"angle\","
        "\"radius\",\"opacity\",\"stroke\",\"strokeWidth\"}\n"
        "- {\"type\":\"qr\",\"x\",\"y\",\"w\",\"text\"} only if a link is given.\n"
        "Text boxes shrink their font to fit, so give each one a sensible box. Include the college name, the title, "
        "the dates and the venue when given, and the organiser."
    )


def design(s: Session, user_id, platform_roles, college_ids, cid: str, data: dict) -> dict:
    """A ready poster document: from the AI when it is on and asked for, else from a built-in layout."""
    access(s, user_id, platform_roles, college_ids, cid)
    size = data.get("size") if data.get("size") in SIZES else "a4"
    style = data.get("style") if data.get("style") in STYLES else "classic"
    ev = _event_of(s, cid, data.get("event_id"))
    i = _info(s, cid, ev, data)
    photos = _photo_list(s, cid, data.get("asset_ids"))
    title = f"{i['title']} poster"[:160]
    if data.get("mode") == "ai":
        raw = clients.ai_json(AI_SYSTEM, _ai_prompt(size, i, photos, style), max_tokens=4000)
        if isinstance(raw, dict) and isinstance(raw.get("elements"), list):
            doc = clean_doc(s, cid, raw, size)
            if sum(1 for e in doc["elements"] if e["type"] == "text") >= 2:
                return {"doc": doc, "used_ai": True, "title": title, "size": size}
        doc = clean_doc(s, cid, layout(style, size, i, photos), size)
        return {"doc": doc, "used_ai": False, "title": title, "size": size,
                "note": "The AI is not available right now, so this was made from the built-in layout."}
    return {"doc": clean_doc(s, cid, layout(style, size, i, photos), size), "used_ai": False,
            "title": title, "size": size}


def catalogue() -> dict:
    return {"sizes": [{"key": k, "label": v[0], "w": v[1], "h": v[2]} for k, v in SIZES.items()],
            "styles": [{"key": k, "label": v} for k, v in STYLES.items()], "fonts": list(FONTS)}


def poster_pdf(s: Session, user_id, platform_roles, college_ids, cid: str, data: dict) -> tuple[bytes, str]:
    """A print-ready PDF of an exported poster (a JPEG from the editor), one page at the poster's size."""
    access(s, user_id, platform_roles, college_ids, cid)
    from .pdfgen import A4, Pdf
    size = data.get("size") if data.get("size") in SIZES else "a4"
    raw, mime, _w, _h = _image(data.get("data_url"), 15_000_000)
    if mime != "image/jpeg":
        raise BadRequest("Send the poster as a JPEG", code="BAD_IMAGE")
    _l, W, H = SIZES[size]
    pw, ph = {"a4": A4, "a4_land": (A4[1], A4[0])}.get(size, (W * 72 / 150, H * 72 / 150))
    title = _str(data.get("title"), 120).strip() or "Poster"
    p = Pdf(title)
    p.page((pw, ph))
    p.image(p.add_image(raw), 0, 0, pw, ph)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", title).strip("-") or "poster"
    return p.output(), f"{safe}.pdf"
