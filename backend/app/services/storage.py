"""MinIO (S3-compatible) wrapper.

Synchronous client (the official `minio` SDK is sync) — wrapped in a
thread executor when called from async paths.
"""
from __future__ import annotations

import asyncio
import io
import uuid
from datetime import timedelta
from typing import BinaryIO, Optional, Tuple

from minio import Minio
from minio.error import S3Error

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_client: Optional[Minio] = None
_public_client: Optional[Minio] = None


def get_client() -> Minio:
    """Internal client — uses the Docker-network hostname (minio:9000)."""
    global _client
    if _client is None:
        _client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_use_ssl,
        )
    return _client


def get_public_client() -> Minio:
    """Public client — uses the browser-reachable hostname (localhost:9000).

    Presigned URLs embed the endpoint in their HMAC signature, so the client
    that *signs* the URL must use the same hostname the browser will hit.
    """
    global _public_client
    if _public_client is None:
        # Strip the scheme — Minio() expects just "host:port"
        public_endpoint = (
            settings.minio_public_endpoint
            .replace("https://", "")
            .replace("http://", "")
            .rstrip("/")
        )
        _public_client = Minio(
            public_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_public_endpoint.startswith("https"),
        )
    return _public_client


def ensure_buckets() -> None:
    """Create the upload + artifact buckets if they don't exist."""
    client = get_client()
    for bucket in (settings.minio_bucket_uploads, settings.minio_bucket_artifacts):
        try:
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
                logger.info("minio.bucket_created", bucket=bucket)
        except S3Error as exc:  # pragma: no cover - infra path
            logger.error("minio.bucket_error", bucket=bucket, error=str(exc))


def make_object_key(filename: str, *, prefix: str = "uploads") -> str:
    safe = filename.replace("/", "_").replace("\\", "_")
    return f"{prefix}/{uuid.uuid4().hex}/{safe}"


def put_object_sync(
    bucket: str,
    key: str,
    data: BinaryIO,
    *,
    length: int,
    content_type: str = "application/octet-stream",
) -> str:
    client = get_client()
    client.put_object(
        bucket_name=bucket,
        object_name=key,
        data=data,
        length=length,
        content_type=content_type,
    )
    return key


async def put_object(
    bucket: str,
    key: str,
    data: bytes,
    *,
    content_type: str = "application/octet-stream",
) -> str:
    """Async helper — runs the sync client in a thread."""
    return await asyncio.to_thread(
        put_object_sync,
        bucket,
        key,
        io.BytesIO(data),
        length=len(data),
        content_type=content_type,
    )


def get_object_sync(bucket: str, key: str) -> Tuple[bytes, str]:
    client = get_client()
    response = client.get_object(bucket, key)
    try:
        body = response.read()
        ctype = response.headers.get("Content-Type", "application/octet-stream")
        return body, ctype
    finally:
        response.close()
        response.release_conn()


def presigned_get_url(bucket: str, key: str, expires_minutes: int = 60) -> str:
    """Issue a browser-reachable presigned GET URL.

    Uses the public client so the HMAC signature is computed against
    localhost:9000 — the same host the browser will send the request to.
    """
    return get_public_client().presigned_get_object(
        bucket, key, expires=timedelta(minutes=expires_minutes)
    )
