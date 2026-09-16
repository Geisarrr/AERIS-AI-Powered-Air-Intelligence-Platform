from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import settings
from app.models.user import User
from app.repositories.user import UserRepository

password_hash = PasswordHash.recommended()
dummy_password_hash = password_hash.hash("aeris-dummy-password")


class AuthenticationError(ValueError):
    """Credentials are invalid, expired, malformed, or belong to an inactive user."""


class DuplicateEmailError(ValueError):
    """A registration attempted to use an existing email address."""


class AuthorizationError(PermissionError):
    """An authenticated user lacks the required role."""


class UserNotFoundError(ValueError):
    """The user or requested referenced entity was not found."""


class AuthService:
    """Own registration, password verification, JWT issuance, and RBAC checks."""

    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    async def register(self, email: str, password: str) -> User:
        normalized_email = normalize_email(email)
        if await self.repository.get_by_email(normalized_email) is not None:
            raise DuplicateEmailError("An account already exists for this email")
        return await self.repository.create(
            User(
                email=normalized_email,
                password_hash=password_hash.hash(password),
                is_active=True,
                role="viewer",
            )
        )

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.repository.get_by_email(normalize_email(email))
        if user is None:
            password_hash.verify(password, dummy_password_hash)
            raise AuthenticationError("Incorrect email or password")
        if not password_hash.verify(password, user.password_hash) or not user.is_active:
            raise AuthenticationError("Incorrect email or password")
        return user

    async def get_active_user(self, user_id: int) -> User:
        user = await self.repository.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User is inactive or no longer exists")
        return user

    async def set_role(self, user_id: int, role: str) -> User:
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError("User not found")
        return await self.repository.set_role(user, role)

    @staticmethod
    def create_access_token(user: User) -> tuple[str, datetime]:
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.access_token_expire_minutes
        )
        payload = {
            "sub": str(user.id),
            "role": user.role,
            "exp": expires_at,
            "iat": datetime.now(timezone.utc),
        }
        return (
            jwt.encode(
                payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
            ),
            expires_at,
        )

    @staticmethod
    def decode_access_token(token: str) -> int:
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
                options={"require": ["exp", "sub"]},
            )
            return int(payload["sub"])
        except (InvalidTokenError, KeyError, TypeError, ValueError) as exc:
            raise AuthenticationError("Could not validate credentials") from exc


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError("A valid email address is required")
    return email
