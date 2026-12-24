"""Second WEM test: the flows smoke.py does not cover (staff, sessions template,
roster edits, requests, team admin actions, workspace, quiz, offline and CSV
attendance, reopen, messaging extras, reminders, awards, revoke, retention)."""
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("DEBUG", "true")
os.environ.setdefault("WEM_JOBS", "0")

from dotenv import load_dotenv

load_dotenv()

from app import clients, workspace  # noqa: E402
from app.factory import build_app  # noqa: E402

clients.send_email = lambda *a, **k: True
clients.ensure_staff_account = lambda email, name, role, college, **k: "user-" + email.split("@")[0]
clients.sync_staff_role = lambda *a, **k: None
clients.college_branches = lambda college: None
clients.set_account_status = lambda uid, status: None
clients.student_session = lambda email, name: {"user_id": "u-" + email.split("@")[0], "access_token": "a"}
clients.file_meta = lambda fid, owner: {"size": 1234}
clients.file_download_url = lambda fid, owner: f"https://files.example.com/{fid}"
clients.ai_project_focuses = lambda *a: None
clients.quiz_start = lambda aid, uid: {"attempt_id": f"att-{uid}", "items": [{"id": "q1", "prompt": "2+2?", "options": ["3", "4"]}]}
clients.quiz_submit = lambda att, uid, answers: {"percentage": 80}
workspace.github_info = lambda url: {"public": True, "repo": "x/y"}
workspace.check_url = lambda url: {"ok": True} if url else None

app = build_app()
c = app.test_client()
P = "/lms/v1/wem"
SA = {"X-User-Id": "u-super", "X-Roles": "super_admin"}
fails: list[str] = []
NOW = datetime.now(timezone.utc)
TODAY = NOW.date().isoformat()


def H(uid, roles="student"):
    return {"X-User-Id": uid, "X-Roles": roles}


def call(method, path, headers=None, expect=None, label=None, **kw):
    r = getattr(c, method)(P + path, headers=SA if headers is None else headers, **kw)
    try:
        b = r.get_json() or {}
    except Exception:  # noqa: BLE001
        b = {}
    if expect is not None and r.status_code not in (expect if isinstance(expect, tuple) else (expect,)):
        fails.append(f"{label or method + ' ' + path}: expected {expect}, got {r.status_code} {json.dumps(b)[:250]}")
        print("FAIL", label or path, r.status_code, json.dumps(b)[:250])
    else:
        print("ok  ", label or path, r.status_code)
    return b.get("data") if isinstance(b, dict) else None


def check(cond, label):
    (print("ok  ", label) if cond else (fails.append(label), print("FAIL", label)))


def items(x, *keys):
    if isinstance(x, list):
        return x
    for k in keys:
        if isinstance(x, dict) and isinstance(x.get(k), list):
            return x[k]
    return []


# ---------------------------------------------------------------- event, staff
ev = call("post", "/events", expect=201, label="create", json={
    "college_id": "col-2", "college_name": "College Two", "name": "Hack Two", "type": "hackathon",
    "branches": ["CSE"], "start_date": TODAY, "end_date": (NOW + timedelta(days=1)).date().isoformat(),
    "code_prefix": "HK2", "rules": {"team_min": 2, "team_max": 4},
    "settings": {"quiz_open": True, "student_dm": False}})
E, CODE = ev["id"], ev["invite_code"]
call("patch", f"/events/{E}", expect=200, label="patch quiz id", json={"quiz_assessment_id": "qa-1"})
call("patch", f"/events/{E}", expect=400, label="bad rules", json={"rules": {"team_min": 5, "team_max": 2}})
csv_staff = ("full_name,college_email,phone,department,designation,is_hod\n"
             "Dr Hod,hod@col2.example.com,9000000001,CSE,Professor,yes\n"
             "Coord One,coord@col2.example.com,9000000002,CSE,Asst Prof,no\n"
             "Train One,trainer@col2.example.com,9000000003,CSE,Trainer,no\n"
             "Mentor One,mentor@col2.example.com,9000000004,CSE,Asst Prof,no\n"
             "Judge One,judge@col2.example.com,9000000005,ECE,Industry,no\n"
             "Bad,not-an-email,,,,\n")
st = call("post", "/colleges/col-2/staff", expect=201, label="staff csv", json={"csv_text": csv_staff})
check(len(st["created"]) == 5 and len(st["errors"]) == 1, "staff created and bad row reported")
call("post", "/colleges/col-2/staff", headers=H("x", "faculty"), expect=403, label="non-admin add staff",
     json={"staff": [{"full_name": "X Y", "college_email": "x@y.example.com"}]})
staff = call("get", "/colleges/col-2/staff", expect=200, label="list staff")
by = {s_["college_email"].split("@")[0]: s_ for s_ in staff}
call("patch", f"/staff/{by['coord']['id']}", expect=200, label="edit staff", json={"designation": "Assoc Prof"})
call("post", f"/events/{E}/coordinators", expect=201, label="coordinator", json={"staff_ids": [by["coord"]["id"]]})
for role, who in (("trainer", "trainer"), ("mentor", "mentor"), ("judge", "judge")):
    call("post", f"/events/{E}/roles", expect=201, label=f"role {role}",
         json={"user_id": f"user-{who}", "role": role, "display_name": who.title()})
roles = call("get", f"/events/{E}/roles", expect=200, label="roles")
extra = call("post", f"/events/{E}/roles", expect=201, label="extra role",
             json={"user_id": "user-trainer", "role": "mentor"})
call("delete", f"/events/{E}/roles/{extra['id']}", expect=200, label="remove role")
call("get", "/staff/me/events", headers=H("user-coord", "faculty"), expect=200, label="staff my events")
HOD, CO, TR, ME, JU = (H("user-hod", "hod"), H("user-coord", "faculty"), H("user-trainer", "faculty"),
                       H("user-mentor", "faculty"), H("user-judge", "faculty"))
hod_ev = call("get", f"/events/{E}", headers=HOD, expect=200, label="HOD sees event (department)")
check("hod" in (hod_ev or {}).get("my_roles", []), "HOD role from department")

# ---------------------------------------------------------------- sessions, rubric, photos, assets, clone
ss = call("post", f"/events/{E}/sessions", expect=201, label="template sessions",
          json={"template": {"days": 2, "slots": [{"code": "AM", "start": "09:30", "end": "12:30"},
                                                  {"code": "PM", "start": "13:30", "end": "16:30"}]}})
sess = items(ss, "sessions", "created")
check(len(sess) == 4, "4 sessions from the template")
call("patch", f"/sessions/{sess[3]['id']}", expect=400, label="cancel needs reason", json={"status": "cancelled"})
call("patch", f"/sessions/{sess[3]['id']}", expect=200, label="cancel", json={"status": "cancelled", "reason": "holiday"})
call("delete", f"/sessions/{sess[2]['id']}", expect=200, label="delete session")
rub = items(call("get", f"/events/{E}/rubric", expect=200, label="rubric"), "criteria")
call("put", f"/events/{E}/rubric", expect=200, label="set rubric", json={"criteria": [
    {"key": x["key"], "name": x["name"], "max_marks": x["max_marks"], "scope": x["scope"]} for x in rub]})
PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
ph = call("post", f"/events/{E}/photos", expect=201, label="photo", json={"caption": "Day 1", "data_url": PNG})
call("get", f"/events/{E}/photos", expect=200, label="photos")
asset = call("post", "/cert-assets", expect=201, label="signature", json={"name": "Director A", "data_url": PNG})
call("post", "/cert-assets", headers=H("x", "company_admin"), expect=403, label="non-super signature",
     json={"name": "Director B", "data_url": PNG})
call("get", "/cert-assets", expect=200, label="assets")
cl = call("post", f"/events/{E}/clone", expect=201, label="clone",
          json={"name": "Hack Two again", "start_date": (NOW + timedelta(days=30)).date().isoformat()})
call("delete", f"/events/{cl['id']}", expect=200, label="delete draft clone", json={"reason": "made by mistake"})

# ---------------------------------------------------------------- roster
HEAD = "roll_no,full_name,branch,year,section,email,phone\n"
csv = HEAD + "".join(f"22B{i:02d},Learner {i},CSE,2,B,l{i}@example.com,91000000{i:02d}\n" for i in range(1, 9))
call("post", f"/events/{E}/roster/commit", expect=201, label="roster csv",
     json={"content_base64": base64.b64encode(csv.encode()).decode(), "filename": "r.csv"})
call("post", f"/events/{E}/roster/approve", headers=HOD, expect=200, label="HOD approves roster")
added = call("post", f"/events/{E}/roster/students", expect=201, label="add student",
             json={"roll_no": "22B09", "full_name": "Learner 9", "email": "l9@example.com", "phone": "9100000009",
                   "reason": "late admission"})
call("patch", f"/events/{E}/roster/students/{added['id']}", expect=200, label="edit student",
     json={"section": "C", "reason": "section change"})
call("delete", f"/events/{E}/roster/students/{added['id']}", expect=200, label="remove student",
     json={"reason": "left college"})
call("patch", f"/events/{E}", expect=200, label="open registration", json={"state": "registration_open"})
SID = {}
for i in range(1, 9):
    sres = call("post", f"/public/events/{CODE}/claim/start", headers=H(f"lr-{i}"), expect=200, label=f"claim {i}",
                json={"roll_no": f"22b {i:02d}"})
    call("post", f"/public/events/{CODE}/claim/verify", headers=H(f"lr-{i}"), expect=200, label=f"verify {i}",
         json={"roll_no": f"22B{i:02d}", "code": sres["dev_code"]})
    call("post", f"/events/{E}/me/consent", headers=H(f"lr-{i}"), expect=200, label=f"consent {i}")
    SID[i] = call("get", f"/events/{E}/me", headers=H(f"lr-{i}"), expect=200, label=f"me {i}")["student"]["id"]
call("post", f"/public/events/{CODE}/claim/verify", headers={}, expect=(400, 409), label="wrong code signed out",
     json={"roll_no": "22B01", "code": "000000"})
call("post", f"/events/{E}/me/name", headers=H("lr-1"), expect=200, label="name change request",
     json={"confirm": False, "requested_name": "Learner One Kumar"})
nc = call("get", f"/events/{E}/name-corrections", expect=200, label="name corrections")
call("post", f"/events/{E}/name-corrections/{nc[0]['id']}/decision", expect=200, label="approve name",
     json={"decision": "approve"})
for i in range(2, 9):
    call("post", f"/events/{E}/me/name", headers=H(f"lr-{i}"), expect=200, label=f"confirm name {i}", json={"confirm": True})
call("get", f"/events/{E}/students/search?q=Learner", headers=H("lr-1"), expect=200, label="student search")
call("get", f"/invite/{CODE}/status", headers=H("newbie"), expect=200, label="invite status")
req = call("post", f"/invite/{CODE}/not-listed", headers=H("newbie"), expect=201, label="not listed", json={
    "roll_no": "22B20", "full_name": "New Bee", "email": "nb@example.com", "phone": "9100000020"})
call("post", f"/invite/{CODE}/not-listed", headers=H("newbie"), expect=409, label="second request", json={
    "roll_no": "22B20", "full_name": "New Bee", "email": "nb@example.com", "phone": "9100000020"})
call("get", f"/events/{E}/enrollment-requests", headers=CO, expect=200, label="requests as coordinator")
call("post", f"/enrollment-requests/{req['id']}/decision", headers=CO, expect=200, label="coordinator approves",
     json={"decision": "approve"})
call("post", f"/events/{E}/me/consent", headers=H("newbie"), expect=200, label="newbie consent")

# ---------------------------------------------------------------- teams
ta = call("post", f"/events/{E}/teams", headers=H("lr-1"), expect=201, label="team A", json={"name": "Alpha"})
inv = call("post", f"/teams/{ta['id']}/invites", headers=H("lr-1"), expect=201, label="invite 2", json={"student_id": SID[2]})
call("post", f"/invites/{inv['id']}/decline", headers=H("lr-2"), expect=200, label="decline")
inv = call("post", f"/teams/{ta['id']}/invites", headers=H("lr-1"), expect=201, label="invite 2 again", json={"student_id": SID[2]})
call("post", f"/invites/{inv['id']}/cancel", headers=H("lr-1"), expect=200, label="cancel invite")
call("post", f"/teams/{ta['id']}/invites", headers=H("lr-1"), expect=201, label="join code", json={})
for i in (2, 3):
    call("post", f"/events/{E}/teams/join", headers=H(f"lr-{i}"), expect=200, label=f"join {i}", json={"join_code": ta["join_code"]})
call("put", f"/teams/{ta['id']}/members/{SID[2]}/role", headers=H("lr-1"), expect=200, label="member role", json={"role": "Testing"})
call("patch", f"/teams/{ta['id']}", headers=H("lr-1"), expect=200, label="rename", json={"name": "Alpha Prime"})
call("post", f"/teams/{ta['id']}/leader", headers=H("lr-1"), expect=200, label="transfer lead", json={"student_id": SID[2]})
call("post", f"/teams/{ta['id']}/leader", headers=H("lr-2"), expect=200, label="transfer back", json={"student_id": SID[1]})
call("delete", f"/teams/{ta['id']}/members/{SID[3]}", headers=H("lr-3"), expect=200, label="member leaves", json={})
tb = call("post", f"/events/{E}/teams", headers=H("lr-4"), expect=201, label="team B")
call("post", f"/events/{E}/teams/join", headers=H("lr-3"), expect=200, label="3 joins B", json={"join_code": tb["join_code"]})
td = call("post", f"/events/{E}/teams", headers=H("lr-6"), expect=201, label="team D")
call("delete", f"/teams/{td['id']}", expect=400, label="dissolve needs reason", json={})
call("delete", f"/teams/{td['id']}", expect=200, label="dissolve", json={"reason": "duplicate team"})
up = call("get", f"/events/{E}/unplaced", headers=CO, expect=200, label="unplaced")
check(len(up["students"]) >= 3, "unplaced students listed")
call("post", f"/events/{E}/unplaced/{SID[5]}/place", expect=200, label="place 5", json={"team_id": ta["id"], "reason": "placement"})
call("post", f"/events/{E}/unplaced/{SID[6]}/place", expect=200, label="place 6", json={"team_id": tb["id"], "reason": "placement"})
call("put", f"/teams/{ta['id']}/mentor", expect=200, label="mentor A", json={"user_id": "user-mentor"})
call("put", f"/teams/{tb['id']}/mentor", expect=200, label="mentor B", json={"user_id": "user-mentor"})
sp = call("post", f"/teams/{ta['id']}/admin", expect=200, label="split",
          json={"action": "split", "student_ids": [SID[5]], "reason": "too many"})
teams = call("get", f"/events/{E}/teams", expect=200, label="teams")
newt = next(t for t in teams if t["id"] not in (ta["id"], tb["id"], td["id"]))
call("post", f"/teams/{newt['id']}/admin", expect=200, label="merge back",
     json={"action": "merge", "to_team_id": ta["id"], "reason": "merge back"})
call("post", f"/events/{E}/unplaced/{SID[7]}/place", expect=200, label="place 7", json={"team_id": tb["id"], "reason": "placement"})
call("get", f"/teams/{ta['id']}", headers=ME, expect=200, label="mentor sees team")
call("get", f"/events/{E}/teams", headers=ME, expect=200, label="mentor team list")

# ---------------------------------------------------------------- projects + workspace
call("patch", f"/events/{E}", expect=200, label="projects open", json={"state": "projects_open"})
call("post", f"/teams/{ta['id']}/project/check", headers=H("lr-1"), expect=200, label="check", json={"title": "Bus tracker"})
call("post", f"/teams/{ta['id']}/project/focuses", headers=H("lr-1"), expect=200, label="focuses",
     json={"title": "Bus tracker", "problem": "late buses"})
proj = {"title": "Bus arrival predictor", "area": "Transport", "problem": "Students miss college buses every day.",
        "features": [{"name": "ETA", "mvp": True}], "public_data_confirmed": True}
call("put", f"/teams/{ta['id']}/project", headers=H("lr-1"), expect=400, label="no public data",
     json={**proj, "public_data_confirmed": False})
call("put", f"/teams/{ta['id']}/project", headers=H("lr-1"), expect=400, label="no MVP",
     json={**proj, "features": [{"name": "x", "mvp": False}]})
pa = call("put", f"/teams/{ta['id']}/project", headers=H("lr-1"), expect=200, label="project A", json=proj)
call("post", f"/projects/{pa['id']}/review", headers=ME, expect=400, label="return needs comment", json={"decision": "return"})
call("post", f"/projects/{pa['id']}/review", headers=ME, expect=200, label="return", json={"decision": "return", "comment": "narrow it"})
call("put", f"/teams/{ta['id']}/project", headers=H("lr-1"), expect=200, label="resubmit", json={**proj, "title": "Bus ETA for hostel"})
call("post", f"/projects/{pa['id']}/review", headers=ME, expect=200, label="approve", json={"decision": "approve"})
call("put", f"/teams/{tb['id']}/project", headers=H("lr-4"), expect=200, label="project B", json={
    **proj, "title": "Canteen queue counter", "area": "Campus", "problem": "Long canteen queues at lunch time."})
call("get", f"/events/{E}/projects", headers=CO, expect=200, label="board")
call("put", f"/teams/{ta['id']}/charter", headers=H("lr-1"), expect=400, label="bad github", json={"github_url": "http://x"})
call("put", f"/teams/{ta['id']}/charter", headers=H("lr-1"), expect=200, label="charter", json={
    "problem": "p", "users": "u", "features": "f", "tools": "t", "expected_output": "o",
    "github_url": "https://github.com/acme/bus-eta"})
call("post", f"/teams/{ta['id']}/charter/complete", headers=ME, expect=200, label="mentor completes charter", json={})
call("put", f"/teams/{ta['id']}/tracker/1", headers=H("lr-2"), expect=200, label="tracker", json={"status": "done", "work_done": "x"})
call("put", f"/teams/{ta['id']}/tracker/99", headers=H("lr-2"), expect=400, label="tracker bad day", json={"status": "done"})
doc = call("post", f"/teams/{ta['id']}/docs", headers=H("lr-1"), expect=201, label="doc", json={"kind": "srs", "title": "SRS", "file_id": "f1"})
call("get", f"/teams/{ta['id']}/docs/{doc['id']}/download", headers=ME, expect=200, label="doc download")
call("delete", f"/teams/{ta['id']}/docs/{doc['id']}", headers=H("lr-1"), expect=200, label="doc delete")
call("post", f"/teams/{ta['id']}/comments", headers=ME, expect=201, label="comment", json={"body": "good start"})
call("get", f"/teams/{ta['id']}/workspace", headers=ME, expect=200, label="workspace as mentor")
call("get", f"/teams/{ta['id']}/workspace", headers=H("lr-4"), expect=(403, 404), label="other team workspace")
call("get", "/github?url=https://github.com/acme/bus-eta", expect=200, label="github")

# ---------------------------------------------------------------- attendance: offline, CSV, corrections
S1, S2 = sess[0]["id"], sess[1]["id"]
call("post", f"/sessions/{S1}/attendance/bulk", headers=TR, expect=200, label="offline sync", json={
    "marks": [{"student_id": SID[i], "status": "present"} for i in range(1, 8)] + [{"student_id": SID[8], "status": "absent"}],
    "method": "manual"})
csv_att = "roll_no,status\n" + "".join(f"22B{i:02d},{'P' if i < 8 else 'A'}\n" for i in range(1, 9)) + "99Z99,P\n"
call("post", f"/sessions/{S2}/attendance/import", headers=TR, expect=409, label="import unknown roll", json={"csv_text": csv_att})
call("post", f"/sessions/{S2}/attendance/import", headers=TR, expect=200, label="import",
     json={"csv_text": csv_att, "ignore_unknown": True})
call("get", f"/sessions/{S1}/live", headers=HOD, expect=200, label="HOD live")
call("get", f"/events/{E}/today", headers=TR, expect=200, label="today")
cr = call("post", f"/sessions/{S1}/corrections", headers=H("lr-8"), expect=201, label="correction", json={"reason": "I was there"})
call("get", f"/events/{E}/corrections", headers=TR, expect=200, label="corrections")
call("post", f"/corrections/{cr['id']}/decision", headers=TR, expect=200, label="approve correction", json={"decision": "approve"})
call("put", f"/sessions/{S1}/attendance/{SID[1]}", headers=H("lr-2"), expect=403, label="student cannot mark",
     json={"status": "present", "reason": "x"})

# ---------------------------------------------------------------- submissions, reminders
call("patch", f"/events/{E}", expect=200, label="submissions open", json={"state": "submission_open"})
call("patch", f"/events/{E}", expect=200, label="deadline in 1h",
     json={"rules": {"submission_deadline": (NOW + timedelta(hours=1)).isoformat()}})
t1 = call("post", "/admin/tick", expect=200, label="tick reminders", json={})
check((t1 or {}).get("reminders", 0) >= 1, "reminder sent to teams without a submission")
call("post", "/admin/tick", headers=H("x", "company_admin"), expect=403, label="tick not super")
call("post", f"/teams/{ta['id']}/submissions", headers=H("lr-1"), expect=201, label="submit A",
     json={"github_url": "https://github.com/acme/bus-eta"})
call("post", f"/teams/{ta['id']}/submissions", headers=H("lr-1"), expect=201, label="submit A v2",
     json={"github_url": "https://github.com/acme/bus-eta", "slides_url": "https://example.com/s"})
call("patch", f"/events/{E}", expect=200, label="judging", json={"state": "judging"})
call("post", f"/teams/{tb['id']}/submissions", headers=H("lr-4"), expect=409, label="B late refused",
     json={"github_url": "https://github.com/acme/canteen"})
call("post", f"/teams/{tb['id']}/submissions/reopen", expect=200, label="reopen B", json={"hours": 2, "reason": "power cut"})
call("post", f"/teams/{tb['id']}/submissions", headers=H("lr-4"), expect=201, label="B late ok",
     json={"github_url": "https://github.com/acme/canteen"})
call("get", f"/events/{E}/submissions", headers=JU, expect=200, label="judge submissions")

# ---------------------------------------------------------------- quiz, judging, results
call("get", f"/events/{E}/quiz", headers=H("lr-1"), expect=200, label="quiz status")
call("post", f"/events/{E}/quiz/submit", headers=H("lr-1"), expect=409, label="quiz not started", json={"answers": {}})
call("post", f"/events/{E}/quiz/start", headers=H("lr-1"), expect=200, label="quiz start")
call("post", f"/events/{E}/quiz/submit", headers=H("lr-1"), expect=200, label="quiz submit", json={"answers": {"q1": {"option": "b"}}})
call("post", f"/events/{E}/quiz/start", headers=H("lr-1"), expect=409, label="quiz twice")
call("post", f"/events/{E}/judges", expect=200, label="assign", json={"judge_user_id": "user-judge", "team_ids": [ta["id"], tb["id"]]})
call("get", f"/events/{E}/judges", headers=CO, expect=200, label="assignments")
mj = call("get", f"/events/{E}/judging", headers=JU, expect=200, label="my judging")
crit = [x for x in mj["rubric"] if x["scope"] == "team" and x["key"] != "process"]
call("post", f"/teams/{ta['id']}/scores", headers=JU, expect=400, label="over max",
     json={"scores": [{"criterion_id": crit[0]["id"], "marks": crit[0]["max_marks"] + 1}]})
for t in (ta, tb):
    call("post", f"/teams/{t['id']}/scores", headers=JU, expect=200, label="scores",
         json={"scores": [{"criterion_id": x["id"], "marks": x["max_marks"] / 2, "comment": "ok"} for x in crit]})
call("post", f"/teams/{ta['id']}/scores", headers=ME, expect=403, label="non-judge scores",
     json={"scores": [{"criterion_id": crit[0]["id"], "marks": 1}]})
call("post", f"/events/{E}/moderate", expect=400, label="moderate needs reason",
     json={"criterion_id": crit[0]["id"], "team_id": ta["id"], "marks": 10})
call("post", f"/events/{E}/moderate", expect=200, label="moderate",
     json={"criterion_id": crit[0]["id"], "team_id": ta["id"], "marks": 10, "reason": "judge typo"})
call("post", f"/events/{E}/process-marks", expect=200, label="process")
call("get", f"/events/{E}/leaderboard", headers=H("lr-1"), expect=409, label="leaderboard before publish")
call("post", f"/events/{E}/publish", expect=200, label="publish", json={"force": True})
call("get", f"/events/{E}/me/marks", headers=H("lr-1"), expect=200, label="my marks")

# ---------------------------------------------------------------- certificates: awards, revoke
call("put", f"/events/{E}/awards", expect=200, label="awards", json={"awards": [{"type": "winner", "title": "First place", "team_id": ta["id"]}]})
call("post", f"/events/{E}/certificates/approve", headers=HOD, expect=200, label="HOD approves certs")
ov = call("get", f"/events/{E}/certificates", headers=HOD, expect=200, label="overview")
gen = call("post", f"/events/{E}/certificates/generate", expect=(201, 409), label="generate",
           json={"confirm": len(ov["planned"])})
ov = call("get", f"/events/{E}/certificates", expect=200, label="overview after")
check(any(x["type"] == "winner" for x in ov["issued"]), "winner certificate issued")
x = ov["issued"][0]
call("post", f"/certificates/{x['id']}/revoke", expect=400, label="revoke needs reason", json={})
call("post", f"/certificates/{x['id']}/revoke", expect=200, label="revoke", json={"reason": "wrong name"})
v = call("get", f"/public/verify/{x['certificate_no']}", headers={}, expect=200, label="verify revoked")
check(v and not v["valid"], "revoked shows invalid")

# ---------------------------------------------------------------- messaging extras
chans = call("get", f"/me/channels?event_id={E}", headers=H("lr-1"), expect=200, label="channels")
gen_ch = next(ch for ch in chans if ch["type"] == "general")
m = call("post", f"/channels/{gen_ch['id']}/messages", headers=H("lr-1"), expect=201, label="general post",
         json={"body": "hello all", "attachments": [{"file_id": "f9", "name": "a.pdf", "size": 100, "mime": "application/pdf"}]})
call("post", f"/channels/{gen_ch['id']}/messages", headers=H("lr-2"), expect=201, label="thread reply",
     json={"body": "hi", "parent_message_id": m["id"]})
call("post", f"/channels/{gen_ch['id']}/messages", headers=H("lr-2"), expect=(400, 403), label="@all by student",
     json={"body": "@all hey", "mentions": ["@all"]})
call("get", f"/channels/{gen_ch['id']}/messages?parent={m['id']}", headers=H("lr-3"), expect=200, label="thread")
call("get", f"/messages/{m['id']}/attachments/f9", headers=H("lr-3"), expect=200, label="attachment")
call("get", f"/messages/{m['id']}/attachments/nope", headers=H("lr-3"), expect=404, label="attachment wrong id")
call("get", f"/channels/{gen_ch['id']}/members", headers=H("lr-1"), expect=200, label="members")
call("post", f"/messages/{m['id']}/pin", headers=CO, expect=200, label="pin", json={"on": True})
call("post", f"/messages/{m['id']}/hide", headers=H("lr-2"), expect=403, label="student hide")
call("post", f"/messages/{m['id']}/hide", headers=CO, expect=200, label="hide", json={"reason": "spam"})
call("get", "/messages/search?q=hi", headers=H("lr-2"), expect=200, label="search")
call("get", "/messages/search?q=h", headers=H("lr-2"), expect=400, label="search short")
call("post", f"/messages/{m['id']}/read", headers=H("lr-2"), expect=200, label="read")
call("post", "/dm", headers=H("lr-1"), expect=403, label="student DM off", json={"event_id": E, "user_id": "lr-2"})
dm = call("post", "/dm", headers=H("lr-1"), expect=200, label="DM mentor", json={"event_id": E, "user_id": "user-mentor"})
call("post", f"/channels/{dm['id']}/messages", headers=H("lr-1"), expect=201, label="DM message", json={"body": "doubt"})
call("get", f"/channels/{dm['id']}/messages", headers=H("lr-2"), expect=403, label="DM private")
tp = call("post", f"/events/{E}/templates", headers=CO, expect=201, label="template", json={"name": "Remind", "body": "Push code"})
call("put", f"/events/{E}/templates/{tp['id']}", headers=CO, expect=200, label="template edit", json={"name": "Remind", "body": "Push code now"})
call("get", f"/events/{E}/templates", headers=CO, expect=200, label="templates")
call("delete", f"/events/{E}/templates/{tp['id']}", headers=CO, expect=200, label="template delete")
call("put", "/me/prefs", headers=CO, expect=200, label="prefs", json={"signature": "— Coord"})
call("get", "/me/prefs", headers=CO, expect=200, label="get prefs")
call("get", f"/events/{E}/groups", headers=CO, expect=200, label="groups")
call("post", f"/events/{E}/announcements", headers=CO, expect=201, label="group announcement",
     json={"body": "Below attendance: meet me", "group": "below_attendance"})
call("post", f"/events/{E}/announcements", headers=H("lr-1"), expect=403, label="student announcement", json={"body": "x"})
al = call("get", "/me/alerts", headers=H("lr-1"), expect=200, label="alerts")
call("post", "/me/alerts/read", headers=H("lr-1"), expect=200, label="alerts read", json={})
call("get", "/me/unread", headers=H("lr-1"), expect=200, label="unread")

# ---------------------------------------------------------------- reports, audit, staff deactivate, close
call("get", f"/events/{E}/coordinator", headers=CO, expect=200, label="coordinator dashboard")
call("get", f"/events/{E}/dashboard", headers=HOD, expect=200, label="HOD dashboard")
call("get", f"/events/{E}/audit", headers=HOD, expect=200, label="HOD audit")
call("get", f"/events/{E}/audit", headers=TR, expect=403, label="trainer no audit")
call("get", f"/events/{E}/exports/nope", expect=400, label="bad export")
call("delete", f"/events/{E}/photos/{ph['id']}", expect=200, label="delete photo")
call("delete", f"/cert-assets/{asset['id']}", expect=200, label="remove signature")
call("patch", f"/staff/{by['judge']['id']}", expect=400, label="deactivate needs reason", json={"status": "deactivated"})
call("patch", f"/staff/{by['judge']['id']}", expect=200, label="deactivate", json={"status": "deactivated", "reason": "left"})
call("get", f"/events/{E}/judging", headers=JU, expect=404, label="deactivated judge loses access")
call("patch", f"/events/{E}", expect=200, label="close", json={"state": "closed"})
call("patch", f"/events/{E}", expect=409, label="closed is read-only", json={"venue": "x"})
call("patch", f"/events/{E}", expect=409, label="back two steps", json={"state": "judging", "reason": "x"})

# ---------------------------------------------------------------- retention
old = call("post", "/events", expect=201, label="old event", json={
    "college_id": "col-3", "name": "Old Camp", "start_date": "2019-01-01", "end_date": "2019-01-02"})
call("post", f"/events/{old['id']}/roster/commit", expect=201, label="old roster",
     json={"csv_text": HEAD + "19C01,Old One,CSE,4,A,o1@example.com,9200000001\n"})
call("post", "/admin/tick", expect=200, label="purge", json={"purge": True})
r = call("get", f"/events/{old['id']}/roster", expect=200, label="old roster after purge")
check(r and r[0]["full_name"] == "Removed", "student anonymised after the retention period")

print("\n" + "=" * 40)
if fails:
    print(f"{len(fails)} FAILURES:")
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("ALL EVENT FLOW CHECKS PASSED")
