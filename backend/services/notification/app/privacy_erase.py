"""Delete a person's notifications and preferences (DPDP)."""
from __future__ import annotations

from lare_common.privacy import drop

from .models import Notification, Preference


def erase(s, uid: str) -> dict:
    return {"notifications": drop(s, Notification, Notification.user_id == uid),
            "preferences": drop(s, Preference, Preference.user_id == uid)}
