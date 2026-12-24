"""The IQAC activity file as a document: a list of blocks rendered either as a
PDF (on pdfgen) or as a Word .docx (stdlib zip + WordprocessingML).

Both look like the reports colleges file by hand: the college letterhead at
the top of every page, a ruled footer with "Page No. N", justified paragraphs
with bold phrases, numbered objectives, bulleted outcomes, a bordered photo
gallery and signatures at the end; letters, circulars, tables and scans follow
as annexures, each on a page of its own.

Blocks (tuples, first item the kind):
  ("title", [(text, size, bold), ...])   centred title lines between two rules
  ("h", text)                             section heading
  ("p", text)                             paragraph; **words** print bold
  ("ol", [text, ...]) / ("ul", [text, ...])
  ("kv", [(label, value), ...])           two-column details
  ("table", head, rows, widths)           bordered table, widths are ratios
  ("gallery", [(image bytes, caption), ...])   two photos a row, captions under
  ("image", bytes, caption)               one scan or poster, as large as fits
  ("letter", dict)                        a typed letter / circular (see _letter_lines)
  ("sign", [(name, role), ...])           signature row
  ("annex", title)                        starts a new page with the annexure title
  ("space", points)
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from xml.sax.saxutils import escape

from .pdfgen import A4, Pdf, image_size, text_width

BOLD = re.compile(r"\*\*(.+?)\*\*")


@dataclass
class Head:
    """What goes in every page's header and footer."""
    college: str
    dept_line: str = ""          # "DEPARTMENT OF ARTIFICIAL INTELLIGENCE AND DATA SCIENCE"
    tagline: str = ""            # "(UGC-Autonomous Institution)"
    accreditation: str = ""      # "NAAC A+ · NBA accredited"
    address: str = ""
    contact: str = ""
    logo: bytes | None = None
    letterhead: bytes | None = None   # the college's own full-width header image
    primary: str = "#1b2a5a"
    accent: str = "#c0392b"
    footer_left: str = ""


def runs(text: str) -> list[tuple[str, bool]]:
    """'a **b** c' -> [('a ', False), ('b', True), (' c', False)]"""
    out, pos = [], 0
    for m in BOLD.finditer(text or ""):
        if m.start() > pos:
            out.append((text[pos:m.start()], False))
        out.append((m.group(1), True))
        pos = m.end()
    if pos < len(text or ""):
        out.append((text[pos:], False))
    return out


def plain(text: str) -> str:
    return BOLD.sub(r"\1", text or "")


def _rgb(hex_: str, default=(0.1, 0.16, 0.36)):
    try:
        return tuple(int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    except (TypeError, ValueError, IndexError):
        return default


def _img_ok(data: bytes | None) -> bool:
    if not data:
        return False
    try:
        image_size(data)
        return True
    except Exception:  # noqa: BLE001
        return False


# =================================================================== PDF
W, H = A4
M = 56            # left / right margin
BOTTOM = 66       # content stops above the footer rule
INK = (0.1, 0.1, 0.12)
GREY = (0.42, 0.44, 0.5)
RULE = (0.55, 0.6, 0.7)


class PdfFile:
    def __init__(self, head: Head, title: str):
        self.head = head
        self.pdf = Pdf(title)
        self.n = 0
        self.y = 0.0
        self.top = 0.0
        self._imgs: dict[int, str | None] = {}

    # ---- images, added once each
    def img(self, data: bytes | None) -> str | None:
        if not _img_ok(data):
            return None
        k = id(data)
        if k not in self._imgs:
            try:
                self._imgs[k] = self.pdf.add_image(data)
            except Exception:  # noqa: BLE001 — a bad picture must not break the file
                self._imgs[k] = None
        return self._imgs[k]

    # ---- page furniture
    def page(self):
        self.pdf.page(A4)
        self.n += 1
        self.y = self._header()
        self.top = self.y
        p = self.pdf
        p.line(M, 50, W - M, 50, RULE, 0.8)
        if self.head.footer_left:
            p.text(M, 36, self.head.footer_left[:110], 7.5, "F3", color=GREY)
        p.text(W - M, 36, f"Page No. {self.n}", 9, "F5", "right", INK)

    def _header(self) -> float:
        h, p = self.head, self.pdf
        primary = _rgb(h.primary)
        lh = self.img(h.letterhead)
        y = H - 30
        if lh:
            meta = next(i for i in p.images if i["name"] == lh)
            bw = W - 2 * M
            bh = min(105, bw * meta["h"] / max(1, meta["w"]))
            p.image_fit(lh, M, y - bh, bw, bh)
            y -= bh + 4
        else:
            logo = self.img(h.logo)
            left = M + (74 if logo else 0)
            cx = (left + W - M) / 2
            if logo:
                p.image_fit(logo, M, y - 66, 66, 66)
            yy = y - 10
            if h.dept_line:
                p.text(cx, yy, h.dept_line.upper()[:80], 10, "F2", "center", _rgb(h.accent, (0.75, 0.15, 0.15)))
                yy -= 18
            name = h.college.upper()
            size = 17 if text_width(name, 17, "F4") < (W - M - left) else 14
            p.text(cx, yy, name, size, "F4", "center", primary)
            yy -= 15
            for line, font, sz in ((h.tagline, "F2", 10), (h.accreditation, "F3", 8.5), (h.address, "F1", 8.5),
                                   (h.contact, "F1", 8.5)):
                if line:
                    p.text(cx, yy, line[:120], sz, font, "center", INK if font == "F2" else GREY)
                    yy -= sz + 3.5
            y = min(yy + 2, y - 72)
        p.line(M, y, W - M, y, primary, 1.8)
        p.line(M, y - 3, W - M, y - 3, primary, 0.6)
        return y - 22

    def need(self, h: float):
        if self.y - h < BOTTOM:
            self.page()

    # ---- text
    @staticmethod
    def _words(para: str, size: float) -> list[list[tuple[str, str, float]]]:
        """A paragraph as words; each word is pieces of (text, font, width), so '**AI**'s' stays one word."""
        words, cur = [], []
        for t, bold in runs(para):
            font = "F2" if bold else "F1"
            for i, piece in enumerate(t.split(" ")):
                if i:                      # a space ended the word before
                    if cur:
                        words.append(cur)
                    cur = []
                if piece:
                    cur.append((piece, font, text_width(piece, size, font)))
        if cur:
            words.append(cur)
        return words

    def para(self, text: str, size: float = 11, indent: float = 0, lead: float = 1.5, justify: bool = True,
             prefix: str | None = None, prefix_w: float = 18, after: float = 8):
        width = W - 2 * M - indent
        space = text_width(" ", size)
        first = True
        for para in (text or "").split("\n"):
            words = self._words(para, size)
            lines, line, lw = [], [], 0.0
            for wd in words:
                ww = sum(x[2] for x in wd)
                add = ww + (space if line else 0)
                if line and lw + add > width:
                    lines.append(line)
                    line, lw, add = [], 0.0, ww
                line.append((wd, ww))
                lw += add
            lines.append(line)
            for i, line in enumerate(lines):
                self.need(size * lead)
                x = M + indent
                if prefix and first:
                    self.pdf.text(x - prefix_w, self.y, prefix, size, "F1", color=INK)
                first = False
                natural = sum(ww for _, ww in line) + space * max(0, len(line) - 1)
                last = i == len(lines) - 1
                extra = (width - natural) / (len(line) - 1) if justify and not last and len(line) > 1 else 0
                if extra > space * 4:
                    extra = 0
                for wd, ww in line:
                    xx = x
                    for t, font, pw in wd:
                        self.pdf.text(xx, self.y, t, size, font, color=INK)
                        xx += pw
                    x += ww + space + extra
                self.y -= size * lead
        self.y -= after

    def heading(self, text: str, size: float = 11.5):
        self.need(size * 4)
        self.y -= 4
        self.pdf.text(M, self.y, plain(text), size, "F2", color=INK)
        self.y -= size * 1.9

    # ---- blocks
    def title(self, lines):
        self.need(120)
        self.pdf.text(W / 2, self.y, "", 1)
        first = True
        for text, size, bold in lines:
            for ln in _wrap_plain(text, size, W - 2 * M - 20, "F2" if bold else "F1"):
                self.pdf.text(W / 2, self.y, ln, size, "F2" if bold else "F1", "center", INK)
                self.y -= size * 1.6
            if first:
                self.y -= 10
                self.pdf.line(M, self.y + 8, W - M, self.y + 8, RULE, 1)
                self.y -= 18
                first = False
        self.pdf.line(M, self.y + 4, W - M, self.y + 4, RULE, 1)
        self.y -= 26

    def kv(self, rows):
        for k, v in rows:
            if not v:
                continue
            lines = _wrap_plain(str(v), 10.5, W - 2 * M - 150)
            self.need(16 * len(lines))
            self.pdf.text(M, self.y, k, 10.5, "F2", color=GREY)
            for ln in lines:
                self.pdf.text(M + 150, self.y, ln, 10.5, color=INK)
                self.y -= 15
        self.y -= 8

    def table(self, head, rows, widths, size: float = 9.5):
        total = W - 2 * M
        cols = [w * total / sum(widths) for w in widths]
        pad = 5

        def row(cells, bold=False, fill=None):
            wrapped = [_wrap_plain("" if v is None else str(v), size, w - 2 * pad, "F2" if bold else "F1") for v, w in zip(cells, cols)]
            hgt = max(len(c) for c in wrapped) * size * 1.35 + 2 * pad
            if self.y - hgt < BOTTOM:
                self.page()
                if not bold:
                    row(head, True, (0.92, 0.93, 0.96))
            top = self.y
            if fill:
                self.pdf.rect(M, top - hgt, total, hgt, fill=fill)
            x = M
            for lines, w in zip(wrapped, cols):
                yy = top - pad - size * 0.85
                for ln in lines:
                    self.pdf.text(x + pad, yy, ln, size, "F2" if bold else "F1", color=INK)
                    yy -= size * 1.35
                self.pdf.rect(x, top - hgt, w, hgt, stroke=(0.25, 0.25, 0.3), lw=0.5)
                x += w
            self.y = top - hgt
        self.need(size * 6)
        row(head, True, (0.92, 0.93, 0.96))
        for r in rows:
            row(r)
        self.y -= 14

    def gallery(self, photos):
        total = W - 2 * M
        cw = total / 2
        ih = cw * 0.72
        for i in range(0, len(photos), 2):
            pair = photos[i:i + 2]
            caps = [c for _, c in pair]
            shared = any(caps) and (len(set(caps)) == 1 or len(pair) == 1)
            if shared:
                cells = [_wrap_plain(caps[0], 10, total - 20, "F2")]
            else:
                cells = [_wrap_plain(c, 10, cw - 16, "F2") if c else [] for c in caps]
            nl = max((len(x) for x in cells), default=0)
            ch = nl * 13 + 10 if nl else 0
            hgt = ih + 8 + ch
            self.need(hgt + 4)
            top = self.y
            for j, (data, _) in enumerate(pair):
                x = M + j * cw
                im = self.img(data)
                if im:
                    self.pdf.image_fit(im, x + 4, top - ih - 4, cw - 8, ih)
                self.pdf.rect(x, top - ih - 8, cw, ih + 8, stroke=(0.1, 0.1, 0.1), lw=0.7)
            if len(pair) == 1:
                self.pdf.rect(M + cw, top - ih - 8, cw, ih + 8, stroke=(0.1, 0.1, 0.1), lw=0.7)
            if ch:
                spans = [(M, total)] if shared else [(M + j * cw, cw) for j in range(len(pair))]
                for (x0, wd), lines in zip(spans, cells):
                    self.pdf.rect(x0, top - ih - 8 - ch, wd, ch, stroke=(0.1, 0.1, 0.1), lw=0.7)
                    yy = top - ih - 8 - 15
                    for ln in lines:
                        self.pdf.text(x0 + wd / 2, yy, ln, 10, "F2", "center", INK)
                        yy -= 13
            self.y = top - hgt
        self.y -= 14

    def image(self, data, caption):
        im = self.img(data)
        if not im:
            return
        if self.y < self.top - 40:
            self.page()
        box_h = self.y - BOTTOM - (22 if caption else 6)
        self.pdf.image_fit(im, M, BOTTOM + (22 if caption else 6), W - 2 * M, box_h)
        if caption:
            self.pdf.text(W / 2, BOTTOM + 6, caption[:100], 9, "F3", "center", GREY)
        self.y = BOTTOM

    def sign(self, people):
        people = [x for x in people if x[1]]
        if not people:
            return
        self.need(110)
        self.y -= 50
        n = len(people)
        cw = (W - 2 * M) / n
        for j, (name, role) in enumerate(people):
            if n == 2:
                x, align = (M, "left") if j == 0 else (W - M, "right")
            else:
                x, align = M + j * cw + cw / 2, "center"
            lw = min(130, cw - 16)
            lx = x if align == "left" else (x - lw if align == "right" else x - lw / 2)
            self.pdf.line(lx, self.y + 12, lx + lw, self.y + 12, GREY, 0.6)
            size = 10.5
            while size > 8 and text_width(role, size, "F2") > cw - 8:
                size -= 0.5
            self.pdf.text(x, self.y, role, size, "F2", align, INK)
            if name:
                self.pdf.text(x, self.y - 14, name, 9.5, "F1", align, GREY)
        self.y -= 40

    def annex(self, title):
        self.page()
        self.pdf.text(W / 2, self.y, title.upper(), 12.5, "F2", "center", INK)
        tw = text_width(title.upper(), 12.5, "F2")
        self.pdf.line(W / 2 - tw / 2, self.y - 4, W / 2 + tw / 2, self.y - 4, INK, 0.8)
        self.y -= 34

    def letter(self, d):
        p = self.pdf
        if d.get("ref") or d.get("date"):
            self.need(30)
            if d.get("ref"):
                p.text(M, self.y, f"Ref: {d['ref']}", 10.5, color=INK)
            if d.get("date"):
                p.text(W - M, self.y, f"Date: {d['date']}", 10.5, "F1", "right", INK)
            self.y -= 28
        if d.get("heading"):
            p.text(W / 2, self.y, d["heading"], 13, "F2", "center", INK)
            self.y -= 26
        for k in ("to", "through", "from"):
            if d.get(k):
                self.para(d[k], 11, justify=False, after=6)
        if d.get("subject"):
            self.para(f"**Subject: {plain(d['subject'])}**", 11, justify=False, after=8)
        self.para(d.get("body") or "", 11)
        self.y -= 20
        left, right = d.get("sign_left"), d.get("sign_right")
        self.need(80)
        if left:
            p.text(M, self.y, left[0], 11, color=INK)
            if left[1]:
                p.text(M, self.y - 40, left[1], 11, "F2", color=INK)
            if left[2:] and left[2]:
                p.text(M, self.y - 54, left[2], 9.5, color=GREY)
        if right:
            p.text(W - M, self.y, right[0], 11, "F2", "right", INK)
            if right[1]:
                p.text(W - M, self.y - 40, right[1], 11, "F2", "right", INK)
            if right[2:] and right[2]:
                p.text(W - M, self.y - 54, right[2], 9.5, "F1", "right", GREY)
        self.y -= 72
        if d.get("note"):
            self.para(f"{d['note']}", 9.5, justify=False)


def _wrap_plain(text: str, size: float, max_w: float, font: str = "F1") -> list[str]:
    out = []
    for para in str(text or "").split("\n"):
        line = ""
        for word in para.split(" "):
            trial = (line + " " + word).strip()
            if text_width(trial, size, font) <= max_w or not line:
                line = trial
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def to_pdf(head: Head, blocks: list[tuple], title: str) -> bytes:
    f = PdfFile(head, title)
    f.page()
    for i, b in enumerate(blocks):
        k = b[0]
        nxt = blocks[i + 1][0] if i + 1 < len(blocks) else ""
        if k == "h" and nxt == "gallery":
            f.need((W - 2 * M) / 2 * 0.72 + 90)    # never leave "Photo Gallery" alone at a page foot
        if k == "title":
            f.title(b[1])
        elif k == "h":
            f.heading(b[1])
        elif k == "p":
            f.para(b[1])
        elif k == "ol":
            for i, t in enumerate(b[1], 1):
                f.para(t, indent=24, prefix=f"{i}.", prefix_w=20, after=3)
            f.y -= 6
        elif k == "ul":
            for t in b[1]:
                f.para(t, indent=24, prefix="•", prefix_w=14, after=3)
            f.y -= 6
        elif k == "kv":
            f.kv(b[1])
        elif k == "table":
            f.table(b[1], b[2], b[3])
        elif k == "gallery":
            f.gallery(b[1])
            f.y -= 6
        elif k == "image":
            f.image(b[1], b[2])
        elif k == "letter":
            f.letter(b[1])
        elif k == "sign":
            f.sign(b[1])
        elif k == "annex":
            f.annex(b[1])
        elif k == "space":
            f.y -= b[1]
    return f.pdf.output()


# =================================================================== DOCX
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
TW = 11906 - 2 * 1134      # text width in twentieths of a point (A4, 2 cm margins)
EMU_PER_TW = 635


def _x(t: str) -> str:
    return escape(str(t or ""), {'"': "&quot;"})


class _Parts:
    """Images and relationships of one XML part (document or header)."""

    def __init__(self, media: list, prefix: str):
        self.media, self.prefix, self.rels = media, prefix, []
        self.n = 0

    def image(self, data: bytes, w_tw: float, h_tw: float | None = None) -> str:
        """An inline picture fitted into w x h (twips); "" when the bytes are not an image."""
        if not _img_ok(data):
            return ""
        iw, ih = image_size(data)
        h_tw = h_tw or w_tw * ih / max(1, iw)
        scale = min(w_tw / iw, h_tw / ih)
        cx, cy = int(iw * scale * EMU_PER_TW), int(ih * scale * EMU_PER_TW)
        ext = "png" if data[:4] == b"\x89PNG" else "jpeg"
        name = f"media/{self.prefix}{len(self.media) + 1}.{ext}"
        self.media.append((name, data))
        self.n += 1
        rid = f"rIdImg{self.n}"
        self.rels.append((rid, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", name))
        pid = len(self.media)
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:docPr id="{pid}" name="Picture {pid}"/><a:graphic><a:graphicData '
                f'uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
                f'<pic:cNvPr id="{pid}" name="Picture {pid}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>'
                f'<a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr>'
                f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect">'
                f'<a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    def rels_xml(self, extra: list[tuple[str, str, str]] = ()) -> str:
        rows = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{g}"/>' for i, t, g in list(extra) + self.rels)
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
                f'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rows}</Relationships>')


def _run(text: str, bold=False, italic=False, size=None, color=None, caps=False, font=None) -> str:
    pr = ""
    if font:
        pr += f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
    if bold:
        pr += "<w:b/>"
    if italic:
        pr += "<w:i/>"
    if caps:
        pr += "<w:caps/>"
    if color:
        pr += f'<w:color w:val="{color.lstrip("#")}"/>'
    if size:
        pr += f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/>'
    parts = str(text).split("\n")
    body = "<w:br/>".join(f'<w:t xml:space="preserve">{_x(t)}</w:t>' for t in parts)
    return f"<w:r>{'<w:rPr>' + pr + '</w:rPr>' if pr else ''}{body}</w:r>"


def _p(content: str, align="left", after=120, before=0, ind="", keep=False, border="", line=None) -> str:
    jc = {"left": "left", "center": "center", "right": "right", "justify": "both"}[align]
    spacing = f'<w:spacing w:before="{before}" w:after="{after}"' + (f' w:line="{line}" w:lineRule="auto"' if line else "") + "/>"
    pr = f"{'<w:keepNext/>' if keep else ''}{border}{spacing}{ind}<w:jc w:val=\"{jc}\"/>"
    return f"<w:p><w:pPr>{pr}</w:pPr>{content}</w:p>"


def _rich(text: str, size=11) -> str:
    return "".join(_run(t, bold=b, size=size) for t, b in runs(text))


def _cell(content: str, w: int, shade: str | None = None, span: int = 1, borders=True) -> str:
    pr = f'<w:tcW w:w="{w}" w:type="dxa"/>'
    if span > 1:
        pr += f'<w:gridSpan w:val="{span}"/>'
    if shade:
        pr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>'
    pr += '<w:vAlign w:val="center"/>'
    return f"<w:tc><w:tcPr>{pr}</w:tcPr>{content or _p('', after=0)}</w:tc>"


def _table(rows_xml: list[str], widths: list[int], borders=True) -> str:
    b = ("<w:tblBorders>" + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="333333"/>'
                                     for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
         + "</w:tblBorders>") if borders else '<w:tblBorders><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>'
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:jc w:val="center"/>{b}'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
            f'<w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            f'<w:tblGrid>{grid}</w:tblGrid>{"".join(rows_xml)}</w:tbl>')


def _tr(cells: str, header=False, cant_split=True) -> str:
    pr = ("<w:tblHeader/>" if header else "") + ("<w:cantSplit/>" if cant_split else "")
    return f"<w:tr><w:trPr>{pr}</w:trPr>{cells}</w:tr>"


def _header_xml(h: Head, part: _Parts) -> str:
    primary = h.primary.lstrip("#") if h.primary else "1B2A5A"
    accent = h.accent.lstrip("#") if h.accent else "C0392B"
    rule = (f'<w:pBdr><w:bottom w:val="thinThickSmallGap" w:sz="18" w:space="1" w:color="{primary}"/></w:pBdr>')
    if _img_ok(h.letterhead):
        body = _p(part.image(h.letterhead, TW, 1900), "center", after=0, border=rule)
    else:
        lines = []
        if h.dept_line:
            lines.append(_p(_run(h.dept_line.upper(), bold=True, size=10, color=accent), "center", after=0))
        lines.append(_p(_run(h.college.upper(), bold=True, size=16, color=primary, font="Times New Roman"), "center", after=0))
        for t, b, i, sz in ((h.tagline, True, False, 10), (h.accreditation, False, True, 8.5),
                            (h.address, False, False, 8.5), (h.contact, False, False, 8.5)):
            if t:
                lines.append(_p(_run(t, bold=b, italic=i, size=sz, color="333333"), "center", after=0))
        logo = part.image(h.logo, 1250, 1250) if _img_ok(h.logo) else ""
        if logo:
            body = _table([_tr(_cell(_p(logo, "center", after=0), 1500, borders=False)
                               + _cell("".join(lines), TW - 1500, borders=False))], [1500, TW - 1500], borders=False)
        else:
            body = "".join(lines)
        body += _p("", after=60, border=rule)
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {NS}>{body}</w:hdr>'


def _footer_xml(h: Head) -> str:
    rule = '<w:pBdr><w:top w:val="single" w:sz="6" w:space="4" w:color="8A94AA"/></w:pBdr>'
    left = _run(h.footer_left, italic=True, size=7.5, color="6B7280") if h.footer_left else ""
    page = (_run("Page No. ", bold=True, italic=True, size=9)
            + '<w:r><w:rPr><w:b/><w:i/><w:sz w:val="18"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:rPr><w:b/><w:i/><w:sz w:val="18"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
            '<w:r><w:rPr><w:b/><w:i/><w:sz w:val="18"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
            '<w:r><w:rPr><w:b/><w:i/><w:sz w:val="18"/></w:rPr><w:t>1</w:t></w:r>'
            '<w:r><w:rPr><w:b/><w:i/><w:sz w:val="18"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>')
    tabs = f'<w:tabs><w:tab w:val="right" w:pos="{TW}"/></w:tabs>'
    body = f"<w:p><w:pPr>{rule}{tabs}<w:spacing w:after=\"0\"/></w:pPr>{left}<w:r><w:tab/></w:r>{page}</w:p>"
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}>{body}</w:ftr>'


def to_docx(head: Head, blocks: list[tuple], title: str) -> bytes:
    media: list[tuple[str, bytes]] = []
    doc = _Parts(media, "image")
    hdr = _Parts(media, "head")
    body: list[str] = []
    started = False
    for b in blocks:
        k = b[0]
        if k == "title":
            first = True
            for text, size, bold in b[1]:
                if first:
                    body.append(_p(_run(text, bold=bold, size=size), "center", after=240,
                                   border='<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="8" w:color="8A94AA"/></w:pBdr>'))
                    first = False
                else:
                    body.append(_p(_run(text, bold=bold, size=size), "center", after=60))
            body.append(_p("", after=240, border='<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="1" w:color="8A94AA"/></w:pBdr>'))
        elif k == "h":
            body.append(_p(_run(plain(b[1]), bold=True, size=12), after=120, before=200, keep=True))
        elif k == "p":
            body.append(_p(_rich(b[1]), "justify", after=160, line=300))
        elif k in ("ol", "ul"):
            for i, t in enumerate(b[1], 1):
                mark = f"{i}." if k == "ol" else "•"
                body.append(_p(_run(mark, size=11) + '<w:r><w:tab/></w:r>' + _rich(t), "justify", after=60, line=280,
                               ind='<w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs><w:ind w:left="720" w:hanging="360"/>'))
            body.append(_p("", after=60))
        elif k == "kv":
            rows = [_tr(_cell(_p(_run(a, bold=True, size=10.5, color="555B6E"), after=0), 2600)
                        + _cell(_p(_run(v, size=10.5), after=0), TW - 2600)) for a, v in b[1] if v]
            if rows:
                body.append(_table(rows, [2600, TW - 2600], borders=False))
                body.append(_p("", after=120))
        elif k == "table":
            head_cells, rows, ratio = b[1], b[2], b[3]
            ws = [int(TW * r / sum(ratio)) for r in ratio]
            trs = [_tr("".join(_cell(_p(_run(t, bold=True, size=9.5), after=0), w, "E9ECF4") for t, w in zip(head_cells, ws)), header=True)]
            for r in rows:
                trs.append(_tr("".join(_cell(_p(_run("" if v is None else v, size=9.5), after=0), w) for v, w in zip(r, ws))))
            body.append(_table(trs, ws))
            body.append(_p("", after=160))
        elif k == "gallery":
            half = TW // 2
            trs = []
            photos = b[1]
            for i in range(0, len(photos), 2):
                pair = photos[i:i + 2]
                cells = "".join(_cell(_p(doc.image(data, half - 300, int((half - 300) * 0.72)), "center", after=0), half)
                                for data, _ in pair)
                if len(pair) == 1:
                    cells += _cell("", half)
                trs.append(_tr(cells))
                caps = [c for _, c in pair]
                if any(caps) and (len(set(caps)) == 1 or len(pair) == 1):
                    trs.append(_tr(_cell(_p(_run(caps[0], bold=True, size=10), "center", after=0), TW, span=2)))
                elif any(caps):
                    trs.append(_tr("".join(_cell(_p(_run(c, bold=True, size=10), "center", after=0), half) for c in caps)))
            body.append(_table(trs, [half, half]))
            body.append(_p("", after=160))
        elif k == "image":
            pic = doc.image(b[1], TW, 12500)
            if pic:
                body.append(_p(pic, "center", after=60))
                if b[2]:
                    body.append(_p(_run(b[2], italic=True, size=9, color="6B7280"), "center"))
        elif k == "letter":
            d = b[1]
            if d.get("ref") or d.get("date"):
                body.append(_p(_run(f"Ref: {d['ref']}" if d.get("ref") else "", size=11) + '<w:r><w:tab/></w:r>'
                               + _run(f"Date: {d['date']}" if d.get("date") else "", size=11), after=240,
                               ind=f'<w:tabs><w:tab w:val="right" w:pos="{TW}"/></w:tabs>'))
            if d.get("heading"):
                body.append(_p(_run(d["heading"], bold=True, size=13), "center", after=200))
            for kk in ("to", "through", "from"):
                if d.get(kk):
                    body.append(_p(_run(d[kk], size=11), after=120))
            if d.get("subject"):
                body.append(_p(_run(f"Subject: {plain(d['subject'])}", bold=True, size=11), after=160))
            for para in (d.get("body") or "").split("\n\n"):
                body.append(_p(_rich(para.strip()), "justify", after=160, line=300))
            left, right = d.get("sign_left") or ("", "", ""), d.get("sign_right") or ("", "", "")
            tab = f'<w:tabs><w:tab w:val="right" w:pos="{TW}"/></w:tabs>'
            body.append(_p(_run(left[0], size=11) + '<w:r><w:tab/></w:r>' + _run(right[0], bold=True, size=11),
                           before=360, after=600, ind=tab))
            body.append(_p(_run(left[1], bold=True, size=11) + '<w:r><w:tab/></w:r>' + _run(right[1], bold=True, size=11),
                           after=0, ind=tab))
            if (left[2:] and left[2]) or (right[2:] and right[2]):
                body.append(_p(_run(left[2] if left[2:] else "", size=9.5, color="555B6E") + '<w:r><w:tab/></w:r>'
                               + _run(right[2] if right[2:] else "", size=9.5, color="555B6E"), after=200, ind=tab))
            if d.get("note"):
                body.append(_p(_run(d["note"], italic=True, size=9.5), before=240))
        elif k == "sign":
            people = [x for x in b[1] if x[1]]
            if people:
                n = len(people)
                ws = [TW // n] * n
                cells = "".join(_cell(_p(_run("_" * 16, color="999999"), "center", after=40)
                                      + _p(_run(role, bold=True, size=10.5), "center", after=0)
                                      + (_p(_run(name, size=9.5, color="555B6E"), "center", after=0) if name else ""), w)
                                for (name, role), w in zip(people, ws))
                body.append(_p("", before=600, after=0))
                body.append(_table([_tr(cells)], ws, borders=False))
        elif k == "annex":
            if started:
                body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            body.append(_p(_run(b[1].upper(), bold=True, size=12.5) .replace("<w:rPr>", "<w:rPr><w:u w:val=\"single\"/>", 1),
                           "center", after=360))
        elif k == "space":
            body.append(_p("", after=int(b[1] * 20)))
        started = True

    header = _header_xml(head, hdr)
    footer = _footer_xml(head)
    sect = ('<w:sectPr><w:headerReference w:type="default" r:id="rIdHdr"/><w:footerReference w:type="default" r:id="rIdFtr"/>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="2600" w:right="1134" w:bottom="1300" w:left="1134" '
            'w:header="500" w:footer="500" w:gutter="0"/></w:sectPr>')
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>'
                + "".join(body) + sect + "</w:body></w:document>")
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles '
              'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr>'
              '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial" w:eastAsia="Arial"/><w:sz w:val="22"/><w:szCs w:val="22"/>'
              '<w:color w:val="1A1A1F"/><w:lang w:val="en-IN"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
              '<w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
              '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/>'
              '<w:tblPr><w:tblCellMar><w:left w:w="108" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
              '</w:styles>')
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    doc_rels = doc.rels_xml([("rIdStyles", f"{rel}/styles", "styles.xml"), ("rIdHdr", f"{rel}/header", "header1.xml"),
                             ("rIdFtr", f"{rel}/footer", "footer1.xml")])
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types '
             'xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
             '<Default Extension="jpeg" ContentType="image/jpeg"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
             '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
             '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
             '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
             '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
             '</Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
                 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="word/document.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
                 'Target="docProps/core.xml"/></Relationships>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f'<dc:title>{_x(title)}</dc:title><dc:creator>{_x(head.college)}</dc:creator></cp:coreProperties>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/header1.xml", header)
        z.writestr("word/footer1.xml", footer)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        if hdr.rels:
            z.writestr("word/_rels/header1.xml.rels", hdr.rels_xml())
        for name, data in media:
            z.writestr(f"word/{name}", data)
    return out.getvalue()
