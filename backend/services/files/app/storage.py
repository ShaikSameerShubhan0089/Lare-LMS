"""Storage backend abstraction.

`LocalStorage` (dev) writes objects under a base directory. `S3Storage` (prod)
keeps them in one S3 bucket, so files survive redeploys and instance loss. The
service depends only on this interface."""
from __future__ import annotations

from pathlib import Path


class Storage:
    def put(self, bucket: str, key: str, data: bytes) -> None:
        raise NotImplementedError

    def get(self, bucket: str, key: str) -> bytes:
        raise NotImplementedError

    def delete(self, bucket: str, key: str) -> None:
        raise NotImplementedError


class LocalStorage(Storage):
    def __init__(self, base_dir: str):
        self.base = Path(base_dir)

    def _path(self, bucket: str, key: str) -> Path:
        # bucket/key are service-generated (UUIDs) — no user-controlled paths.
        p = self.base / bucket / key
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def put(self, bucket: str, key: str, data: bytes) -> None:
        self._path(bucket, key).write_bytes(data)

    def get(self, bucket: str, key: str) -> bytes:
        return self._path(bucket, key).read_bytes()

    def delete(self, bucket: str, key: str) -> None:
        p = self._path(bucket, key)
        if p.exists():
            p.unlink()


class S3Storage(Storage):
    """Objects live at s3://<bucket_name>/<logical bucket>/<key>.

    Credentials come from the standard AWS chain (instance role on EC2 —
    preferred — or AWS_* env vars). Missing objects raise FileNotFoundError,
    matching LocalStorage, so callers need no S3-specific handling."""

    def __init__(self, bucket_name: str, region: str | None = None):
        import boto3  # only needed when S3 is configured

        self.bucket_name = bucket_name
        self.s3 = boto3.client("s3", region_name=region or None)

    def _key(self, bucket: str, key: str) -> str:
        return f"{bucket}/{key}"

    def put(self, bucket: str, key: str, data: bytes) -> None:
        self.s3.put_object(Bucket=self.bucket_name, Key=self._key(bucket, key), Body=data,
                           ServerSideEncryption="AES256")

    def get(self, bucket: str, key: str) -> bytes:
        try:
            obj = self.s3.get_object(Bucket=self.bucket_name, Key=self._key(bucket, key))
        except self.s3.exceptions.NoSuchKey as exc:
            raise FileNotFoundError(self._key(bucket, key)) from exc
        return obj["Body"].read()

    def delete(self, bucket: str, key: str) -> None:
        self.s3.delete_object(Bucket=self.bucket_name, Key=self._key(bucket, key))


def build_storage(cfg) -> Storage:
    if cfg.STORAGE_BACKEND == "s3":
        if not cfg.S3_BUCKET:
            raise RuntimeError("STORAGE_BACKEND=s3 needs S3_BUCKET")
        return S3Storage(cfg.S3_BUCKET, cfg.AWS_REGION)
    if cfg.STORAGE_BACKEND != "local":
        raise RuntimeError(f"unknown STORAGE_BACKEND '{cfg.STORAGE_BACKEND}' (use local or s3)")
    return LocalStorage(cfg.STORAGE_DIR)
