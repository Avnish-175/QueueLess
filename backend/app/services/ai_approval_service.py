"""Persistent AI action approval service with row-level locking and revalidation."""

from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.tool_registry import MUTATION_TOOLS
from app.db.base import utc_now
from app.models.ai import AIActionApproval, ApprovalStatus
from app.models.organization import OrganizationMembership
from app.services import staff_queue_service

APPROVAL_TTL_MINUTES = 5


async def _get_active_org_membership(
    db: AsyncSession, user_id: UUID, organization_id: UUID
) -> OrganizationMembership | None:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


async def create_pending_approval(
    db: AsyncSession,
    user_id: UUID,
    organization_id: UUID,
    tool_name: str,
    arguments: dict,
) -> AIActionApproval:
    """Create a pending 5-minute approval request for an allow-listed mutation."""
    if tool_name not in MUTATION_TOOLS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported mutation tool.",
        )

    membership = await _get_active_org_membership(db, user_id, organization_id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or admin organization membership required.",
        )

    now = utc_now()
    approval = AIActionApproval(
        user_id=user_id,
        organization_id=organization_id,
        tool_name=tool_name,
        arguments=arguments,
        status=ApprovalStatus.PENDING,
        created_at=now,
        expires_at=now + timedelta(minutes=APPROVAL_TTL_MINUTES),
    )
    db.add(approval)
    await db.commit()
    await db.refresh(approval)
    return approval


async def list_user_approvals(
    db: AsyncSession, user_id: UUID
) -> list[AIActionApproval]:
    """List AI action approvals belonging to the authenticated user."""
    result = await db.execute(
        select(AIActionApproval)
        .where(AIActionApproval.user_id == user_id)
        .order_by(AIActionApproval.created_at.desc())
        .limit(50)
    )
    return list(result.scalars().all())


async def resolve_approval(
    db: AsyncSession,
    approval_id: UUID,
    user_id: UUID,
    approve: bool,
) -> tuple[AIActionApproval, dict | None]:
    """Approve or reject a pending AI action with row-level locking."""
    result = await db.execute(
        select(AIActionApproval)
        .where(AIActionApproval.id == approval_id)
        .with_for_update()
    )
    approval = result.scalar_one_or_none()
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )

    if approval.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only resolve your own approval requests.",
        )

    if approval.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request is already '{approval.status.value}'.",
        )

    now = utc_now()
    if now > approval.expires_at:
        approval.status = ApprovalStatus.EXPIRED
        approval.resolved_at = now
        await db.commit()
        await db.refresh(approval)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Approval request has expired.",
        )

    if not approve:
        approval.status = ApprovalStatus.REJECTED
        approval.resolved_at = now
        await db.commit()
        await db.refresh(approval)
        return approval, None

    if approval.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approval is missing organization context.",
        )

    membership = await _get_active_org_membership(
        db, user_id, approval.organization_id
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active organization membership required to execute this action.",
        )

    args = approval.arguments or {}
    org_id = approval.organization_id

    if approval.tool_name == "call_next_token":
        token = await staff_queue_service.call_next_token(
            db, org_id, UUID(args["counter_id"]), membership
        )
    elif approval.tool_name == "start_token_service":
        token = await staff_queue_service.start_service(
            db, org_id, UUID(args["token_id"]), membership
        )
    elif approval.tool_name == "complete_token_service":
        token = await staff_queue_service.complete_service(
            db, org_id, UUID(args["token_id"]), membership
        )
    elif approval.tool_name == "skip_token":
        token = await staff_queue_service.skip_token(
            db, org_id, UUID(args["token_id"]), membership
        )
    elif approval.tool_name == "recall_token":
        token = await staff_queue_service.recall_token(
            db, org_id, UUID(args["token_id"]), membership
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported tool in approval record.",
        )

    approval.status = ApprovalStatus.EXECUTED
    approval.resolved_at = utc_now()
    await db.commit()
    await db.refresh(approval)

    return approval, {
        "token_id": str(token.id),
        "token_code": token.token_code,
        "status": token.status.value,
    }
