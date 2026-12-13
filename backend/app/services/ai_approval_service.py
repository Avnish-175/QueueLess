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
_TOOL_ARGUMENT_KEYS = {
    "call_next_token": {"organization_id", "counter_id"},
    "start_token_service": {"organization_id", "token_id"},
    "complete_token_service": {"organization_id", "token_id"},
    "skip_token": {"organization_id", "token_id"},
    "recall_token": {"organization_id", "token_id"},
}


def _validated_arguments(tool_name: str, arguments: dict) -> dict:
    """Validate exact argument keys and UUID values before persisting or executing."""
    expected = _TOOL_ARGUMENT_KEYS.get(tool_name)
    if tool_name not in MUTATION_TOOLS or expected is None:
        raise HTTPException(status_code=400, detail="Unsupported mutation tool.")
    if not isinstance(arguments, dict) or set(arguments) != expected:
        raise HTTPException(status_code=400, detail="Invalid arguments for mutation tool.")
    validated = {}
    for key in expected:
        try:
            validated[key] = str(UUID(str(arguments[key])))
        except (ValueError, TypeError, AttributeError) as exc:
            raise HTTPException(
                status_code=400, detail="Mutation tool arguments must contain valid UUIDs."
            ) from exc
    return validated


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
    validated = _validated_arguments(tool_name, arguments)
    if UUID(validated["organization_id"]) != organization_id:
        raise HTTPException(status_code=400, detail="Organization context does not match action.")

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
        arguments=validated,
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


async def _execute_approved_action(
    db: AsyncSession,
    approval: AIActionApproval,
    membership: OrganizationMembership,
):
    args = _validated_arguments(approval.tool_name, approval.arguments or {})
    org_id = approval.organization_id
    if approval.tool_name == "call_next_token":
        return await staff_queue_service.call_next_token(
            db, org_id, UUID(args["counter_id"]), membership
        )
    if approval.tool_name == "start_token_service":
        return await staff_queue_service.start_service(
            db, org_id, UUID(args["token_id"]), membership
        )
    if approval.tool_name == "complete_token_service":
        return await staff_queue_service.complete_service(
            db, org_id, UUID(args["token_id"]), membership
        )
    if approval.tool_name == "skip_token":
        return await staff_queue_service.skip_token(
            db, org_id, UUID(args["token_id"]), membership
        )
    if approval.tool_name == "recall_token":
        return await staff_queue_service.recall_token(
            db, org_id, UUID(args["token_id"]), membership
        )
    raise HTTPException(status_code=400, detail="Unsupported tool in approval record.")


async def resolve_approval(
    db: AsyncSession,
    approval_id: UUID,
    user_id: UUID,
    approve: bool,
) -> tuple[AIActionApproval, dict | None]:
    """Claim approval under lock before invoking queue services that commit internally."""
    result = await db.execute(
        select(AIActionApproval)
        .where(AIActionApproval.id == approval_id)
        .with_for_update()
    )
    approval = result.scalar_one_or_none()
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if approval.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="You can only resolve your own approval requests."
        )
    if approval.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"Approval request is already '{approval.status.value}'.",
        )

    now = utc_now()
    if now >= approval.expires_at:
        approval.status = ApprovalStatus.EXPIRED
        approval.resolved_at = now
        await db.commit()
        raise HTTPException(status_code=410, detail="Approval request has expired.")

    if not approve:
        approval.status = ApprovalStatus.REJECTED
        approval.resolved_at = now
        await db.commit()
        await db.refresh(approval)
        return approval, None

    if approval.organization_id is None:
        raise HTTPException(status_code=400, detail="Approval is missing organization context.")

    membership = await _get_active_org_membership(db, user_id, approval.organization_id)
    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="Active organization membership required to execute this action.",
        )

    # Claim and commit while holding the row lock. Queue services commit their own
    # transactions, so this durable claim prevents a concurrent resolver from replaying
    # the same action after those internal commits release the original lock.
    approval.status = ApprovalStatus.APPROVED
    approval.resolved_at = now
    await db.commit()

    try:
        token = await _execute_approved_action(db, approval, membership)
    except Exception:
        # A failed action is terminal; do not make it retryable and risk replaying a
        # mutation whose database commit may have succeeded before an exception.
        current = await db.get(AIActionApproval, approval_id)
        if current is not None:
            current.status = ApprovalStatus.FAILED
            current.resolved_at = utc_now()
            await db.commit()
        raise

    current = await db.get(AIActionApproval, approval_id)
    if current is not None:
        current.status = ApprovalStatus.EXECUTED
        current.resolved_at = utc_now()
        await db.commit()
        await db.refresh(current)
        approval = current

    return approval, {
        "token_id": str(token.id),
        "token_code": token.token_code,
        "status": token.status.value,
    }
