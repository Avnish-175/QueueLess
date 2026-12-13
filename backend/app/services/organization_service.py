"""Business logic for organizations, services, and counters."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import (
    Counter,
    CounterStatus,
    MembershipRole,
    Organization,
    OrganizationMembership,
    Service,
)
from app.schemas.organization import (
    CounterCreateRequest,
    ServiceCreateRequest,
    ServiceUpdateRequest,
)


async def list_active_organizations(db: AsyncSession) -> list[Organization]:
    result = await db.execute(
        select(Organization)
        .where(Organization.is_active.is_(True))
        .order_by(Organization.name)
    )
    return list(result.scalars().all())


async def get_organization_by_id(
    db: AsyncSession, org_id: UUID
) -> Organization:
    result = await db.execute(
        select(Organization).where(
            Organization.id == org_id, Organization.is_active.is_(True)
        )
    )
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )
    return org


async def list_organization_services(
    db: AsyncSession, org_id: UUID, active_only: bool = True
) -> list[Service]:
    await get_organization_by_id(db, org_id)
    stmt = select(Service).where(Service.organization_id == org_id)
    if active_only:
        stmt = stmt.where(Service.is_active.is_(True))
    stmt = stmt.order_by(Service.name)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_service(
    db: AsyncSession, org_id: UUID, data: ServiceCreateRequest
) -> Service:
    await get_organization_by_id(db, org_id)
    service = Service(
        organization_id=org_id,
        name=data.name.strip(),
        code_prefix=data.code_prefix.strip().upper(),
        description=data.description.strip() if data.description else None,
        estimated_service_minutes=data.estimated_service_minutes,
        is_active=data.is_active,
    )
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


async def update_service(
    db: AsyncSession,
    org_id: UUID,
    service_id: UUID,
    data: ServiceUpdateRequest,
) -> Service:
    result = await db.execute(
        select(Service).where(
            Service.id == service_id, Service.organization_id == org_id
        )
    )
    service = result.scalar_one_or_none()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found in this organization.",
        )

    if data.name is not None:
        service.name = data.name.strip()
    if data.code_prefix is not None:
        service.code_prefix = data.code_prefix.strip().upper()
    if data.description is not None:
        service.description = data.description.strip() if data.description else None
    if data.estimated_service_minutes is not None:
        service.estimated_service_minutes = data.estimated_service_minutes
    if data.is_active is not None:
        service.is_active = data.is_active

    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


async def _validate_service_belongs_to_org(
    db: AsyncSession, org_id: UUID, service_id: UUID
) -> None:
    result = await db.execute(
        select(Service.id).where(
            Service.id == service_id, Service.organization_id == org_id
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Primary service does not belong to this organization.",
        )


async def _validate_staff_belongs_to_org(
    db: AsyncSession, org_id: UUID, staff_user_id: UUID
) -> None:
    result = await db.execute(
        select(OrganizationMembership.id).where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == staff_user_id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned staff member does not belong to this organization.",
        )


async def list_organization_counters(
    db: AsyncSession, org_id: UUID
) -> list[Counter]:
    await get_organization_by_id(db, org_id)
    result = await db.execute(
        select(Counter)
        .where(Counter.organization_id == org_id)
        .order_by(Counter.name)
    )
    return list(result.scalars().all())


async def create_counter(
    db: AsyncSession, org_id: UUID, data: CounterCreateRequest
) -> Counter:
    await get_organization_by_id(db, org_id)
    await _validate_service_belongs_to_org(db, org_id, data.primary_service_id)
    if data.assigned_staff_id is not None:
        await _validate_staff_belongs_to_org(db, org_id, data.assigned_staff_id)

    counter = Counter(
        organization_id=org_id,
        primary_service_id=data.primary_service_id,
        name=data.name.strip(),
        status=data.status,
        assigned_staff_id=data.assigned_staff_id,
    )
    db.add(counter)
    await db.commit()
    await db.refresh(counter)
    return counter


async def update_counter_status(
    db: AsyncSession,
    org_id: UUID,
    counter_id: UUID,
    new_status: CounterStatus,
    membership: OrganizationMembership,
) -> Counter:
    result = await db.execute(
        select(Counter).where(
            Counter.id == counter_id, Counter.organization_id == org_id
        )
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Counter not found in this organization.",
        )

    if (
        membership.role != MembershipRole.ADMIN
        and counter.assigned_staff_id != membership.user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to manage this counter.",
        )

    counter.status = new_status
    db.add(counter)
    await db.commit()
    await db.refresh(counter)
    return counter


async def assign_staff_to_counter(
    db: AsyncSession,
    org_id: UUID,
    counter_id: UUID,
    staff_user_id: UUID | None,
) -> Counter:
    result = await db.execute(
        select(Counter).where(
            Counter.id == counter_id, Counter.organization_id == org_id
        )
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Counter not found in this organization.",
        )

    if staff_user_id is not None:
        await _validate_staff_belongs_to_org(db, org_id, staff_user_id)

    counter.assigned_staff_id = staff_user_id
    db.add(counter)
    await db.commit()
    await db.refresh(counter)
    return counter
