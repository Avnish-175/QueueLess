"""Idempotent seed script for initial Indian clinic demonstration data.

Usage:
    SEED_ADMIN_EMAIL=admin@clinic.in SEED_ADMIN_PASSWORD=... python -m scripts.seed
"""

import asyncio
import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import hash_password, normalize_email
from app.db.session import AsyncSessionLocal
from app.models.organization import (
    Counter,
    CounterStatus,
    MembershipRole,
    Organization,
    OrganizationMembership,
    Service,
)
from app.models.user import User

CLINIC_SLUG = "asha-care-clinic-bengaluru"

SERVICES_DATA = [
    ("General Consultation", "GC", "Primary care and general physician consultations", 12),
    ("Blood Test", "BT", "Pathology sample collection and blood diagnostics", 8),
    ("Pharmacy", "PH", "Prescription dispensing and medication counseling", 5),
    ("Radiology", "RD", "X-ray, ultrasound, and diagnostic imaging", 15),
]

COUNTERS_DATA = [
    ("Consultation Room 1", "GC"),
    ("Phlebotomy Bay 1", "BT"),
    ("Pharmacy Desk 1", "PH"),
    ("Radiology Suite 1", "RD"),
]


async def _get_or_create_user(
    db: AsyncSession, email: str, password: str, full_name: str
) -> User:
    normalized = normalize_email(email)
    result = await db.execute(select(User).where(User.email == normalized))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            email=normalized,
            password_hash=hash_password(password),
            full_name=full_name,
            is_active=True,
        )
        db.add(user)
        await db.flush()
    return user


async def _ensure_membership(
    db: AsyncSession, user_id, org_id, role: MembershipRole
) -> None:
    result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == org_id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        db.add(
            OrganizationMembership(
                user_id=user_id,
                organization_id=org_id,
                role=role,
                is_active=True,
            )
        )
    else:
        # Explicit seeding restores the expected demo role without changing
        # the existing user's password or unrelated account data.
        membership.role = role
        membership.is_active = True
        db.add(membership)


async def seed() -> None:
    admin_email = os.getenv("SEED_ADMIN_EMAIL")
    admin_password = os.getenv("SEED_ADMIN_PASSWORD")
    if not admin_email or not admin_password:
        raise RuntimeError(
            "SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD environment variables are required."
        )

    staff_email = os.getenv("SEED_STAFF_EMAIL")
    staff_password = os.getenv("SEED_STAFF_PASSWORD")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Organization).where(Organization.slug == CLINIC_SLUG)
        )
        org = result.scalar_one_or_none()
        if org is None:
            org = Organization(
                name="Asha Care Clinic",
                slug=CLINIC_SLUG,
                description="Multi-specialty outpatient clinic in Bengaluru.",
                address="100 Feet Road, Indiranagar, Bengaluru, Karnataka",
                timezone="Asia/Kolkata",
                is_active=True,
            )
            db.add(org)
            await db.flush()

        admin_user = await _get_or_create_user(
            db, admin_email, admin_password, "Clinic Administrator"
        )
        await _ensure_membership(db, admin_user.id, org.id, MembershipRole.ADMIN)

        staff_user = None
        if staff_email and staff_password:
            staff_user = await _get_or_create_user(
                db, staff_email, staff_password, "Clinic Staff Operator"
            )
            await _ensure_membership(db, staff_user.id, org.id, MembershipRole.STAFF)

        service_by_prefix: dict[str, Service] = {}
        for name, prefix, desc, minutes in SERVICES_DATA:
            svc_res = await db.execute(
                select(Service).where(
                    Service.organization_id == org.id,
                    Service.code_prefix == prefix,
                )
            )
            svc = svc_res.scalar_one_or_none()
            if svc is None:
                svc = Service(
                    organization_id=org.id,
                    name=name,
                    code_prefix=prefix,
                    description=desc,
                    estimated_service_minutes=minutes,
                    is_active=True,
                )
                db.add(svc)
                await db.flush()
            service_by_prefix[prefix] = svc

        for counter_name, prefix in COUNTERS_DATA:
            cnt_res = await db.execute(
                select(Counter).where(
                    Counter.organization_id == org.id,
                    Counter.name == counter_name,
                )
            )
            if cnt_res.scalar_one_or_none() is None:
                db.add(
                    Counter(
                        organization_id=org.id,
                        primary_service_id=service_by_prefix[prefix].id,
                        name=counter_name,
                        status=CounterStatus.CLOSED,
                        assigned_staff_id=staff_user.id if staff_user else None,
                    )
                )

        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
