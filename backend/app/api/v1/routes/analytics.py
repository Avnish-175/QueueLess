"""Staff and administrator organization analytics routes."""
from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth.dependencies import require_org_admin, require_org_staff
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.schemas.analytics import AnalyticsSummaryResponse, HistoricalAnalyticsResponse
from app.services import analytics_service

router = APIRouter(prefix="/organizations/{org_id}/analytics", tags=["Organization Analytics"])

@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_summary(org_id: UUID, _membership: OrganizationMembership = Depends(require_org_staff), db: AsyncSession = Depends(get_db)):
    """Get today's organization queue and counter metrics."""
    return await analytics_service.get_analytics_summary(db, org_id)

@router.get("/historical", response_model=HistoricalAnalyticsResponse)
async def get_historical(
    org_id: UUID,
    from_date: date = Query(..., description="First business date, inclusive"),
    to_date: date = Query(..., description="Last business date, inclusive"),
    _admin: OrganizationMembership = Depends(require_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Get daily historical metrics for an admin-selected range of up to 90 days."""
    return await analytics_service.get_historical_analytics(db, org_id, from_date, to_date)
