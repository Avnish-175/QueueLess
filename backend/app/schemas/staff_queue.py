"""Pydantic v2 schemas for staff queue and token processing operations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.queue import TokenStatus


class StaffTokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    queue_id: UUID
    counter_id: UUID | None
    token_number: int
    token_code: str
    status: TokenStatus
    joined_at: datetime
    called_at: datetime | None = None
    service_started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
