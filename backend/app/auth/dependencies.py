"""FastAPI authentication and organization-scoped RBAC dependencies."""

from uuid import UUID

from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import decode_access_token
from app.db.session import get_db
from app.models.organization import MembershipRole, OrganizationMembership
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve and validate the current authenticated user from the JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )

    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
        )
    return user


async def get_current_customer(
    current_user: User = Depends(get_current_user),
) -> User:
    """Any active authenticated user has customer-level access."""
    return current_user


async def _get_org_membership(
    db: AsyncSession,
    user_id: UUID,
    org_id: UUID,
) -> OrganizationMembership | None:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


async def require_org_staff(
    org_id: UUID = Path(..., description="Target organization ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrganizationMembership:
    """Require an active staff or admin membership in the target organization."""
    membership = await _get_org_membership(db, current_user.id, org_id)
    if membership is None or membership.role not in (
        MembershipRole.STAFF,
        MembershipRole.ADMIN,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or admin membership required for this organization.",
        )
    return membership


async def require_org_admin(
    org_id: UUID = Path(..., description="Target organization ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrganizationMembership:
    """Require an active admin membership in the target organization."""
    membership = await _get_org_membership(db, current_user.id, org_id)
    if membership is None or membership.role != MembershipRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin membership required for this organization.",
        )
    return membership
