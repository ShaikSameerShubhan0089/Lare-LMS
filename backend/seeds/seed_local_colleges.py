"""Seed three demo colleges into a LOCAL LARE instance, through its own API.

Everything goes through the running app (gateway on 127.0.0.1:8000), so the
data passes the same checks a real user would: role grants, college scoping,
the WEM approval flow, the studio's college isolation.

What it creates
  * Aravalli College of Engineering   6 departments x 4 years
  * Nallamala Institute of Technology  6 departments x 4 years
  * Krishnaveni Degree College         4 departments x 3 years
  Per college: Principal, Dean, College Admin, TPO; per department an HOD and
  two faculty with teaching assignments and a class in-charge per section;
  a Physical Director; cell chairpersons (NSS, cultural, technical, EDC,
  placement, sports) and an IQAC coordinator in the college staff directory;
  students in every section (learner records with roll numbers and CGPA).
  LARE: a company admin and two trainers.
  Workshops & events: activities created by the Principal, HODs and cell
  chairpersons, some approved, some waiting for the Principal; a roster for
  the CSE workshop with registration open; the letterhead and colours of each
  college; one poster per college.

Logins: every account is written to backend/.run/local_logins.csv (gitignored).

Usage (backend/, app running locally on SQLite):
    .venv\\Scripts\\python seeds\\seed_local_colleges.py
    .venv\\Scripts\\python seeds\\seed_local_colleges.py --per-section 3     # fewer students

Super admin login comes from SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD (as for
init-db) or --admin-email / --admin-password. Refuses any host but localhost.
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import pathlib
import random
import sqlite3
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import date, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAFF_PASSWORD = "Demo@2026"
STUDENT_PASSWORD = "Student@2026"

ENG = [("Computer Science and Engineering", "CSE", "cse_allied"), ("Electronics and Communication Engineering", "ECE", "core"),
       ("Electrical and Electronics Engineering", "EEE", "core"), ("Mechanical Engineering", "MECH", "core"),
       ("Civil Engineering", "CIVIL", "core"), ("Artificial Intelligence and Data Science", "AIDS", "cse_allied")]
DEG = [("BSc Computer Science", "BSCCS", "cse_allied"), ("BCom Computers", "BCOM", "core"),
       ("BBA", "BBA", "core"), ("BSc Mathematics, Physics, Chemistry", "MPC", "core")]
COLLEGES = [
    {"key": "ace", "name": "Aravalli College of Engineering", "code": "ACE", "town": "Madanapalle, Andhra Pradesh",
     "branches": ENG, "years": 4, "primary": "#7a1020", "accent": "#f5b301",
     "tagline": "Autonomous · Affiliated to JNTUA · Approved by AICTE", "accreditation": "NAAC A+ · NBA accredited (CSE, ECE, EEE)"},
    {"key": "nit", "name": "Nallamala Institute of Technology", "code": "NIT", "town": "Kurnool, Andhra Pradesh",
     "branches": ENG, "years": 4, "primary": "#0b3d91", "accent": "#21c7a8",
     "tagline": "Affiliated to JNTUA · Approved by AICTE", "accreditation": "NAAC A · NBA accredited (CSE)"},
    {"key": "kdc", "name": "Krishnaveni Degree College", "code": "KDC", "town": "Vijayawada, Andhra Pradesh",
     "branches": DEG, "years": 3, "primary": "#14532d", "accent": "#facc15",
     "tagline": "Affiliated to Krishna University", "accreditation": "NAAC B++"},
]
FIRST = ["Aarav", "Vivek", "Sai", "Karthik", "Rahul", "Arjun", "Rohit", "Nikhil", "Pranav", "Teja", "Harsha", "Manoj",
         "Ananya", "Divya", "Sneha", "Keerthi", "Lakshmi", "Pooja", "Swathi", "Meghana", "Bhavya", "Harika", "Sravani", "Nandini"]
LAST = ["Reddy", "Naidu", "Rao", "Sharma", "Varma", "Chowdary", "Kumar", "Prasad", "Goud", "Shetty", "Iyer", "Patel"]
STAFF_FIRST = ["Ramesh", "Suresh", "Lakshmi", "Padma", "Venkat", "Srinivas", "Anitha", "Kavitha", "Mohan", "Ravi",
               "Sunitha", "Prakash", "Jyothi", "Madhavi", "Krishna", "Satish", "Uma", "Gopal", "Radha", "Vijay"]


class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.token = None

    def call(self, method: str, path: str, body=None, token=None, ok=(200, 201)):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json",
                                              **({"Authorization": f"Bearer {token or self.token}"} if (token or self.token) else {})})
        for attempt in range(15):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    raw = r.read()
                    return json.loads(raw).get("data") if raw else None
            except urllib.error.HTTPError as e:
                txt = e.read().decode("utf-8", "replace")
                if e.code == 429 and attempt < 14:  # gateway allows ~240 requests a minute
                    if attempt == 0:
                        print("  (rate limited, waiting)", flush=True)
                    time.sleep(6)
                    continue
                if e.code in ok:
                    return json.loads(txt).get("data")
                raise SystemExit(f"\n{method} {path} -> HTTP {e.code}: {txt[:400]}") from None

    def login(self, email: str, password: str) -> str:
        r = self.call("POST", "/auth/v1/login", {"email": email, "password": password, "product": "learn"}, token="")
        tok = (r or {}).get("access_token") or (r or {}).get("tokens", {}).get("access_token")
        if not tok:
            raise SystemExit(f"Login for {email} returned no token: {str(r)[:200]}")
        return tok


def emblem(primary: str, accent: str, n: int = 96) -> str:
    """A simple round emblem PNG in the college colours (stands in for a logo)."""
    p = tuple(int(primary[i:i + 2], 16) for i in (1, 3, 5))
    a = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
    rows = []
    c = (n - 1) / 2
    for y in range(n):
        row = bytearray(b"\x00")
        for x in range(n):
            d = ((x - c) ** 2 + (y - c) ** 2) ** 0.5
            if d > n * 0.48:
                px = (255, 255, 255, 0)
            elif d > n * 0.42:
                px = (*a, 255)
            elif d > n * 0.36:
                px = (*p, 255)
            elif abs(x - c) < n * 0.07 or (abs(y - c * 0.95) < n * 0.06 and abs(x - c) < n * 0.26):
                px = (*a, 255)
            else:
                px = (*p, 255)
            row += bytes(px)
        rows.append(bytes(row))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)  # noqa: E731
    png = (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
           + ch(b"IDAT", zlib.compress(b"".join(rows))) + ch(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


def _tokens(path):
    if not path.exists():
        return None
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute("select count(*) from refresh_tokens").fetchone()[0]
    except sqlite3.Error:
        return None
    finally:
        con.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--per-section", type=int, default=5, help="students per class section (default 5)")
    ap.add_argument("--admin-email", default=os.getenv("SEED_ADMIN_EMAIL") or "admin@lareitcloudsolutions.com")
    ap.add_argument("--admin-password", default=os.getenv("SEED_ADMIN_PASSWORD") or "ChangeMe#123")
    a = ap.parse_args()
    host = urllib.parse.urlparse(a.base).hostname
    if host not in ("127.0.0.1", "localhost"):
        raise SystemExit("This seeds demo data and runs only against a local app (127.0.0.1 / localhost).")
    random.seed(2026)
    api = Api(a.base)
    # The app may be pointed at a shared Postgres (backend/.env). Prove it writes to the
    # local SQLite files before seeding anything: a login must add a refresh token there.
    auth_db = ROOT / ".data" / "auth.sqlite3"
    before = _tokens(auth_db)
    api.token = api.login(a.admin_email, a.admin_password)
    if before is None or (_tokens(auth_db) or 0) <= before:
        raise SystemExit("The running app is not using the local SQLite database (backend/.data). Start it with\n"
                         "  .\\run-all.ps1 -DatabaseUrl \"sqlite:///local\"\nNothing was seeded.")
    existing = {c["name"] for c in (api.call("GET", "/lms/v1/colleges?limit=200") or [])}
    if any(c["name"] in existing for c in COLLEGES):
        raise SystemExit("The demo colleges already exist in this database. Start from a fresh local database to seed again.")

    logins: list[list[str]] = []
    used_emails: set[str] = set()
    staff_names = iter(random.sample([f"{f} {l}" for f in STAFF_FIRST for l in LAST], 200))

    def user(email, name, role, college=None, branch=None, cohort=None, password=STAFF_PASSWORD, label="", college_name=""):
        assert email not in used_emails, email
        used_emails.add(email)
        u = api.call("POST", "/auth/v1/admin/users", {"email": email, "full_name": name, "password": password, "product": "learn",
                                                       "role": role, "college_id": college, "branch_id": branch, "cohort_id": cohort})
        if password == STAFF_PASSWORD or role != "student":
            logins.append([college_name or "LARE", label or role, name, email, password])
        return u["id"]

    print("LARE staff")
    user("ops@lare.dev", "LARE Operations", "company_admin", label="LARE company admin")
    trainers = [user("trainer1@lare.dev", "Kiran Trainer", "trainer", label="LARE trainer"),
                user("trainer2@lare.dev", "Deepa Trainer", "trainer", label="LARE trainer")]
    today = date.today()
    summary = []

    for ci, col in enumerate(COLLEGES):
        k, cname = col["key"], col["name"]
        dom = f"{k}.lare.dev"
        print(f"\n{cname}")
        cid = api.call("POST", "/lms/v1/colleges", {"name": cname, "address": col["town"]})["id"]
        years = {y: api.call("POST", f"/lms/v1/colleges/{cid}/calendar",
                             {"year_no": y, "start": f"{today.year}-06-15", "end": f"{today.year + 1}-04-30",
                              "semesters": [{"type": "odd"}, {"type": "even"}]})["id"] for y in range(1, col["years"] + 1)}
        # management
        mg = {}
        for role, label in (("principal", "Principal"), ("dean", "Dean"), ("college_admin", "College Admin"), ("tpo", "TPO")):
            nm = f"Dr. {next(staff_names)}" if role in ("principal", "dean") else next(staff_names)
            mg[role] = (user(f"{role.replace('_', '')}@{dom}", nm, role, cid, label=label, college_name=cname), f"{role.replace('_', '')}@{dom}", nm)
        for t in trainers[:2 if ci < 2 else 1]:
            api.call("POST", "/auth/v1/roles/assign", {"user_id": t, "role": "trainer", "college_id": cid})
        depts = {}
        staff_rows = []
        n_students = 0
        for bname, code, cat in col["branches"]:
            bid = api.call("POST", f"/lms/v1/colleges/{cid}/branches", {"name": bname, "code": code, "category": cat})["id"]
            lc = code.lower()
            hod_name = f"Dr. {next(staff_names)}"
            hod = user(f"hod.{lc}@{dom}", hod_name, "hod", cid, bid, label=f"HOD {code}", college_name=cname)
            f1n, f2n = next(staff_names), next(staff_names)
            f1 = user(f"{lc}.faculty1@{dom}", f1n, "faculty", cid, bid, label=f"Faculty {code}", college_name=cname)
            f2 = user(f"{lc}.faculty2@{dom}", f2n, "faculty", cid, bid, label=f"Faculty {code}", college_name=cname)
            depts[code] = {"bid": bid, "hod": (hod, f"hod.{lc}@{dom}"), "f1": (f1, f"{lc}.faculty1@{dom}", f1n), "f2": (f2, f"{lc}.faculty2@{dom}", f2n), "cohorts": {}}
            staff_rows += [[hod_name, f"hod.{lc}@{dom}", code, "Professor and Head", "yes", "", ""],
                           [f1n, f"{lc}.faculty1@{dom}", code, "Associate Professor", "", "", ""],
                           [f2n, f"{lc}.faculty2@{dom}", code, "Assistant Professor", "", "", ""]]
            for y in range(1, col["years"] + 1):
                kh = api.call("POST", f"/lms/v1/colleges/{cid}/cohorts",
                              {"branch_id": bid, "academic_year_id": years[y], "section": "A", "year_no": y, "size": a.per_section})["id"]
                depts[code]["cohorts"][y] = kh
                teacher = f1 if y <= (col["years"] + 1) // 2 else f2
                for fid in {f1, f2}:
                    api.call("POST", "/auth/v1/teaching", {"user_id": fid, "cohort_id": kh, "kind": "teaches",
                                                           "college_id": cid, "branch_id": bid,
                                                           "subject": f"{code} core subject, year {y}"})
                api.call("POST", "/auth/v1/teaching", {"user_id": teacher, "cohort_id": kh, "kind": "incharge",
                                                       "college_id": cid, "branch_id": bid})
                admit = (today.year - y + 1) % 100
                for n in range(1, a.per_section + 1):
                    nm = f"{random.choice(FIRST)} {random.choice(LAST)}"
                    roll = f"{admit:02d}{col['code']}{code}{n:03d}"
                    em = f"{roll.lower()}@{dom}"
                    uid = user(em, nm, "student", cid, bid, kh, password=STUDENT_PASSWORD)
                    api.call("POST", "/lms/v1/learners", {"user_id": uid, "college_id": cid, "cohort_id": kh, "branch_id": bid,
                                                          "roll_no": roll, "full_name": nm, "email": em, "year_no": y,
                                                          "cgpa": round(random.uniform(6.2, 9.6), 2)})
                    if n == 1:
                        logins.append([cname, f"Student {code} year {y}", nm, em, STUDENT_PASSWORD])
                    n_students += 1
            print(f"  {code}: HOD, 2 faculty, {col['years']} sections, {col['years'] * a.per_section} students")
        codes = [b[1] for b in col["branches"]]
        # physical director + cell chairpersons + IQAC (college staff directory)
        pd_name = next(staff_names)
        pd = user(f"physicaldirector@{dom}", pd_name, "faculty", cid, label="Physical Director (sports cell)", college_name=cname)
        cells = {codes[1]: ("f1", "nss", "NSS programme officer"), codes[min(4, len(codes) - 1)]: ("f1", "cultural", "Cultural cell chairperson"),
                 codes[0]: ("f2", "technical;placement", "Technical club + placement cell chairperson"),
                 codes[min(3, len(codes) - 1)]: ("f2", "edc", "EDC chairperson")}
        iqac_code = codes[2]
        for row in staff_rows:
            code = row[2]
            fac = "f1" if row[1].endswith("faculty1@" + dom) else "f2" if row[1].endswith("faculty2@" + dom) else None
            if code in cells and cells[code][0] == fac:
                row[5] = cells[code][1]
                for lg in logins:
                    if lg[3] == row[1]:
                        lg[1] += f" · {cells[code][2]}"
            if code == iqac_code and fac == "f1":
                row[6] = "yes"
                for lg in logins:
                    if lg[3] == row[1]:
                        lg[1] += " · IQAC coordinator"
        staff_rows.append([pd_name, f"physicaldirector@{dom}", "", "Physical Director", "", "sports", ""])
        csv_text = "full_name,college_email,department,designation,is_hod,cells,is_iqac\n" + "\n".join(
            ",".join(f'"{v}"' for v in r) for r in staff_rows)
        r = api.call("POST", f"/lms/v1/wem/colleges/{cid}/staff", {"csv_text": csv_text, "college_name": cname})
        if r.get("errors"):
            print("  staff directory rows skipped:", r["errors"][:3])
        # letterhead, colours, logo
        api.call("PUT", f"/lms/v1/wem/studio/colleges/{cid}/brand", {
            "college_name": cname, "tagline": col["tagline"], "accreditation": col["accreditation"],
            "address": col["town"], "contact": f"+91 90000 0{ci}{ci}{ci}{ci} · office@{dom} · www.{dom}",
            "primary_color": col["primary"], "accent_color": col["accent"], "logo": emblem(col["primary"], col["accent"])})
        # activities, created by the people who really create them
        P = api.login(mg["principal"][1], STAFF_PASSWORD)
        d = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
        ev = lambda tok, body: api.call("POST", "/lms/v1/wem/events", {"college_id": cid, "college_name": cname, **body}, token=tok)  # noqa: E731
        c0, c1 = codes[0], codes[1]
        ws = ev(P, {"name": f"AI and Machine Learning Workshop ({c0})", "type": "workshop", "branches": [c0],
                    "start_date": d(7), "end_date": d(9), "venue": f"Seminar Hall, {c0} Block"})
        top = depts[c0]["cohorts"][min(3, col["years"])]
        roster = ["roll_no,full_name,email,phone,branch,year"]
        y3 = min(3, col["years"])
        admit = (today.year - y3 + 1) % 100
        for n in range(1, a.per_section + 1):
            roll = f"{admit:02d}{col['code']}{c0}{n:03d}"
            roster.append(f"{roll},Student {roll},{roll.lower()}@{dom},9{random.randint(100000000, 999999999)},{c0},{y3}")
        api.call("POST", f"/lms/v1/wem/events/{ws['id']}/roster/commit", {"csv_text": "\n".join(roster)}, token=P)
        api.call("PATCH", f"/lms/v1/wem/events/{ws['id']}", {"state": "registration_open"}, token=P, ok=(200, 201, 409))
        acts = [f"{ws['name']} (approved, registration open, roster of {a.per_section})"]
        H0 = api.login(depts[c0]["hod"][1], STAFF_PASSWORD)
        ev(H0, {"name": f"Full Stack Web Development Bootcamp ({c0})", "type": "bootcamp", "branches": [c0],
                "start_date": d(21), "end_date": d(25), "venue": f"{c0} Lab 2"})
        acts.append("Full Stack Bootcamp by HOD - waiting for the Principal")
        H1 = api.login(depts[c1]["hod"][1], STAFF_PASSWORD)
        sem = ev(H1, {"name": f"IoT and Embedded Systems Seminar ({c1})" if col["branches"] is ENG else f"Industry Connect Seminar ({c1})",
                      "type": "seminar", "branches": [c1], "start_date": d(12), "end_date": d(12), "venue": "Auditorium"})
        api.call("POST", f"/lms/v1/wem/events/{sem['id']}/approval", {"decision": "approve", "note": "Approved. Book the auditorium."}, token=P)
        acts.append(f"{sem['name']} by HOD - approved by the Principal")
        NSS = api.login(depts[c1]["f1"][1], STAFF_PASSWORD)
        ev(NSS, {"name": "NSS Special Camp - Village Adoption", "type": "nss", "branches": [],
                 "start_date": d(30), "end_date": d(36), "venue": "Adopted village"})
        acts.append("NSS Special Camp by the NSS officer - waiting for the Principal")
        PD = api.login(f"physicaldirector@{dom}", STAFF_PASSWORD)
        sp = ev(PD, {"name": f"Annual Sports Meet {today.year + 1}", "type": "sports", "branches": [],
                     "start_date": d(40), "end_date": d(42), "venue": "College Grounds"})
        api.call("POST", f"/lms/v1/wem/events/{sp['id']}/approval", {"decision": "approve"}, token=P)
        acts.append("Annual Sports Meet by the Physical Director - approved")
        if col["branches"] is ENG:
            ev(P, {"name": "Industrial Visit to a Thermal Power Station", "type": "industrial_visit", "branches": ["MECH", "EEE"],
                   "start_date": d(15), "end_date": d(15), "venue": "Power station (to be confirmed)"})
            acts.append("Industrial Visit by the Principal (MECH, EEE)")
        else:
            ev(P, {"name": "Career Guidance Seminar", "type": "career_guidance", "branches": [],
                   "start_date": d(10), "end_date": d(10), "venue": "Main Hall"})
            acts.append("Career Guidance Seminar by the Principal")
        # one poster from a layout
        lay = api.call("POST", f"/lms/v1/wem/studio/colleges/{cid}/design",
                       {"style": ["classic", "bold", "split"][ci], "size": "a4", "event_id": ws["id"]}, token=P)
        api.call("POST", f"/lms/v1/wem/studio/colleges/{cid}/posters",
                 {"title": lay["title"], "size": "a4", "doc": lay["doc"], "event_id": ws["id"], "source": "template"}, token=P)
        summary.append((cname, len(codes), n_students, acts, ws.get("invite_code")))
        _ = top

    out = ROOT / ".run"
    out.mkdir(exist_ok=True)
    path = out / "local_logins.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["college", "role", "name", "email", "password"])
        w.writerows(logins)
    print("\n" + "=" * 72)
    for cname, nd, ns, acts, code in summary:
        print(f"{cname}: {nd} departments, {ns} students. Workshop invite code {code}")
        for x in acts:
            print(f"   - {x}")
    print(f"\nStaff password: {STAFF_PASSWORD}   Student password: {STUDENT_PASSWORD}")
    print(f"All logins ({len(logins)} rows, one sample student per section): {path}")


if __name__ == "__main__":
    main()
