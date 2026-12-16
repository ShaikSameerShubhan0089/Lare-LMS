"""Exam-drive load test: simulates real candidates taking a Hire exam.

Unlike tools/loadtest.py (one URL, as fast as possible), this replays the
candidate journey with think time, which is what a recruitment drive does to
the platform:

  login (Hire) -> enter Drive Access ID -> start exam -> start proctoring
  -> save answers every SAVE_EVERY seconds (+ an occasional proctor event)
  -> submit

Run it against STAGING, never production: it creates accounts and exam sessions.
Zero dependencies (stdlib only).

1) Prepare (once, in the UI as a recruiter / company admin): a test drive, an
   exam in it, and a Drive Access ID for that drive. Note the exam id and code.

2) Create the candidate accounts (admin API: no emails are sent):

   python tools/drive_loadtest.py seed --base https://staging.example.com \
       --admin-email admin@example.com --users 2000 --prefix lt1

   The admin password is read from the LT_ADMIN_PASSWORD environment variable
   (prompted if unset). Accounts are lt1-00000@loadtest.example.com ... with the
   password from LT_USER_PASSWORD (default LoadTest#2026).

3) Run the drive:

   python tools/drive_loadtest.py run --base https://staging.example.com \
       --exam-id <EXAM_ID> --code <ACCESS_ID> --users 2000 --prefix lt1 \
       --ramp 300 --duration 1200

   --ramp spreads the logins over that many seconds (a real drive staggers
   batches; 30k logins in the same second is a bcrypt storm no server absorbs).
   One machine comfortably drives ~2000 virtual candidates (they mostly sleep);
   for more, run it from several machines with --start 0 / 2000 / 4000 ...

Read the report: p95 of exam.save should stay well under 1s and errors near 0.
Watch the servers at the same time (CloudWatch: CPU, DB connections, 5xx).
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import random
import statistics
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict

USER_PASSWORD = os.getenv("LT_USER_PASSWORD", "LoadTest#2026")
SAVE_EVERY = 40          # seconds between autosaves, like the exam UI
EVENT_CHANCE = 0.1       # chance a save is accompanied by a proctor event

_lock = threading.Lock()
_lat: dict[str, list[float]] = defaultdict(list)
_err: dict[str, int] = defaultdict(int)
_codes: dict[str, int] = defaultdict(int)
_journeys = {"started": 0, "submitted": 0, "failed": 0}


def _email(prefix: str, i: int) -> str:
    return f"{prefix}-{i:05d}@loadtest.example.com"


class Client:
    def __init__(self, base: str, timeout: float = 30):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.headers: dict[str, str] = {}

    def call(self, name: str, method: str, path: str, body=None, record=True):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        for k, v in self.headers.items():
            req.add_header(k, v)
        t0 = time.perf_counter()
        status, payload = 0, None
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310
                status = r.status
                payload = json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                payload = json.loads(e.read() or b"null")
            except Exception:  # noqa: BLE001
                payload = None
        except Exception:  # noqa: BLE001 — timeout / connection reset
            status = 0
        ms = (time.perf_counter() - t0) * 1000
        if record:
            with _lock:
                _codes[f"{name} {status}"] += 1
                if 200 <= status < 300:
                    _lat[name].append(ms)
                else:
                    _err[name] += 1
        if not 200 <= status < 300:
            err = (payload or {}).get("errors") if isinstance(payload, dict) else None
            raise RuntimeError(f"{name}: HTTP {status} {err or ''}".strip())
        return (payload or {}).get("data") if isinstance(payload, dict) else None

    def login(self, email: str, password: str, product: str):
        data = self.call("auth.login", "POST", "/auth/v1/login",
                         {"email": email, "password": password, "device": "web",
                          "product": product})
        self.headers["Authorization"] = f"Bearer {data['access_token']}"
        return data


# ---------------------------------------------------------------- seed
def seed(args):
    pw = os.getenv("LT_ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    admin = Client(args.base)
    admin.login(args.admin_email, pw, args.admin_product)
    made = skipped = failed = 0
    for i in range(args.start, args.start + args.users):
        body = {"email": _email(args.prefix, i), "password": USER_PASSWORD,
                "full_name": f"Load Test {i}", "product": "hire", "role": "student"}
        try:
            for _attempt in range(30):
                try:
                    admin.call("seed", "POST", "/auth/v1/admin/users", body, record=False)
                    break
                except RuntimeError as e:
                    if "HTTP 429" not in str(e):  # the admin's per-minute limit: wait it out
                        raise
                    time.sleep(5)
            else:
                raise RuntimeError("seed: still rate limited after 150s")
            made += 1
        except RuntimeError as e:
            if "409" in str(e) or "exists" in str(e).lower():
                skipped += 1
            else:
                failed += 1
                if failed <= 3:
                    print("  ", e)
        if (i + 1) % 250 == 0:
            print(f"  {i + 1 - args.start}/{args.users}")
    print(f"seed: created {made}, already existed {skipped}, failed {failed}")


# ---------------------------------------------------------------- run
def _answer_for(q: dict):
    opts = q.get("options") or []
    if opts:
        o = random.choice(opts)
        return {"option": o.get("id") or o.get("key") or o.get("label")} if isinstance(o, dict) else {"option": o}
    if q.get("type") == "coding":
        return {"language": "python", "code": "print(input())\n"}
    return {"text": "load test answer"}


def candidate(args, i: int, deadline: float):
    c = Client(args.base, timeout=args.timeout)
    try:
        c.login(_email(args.prefix, i), USER_PASSWORD, "hire")
        grant = c.call("drive.access", "POST", "/drive/v1/access/validate", {"code": args.code})
        c.headers["X-Access-Grant"] = grant["grant"]
        st = c.call("exam.start", "POST", f"/drive/v1/exams/{args.exam_id}/start", {})
        sid = st["session_id"]
        with _lock:
            _journeys["started"] += 1
        try:
            c.call("proctor.start", "POST", "/drive/v1/proctor/start", {
                "exam_session_id": sid, "candidate_id": "self",
                "drive_id": grant.get("drive_id")})
        except RuntimeError:
            pass  # recorded; proctoring failing must not end the attempt
        questions = [q for sec in st.get("sections", []) for q in sec.get("questions", [])]
        random.shuffle(questions)
        exam_end = min(deadline, time.time() + max(60, st.get("remaining_sec") or 3600) - 30)
        while time.time() < exam_end:
            time.sleep(SAVE_EVERY * random.uniform(0.8, 1.2))
            batch = {q["id"]: _answer_for(q) for q in questions[:random.randint(1, 3)]}
            questions = questions[len(batch):] + questions[:len(batch)]
            if batch:
                c.call("exam.save", "POST", f"/drive/v1/exam-sessions/{sid}/save",
                       {"answers": batch})
            if random.random() < EVENT_CHANCE:
                try:
                    c.call("proctor.event", "POST", f"/drive/v1/proctor/{sid}/events",
                           {"type": random.choice(["window_blur", "tab_switch"]), "meta": {}})
                except RuntimeError:
                    pass
        c.call("exam.submit", "POST", f"/drive/v1/exam-sessions/{sid}/submit")
        with _lock:
            _journeys["submitted"] += 1
    except Exception as e:  # noqa: BLE001
        with _lock:
            _journeys["failed"] += 1
            if _journeys["failed"] <= 5:
                print(f"  candidate {i}: {e}")


def _pct(data: list[float], p: float) -> float:
    if not data:
        return 0.0
    data = sorted(data)
    return data[min(len(data) - 1, int(round(p / 100 * (len(data) - 1))))]


def report():
    print(f"\n{'step':<15}{'ok':>8}{'err':>7}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}{'max ms':>9}")
    for name in sorted(set(_lat) | set(_err)):
        d = _lat[name]
        print(f"{name:<15}{len(d):>8}{_err[name]:>7}"
              f"{(statistics.median(d) if d else 0):>9.0f}{_pct(d, 95):>9.0f}"
              f"{_pct(d, 99):>9.0f}{(max(d) if d else 0):>9.0f}")
    bad = {k: v for k, v in _codes.items() if not k.endswith((" 200", " 201"))}
    if bad:
        print("non-2xx:", ", ".join(f"{k} x{v}" for k, v in sorted(bad.items())))
    print(f"journeys: {_journeys}")


def run(args):
    deadline = time.time() + args.duration
    threads = []
    gap = args.ramp / max(1, args.users)
    print(f"starting {args.users} candidates over {args.ramp}s, "
          f"exam for up to {args.duration}s ...")
    for n, i in enumerate(range(args.start, args.start + args.users)):
        t = threading.Thread(target=candidate, args=(args, i, deadline), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(gap)
        if (n + 1) % 500 == 0:
            with _lock:
                print(f"  launched {n + 1}, in exam {_journeys['started']}, "
                      f"failed {_journeys['failed']}")
    for t in threads:
        t.join(timeout=max(1, deadline - time.time() + args.timeout * 2))
    report()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("seed", "run"):
        p = sub.add_parser(name)
        p.add_argument("--base", required=True, help="site URL, e.g. https://staging.example.com")
        p.add_argument("--users", type=int, default=100)
        p.add_argument("--start", type=int, default=0, help="first account number (split across machines)")
        p.add_argument("--prefix", default="lt")
    s = sub.choices["seed"]
    s.add_argument("--admin-email", required=True)
    s.add_argument("--admin-product", default="hire", help="product the admin logs into")
    r = sub.choices["run"]
    r.add_argument("--exam-id", required=True)
    r.add_argument("--code", required=True, help="Drive Access ID")
    r.add_argument("--ramp", type=int, default=120, help="seconds over which logins are spread")
    r.add_argument("--duration", type=int, default=900, help="max seconds each candidate stays in the exam")
    r.add_argument("--timeout", type=float, default=30)
    args = ap.parse_args()
    (seed if args.cmd == "seed" else run)(args)


if __name__ == "__main__":
    main()
