"""A small PDF writer (stdlib only): text with real Helvetica metrics (so it can
centre and wrap), filled shapes, JPEG/PNG images (PNG transparency via SMask),
vector QR codes and multi-page tables. Used for certificates and reports."""
from __future__ import annotations

import io
import struct
import zlib

# Standard AFM widths, chars 32..126 (1/1000 em).
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556,
         556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667,
         611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667,
         667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500,
         222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HELV_B = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556,
           556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667,
           611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667,
           667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556,
           278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
# Times-Bold, for college names on letterheads.
_TIMES_B = [250, 333, 555, 500, 500, 1000, 833, 333, 333, 333, 500, 570, 250, 333, 250, 278, 500, 500, 500,
            500, 500, 500, 500, 500, 500, 500, 333, 333, 570, 570, 570, 500, 930, 722, 667, 722, 722, 667,
            611, 778, 778, 389, 500, 778, 667, 944, 722, 778, 611, 778, 722, 556, 667, 722, 722, 1000, 722,
            722, 667, 333, 278, 333, 581, 500, 333, 500, 556, 444, 556, 444, 333, 500, 556, 278, 333, 556,
            278, 833, 556, 500, 556, 556, 444, 389, 333, 556, 500, 722, 500, 500, 444, 394, 220, 394, 520]
FONTS = {"F1": ("Helvetica", _HELV), "F2": ("Helvetica-Bold", _HELV_B), "F3": ("Helvetica-Oblique", _HELV),
         "F4": ("Times-Bold", _TIMES_B), "F5": ("Helvetica-BoldOblique", _HELV_B)}

A4 = (595.28, 841.89)
A4_LANDSCAPE = (841.89, 595.28)


def text_width(text: str, size: float, font: str = "F1") -> float:
    widths = FONTS[font][1]
    w = 0
    for ch in text:
        o = ord(ch)
        w += widths[o - 32] if 32 <= o <= 126 else 556
    return w * size / 1000.0


def wrap(text: str, size: float, max_w: float, font: str = "F1") -> list[str]:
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


def fit(text: str, size: float, max_w: float, font: str = "F1") -> str:
    t = str(text if text is not None else "")
    if text_width(t, size, font) <= max_w:
        return t
    while t and text_width(t + "…", size, font) > max_w:
        t = t[:-1]
    return t + "…"


def _esc(t: str) -> bytes:
    b = str(t).encode("cp1252", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


# ---------------------------------------------------------------- images
def image_size(data: bytes) -> tuple[int, int]:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            seg = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + seg
    raise ValueError("Unsupported image (use PNG or JPEG)")


def _jpeg_components(data: bytes) -> int:
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return data[i + 9]
        seg = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + seg
    return 3


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png(data: bytes) -> tuple[int, int, bytes, bytes | None]:
    """Return (w, h, rgb_bytes, alpha_bytes_or_None) for 8-bit PNGs."""
    pos = 8
    idat = b""
    palette = trns = None
    w = h = depth = ctype = 0
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or interlace:
                raise ValueError("PNG must be 8-bit and not interlaced")
        elif typ == b"PLTE":
            palette = chunk
        elif typ == b"tRNS":
            trns = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + ln
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = w * channels
    out = bytearray(h * stride)
    prev = bytearray(stride)
    i = 0
    for y in range(h):
        f = raw[i]
        i += 1
        line = bytearray(raw[i:i + stride])
        i += stride
        for x in range(stride):
            a = line[x - channels] if x >= channels else 0
            b = prev[x]
            c = prev[x - channels] if x >= channels else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                line[x] = (line[x] + _paeth(a, b, c)) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    rgb = bytearray()
    alpha = bytearray()
    has_alpha = ctype in (4, 6) or (ctype == 3 and trns)
    for p in range(w * h):
        px = out[p * channels:(p + 1) * channels]
        if ctype == 0:
            rgb += bytes((px[0],) * 3)
        elif ctype == 2:
            rgb += px
        elif ctype == 3:
            idx = px[0]
            rgb += palette[idx * 3:idx * 3 + 3]
            if trns:
                alpha.append(trns[idx] if idx < len(trns) else 255)
        elif ctype == 4:
            rgb += bytes((px[0],) * 3)
            alpha.append(px[1])
        else:
            rgb += px[:3]
            alpha.append(px[3])
    return w, h, bytes(rgb), (bytes(alpha) if has_alpha else None)


# ---------------------------------------------------------------- document
class Pdf:
    def __init__(self, title: str = ""):
        self.title = title
        self.pages: list[tuple[float, float, list[bytes]]] = []
        self.images: list[dict] = []
        self.cur: list[bytes] | None = None
        self.w = self.h = 0.0

    # pages ---------------------------------------------------------
    def page(self, size=A4) -> None:
        self.w, self.h = size
        self.cur = []
        self.pages.append((self.w, self.h, self.cur))

    def _op(self, s: str | bytes) -> None:
        self.cur.append(s.encode("latin-1") if isinstance(s, str) else s)

    # drawing -------------------------------------------------------
    def text(self, x: float, y: float, t: str, size: float = 11, font: str = "F1",
             align: str = "left", color=(0.1, 0.12, 0.16)) -> None:
        if align == "center":
            x -= text_width(t, size, font) / 2
        elif align == "right":
            x -= text_width(t, size, font)
        r, g, b = color
        self._op(f"BT {r:.3f} {g:.3f} {b:.3f} rg /{font} {size:.2f} Tf {x:.2f} {y:.2f} Td (".encode()
                 + _esc(t) + b") Tj ET")

    def paragraph(self, x: float, y: float, t: str, size: float, max_w: float, font: str = "F1",
                  leading: float | None = None, align: str = "left", color=(0.1, 0.12, 0.16)) -> float:
        lead = leading or size * 1.35
        for line in wrap(t, size, max_w, font):
            ax = x + max_w / 2 if align == "center" else x
            self.text(ax, y, line, size, font, align, color)
            y -= lead
        return y

    def rect(self, x, y, w, h, fill=None, stroke=None, lw: float = 1.0) -> None:
        ops = []
        if fill:
            ops.append(f"{fill[0]:.3f} {fill[1]:.3f} {fill[2]:.3f} rg")
        if stroke:
            ops.append(f"{stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG {lw:.2f} w")
        paint = "B" if fill and stroke else ("f" if fill else "S")
        ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {paint}")
        self._op(" ".join(ops))

    def line(self, x1, y1, x2, y2, color=(0.6, 0.6, 0.6), lw: float = 0.8) -> None:
        self._op(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {lw:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def add_image(self, data: bytes) -> str:
        name = f"Im{len(self.images) + 1}"
        if data[:2] == b"\xff\xd8":
            w, h = image_size(data)
            comps = _jpeg_components(data)
            self.images.append({"name": name, "w": w, "h": h, "filter": "DCTDecode", "data": data,
                                "cs": "DeviceGray" if comps == 1 else ("DeviceCMYK" if comps == 4 else "DeviceRGB"),
                                "smask": None})
        else:
            w, h, rgb, alpha = decode_png(data)
            self.images.append({"name": name, "w": w, "h": h, "filter": "FlateDecode",
                                "data": zlib.compress(rgb), "cs": "DeviceRGB",
                                "smask": zlib.compress(alpha) if alpha else None})
        return name

    def image(self, name: str, x: float, y: float, w: float, h: float) -> None:
        self._op(f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {y:.2f} cm /{name} Do Q")

    def image_fit(self, name: str, x: float, y: float, box_w: float, box_h: float) -> tuple[float, float]:
        img = next(i for i in self.images if i["name"] == name)
        scale = min(box_w / img["w"], box_h / img["h"])
        w, h = img["w"] * scale, img["h"] * scale
        self.image(name, x + (box_w - w) / 2, y + (box_h - h) / 2, w, h)
        return w, h

    def qr(self, text: str, x: float, y: float, size: float) -> None:
        import qrcode
        q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(text)
        q.make(fit=True)
        m = q.get_matrix()
        n = len(m)
        cell = size / n
        ops = ["0 0 0 rg"]
        for r, row in enumerate(m):
            for col, on in enumerate(row):
                if on:
                    ops.append(f"{x + col * cell:.2f} {y + size - (r + 1) * cell:.2f} {cell + 0.05:.2f} {cell + 0.05:.2f} re")
        ops.append("f")
        self._op("\n".join(ops))

    # tables --------------------------------------------------------
    def table(self, title: str, headers: list[str], rows: list[list], widths: list[float],
              size=A4_LANDSCAPE, font_size: float = 8.5, subtitle: str | None = None) -> None:
        margin = 36
        scale = (size[0] - 2 * margin) / sum(widths)
        cols = [w * scale for w in widths]
        row_h = font_size * 1.9

        def header_page():
            self.page(size)
            y = self.h - margin
            self.text(margin, y - 12, title, 14, "F2")
            if subtitle:
                self.text(margin, y - 28, subtitle, 9, "F1", color=(0.4, 0.42, 0.48))
            y -= 44
            self.rect(margin, y - row_h + 4, sum(cols), row_h, fill=(0.93, 0.94, 0.97))
            x = margin
            for h, w in zip(headers, cols):
                self.text(x + 3, y - row_h + 4 + font_size * 0.6, fit(h, font_size, w - 6, "F2"), font_size, "F2")
                x += w
            return y - row_h

        y = header_page()
        for i, r in enumerate(rows):
            if y - row_h < margin:
                self.text(self.w - margin, margin - 14, f"continued", 7, "F3", "right", (0.5, 0.5, 0.5))
                y = header_page()
            if i % 2:
                self.rect(margin, y - row_h + 4, sum(cols), row_h, fill=(0.98, 0.98, 0.99))
            x = margin
            for v, w in zip(r, cols):
                self.text(x + 3, y - row_h + 4 + font_size * 0.6,
                          fit("" if v is None else str(v), font_size, w - 6), font_size)
                x += w
            y -= row_h
        if not rows:
            self.text(margin, y - 14, "No records.", 9, "F3")

    # output --------------------------------------------------------
    def output(self) -> bytes:
        objs: list[bytes] = []

        def add(b: bytes) -> int:
            objs.append(b)
            return len(objs)

        catalog = add(b"")
        pages_id = add(b"")
        font_ids = {k: add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{v[0]} /Encoding /WinAnsiEncoding >>".encode())
                    for k, v in FONTS.items()}
        img_ids = {}
        for img in self.images:
            smask_ref = b""
            if img["smask"]:
                sid = add(f"<< /Type /XObject /Subtype /Image /Width {img['w']} /Height {img['h']} "
                          f"/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode "
                          f"/Length {len(img['smask'])} >>\nstream\n".encode() + img["smask"] + b"\nendstream")
                smask_ref = f" /SMask {sid} 0 R".encode()
            img_ids[img["name"]] = add(
                f"<< /Type /XObject /Subtype /Image /Width {img['w']} /Height {img['h']} "
                f"/ColorSpace /{img['cs']} /BitsPerComponent 8 /Filter /{img['filter']} "
                f"/Length {len(img['data'])}".encode() + smask_ref + b" >>\nstream\n" + img["data"] + b"\nendstream")
        fonts = " ".join(f"/{k} {v} 0 R" for k, v in font_ids.items())
        xobj = " ".join(f"/{k} {v} 0 R" for k, v in img_ids.items())
        resources = f"<< /Font << {fonts} >> /XObject << {xobj} >> >>"
        page_ids = []
        for w, h, ops in self.pages:
            stream = zlib.compress(b"\n".join(ops))
            cid = add(f"<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n".encode() + stream + b"\nendstream")
            page_ids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {w:.2f} {h:.2f}] "
                                f"/Resources {resources} /Contents {cid} 0 R >>".encode()))
        objs[catalog - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
        kids = " ".join(f"{p} 0 R" for p in page_ids)
        objs[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
        info = add(b"<< /Producer (LARE LMS) /Title (" + _esc(self.title) + b") >>")
        out = io.BytesIO()
        out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, o in enumerate(objs, start=1):
            offsets.append(out.tell())
            out.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
        xref = out.tell()
        out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
        for off in offsets:
            out.write(f"{off:010d} 00000 n \n".encode())
        out.write(f"trailer\n<< /Size {len(objs) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\n"
                  f"startxref\n{xref}\n%%EOF".encode())
        return out.getvalue()
