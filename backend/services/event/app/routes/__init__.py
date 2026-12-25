"""Importing the route modules registers their handlers on the shared blueprint."""
from . import attendance_routes, dossier_routes, message_routes, outreach_routes, program_routes, setup_routes, studio_routes, team_routes, track_routes  # noqa: F401
from ._common import bp

__all__ = ["bp"]


# DPDP erasure: the auth service asks this service to erase a person's identifying data.
from lare_common.privacy import register_eraser as _register_eraser  # noqa: E402

from .. import privacy_erase as _privacy_erase  # noqa: E402

_register_eraser(bp, "/internal/privacy/erase", _privacy_erase.erase)
