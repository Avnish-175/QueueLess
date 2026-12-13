"""Controlled AI assistant chat and action approval routes."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ai_service import run_ai_chat
from app.auth.dependencies import get_current_user
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai import (
    AIApprovalResolveRequest,
    AIApprovalResolveResponse,
    AIApprovalResponse,
    AIChatRequest,
    AIChatResponse,
)
from app.services import ai_approval_service

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.post(
    "/chat",
    response_model=AIChatResponse,
    dependencies=[Depends(rate_limit("ai_chat", max_requests=20, window_seconds=60))],
)
async def ai_chat(
    payload: AIChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Send a message to the local QueueLess AI assistant."""
    return await run_ai_chat(db=db, user=current_user, user_message=payload.message)


@router.get("/approvals", response_model=list[AIApprovalResponse])
async def list_approvals(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List AI action approval requests belonging to the authenticated user."""
    return await ai_approval_service.list_user_approvals(db, current_user.id)


@router.post(
    "/approvals/{approval_id}/resolve",
    response_model=AIApprovalResolveResponse,
)
async def resolve_approval(
    approval_id: UUID,
    payload: AIApprovalResolveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Explicitly approve or reject a pending AI-proposed mutation."""
    approval, result = await ai_approval_service.resolve_approval(
        db=db,
        approval_id=approval_id,
        user_id=current_user.id,
        approve=payload.approve,
    )
    return AIApprovalResolveResponse(approval=approval, execution_result=result)
