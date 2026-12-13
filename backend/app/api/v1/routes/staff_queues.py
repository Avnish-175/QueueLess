"""Staff token-processing routes scoped to an organization."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_org_staff
from app.db.session import get_db
from app.models.organization import OrganizationMembership
from app.schemas.staff_queue import StaffQueueSnapshotResponse, StaffTokenResponse
from app.services import staff_queue_service

router = APIRouter(
    prefix="/organizations/{org_id}",
    tags=["Staff Queue Operations"],
)


@router.post(
    "/counters/{counter_id}/call-next",
    response_model=StaffTokenResponse,
)
async def call_next(
    org_id: UUID,
    counter_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Call the next waiting token to the specified open counter."""
    return await staff_queue_service.call_next_token(
        db=db,
        org_id=org_id,
        counter_id=counter_id,
        membership=membership,
    )


@router.post(
    "/tokens/{token_id}/start-service",
    response_model=StaffTokenResponse,
)
async def start_service(
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Start serving a called token."""
    return await staff_queue_service.start_service(
        db=db,
        org_id=org_id,
        token_id=token_id,
        membership=membership,
    )


@router.post(
    "/tokens/{token_id}/complete",
    response_model=StaffTokenResponse,
)
async def complete_service(
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Mark a serving token as served."""
    return await staff_queue_service.complete_service(
        db=db,
        org_id=org_id,
        token_id=token_id,
        membership=membership,
    )


@router.post(
    "/tokens/{token_id}/skip",
    response_model=StaffTokenResponse,
)
async def skip_token(
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Skip a waiting or called token."""
    return await staff_queue_service.skip_token(
        db=db,
        org_id=org_id,
        token_id=token_id,
        membership=membership,
    )


@router.post(
    "/tokens/{token_id}/recall",
    response_model=StaffTokenResponse,
)
async def recall_token(
    org_id: UUID,
    token_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Recall a previously called token."""
    return await staff_queue_service.recall_token(
        db=db,
        org_id=org_id,
        token_id=token_id,
        membership=membership,
    )


@router.get(
    "/queue-snapshot",
    response_model=StaffQueueSnapshotResponse,
)
async def get_queue_snapshot(
    org_id: UUID,
    membership: OrganizationMembership = Depends(require_org_staff),
    db: AsyncSession = Depends(get_db),
):
    """Get today's waiting queues and active tokens for assigned counters."""
    return await staff_queue_service.get_staff_queue_snapshot(
        db=db,
        org_id=org_id,
        membership=membership,
    )
