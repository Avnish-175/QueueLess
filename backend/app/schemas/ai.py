"""Pydantic v2 schemas for AI assistant chat and action approvals."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.ai import ApprovalStatus


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class PendingApprovalSummary(BaseModel):
    approval_id: str
    tool_name: str
    arguments: dict = Field(default_factory=dict)
    status: str
    expires_at: str


class AIChatResponse(BaseModel):
    reply: str
    pending_approvals: list[PendingApprovalSummary] = Field(default_factory=list)


class AIApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    organization_id: UUID | None
    tool_name: str
    arguments: dict
    status: ApprovalStatus
    created_at: datetime
    expires_at: datetime
    resolved_at: datetime | None = None


class AIApprovalResolveRequest(BaseModel):
    approve: bool


class AIApprovalResolveResponse(BaseModel):
    approval: AIApprovalResponse
    execution_result: dict | None = None
