"""Response schemas for organization analytics."""
from datetime import date
from uuid import UUID
from pydantic import BaseModel

class AnalyticsSummaryResponse(BaseModel):
    organization_id: UUID
    date: date
    total_tokens: int
    waiting: int
    called: int
    serving: int
    served: int
    skipped: int
    cancelled: int
    average_wait_minutes: float | None
    average_service_minutes: float | None
    active_counters: int
    total_counters: int

class DailyAnalyticsPoint(BaseModel):
    date: date
    total_tokens: int
    served: int
    skipped: int
    cancelled: int
    average_wait_minutes: float | None
    average_service_minutes: float | None

class HistoricalAnalyticsResponse(BaseModel):
    organization_id: UUID
    from_date: date
    to_date: date
    days: list[DailyAnalyticsPoint]
