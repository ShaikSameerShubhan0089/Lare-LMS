"""WSGI entry point for production:

    cd backend && gunicorn -c deploy/gunicorn.monolith.py monolith.wsgi:application
"""
from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()  # backend/.env, if present (systemd also passes EnvironmentFile)

from monolith.loader import load_all  # noqa: E402

application = load_all()
