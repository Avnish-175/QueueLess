"""Organization counter management routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_org_admin, require_org_staff
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.schemas.organization import (
    CounterAssignStaffRequest,
    CounterCreateRequest,
    CounterResponse,
    CounterStatusUpdateRequest,
)
from app.services import organization_service

router = APIRouter(
    prefix="/organizations/{org_id}/counters", tags=["Counters"]
)


@router.get("", response_model=list[CounterResponse])
async def list_counters(
    org_id: UUID,
    _staff: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """List all counters in the organization (Staff or Admin)."""
    return await organization_service.list_organization_counters(db, org_id)


@router.post(
    "", response_model=CounterResponse, status_code=status.HTTP_201_CREATED
)
async def create_counter(
    org_id: UUID,
    payload: CounterCreateRequest,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Create a counter in the organization (Admin only)."""
    return await organization_service.create_counter(db, org_id, payload)


@router.patch("/{counter_id}/status", response_model=CounterResponse)
async def update_counter_status(
    org_id: UUID,
    counter_id: UUID,
    payload: CounterStatusUpdateRequest,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Open, pause, or close an assigned counter (Staff) or any org counter (Admin)."""
    return await organization_service.update_counter_status(
        db, org_id, counter_id, payload.status, membership
    )


@router.patch("/{counter_id}/assign-staff", response_model=CounterResponse)
async def assign_staff(
    org_id: UUID,
    counter_id: UUID,
    payload: CounterAssignStaffRequest,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Assign or unassign a staff member to a counter (Admin only)."""
    return await organization_service.assign_staff_to_counter(
        db, org_id, counter_id, payload.assigned_staff_id
    )
