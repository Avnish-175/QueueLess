"""Organization service management routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_org_admin
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.schemas.organization import (
    ServiceCreateRequest,
    ServiceResponse,
    ServiceUpdateRequest,
)
from app.services import organization_service

router = APIRouter(
    prefix="/organizations/{org_id}/services", tags=["Services"]
)


@router.get("", response_model=list[ServiceResponse])
async def list_services(org_id: UUID, db: AsyncSession = Depends(get_db)):
    """List active public services for an organization."""
    return await organization_service.list_organization_services(db, org_id)


@router.post(
    "", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED
)
async def create_service(
    org_id: UUID,
    payload: ServiceCreateRequest,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Create a new service in the organization (Admin only)."""
    return await organization_service.create_service(db, org_id, payload)


@router.patch("/{service_id}", response_model=ServiceResponse)
async def update_service(
    org_id: UUID,
    service_id: UUID,
    payload: ServiceUpdateRequest,
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing service in the organization (Admin only)."""
    return await organization_service.update_service(db, org_id, service_id, payload)
