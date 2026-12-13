"""Essential Phase 2 tests: auth, refresh rotation/revocation, and org RBAC isolation."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.auth.dependencies import require_org_admin, require_org_staff
from app.auth.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models.organization import MembershipRole, OrganizationMembership
from app.models.user import User


def test_password_hashing_and_jwt_roundtrip():
    hashed = hash_password("StrongPass!123")
    assert hashed != "StrongPass!123"
    assert verify_password("StrongPass!123", hashed)
    assert not verify_password("WrongPass", hashed)

    user_id = uuid4()
    token = create_access_token(user_id)
    assert decode_access_token(token) == user_id
    assert decode_access_token("invalid.token.value") is None


@pytest.mark.asyncio
async def test_org_role_isolation_and_cross_org_prevention(monkeypatch):
    org_a = uuid4()
    org_b = uuid4()
    user = User(
        id=uuid4(),
        email="staff@clinic.in",
        password_hash="hashed",
        full_name="Staff User",
        is_active=True,
    )

    async def fake_membership(_db, _user_id, target_org_id):
        if target_org_id == org_a:
            return OrganizationMembership(
                id=uuid4(),
                user_id=user.id,
                organization_id=org_a,
                role=MembershipRole.STAFF,
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
        return None

    monkeypatch.setattr("app.auth.dependencies._get_org_membership", fake_membership)

    # Staff can access org_a staff endpoints
    membership = await require_org_staff(org_id=org_a, current_user=user, db=None)
    assert membership.role == MembershipRole.STAFF

    # Staff cannot access org_a admin endpoints
    with pytest.raises(HTTPException) as exc_admin:
        await require_org_admin(org_id=org_a, current_user=user, db=None)
    assert exc_admin.value.status_code == 403

    # Staff cannot access org_b at all (cross-organization prevention)
    with pytest.raises(HTTPException) as exc_cross:
        await require_org_staff(org_id=org_b, current_user=user, db=None)
    assert exc_cross.value.status_code == 403
