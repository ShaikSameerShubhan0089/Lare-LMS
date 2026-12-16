import os

from lare_common.config import BaseConfig


class FilesConfig(BaseConfig):
    SERVICE_NAME = os.getenv("SERVICE_NAME", "lare-files")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///files.sqlite3")
    DB_SCHEMA = os.getenv("DB_SCHEMA", "shared_files") or None
    # Storage backend: 'local' (dev, files on this disk) or 's3' (production:
    # durable, survives redeploys). s3 needs S3_BUCKET (+ AWS_REGION).
    STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local")
    # Relative paths are anchored to services/files/ (where uploads lived when
    # the service ran on its own), whatever the process's working directory.
    STORAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               os.getenv("STORAGE_DIR", "_storage"))
    S3_BUCKET = os.getenv("S3_BUCKET", "")
    AWS_REGION = os.getenv("AWS_REGION", "")
    UPLOAD_TOKEN_TTL_MIN = int(os.getenv("UPLOAD_TOKEN_TTL_MIN", "15"))
    DOWNLOAD_TOKEN_TTL_MIN = int(os.getenv("DOWNLOAD_TOKEN_TTL_MIN", "10"))
