"""Read the first sheet of an .xlsx (stdlib only) or a CSV into rows of strings."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from xml.etree import ElementTree as ET

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read_xlsx(data: bytes) -> list[list[str]]:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ValueError("Not a valid .xlsx file") from e
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall("m:si", _NS):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
    # First sheet in workbook order.
    sheet_path = "xl/worksheets/sheet1.xml"
    try:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        first = wb.find("m:sheets/m:sheet", _NS)
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = first.get(_REL) if first is not None else None
        for r in rels:
            if r.get("Id") == rid:
                target = r.get("Target").lstrip("/")
                sheet_path = target if target.startswith("xl/") else "xl/" + target
    except (KeyError, ET.ParseError):
        pass
    root = ET.fromstring(z.read(sheet_path))
    rows: list[list[str]] = []
    for row in root.iter(f"{{{_NS['m']}}}row"):
        cells: dict[int, str] = {}
        for c in row.findall("m:c", _NS):
            idx = _col_index(c.get("r", "A1"))
            t = c.get("t")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{_NS['m']}}}t"))
            else:
                v = c.find("m:v", _NS)
                val = v.text if v is not None and v.text is not None else ""
                if t == "s" and val != "":
                    val = shared[int(val)]
                elif t in (None, "n") and re.fullmatch(r"-?\d+\.0+", val or ""):
                    val = val.split(".")[0]   # 9876543210.0 -> 9876543210
                elif t in (None, "n") and re.fullmatch(r"-?\d+(\.\d+)?[eE]\+?\d+", val or ""):
                    val = str(int(float(val)))  # phone numbers stored as 9.87E+09
            cells[idx] = val.strip()
        if cells:
            width = max(cells) + 1
            rows.append([cells.get(i, "") for i in range(width)])
    return rows


def read_table(filename: str, data: bytes) -> list[list[str]]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")) or data[:2] == b"PK":
        return read_xlsx(data)
    text = data.decode("utf-8-sig", errors="replace")
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(text)) if any(x.strip() for x in r)]
