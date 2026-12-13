"""User profile business logic."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.schemas.user import UserUpdateRequest


async def get_user_with_memberships(db: AsyncSession, user_id: UUID) -> User | None:
    """Fetch a user along with their organization memberships."""
    result = await db.execute(
        select(User)
        .options(selectinload(User.memberships))
        .where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def update_user_profile(
    db: AsyncSession, user: User, data: UserUpdateRequest
) -> User:
    """Update allowed profile fields for the authenticated user."""
    if data.full_name is not None:
        user.full_name = data.full_name.strip()
    if data.phone is not None:
        user.phone = data.phone.strip() if data.phone else None

    db.add(user)
    await db.commit()
    await db.refresh(user)
    return await get_user_with_memberships(db, user.id) or user
