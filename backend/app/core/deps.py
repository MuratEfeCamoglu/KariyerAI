from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AuthenticationError, PermissionDeniedError, TooManyRequestsError
from app.core.security import (
    ACCESS_TOKEN_TTL,
    AUTH_COOKIE_NAME,
    GUEST_TOKEN_TTL,
    IP_QUOTA_MESSAGE,
    IpQuota,
    create_access_token,
    decode_access_token_claims,
)
from app.models.user import User, UserRole

DbSession = Annotated[Session, Depends(get_db)]

GUEST_COOKIE_REFRESH_AFTER = timedelta(days=1)
LAST_SEEN_RESOLUTION = timedelta(hours=1)


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def ensure_ip_quota(quota: IpQuota, request: Request, amount: int) -> None:
    if not quota.allows(client_key(request), amount):
        raise TooManyRequestsError(IP_QUOTA_MESSAGE)


def set_session_cookie(response: Response, user: User) -> None:
    ttl = GUEST_TOKEN_TTL if user.is_guest else ACCESS_TOKEN_TTL
    response.set_cookie(
        AUTH_COOKIE_NAME,
        create_access_token(user.id, ttl=ttl),
        max_age=int(ttl.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        path="/",
    )


def _session_user(db: Session, access_token: str | None) -> tuple[User, datetime] | None:
    claims = decode_access_token_claims(access_token) if access_token else None
    if claims is None:
        return None
    user = db.get(User, claims[0])
    # Pasifleştirilen kullanıcının elindeki token da hemen geçersiz olmalı (F2).
    if user is None or not user.is_active:
        return None
    return user, claims[1]


def get_current_user(
    db: DbSession,
    response: Response,
    access_token: Annotated[str | None, Cookie(alias=AUTH_COOKIE_NAME)] = None,
) -> User:
    session = _session_user(db, access_token)
    if session is None:
        raise AuthenticationError("Oturum açmanız gerekiyor")
    user, issued_at = session
    now = datetime.now(UTC)
    # Kullanılan misafir çalışma alanı 30 günlük süre dolmadan düşmesin; günde bir yenilenir.
    if user.is_guest and now - issued_at > GUEST_COOKIE_REFRESH_AFTER:
        set_session_cookie(response, user)
    # Saklama süresi bu alana bakar; her istekte yazmamak için saatlik çözünürlük yeterli.
    if user.last_seen_at is None or now - user.last_seen_at > LAST_SEEN_RESOLUTION:
        user.last_seen_at = now
        db.commit()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    db: DbSession,
    access_token: Annotated[str | None, Cookie(alias=AUTH_COOKIE_NAME)] = None,
) -> User | None:
    session = _session_user(db, access_token)
    return session[0] if session else None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != UserRole.ADMIN:
        raise PermissionDeniedError("Bu işlem için yetkiniz yok")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def require_member(user: CurrentUser) -> User:
    """İlan ve CV değerlendirme uçları member'ındır; admin yalnızca hesapları yönetir (403)."""
    if user.role != UserRole.MEMBER:
        raise PermissionDeniedError("Bu işlem için yetkiniz yok")
    return user


MemberUser = Annotated[User, Depends(require_member)]
