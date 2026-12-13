"""Business logic for organizations, services, and counters."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import normalize_email
from app.models.organization import (
    Counter,
    CounterStatus,
    MembershipRole,
    Organization,
    OrganizationMembership,
    Service,
)
from app.models.user import User
from app.schemas.organization import (
    AssignedCounterSummary,
    CounterCreateRequest,
    OrganizationMemberResponse,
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


async def _build_member_response(
    db: AsyncSession, membership: OrganizationMembership, user: User
) -> OrganizationMemberResponse:
    cnt_res = await db.execute(
        select(Counter)
        .where(
            Counter.organization_id == membership.organization_id,
            Counter.assigned_staff_id == user.id,
        )
        .order_by(Counter.name)
    )
    assigned = [
        AssignedCounterSummary(id=c.id, name=c.name, status=c.status)
        for c in cnt_res.scalars().all()
    ]
    return OrganizationMemberResponse(
        membership_id=membership.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=membership.role,
        is_active=membership.is_active,
        created_at=membership.created_at,
        assigned_counters=assigned,
    )


async def list_organization_members(
    db: AsyncSession, org_id: UUID
) -> list[OrganizationMemberResponse]:
    """List all staff/admin members of an organization with assigned counters."""
    await get_organization_by_id(db, org_id)
    rows = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, OrganizationMembership.user_id == User.id)
            .where(OrganizationMembership.organization_id == org_id)
            .order_by(OrganizationMembership.is_active.desc(), User.full_name.asc())
        )
    ).all()

    counters = (
        await db.execute(
            select(Counter)
            .where(
                Counter.organization_id == org_id,
                Counter.assigned_staff_id.is_not(None),
            )
            .order_by(Counter.name)
        )
    ).scalars().all()

    counters_by_staff: dict[UUID, list[AssignedCounterSummary]] = {}
    for cnt in counters:
        if cnt.assigned_staff_id is not None:
            counters_by_staff.setdefault(cnt.assigned_staff_id, []).append(
                AssignedCounterSummary(id=cnt.id, name=cnt.name, status=cnt.status)
            )

    return [
        OrganizationMemberResponse(
            membership_id=membership.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=membership.role,
            is_active=membership.is_active,
            created_at=membership.created_at,
            assigned_counters=counters_by_staff.get(user.id, []),
        )
        for membership, user in rows
    ]


async def _get_locked_organization(
    db: AsyncSession, org_id: UUID
) -> Organization:
    """Lock the active Organization row to serialize membership mutations."""
    result = await db.execute(
        select(Organization)
        .where(Organization.id == org_id, Organization.is_active.is_(True))
        .with_for_update()
    )
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )
    return org


async def add_staff_member_by_email(
    db: AsyncSession, org_id: UUID, email: str
) -> OrganizationMemberResponse:
    """Add an existing registered user as STAFF (or reactivate an inactive membership)."""
    await _get_locked_organization(db, org_id)
    normalized = normalize_email(email)
    user = (
        await db.execute(select(User).where(User.email == normalized))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active registered user found with this email address.",
        )

    stmt = (
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == user.id,
        )
        .with_for_update()
    )
    membership = (await db.execute(stmt)).scalar_one_or_none()

    if membership is not None:
        if membership.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already an active member of this organization.",
            )
        membership.is_active = True
        if membership.role != MembershipRole.ADMIN:
            membership.role = MembershipRole.STAFF
        db.add(membership)
        await db.commit()
        await db.refresh(membership)
        return await _build_member_response(db, membership, user)

    try:
        async with db.begin_nested():
            membership = OrganizationMembership(
                user_id=user.id,
                organization_id=org_id,
                role=MembershipRole.STAFF,
                is_active=True,
            )
            db.add(membership)
            await db.flush()
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already has a membership in this organization.",
        ) from exc

    await db.commit()
    await db.refresh(membership)
    return await _build_member_response(db, membership, user)


async def deactivate_organization_member(
    db: AsyncSession, org_id: UUID, target_user_id: UUID, actor_user_id: UUID
) -> OrganizationMemberResponse:
    """Deactivate an organization membership without deleting the underlying user."""
    await _get_locked_organization(db, org_id)
    row = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, OrganizationMembership.user_id == User.id)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == target_user_id,
            )
            .with_for_update(of=OrganizationMembership)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization membership not found.",
        )

    membership, user = row
    if not membership.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Membership is already inactive.",
        )

    if (
        target_user_id == actor_user_id
        and membership.role == MembershipRole.ADMIN
    ):
        other_admins = (
            await db.execute(
                select(func.count(OrganizationMembership.id)).where(
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.role == MembershipRole.ADMIN,
                    OrganizationMembership.is_active.is_(True),
                    OrganizationMembership.user_id != actor_user_id,
                )
            )
        ).scalar_one()
        if other_admins == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate the only active administrator of the organization.",
            )

    membership.is_active = False
    db.add(membership)
    await db.execute(
        update(Counter)
        .where(
            Counter.organization_id == org_id,
            Counter.assigned_staff_id == target_user_id,
        )
        .values(assigned_staff_id=None)
    )
    await db.commit()
    await db.refresh(membership)
    return await _build_member_response(db, membership, user)


async def reactivate_organization_member(
    db: AsyncSession, org_id: UUID, target_user_id: UUID
) -> OrganizationMemberResponse:
    """Reactivate an inactive organization membership."""
    await _get_locked_organization(db, org_id)
    row = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, OrganizationMembership.user_id == User.id)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == target_user_id,
            )
            .with_for_update(of=OrganizationMembership)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization membership not found.",
        )

    membership, user = row
    if membership.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Membership is already active.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Underlying user account is inactive.",
        )

    membership.is_active = True
    db.add(membership)
    await db.commit()
    await db.refresh(membership)
    return await _build_member_response(db, membership, user)
