"""Authentication business logic: registration, login, refresh rotation, logout."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    normalize_email,
    verify_password,
)
from app.core.config import settings
from app.models.user import RefreshSession, User
from app.schemas.auth import RegisterRequest, TokenResponse
from app.services.user_service import get_user_with_memberships


async def _issue_token_pair(
    db: AsyncSession, user: User, *, commit: bool = True
) -> TokenResponse:
    """Create a token pair and persist only a hash of the refresh token."""
    access_token = create_access_token(user.id)
    raw_refresh = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=expires_at,
        )
    )
    await db.flush()
    if commit:
        await db.commit()
    return TokenResponse(access_token=access_token, refresh_token=raw_refresh)


async def register_user(db: AsyncSession, data: RegisterRequest) -> User:
    """Register a new ordinary customer account."""
    email = normalize_email(data.email)
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name.strip(),
        phone=data.phone.strip() if data.phone else None,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return await get_user_with_memberships(db, user.id) or user


async def authenticate_user(
    db: AsyncSession, email: str, password: str
) -> TokenResponse:
    """Verify credentials and issue access + refresh tokens."""
    normalized = normalize_email(email)
    result = await db.execute(select(User).where(User.email == normalized))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    return await _issue_token_pair(db, user)


async def refresh_tokens(db: AsyncSession, raw_refresh_token: str) -> TokenResponse:
    """Atomically rotate a refresh token; a token can be consumed only once."""
    token_hash = hash_refresh_token(raw_refresh_token)
    result = await db.execute(
        select(RefreshSession)
        .where(RefreshSession.token_hash == token_hash)
        .with_for_update()
    )
    session = result.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked refresh token.",
        )

    user_result = await db.execute(select(User).where(User.id == session.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
        )

    # The row lock serializes concurrent refresh attempts. Revocation and
    # replacement-session insertion commit together in the same transaction.
    session.revoked_at = now
    db.add(session)
    token_pair = await _issue_token_pair(db, user, commit=False)
    await db.commit()
    return token_pair


async def logout_user(
    db: AsyncSession, raw_refresh_token: str, user_id: UUID
) -> None:
    """Revoke the provided refresh session if it belongs to the user."""
    token_hash = hash_refresh_token(raw_refresh_token)
    result = await db.execute(
        select(RefreshSession).where(
            RefreshSession.token_hash == token_hash,
            RefreshSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        db.add(session)
        await db.commit()
