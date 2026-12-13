"""Organization discovery routes."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.organization import OrganizationResponse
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
