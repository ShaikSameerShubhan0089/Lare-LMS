"""One-time copy of locally stored uploads into S3.

Run once on the server before switching the files service to STORAGE_BACKEND=s3:

    cd backend/services/files
    python ../../tools/migrate_files_to_s3.py _storage lare-lms-storage ap-south-1

Copies <storage_dir>/<bucket>/<key> to s3://<s3_bucket>/<bucket>/<key>, the
layout S3Storage reads. Skips objects already in S3, so it is safe to re-run.
"""
from __future__ import annotations

import sys
from pathlib import Path

import boto3


def main(storage_dir: str, s3_bucket: str, region: str | None = None) -> None:
    s3 = boto3.client("s3", region_name=region)
    base = Path(storage_dir)
    copied = skipped = 0
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        key = path.relative_to(base).as_posix()
        try:
            s3.head_object(Bucket=s3_bucket, Key=key)
            skipped += 1
            continue
        except s3.exceptions.ClientError:
            pass
        s3.put_object(Bucket=s3_bucket, Key=key, Body=path.read_bytes(),
                      ServerSideEncryption="AES256")
        copied += 1
        print(f"copied {key}")
    print(f"done: {copied} copied, {skipped} already in S3")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: migrate_files_to_s3.py <storage_dir> <s3_bucket> [region]")
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
