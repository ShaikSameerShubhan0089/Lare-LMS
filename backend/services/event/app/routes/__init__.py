"""Importing the route modules registers their handlers on the shared blueprint."""
from . import attendance_routes, dossier_routes, message_routes, program_routes, setup_routes, studio_routes, team_routes, track_routes  # noqa: F401
from ._common import bp

__all__ = ["bp"]
