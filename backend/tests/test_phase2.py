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


def test_counter_creation_requires_primary_service_id():
    from pydantic import ValidationError

    from app.schemas.organization import CounterCreateRequest

    with pytest.raises(ValidationError):
        CounterCreateRequest(name="Consultation Room 2")


@pytest.mark.asyncio
async def test_refresh_token_rotation_locks_and_rejects_reuse():
    from types import SimpleNamespace

    from app.services.auth_service import refresh_tokens

    user_id = uuid4()
    now = datetime.now(timezone.utc)
    existing_session = SimpleNamespace(
        user_id=user_id,
        revoked_at=None,
        expires_at=now + timedelta(days=1),
    )
    user = SimpleNamespace(id=user_id, is_active=True)

    class Result:
        def __init__(self, value):
            self.value = value

        def scalar_one_or_none(self):
            return self.value

    class FakeDB:
        def __init__(self):
            self.results = [existing_session, user, existing_session]
            self.statements = []
            self.added = []
            self.commit_count = 0

        async def execute(self, statement):
            self.statements.append(statement)
            return Result(self.results.pop(0))

        def add(self, value):
            self.added.append(value)

        async def flush(self):
            return None

        async def commit(self):
            self.commit_count += 1

    db = FakeDB()
    token_pair = await refresh_tokens(db, "test-refresh-token-value")

    assert token_pair.access_token
    assert token_pair.refresh_token
    assert existing_session.revoked_at is not None
    assert db.statements[0]._for_update_arg is not None
    assert db.commit_count == 1

    with pytest.raises(HTTPException) as exc:
        await refresh_tokens(db, "test-refresh-token-value")
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_seed_reactivates_existing_membership_without_touching_user_password():
    from types import SimpleNamespace

    from app.models.organization import MembershipRole
    from scripts.seed import _ensure_membership

    user_id = uuid4()
    org_id = uuid4()
    membership = SimpleNamespace(
        user_id=user_id,
        organization_id=org_id,
        role=MembershipRole.STAFF,
        is_active=False,
    )

    class Result:
        def scalar_one_or_none(self):
            return membership

    class FakeDB:
        def __init__(self):
            self.added = []

        async def execute(self, _statement):
            return Result()

        def add(self, value):
            self.added.append(value)

    db = FakeDB()
    await _ensure_membership(db, user_id, org_id, MembershipRole.ADMIN)

    assert membership.is_active is True
    assert membership.role == MembershipRole.ADMIN
    assert db.added == [membership]


@pytest.mark.asyncio
async def test_seed_does_not_replace_existing_user_password():
    from types import SimpleNamespace

    from scripts.seed import _get_or_create_user

    existing_user = SimpleNamespace(
        id=uuid4(),
        email="admin@clinic.in",
        password_hash="existing-argon2-hash",
        full_name="Existing Admin",
        is_active=True,
    )

    class Result:
        def scalar_one_or_none(self):
            return existing_user

    class FakeDB:
        def __init__(self):
            self.added = []

        async def execute(self, _statement):
            return Result()

        def add(self, value):
            self.added.append(value)

    db = FakeDB()
    returned = await _get_or_create_user(
        db, "ADMIN@CLINIC.IN", "new-seed-password", "Clinic Administrator"
    )

    assert returned is existing_user
    assert existing_user.password_hash == "existing-argon2-hash"
    assert db.added == []


def test_production_settings_reject_development_secret():
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", SECRET_KEY="change-this-in-production")
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            SECRET_KEY="development-only-placeholder-do-not-use-in-production",
            DEBUG=False,
        )

    settings = Settings(
        APP_ENV="production",
        SECRET_KEY="a-secure-production-secret-key-with-more-than-32-chars",
        DEBUG=False,
    )
    assert settings.APP_ENV == "production"
