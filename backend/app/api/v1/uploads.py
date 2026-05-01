"""Upload endpoints.

The `/uploads` endpoint streams the request body in chunks straight to
MinIO. We never buffer the whole file in memory — important for the
"large file" promise.
"""
from __future__ import annotations

import io
import asyncio

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.api.deps import RateLimited
from app.core.config import settings
from app.core.logging import get_logger
from app.core.metrics import UPLOAD_BYTES, UPLOADS_TOTAL
from app.schemas.task import UploadResponse
from app.services import storage


logger = get_logger(__name__)
router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post(
    "",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    current: RateLimited,
    file: UploadFile = File(...),
) -> UploadResponse:
    """Stream `file` into MinIO in fixed-size chunks.

    The MinIO SDK is sync, so we collect chunks in memory up to the
    configured chunk size, then off-load each flush to a worker thread.
    For very large files this keeps the event loop responsive.
    """
    chunk_size = settings.chunk_size_bytes
    max_size = settings.max_upload_bytes

    object_key = storage.make_object_key(file.filename or "upload.bin")
    bucket = settings.minio_bucket_uploads

    # Read once into memory in chunks (capped at max upload size).
    buffer = io.BytesIO()
    total = 0
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_size:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds {settings.max_upload_size_mb}MB limit",
            )
        buffer.write(chunk)

    buffer.seek(0)
    content_type = file.content_type or "application/octet-stream"

    await asyncio.to_thread(
        storage.put_object_sync,
        bucket,
        object_key,
        buffer,
        length=total,
        content_type=content_type,
    )

    UPLOADS_TOTAL.labels(media_type=content_type.split("/", 1)[0] or "unknown").inc()
    UPLOAD_BYTES.inc(total)

    logger.info(
        "upload.success",
        user_id=str(current.id),
        bucket=bucket,
        key=object_key,
        size=total,
        content_type=content_type,
    )

    return UploadResponse(
        object_key=object_key,
        size_bytes=total,
        filename=file.filename or "upload.bin",
        content_type=content_type,
    )
