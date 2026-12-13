"""Organization discovery routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_org_admin
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.schemas.organization import (
    OrganizationMemberResponse,
    OrganizationResponse,
    StaffAddRequest,
)
from app.services import organization_service

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("", response_model=list[OrganizationResponse])
async def list_organizations(db: AsyncSession = Depends(get_db)):
    """List all active organizations."""
    return await organization_service.list_active_organizations(db)


@router.get("/{org_id}", response_model=OrganizationResponse)
async def get_organization(org_id: UUID, db: AsyncSession = Depends(get_db)):
    """Retrieve details for an active organization."""
    return await organization_service.get_organization_by_id(db, org_id)


@router.get("/{org_id}/staff", response_model=list[OrganizationMemberResponse])
async def list_staff_members(
    org_id: UUID,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all staff and admin members of the organization (Admin only)."""
    return await organization_service.list_organization_members(db, org_id)


@router.post(
    "/{org_id}/staff",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_staff_member(
    org_id: UUID,
    payload: StaffAddRequest,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Add an existing registered user as STAFF by email (Admin only)."""
    return await organization_service.add_staff_member_by_email(
        db, org_id, payload.email
    )


@router.patch(
    "/{org_id}/staff/{user_id}/deactivate",
    response_model=OrganizationMemberResponse,
)
async def deactivate_staff_member(
    org_id: UUID,
    user_id: UUID,
    admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate an organization membership (Admin only)."""
    return await organization_service.deactivate_organization_member(
        db, org_id, user_id, admin.user_id
    )


@router.patch(
    "/{org_id}/staff/{user_id}/reactivate",
    response_model=OrganizationMemberResponse,
)
async def reactivate_staff_member(
    org_id: UUID,
    user_id: UUID,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reactivate an inactive organization membership (Admin only)."""
    return await organization_service.reactivate_organization_member(
        db, org_id, user_id
    )
