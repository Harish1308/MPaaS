"""Read-only user endpoints (admin)."""
from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import DbSession, require_admin
from app.db.models import User
from app.schemas.user import UserRead


router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=List[UserRead],
    dependencies=[Depends(require_admin)],
)
async def list_users(db: DbSession) -> List[UserRead]:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return [UserRead.model_validate(u) for u in result.scalars().all()]
