"""Pydantic v2 schemas for queues, digital tokens, and queue status."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.queue import QueueStatus, TokenStatus


class QueueJoinRequest(BaseModel):
    organization_id: UUID
    service_id: UUID


class TokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    queue_id: UUID
    token_number: int
    token_code: str
    status: TokenStatus
    position: int | None = None
    joined_at: datetime


class TokenDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    queue_id: UUID
    organization_id: UUID
    service_id: UUID
    service_name: str
    token_number: int
    token_code: str
    status: TokenStatus
    position: int | None = None
    joined_at: datetime
    called_at: datetime | None = None
    service_started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None


class ActiveTokenListResponse(BaseModel):
    tokens: list[TokenDetailResponse]


class TokenCancelResponse(BaseModel):
    id: UUID
    token_code: str
    status: TokenStatus
    cancelled_at: datetime


class QueueServiceSummary(BaseModel):
    id: UUID
    name: str
    code_prefix: str
    estimated_service_minutes: int


class QueueStatusResponse(BaseModel):
    queue_id: UUID
    organization_id: UUID
    queue_date: date
    status: QueueStatus
    service: QueueServiceSummary
    total_waiting: int
    my_token_number: int | None = None
    my_token_code: str | None = None
    my_position: int | None = None
