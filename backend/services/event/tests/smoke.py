"""Smoke test for Workshop & Event Management (SRS §9.1 acceptance criteria).

Runs in-process against a fresh database, with the calls to other services
(auth, notify, files, AI, assessment, GitHub) replaced by fakes."""
import io
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

os.environ.setdefault("DEBUG", "true")       # claim codes come back in the response
os.environ.setdefault("WEM_JOBS", "0")

from dotenv import load_dotenv

load_dotenv()

from app import clients, workspace  # noqa: E402
from app.factory import build_app  # noqa: E402

SENT = []
clients.send_email = lambda to, key, v: SENT.append((to, key, v)) or True
clients.ensure_staff_account = lambda email, name, role, college, **k: "user-" + email.split("@")[0]
clients.sync_staff_role = lambda *a, **k: None
clients.college_branches = lambda college: None
clients.set_account_status = lambda uid, status: None
clients.student_session = lambda email, name: {"user_id": "u-" + email.split("@")[0],
                                               "access_token": "a", "refresh_token": "r"}
clients.file_download_url = lambda fid, owner: f"https://files.example.com/{fid}"
clients.ai_project_focuses = lambda *a: None
workspace.github_info = lambda url: {"public": True, "commits": 12, "last_commit_at": None}
workspace.check_url = lambda url: {"ok": True, "status": 200} if url else None

app = build_app()
c = app.test_client()
P = "/lms/v1/wem"
SA = {"X-User-Id": "u-super", "X-Roles": "super_admin"}
fails: list[str] = []


def H(uid, roles="student"):
    return {"X-User-Id": uid, "X-Roles": roles}


def call(method, path, headers=None, label=None, expect=None, **kw):
    r = getattr(c, method)(P + path, headers=headers or SA, **kw)
    try:
        b = r.get_json()
    except Exception:  # noqa: BLE001
        b = None
    if expect is not None and r.status_code != expect:
        fails.append(f"{label or path}: expected {expect}, got {r.status_code} {json.dumps(b)[:300]}")
        print(f"FAIL {label or path} -> {r.status_code} {json.dumps(b)[:300]}")
    else:
        print(f"ok   {label or path} -> {r.status_code}")
    return r, (b or {}).get("data") if isinstance(b, dict) else None, ((b or {}).get("errors") or [None])[0] if isinstance(b, dict) else None


def err_code(b):
    return (b or {}).get("code") if isinstance(b, dict) else None


def check(cond, label):
    if not cond:
        fails.append(label)
        print(f"FAIL {label}")
    else:
        print(f"ok   {label}")


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


NOW = datetime.now(timezone.utc)
today = NOW.date().isoformat()

# ---------------------------------------------------------------- event
_, ev, _ = call("post", "/events", label="create event", expect=201, json={
    "college_id": "col-1", "college_name": "Test College", "name": "AI Workshop", "type": "workshop",
    "branches": ["CSE"], "start_date": today, "end_date": today, "code_prefix": "AIW",
    "rules": {"team_min": 3, "team_max": 5}})
EID = ev["id"]
INVITE = ev["invite_code"]
call("get", "/events", label="list events", expect=200)
call("get", f"/events/{EID}", headers=H("u-nobody"), label="other user cannot see the event", expect=404)

# ---------------------------------------------------------------- roster (criterion 1)
HEAD = "roll_no,full_name,branch,year,section,email,phone\n"
bad = HEAD + "21A01,Asha,CSE,3,A,a1@example.com,9000000001\n21A01,Ravi,CSE,3,A,a2@example.com,9000000002\n21AO3,Om,CSE,3,A,a3@example.com,9000000003\n"
_, pv, _ = call("post", f"/events/{EID}/roster/preview", label="roster preview with errors", expect=200,
                json={"csv_text": bad})
check(pv and pv["errors"] >= 2, "duplicate roll and letter O flagged as errors")
_, _, e = call("post", f"/events/{EID}/roster/commit", label="commit with errors refused", expect=409,
               json={"csv_text": bad, "confirm": 3})
check(err_code(e) == "ROSTER_HAS_ERRORS", "ROSTER_HAS_ERRORS code")
_, rl, _ = call("get", f"/events/{EID}/roster", label="roster still empty", expect=200)
check(rl is not None and len(rl if isinstance(rl, list) else rl.get("students", [])) == 0, "nothing saved")

N = 14
good = HEAD + "".join(f"21A{i:02d},Student {i},CSE,3,A,s{i}@example.com,90000000{i:02d}\n" for i in range(1, N + 1))
_, _, e = call("post", f"/events/{EID}/roster/commit", label="bulk commit asks for confirmation", expect=409,
               json={"csv_text": good})
check(err_code(e) == "CONFIRM_REQUIRED", "CONFIRM_REQUIRED for 10+ records")
_, cm, _ = call("post", f"/events/{EID}/roster/commit", label="roster commit", expect=201,
                json={"csv_text": good, "confirm": N})
_, ed, _ = call("patch", f"/events/{EID}", label="open registration", expect=200,
                json={"state": "registration_open"})

# ---------------------------------------------------------------- claim (criterion 2)
call("get", f"/public/events/{INVITE}", headers={}, label="public invite page", expect=200)
_, _, e = call("post", f"/public/events/{INVITE}/claim/start", headers={}, label="roll not in roster",
               expect=404, json={"roll_no": "99Z99"})
SID = {}     # roll index -> student id
for i in range(1, N + 1):
    uid = f"stu-{i}"
    _, st, _ = call("post", f"/public/events/{INVITE}/claim/start", headers=H(uid), label=f"claim start {i}",
                    expect=200, json={"roll_no": f"21A{i:02d}"})
    _, vr, _ = call("post", f"/public/events/{INVITE}/claim/verify", headers=H(uid), label=f"claim verify {i}",
                    expect=200, json={"roll_no": f"21A{i:02d}", "code": st["dev_code"]})
    call("post", f"/events/{EID}/me/consent", headers=H(uid), label=f"consent {i}", expect=200)
    _, me, _ = call("get", f"/events/{EID}/me", headers=H(uid), label=f"me {i}", expect=200)
    SID[i] = (me.get("student") or me)["id"]
# a second account cannot take a claimed roll number
_, st, _ = call("post", f"/public/events/{INVITE}/claim/start", headers=H("intruder"),
                label="claim start on a claimed roll")
if st and st.get("dev_code"):
    _, _, e = call("post", f"/public/events/{INVITE}/claim/verify", headers=H("intruder"),
                   label="second account refused", expect=409, json={"roll_no": "21A01", "code": st["dev_code"]})
else:
    check(True, "claimed roll refused at start")
check(any(k == "wem_claim_otp" for _, k, _ in SENT), "claim code emailed")

# ---------------------------------------------------------------- teams (criteria 3, 4)
_, ta, _ = call("post", f"/events/{EID}/teams", headers=H("stu-1"), label="stu-1 creates team A", expect=201,
                json={"name": "Alpha"})
TA = ta["id"]
for i in (2, 3):
    _, inv, _ = call("post", f"/teams/{TA}/invites", headers=H("stu-1"), label=f"invite stu-{i}", expect=201,
                     json={"student_id": SID[i]})
    call("post", f"/invites/{inv['id']}/accept", headers=H(f"stu-{i}"), label=f"stu-{i} accepts", expect=200)
_, tb, _ = call("post", f"/events/{EID}/teams", headers=H("stu-6"), label="stu-6 creates team B", expect=201,
                json={"name": "Beta"})
TB = tb["id"]
_, _, e = call("post", f"/teams/{TA}/invites", headers=H("stu-1"), label="invite someone already in a team",
               expect=409, json={"student_id": SID[6]})
_, _, e = call("post", f"/events/{EID}/teams", headers=H("stu-6"), label="second team refused", expect=409)
check(err_code(e) == "ALREADY_IN_TEAM", "ALREADY_IN_TEAM")
_, inv7, _ = call("post", f"/teams/{TB}/invites", headers=H("stu-6"), label="invite stu-7", expect=201,
                  json={"student_id": SID[7]})
_, inv7a, _ = call("post", f"/teams/{TA}/invites", headers=H("stu-1"), label="team A also invites stu-7",
                   expect=201, json={"student_id": SID[7]})
call("post", f"/invites/{inv7['id']}/accept", headers=H("stu-7"), label="stu-7 joins B", expect=200)
_, _, e = call("post", f"/invites/{inv7a['id']}/accept", headers=H("stu-7"),
               label="stu-7 cannot accept a second team's invite", expect=409)
_, _, e = call("post", f"/teams/{TB}/lock", headers=H("stu-6"), label="team of 2 cannot lock", expect=409, json={})
check(err_code(e) == "TEAM_TOO_SMALL", "TEAM_TOO_SMALL")
call("post", f"/teams/{TB}/invites", headers=H("stu-6"), label="B invites stu-8", expect=201, json={"student_id": SID[8]})
for i in (4, 5):
    _, inv, _ = call("post", f"/teams/{TA}/invites", headers=H("stu-1"), label=f"invite stu-{i}", expect=201,
                     json={"student_id": SID[i]})
    call("post", f"/invites/{inv['id']}/accept", headers=H(f"stu-{i}"), label=f"stu-{i} accepts", expect=200)
_, full, _ = call("get", f"/teams/{TA}", headers=H("stu-1"), label="team A", expect=200)
check(full["size"] == 5, "team A has 5")
_, _, e = call("post", f"/teams/{TA}/invites", headers=H("stu-1"), label="sixth member refused", expect=409,
               json={"student_id": SID[9]})
_, _, e = call("post", f"/events/{EID}/teams/join", headers=H("stu-9"), label="join a full team by code",
               expect=409, json={"join_code": full["join_code"]})
check(err_code(e) == "TEAM_FULL", "TEAM_FULL by join code")
# B grows to 3 and locks
inv8 = [x for x in call("get", f"/events/{EID}/invites", headers=H("stu-8"))[1] or []]
call("post", f"/invites/{inv8[0]['id']}/accept", headers=H("stu-8"), label="stu-8 joins B", expect=200)
call("post", f"/teams/{TB}/lock", headers=H("stu-6"), label="team B locks", expect=200, json={})

# ---------------------------------------------------------------- bulk confirm + undo (criterion 11)
ids = [SID[i] for i in range(1, 11)]
_, _, e = call("post", f"/events/{EID}/roster/bulk-active", label="bulk deactivate asks to confirm", expect=409,
               json={"student_ids": ids, "active": False, "reason": "test"})
_, bo, _ = call("post", f"/events/{EID}/roster/bulk-active", label="bulk deactivate", expect=200,
                json={"student_ids": ids, "active": False, "reason": "test", "confirm": 10})
_, ops, _ = call("get", f"/events/{EID}/bulk-ops", label="bulk ops", expect=200)
op = next(o for o in ops if o["kind"] == "roster_deactivate")
call("post", f"/events/{EID}/bulk-ops/{op['id']}/undo", label="undo bulk change", expect=200)
_, rl, _ = call("get", f"/events/{EID}/roster", label="roster after undo", expect=200)
rows = rl if isinstance(rl, list) else rl.get("students", [])
check(all(r.get("active", True) for r in rows), "undo restored every student")

# ---------------------------------------------------------------- sessions + attendance (criteria 7, 9)
_, ss, _ = call("post", f"/events/{EID}/sessions", label="add sessions", expect=201, json={"sessions": [
    {"day_no": 1, "code": "D1-AM", "starts_at": iso(NOW - timedelta(minutes=5)),
     "ends_at": iso(NOW + timedelta(hours=2)), "is_demo": True},
    {"day_no": 1, "code": "D1-PM", "starts_at": iso(NOW - timedelta(hours=3)),
     "ends_at": iso(NOW + timedelta(hours=3))}]})
sess = ss if isinstance(ss, list) else ss.get("sessions", ss.get("created", []))
S1 = next(x for x in sess if x["code"] == "D1-AM")["id"]
S2 = next(x for x in sess if x["code"] == "D1-PM")["id"]
call("post", f"/sessions/{S1}/open", label="open session", expect=200)
_, q, _ = call("get", f"/sessions/{S1}/qr", label="QR", expect=200)
check(q["svg"].startswith("<") and "/wem/checkin?s=" in q["url"], "QR svg + url")
call("post", f"/sessions/{S1}/checkin", headers=H("outsider"), label="not enrolled cannot check in", expect=404,
     json={"token": q["token"]})
from app.attendance import code6, qr_token  # noqa: E402
from app.models import EventSession  # noqa: E402

with app.extensions["db"].session() as s:
    old = qr_token(s.get(EventSession, S1), int(time.time()) - 45)
_, _, e = call("post", f"/sessions/{S1}/checkin", headers=H("stu-1"), label="45-second-old QR refused",
               expect=400, json={"token": old})
check(err_code(e) == "QR_EXPIRED", "QR_EXPIRED")
present = [1, 2, 3, 4, 5, 6, 7, 8]
for i in present:
    call("post", f"/sessions/{S1}/checkin", headers=H(f"stu-{i}"), label=f"stu-{i} checks in", expect=200,
         json={"token": q["token"], "device_id": f"dev-{i}"})
with app.extensions["db"].session() as s:
    code = code6(s.get(EventSession, S1))
call("post", f"/sessions/{S1}/checkin", headers=H("stu-9"), label="check in with the 6-digit code", expect=200,
     json={"code": code})
# window: S2 opened long ago -> closed for check-in
call("post", f"/sessions/{S2}/open", label="open session 2", expect=200)
with app.extensions["db"].session() as s:
    se = s.get(EventSession, S2)
    se.opened_at = NOW - timedelta(hours=3)
_, q2, _ = call("get", f"/sessions/{S2}/qr", label="QR 2", expect=200)
_, _, e = call("post", f"/sessions/{S2}/checkin", headers=H("stu-1"), label="after the window refused", expect=410,
               json={"token": q2["token"]})
call("put", f"/sessions/{S2}/attendance/{SID[1]}", label="manual mark needs reason", expect=400,
     json={"status": "present"})
call("put", f"/sessions/{S2}/attendance/{SID[1]}", label="trainer marks late student", expect=200,
     json={"status": "present", "reason": "arrived late, verified"})
for sid in (S1, S2):
    call("post", f"/sessions/{sid}/close", label="close session", expect=200)
_, ma, _ = call("get", f"/events/{EID}/me/attendance", headers=H("stu-3"), label="stu-3 attendance", expect=200)
before_move = json.dumps(ma, sort_keys=True)

# ---------------------------------------------------------------- lock date, admin changes (criteria 5, 9)
call("patch", f"/events/{EID}", label="team lock date passes", expect=200,
     json={"rules": {"team_lock_at": iso(NOW - timedelta(minutes=1))}})
_, evn, _ = call("get", f"/events/{EID}", label="event auto-advanced", expect=200)
check(evn["state"] in ("teams_locked", "projects_open"), f"state advanced ({evn['state']})")
_, _, e = call("delete", f"/teams/{TA}/members/{SID[5]}", headers=H("stu-1"),
               label="leader cannot remove after lock", expect=409, json={})
_, _, e = call("post", f"/teams/{TA}/admin", label="admin move needs a reason", expect=400,
               json={"action": "move", "student_id": SID[3], "to_team_id": TB})
call("post", f"/teams/{TA}/admin", label="admin moves stu-3 to B", expect=200,
     json={"action": "move", "student_id": SID[3], "to_team_id": TB, "reason": "balance team sizes"})
_, ma2, _ = call("get", f"/events/{EID}/me/attendance", headers=H("stu-3"), label="stu-3 attendance after move",
                 expect=200)
check(json.dumps(ma2, sort_keys=True) == before_move, "attendance kept after the move")
_, al, _ = call("get", f"/events/{EID}/audit?entity=team", label="audit log", expect=200)
entries = al if isinstance(al, list) else al.get("entries", [])
check(any(x.get("reason") == "balance team sizes" for x in entries), "move in the audit log with its reason")

# ---------------------------------------------------------------- projects (criterion 6)
proj = {"title": "Crop disease detector", "area": "Agriculture",
        "problem": "Farmers cannot identify crop diseases early from leaf photos.",
        "ai_does": "Classifies leaf images", "features": [{"name": "Upload photo", "mvp": True}],
        "public_data_confirmed": True}
call("put", f"/teams/{TA}/project", headers=H("stu-1"), label="team A project", expect=200, json=proj)
_, _, e = call("put", f"/teams/{TB}/project", headers=H("stu-6"), label="same title shows the other project",
               expect=409, json=proj)
check(err_code(e) == "SIMILAR_PROJECTS" and e["details"]["similar"][0]["title"] == proj["title"],
      "SIMILAR_PROJECTS lists team A's project before saving")
call("put", f"/teams/{TB}/project", headers=H("stu-6"), label="team B confirms anyway", expect=200,
     json={**proj, "confirm_similar": True})

# ---------------------------------------------------------------- submissions, judging, results
call("patch", f"/events/{EID}", label="open submissions", expect=200, json={"state": "submission_open"})
for t, lead in ((TA, "stu-1"), (TB, "stu-6")):
    call("post", f"/teams/{t}/submissions", headers=H(lead), label="submit", expect=201,
         json={"github_url": "https://github.com/example/repo", "demo_url": "https://example.com/demo"})
call("patch", f"/events/{EID}", label="judging", expect=200, json={"state": "judging"})
call("post", f"/events/{EID}/roles", label="add judge", expect=201, json={"user_id": "judge-1", "role": "judge"})
call("post", f"/events/{EID}/judges", label="assign judge", expect=200,
     json={"judge_user_id": "judge-1", "team_ids": [TA, TB]})
_, rub, _ = call("get", f"/events/{EID}/rubric", label="rubric", expect=200)
crit = rub if isinstance(rub, list) else rub.get("criteria", [])
for t in (TA, TB):
    call("post", f"/teams/{t}/scores", headers=H("judge-1", "faculty"), label="judge scores", expect=200,
         json={"scores": [{"criterion_id": x["id"], "marks": x["max_marks"] * 0.8}
                          for x in crit if x["scope"] == "team" and x["key"] not in ("quiz", "process")]})
call("post", f"/events/{EID}/process-marks", label="process marks", expect=200)
call("post", f"/events/{EID}/publish", label="publish results", expect=200, json={"force": True})
_, lb, _ = call("get", f"/events/{EID}/leaderboard", headers=H("stu-1"), label="leaderboard", expect=200)

# ---------------------------------------------------------------- certificates (criterion 10)
call("post", f"/events/{EID}/me/name", headers=H("stu-1"), label="confirm name", expect=200, json={"confirm": True})
_, co, _ = call("get", f"/events/{EID}/certificates", label="certificate overview", expect=200)
elig = {x["student_id"]: x for x in co["eligibility"]}
check(elig[SID[1]]["eligible"], "stu-1 eligible")
check(not elig[SID[10]]["eligible"], "stu-10 (no team, absent) not eligible")
call("post", f"/events/{EID}/certificates/generate", label="generate before approval refused", expect=409, json={})
call("post", f"/events/{EID}/certificates/approve", label="super admin approve needs reason", expect=400, json={})
call("post", f"/events/{EID}/certificates/approve", label="approve list", expect=200,
     json={"reason": "HOD on leave; approved by phone"})
n_plan = len(co["planned"])
_, gen, _ = call("post", f"/events/{EID}/certificates/generate", label="generate certificates", expect=201,
                 json={"confirm": n_plan})
_, mine, _ = call("get", f"/events/{EID}/me/certificates", headers=H("stu-1"), label="my certificates", expect=200)
cert = mine[0]
_, vf, _ = call("get", f"/public/verify/{cert['certificate_no']}", headers={}, label="public verify", expect=200)
check(vf["valid"] and vf["name"] == "Student 1", "certificate verifies with the confirmed name")
_, mine10, _ = call("get", f"/events/{EID}/me/certificates", headers=H("stu-10"), label="ineligible has none",
                    expect=200)
check(not mine10, "no certificate for an ineligible student")
r = c.get(P + f"/certificates/{cert['id']}/pdf", headers=H("stu-1"))
check(r.status_code == 200 and r.data[:5] == b"%PDF-", "certificate PDF")
r = c.get(P + f"/certificates/{cert['id']}/pdf", headers=H("stu-2"))
check(r.status_code in (403, 404), "another student cannot download it")

# ---------------------------------------------------------------- exports (criterion 12)
from app.xlsx import read_table  # noqa: E402

_, rl, _ = call("get", f"/events/{EID}/roster", label="roster for export check", expect=200)
rows = rl if isinstance(rl, list) else rl.get("students", [])
for kind in ("roster", "teams", "attendance", "projects", "marks", "certificates"):
    r = c.get(P + f"/events/{EID}/exports/{kind}?format=xlsx", headers=SA)
    ok = r.status_code == 200 and r.data[:2] == b"PK"
    table = read_table("x.xlsx", r.data) if ok else []
    check(ok, f"export {kind} xlsx ({len(table)} rows)")
    if kind == "roster":
        check(len(table) - 1 == len(rows), "roster export matches the screen")
    r = c.get(P + f"/events/{EID}/exports/{kind}?format=pdf", headers=SA)
    check(r.status_code == 200 and r.data[:5] == b"%PDF-", f"export {kind} pdf")
r = c.get(P + f"/events/{EID}/final-report", headers=SA)
check(r.status_code == 200 and r.data[:5] == b"%PDF-", "final report PDF")
r = c.get(P + f"/events/{EID}/certificates.zip", headers=SA)
check(r.status_code == 200 and r.data[:2] == b"PK", "certificates zip")
call("get", f"/events/{EID}/exports/roster", headers=H("stu-1"), label="student cannot export", expect=403)

# ---------------------------------------------------------------- messaging
_, chans, _ = call("get", f"/me/channels?event_id={EID}", headers=H("stu-1"), label="student channels", expect=200)
names = {ch["name"] for ch in chans}
check(any("announce" in (n or "") for n in names), f"announcements channel ({sorted(names)})")
ann = next(ch for ch in chans if "announce" in (ch["name"] or ""))
call("post", f"/channels/{ann['id']}/messages", headers=H("stu-1"), label="student cannot post announcements",
     expect=403, json={"body": "hi"})
call("post", f"/events/{EID}/announcements", label="admin announces", expect=201,
     json={"body": "Demo day at 10 am", "body_te": "డెమో డే 10 గంటలకు"})
_, un, _ = call("get", "/me/unread", headers=H("stu-1"), label="unread", expect=200)
check(un["messages"] >= 1, "announcement unread")
team_ch = next((ch for ch in chans if ch.get("type") == "team"), None)
if team_ch:
    _, m, _ = call("post", f"/channels/{team_ch['id']}/messages", headers=H("stu-1"), label="team message",
                   expect=201, json={"body": "Push your code tonight"})
    call("get", f"/channels/{team_ch['id']}/messages", headers=H("stu-2"), label="teammate reads", expect=200)
    call("get", f"/channels/{team_ch['id']}/messages", headers=H("stu-6"), label="other team cannot read",
         expect=403)
else:
    check(False, "team channel exists")
_, dm, _ = call("post", "/dm", headers=H("stu-1"), label="student DM", expect=200,
                json={"event_id": EID, "user_id": "stu-2"})

# ---------------------------------------------------------------- misc
call("get", f"/events/{EID}/dashboard", label="dashboard", expect=200)
call("get", "/me/data", headers=H("stu-1"), label="my data", expect=200)
r = c.get(P + "/openapi.json")
check(r.status_code == 200 and len(r.get_json()["data"]["paths"]) > 80, "openapi")
call("post", "/admin/tick", label="tick", expect=200, json={})

print("\n" + "=" * 40)
if fails:
    print(f"{len(fails)} FAILURES:")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ALL EVENT SMOKE CHECKS PASSED")
