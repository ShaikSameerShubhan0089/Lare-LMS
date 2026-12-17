"""NFR-1 check: 300 students check in to one session within 2 minutes, each
request under 1 second. Runs in-process against DATABASE_URL (use Postgres)
with up to 30 concurrent clients. SPREAD_SEC spreads the arrivals (default 60:
twice the NFR's rate); SPREAD_SEC=0 fires all at once as a stress test.

    DATABASE_URL=postgresql+psycopg://... DB_SCHEMA=event python tests/perf_checkin.py
"""
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

os.environ.setdefault("WEM_JOBS", "0")
os.environ.setdefault("DEBUG", "true")

from app import clients  # noqa: E402
from app.factory import build_app  # noqa: E402
from app.models import Enrollment, Student  # noqa: E402

clients.send_email = lambda *a, **k: True
N, WORKERS = int(os.getenv("N", "300")), int(os.getenv("WORKERS", "30"))
SPREAD = float(os.getenv("SPREAD_SEC", "60"))
app = build_app()
db = app.extensions["db"]
SA = {"X-User-Id": "perf-admin", "X-Roles": "super_admin"}
P = "/lms/v1/wem"
c = app.test_client()
now = datetime.now(timezone.utc)
tag = str(int(time.time()))

ev = c.post(P + "/events", headers=SA, json={
    "college_id": f"perf-{tag}", "name": f"Perf {tag}", "start_date": now.date().isoformat(),
    "end_date": now.date().isoformat()}).get_json()["data"]
c.patch(P + f"/events/{ev['id']}", headers=SA, json={"state": "registration_open"})
with db.session() as s:
    for i in range(N):
        st = Student(college_id=f"perf-{tag}", roll_no=f"P{i:04d}", full_name=f"Perf {i}",
                     email=f"p{i}@example.com", phone="9000000000", user_id=f"perf-{tag}-{i}")
        s.add(st)
        s.flush()
        s.add(Enrollment(event_id=ev["id"], student_id=st.id, status="claimed", claimed_at=now,
                         consent_at=now, name_confirmed=True))
se = c.post(P + f"/events/{ev['id']}/sessions", headers=SA, json={"sessions": [{
    "day_no": 1, "code": "PERF", "starts_at": now.isoformat(),
    "ends_at": (now + timedelta(hours=2)).isoformat()}]}).get_json()["data"]
sid = (se if isinstance(se, list) else se.get("sessions", se.get("created")))[0]["id"]
c.post(P + f"/sessions/{sid}/open", headers=SA)


def one(i):
    if SPREAD:   # arrival i happens at i * SPREAD / N seconds
        time.sleep(max(0.0, start + i * SPREAD / N - time.perf_counter()))
    cl = app.test_client()
    tok = cl.get(P + f"/sessions/{sid}/qr", headers=SA).get_json()["data"]["token"] if i % 50 == 0 else None
    if tok:
        globals()["TOKEN"] = tok   # the screen refreshes the QR; scanners use the latest
    tok = tok or TOKEN
    t0 = time.perf_counter()
    r = cl.post(P + f"/sessions/{sid}/checkin", headers={"X-User-Id": f"perf-{tag}-{i}", "X-Roles": "student"},
                json={"token": tok, "device_id": f"d{i}"})
    return time.perf_counter() - t0, r.status_code


TOKEN = c.get(P + f"/sessions/{sid}/qr", headers=SA).get_json()["data"]["token"]
start = time.perf_counter()
with ThreadPoolExecutor(WORKERS) as pool:
    res = list(pool.map(one, range(N)))
wall = time.perf_counter() - start
lat = sorted(x for x, _ in res)
bad = [code for _, code in res if code != 200]
live = c.get(P + f"/sessions/{sid}/live", headers=SA).get_json()["data"]
p95 = lat[int(len(lat) * 0.95) - 1]
print(f"{N} check-ins over {SPREAD:.0f}s, up to {WORKERS} concurrent: wall {wall:.1f}s, median {statistics.median(lat)*1000:.0f} ms, "
      f"p95 {p95*1000:.0f} ms, max {lat[-1]*1000:.0f} ms, errors {len(bad)}, present {live['present']}/{live['total']}")
ok = not bad and lat[-1] < 1.0 and wall <= max(120, SPREAD + 5) and live["present"] == N
print("NFR-1", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
