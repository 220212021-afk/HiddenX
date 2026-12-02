import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt, hash_email, normalize_email
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserStatus
from app.schemas.auth import LoginIn, RegisterIn
from app.utils.anon_id import generate_anon_id

_DUMMY_PASSWORD_HASH = hash_password(
    "invalid-password-used-to-hide-unknown-account-timing"
)


async def register(db: AsyncSession, data: RegisterIn) -> User:
    email_hash = hash_email(data.email)

    existing = await db.scalar(select(User.id).where(User.email_hash == email_hash))
    if existing is not None:
        raise ConflictError("Email Sudah terdaftar", code="EMAIL_TAKEN")

    username = data.username.strip()

    for _ in range(5):
        anon_id = generate_anon_id()
        taken = await db.scalar(select(User.id).where(User.anon_id == anon_id))
        if taken is None:
            user = User(
                anon_id=anon_id,
                email_enc=encrypt(normalize_email(data.email)),
                email_hash=email_hash,
                username_asli_enc=encrypt(username),
                password_hash=hash_password(data.password),
            )

            db.add(user)
            try:
                await db.commit()
            except IntegrityError:
                await db.rollback()
                existing = await db.scalar(
                    select(User.id).where(User.email_hash == email_hash)
                )
                if existing is not None:
                    raise ConflictError(
                        "Email Sudah terdaftar", code="EMAIL_TAKEN"
                    )
                continue

            await db.refresh(user)
            return user

    raise ConflictError(
        "gagal membuat anon id, silakan coba lagi", code="ANON_ID_UNAVAILABLE"
    )


async def login(
    db: AsyncSession, data: LoginIn
) -> tuple[str, str, datetime]:
    user = await db.scalar(
        select(User).where(User.email_hash == hash_email(data.email))
    )

    if user is None:
        verify_password(data.password, _DUMMY_PASSWORD_HASH)
        raise UnauthorizedError("Email atau password salah", code="INVALID_CREDENTIALS")

    if user.status != UserStatus.active:
        raise ForbiddenError("Akun tidak aktif", code="ACCOUNT_SUSPENDED")

    if not verify_password(data.password, user.password_hash):
        raise UnauthorizedError(
            "Email atau password salah", code="INVALID_CREDENTIALS"
        )

    access_token = create_access_token(user.id, user.anon_id, user.role.value)
    refresh_token, refresh_expires_at = create_refresh_token(user.id)
    refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=refresh_expires_at,
        )
    )
    await db.commit()
    await db.refresh(user)
    return access_token, refresh_token, refresh_expires_at
