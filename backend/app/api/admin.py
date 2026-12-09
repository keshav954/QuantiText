"""
Admin/Upload router — /api/v1/admin.

POST /admin/upload                — upload CSV/Excel file
POST /admin/upload/preview        — preview auto-detected columns
POST /admin/upload/validate       — validate data before loading
POST /admin/upload/confirm        — load validated data into schema
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis, require_role
from app.core.audit import get_client_ip, log_audit
from app.models.user import User
from app.schemas.upload import (
    UploadConfirmRequest,
    UploadPreviewRequest,
    UploadPreviewResponse,
    UploadResult,
    UploadValidationResult,
)
from app.services import upload_service

router = APIRouter(prefix="/admin", tags=["admin"])

_CHUNK_SIZE = 1024 * 1024  # 1 MB


@router.post(
    "/upload",
    dependencies=[Depends(require_role("manager"))],
)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
) -> dict:
    """
    Upload a CSV or Excel file for data onboarding.
    Streams chunks up to MAX_UPLOAD_BYTES and isolates files per organization.
    """
    from app.core.rate_limit import enforce_rate_limit

    await enforce_rate_limit(
        redis,
        key=f"upload:{current_user.org_id}:{current_user.id}",
        max_requests=10,
        window_seconds=3600,
        message="Upload rate limit exceeded. Please try again later.",
    )

    chunks: list[bytes] = []
    total_size = 0
    while chunk := await file.read(_CHUNK_SIZE):
        total_size += len(chunk)
        if total_size > upload_service.MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds {upload_service.MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    stored_name = await upload_service.save_upload(
        current_user.org_id,
        file.filename or "upload.csv",
        content,
    )

    await log_audit(
        db,
        action="upload",
        resource="data_file",
        resource_id=stored_name,
        user_id=current_user.id,
        org_id=current_user.org_id,
        ip_address=get_client_ip(request),
        details={"size_bytes": len(content)},
    )

    return {"filename": stored_name, "size_bytes": len(content)}


@router.post(
    "/upload/preview",
    response_model=UploadPreviewResponse,
    dependencies=[Depends(require_role("manager"))],
)
async def preview_upload(
    body: UploadPreviewRequest,
    current_user: User = Depends(get_current_user),
) -> UploadPreviewResponse:
    """Preview auto-detected column mappings and sample data (org-scoped)."""
    result = await upload_service.preview_upload(current_user.org_id, body.filename)
    return UploadPreviewResponse(**result)


@router.post(
    "/upload/validate",
    response_model=UploadValidationResult,
    dependencies=[Depends(require_role("manager"))],
)
async def validate_upload(
    body: UploadConfirmRequest,
    current_user: User = Depends(get_current_user),
) -> UploadValidationResult:
    """Validate uploaded data against the target schema (org-scoped)."""
    result = await upload_service.validate_upload(
        current_user.org_id,
        body.filename,
        [m.model_dump() for m in body.mappings],
    )
    return UploadValidationResult(**result)


@router.post(
    "/upload/confirm",
    response_model=UploadResult,
    dependencies=[Depends(require_role("manager"))],
)
async def confirm_upload(
    body: UploadConfirmRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> UploadResult:
    """Load validated data into the standard schema."""
    result = await upload_service.load_upload(
        db,
        org_id=current_user.org_id,
        filename=body.filename,
        mappings=[m.model_dump() for m in body.mappings],
        replace_existing=body.replace_existing,
    )

    if result.get("success"):
        try:
            keys = [
                k async for k in redis.scan_iter(match=f"kpi:{current_user.org_id}:*", count=100)
            ]
            if keys:
                await redis.delete(*keys)
        except Exception:
            pass

    await log_audit(
        db,
        action="data_load",
        resource="data_file",
        resource_id=body.filename,
        user_id=current_user.id,
        org_id=current_user.org_id,
        ip_address=get_client_ip(request),
        details={
            "rows_loaded": result["rows_loaded"],
            "products_created": result["products_created"],
            "replace_existing": body.replace_existing,
        },
    )

    return UploadResult(**result)
