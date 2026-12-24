"""Delete every file a person uploaded: resumes, photos, documents (DPDP)."""
from __future__ import annotations

import logging

from flask import current_app
from sqlalchemy import select

from .models import FileObject

log = logging.getLogger("lare-files")


def erase(s, uid: str) -> dict:
    storage = current_app.extensions["svc"].storage
    n = failed = 0
    for f in s.execute(select(FileObject).where(FileObject.owner_user_id == uid,
                                                FileObject.status != "deleted")).scalars():
        try:
            storage.delete(f.bucket, f.object_key)
        except Exception:  # noqa: BLE001 — mark it anyway; storage cleanup can be retried
            failed += 1
            log.warning("could not delete stored object %s", f.id, exc_info=True)
        f.status = "deleted"
        f.filename = "erased"
        n += 1
    return {"files": n, "storage_errors": failed}
