"""Pydantic schemas for organizations, services, and counters."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.organization import CounterStatus


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None
    address: str | None
    timezone: str
    is_active: bool
    created_at: datetime


class ServiceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    code_prefix: str = Field(..., min_length=1, max_length=10)
    description: str | None = Field(default=None, max_length=1000)
    estimated_service_minutes: int = Field(default=10, ge=1, le=240)
    is_active: bool = True


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    code_prefix: str | None = Field(default=None, min_length=1, max_length=10)
    description: str | None = Field(default=None, max_length=1000)
    estimated_service_minutes: int | None = Field(default=None, ge=1, le=240)
    is_active: bool | None = None


class ServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    code_prefix: str
    description: str | None
    estimated_service_minutes: int
    is_active: bool
    created_at: datetime


class CounterCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    primary_service_id: UUID | None = None
    status: CounterStatus = CounterStatus.CLOSED
    assigned_staff_id: UUID | None = None


class CounterStatusUpdateRequest(BaseModel):
    status: CounterStatus


class CounterAssignStaffRequest(BaseModel):
    assigned_staff_id: UUID | None = None


class CounterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    primary_service_id: UUID | None
    name: str
    status: CounterStatus
    assigned_staff_id: UUID | None
    created_at: datetime
