from pathlib import Path
from typing import Optional

from app.config import settings


def _get_s3_client():
    import boto3

    kwargs = {
        "aws_access_key_id": settings.s3_access_key_id,
        "aws_secret_access_key": settings.s3_secret_access_key,
        "region_name": settings.s3_region or "auto",
    }
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url
    return boto3.client("s3", **kwargs)


def save_notice_file(
    object_name: str,
    file_bytes: bytes,
    content_type: Optional[str] = None,
) -> str:
    """Stores an uploaded notice file in configured persistent storage (S3/R2 or local/disk)."""
    if settings.cloud_storage_provider == "s3":
        client = _get_s3_client()
        key = f"uploads/{object_name}"
        extra = {"ContentType": content_type} if content_type else {}
        client.put_object(
            Bucket=settings.s3_bucket_name,
            Key=key,
            Body=file_bytes,
            **extra,
        )
        return f"s3://{settings.s3_bucket_name}/{key}"

    target = settings.upload_dir / object_name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(file_bytes)
    return str(target)


def read_notice_file_bytes(stored_ref: str) -> Optional[bytes]:
    """Reads bytes of a stored notice file from S3/R2 or local/disk storage."""
    if not stored_ref:
        return None
    if stored_ref.startswith("s3://"):
        _, rest = stored_ref.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        client = _get_s3_client()
        obj = client.get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()

    p = Path(stored_ref)
    if not p.exists():
        return None
    return p.read_bytes()


def delete_notice_file(stored_ref: Optional[str]) -> bool:
    """Deletes a stored notice file from S3/R2 or local/disk storage."""
    if not stored_ref:
        return False
    if stored_ref.startswith("s3://"):
        _, rest = stored_ref.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        client = _get_s3_client()
        client.delete_object(Bucket=bucket, Key=key)
        return True

    p = Path(stored_ref)
    if p.exists():
        p.unlink()
        return True
    return False
