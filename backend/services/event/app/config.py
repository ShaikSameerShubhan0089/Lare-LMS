import os

from lare_common.config import BaseConfig


class EventConfig(BaseConfig):
    SERVICE_NAME = os.getenv("SERVICE_NAME", "lms-event")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///event.sqlite3")
    DB_SCHEMA = os.getenv("DB_SCHEMA", "event") or None
    REDIS_URL = os.getenv("REDIS_URL", "")
