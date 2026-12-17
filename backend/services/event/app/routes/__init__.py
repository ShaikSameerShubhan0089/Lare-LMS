"""Importing the route modules registers their handlers on the shared blueprint."""
from . import attendance_routes, message_routes, setup_routes, team_routes  # noqa: F401
from ._common import bp

__all__ = ["bp"]
