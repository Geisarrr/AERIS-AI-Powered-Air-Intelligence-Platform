"""Promote an existing AERIS account from a trusted backend shell."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import AsyncSessionLocal, engine
from app.repositories.user import UserRepository
from app.services.auth import normalize_email

ROLES = ("admin", "analyst", "viewer")


async def promote(email: str, role: str) -> None:
    async with AsyncSessionLocal() as session:
        repository = UserRepository(session)
        user = await repository.get_by_email(normalize_email(email))
        if user is None:
            raise ValueError(
                "User not found. Register the account before assigning a role."
            )
        await repository.set_role(user, role)
        print(f"Updated {user.email} to role={user.role}")
    await engine.dispose()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--role", choices=ROLES, default="admin")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    asyncio.run(promote(arguments.email, arguments.role))
