"""Gunicorn settings for the LARE app process (gateway + all services but the
code runner), started by the lare-app systemd unit:

    gunicorn -c deploy/gunicorn.monolith.py monolith.wsgi:application

Sizing (per box): WEB_WORKERS processes x WEB_THREADS threads handle requests
concurrently. Each worker holds one shared DB pool of DB_POOL_SIZE +
DB_MAX_OVERFLOW connections, so the database sees at most
WEB_WORKERS x (DB_POOL_SIZE + DB_MAX_OVERFLOW) connections from this process.
"""
import os

bind = os.getenv("BIND", "127.0.0.1:8000")
worker_class = "gthread"
# One worker process per vCPU: a Python process runs one thread at a time, so
# CPU work (password hashing at sign-in, JSON) needs processes to use every
# core; threads cover the time spent waiting on the DB, Redis and the runner.
# Each worker holds ~150 MB and its own DB pool (see the sizing note above).
workers = int(os.getenv("WEB_WORKERS") or max(2, os.cpu_count() or 2))
threads = int(os.getenv("WEB_THREADS", "32"))

# Must exceed the gateway's SLOW_TIMEOUT (120 s for LLM / code-run routes) or
# gunicorn would kill a worker mid-request.
timeout = int(os.getenv("WEB_TIMEOUT", "150"))
graceful_timeout = 30
keepalive = 5

# Recycle workers periodically: bounds the impact of any slow memory leak.
max_requests = 5000
max_requests_jitter = 500

# NOT preloaded: each worker loads the services itself so that every worker
# starts its own event-bus consumer threads (threads do not survive fork).
preload_app = False

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")
