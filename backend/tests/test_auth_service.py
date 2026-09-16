"""Regression tests for credential handling, JWTs, and production safeguards."""

from __future__ import annotations

import asyncio

import pytest

from app.core.config import Settings, settings
from app.models.user import User
from app.services.auth import AuthService, DuplicateEmailError


class InMemoryUserRepository:
    """Minimal repository double so auth tests do not alter PostgreSQL data."""

    def __init__(self) -> None:
        self.users_by_email: dict[str, User] = {}
        self.users_by_id: dict[int, User] = {}
        self.next_id = 1

    async def get_by_email(self, email: str) -> User | None:
        return self.users_by_email.get(email)

    async def get_by_id(self, user_id: int) -> User | None:
        return self.users_by_id.get(user_id)

    async def create(self, user: User) -> User:
        user.id = self.next_id
        self.next_id += 1
        self.users_by_email[user.email] = user
        self.users_by_id[user.id] = user
        return user

    async def set_role(self, user: User, role: str) -> User:
        user.role = role
        return user


def test_register_authenticate_and_decode_access_token() -> None:
    async def scenario() -> None:
        service = AuthService(InMemoryUserRepository())
        user = await service.register("  Viewer@Example.com ", "safe-password-123")

        assert user.id == 1
        assert user.email == "viewer@example.com"
        assert user.role == "viewer"
        assert user.password_hash != "safe-password-123"
        assert (
            await service.authenticate("VIEWER@example.com", "safe-password-123")
            is user
        )

        token, expires_at = service.create_access_token(user)
        assert expires_at.tzinfo is not None
        assert service.decode_access_token(token) == user.id

        with pytest.raises(DuplicateEmailError):
            await service.register("viewer@example.com", "another-safe-password")

    asyncio.run(scenario())


def test_production_requires_a_strong_non_default_jwt_secret() -> None:
    unsafe = Settings(
        database_url="postgresql+asyncpg://aeris:aeris@db:5432/aeris",
        redis_url="redis://redis:6379/0",
        environment="production",
        jwt_secret_key="development-only-change-before-production",
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        unsafe.validate_production_security()

    safe = Settings(
        database_url="postgresql+asyncpg://aeris:aeris@db:5432/aeris",
        redis_url="redis://redis:6379/0",
        environment="production",
        jwt_secret_key="a-32-character-minimum-secret-value!!",
    )
    safe.validate_production_security()


def test_access_token_rejects_an_invalid_signature() -> None:
    user = User(id=42, email="viewer@example.com", password_hash="not-used")
    token, _ = AuthService.create_access_token(user)
    original_secret = settings.jwt_secret_key
    try:
        settings.jwt_secret_key = "different-32-character-secret-value!!!"
        with pytest.raises(ValueError, match="Could not validate credentials"):
            AuthService.decode_access_token(token)
    finally:
        settings.jwt_secret_key = original_secret
