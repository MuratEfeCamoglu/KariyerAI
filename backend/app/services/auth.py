from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, ConflictError, TooManyRequestsError
from app.core.security import (
    generate_access_key,
    guest_rate_limiter,
    hash_access_key,
    hash_password,
    login_rate_limiter,
    register_rate_limiter,
    verify_password_or_dummy,
)
from app.models.user import User, UserRole
from app.services import audit, users

INVALID_CREDENTIALS = "E-posta veya şifre hatalı"
INVALID_ACCESS_KEY = "Bağlantı geçersiz ya da yenilenmiş"
TOO_MANY_LOGINS = "Çok fazla başarısız giriş denemesi. Lütfen bir dakika sonra tekrar deneyin."


def authenticate(db: Session, *, email: str, password: str, client_key: str) -> User:
    if login_rate_limiter.is_blocked(client_key):
        raise TooManyRequestsError(TOO_MANY_LOGINS)

    user = db.scalar(select(User).where(User.email == email.lower()))
    password_ok = verify_password_or_dummy(password, user.password_hash if user else None)
    # Pasif kullanıcıya da aynı genel mesaj: hangi hesapların var olduğu sızmasın.
    if user is None or not password_ok or not user.is_active:
        login_rate_limiter.record_failure(client_key)
        raise AuthenticationError(INVALID_CREDENTIALS)
    audit.record(db, actor_id=user.id, action="auth.login", entity_type="user", entity_id=user.id)
    db.commit()
    return user


def register(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    client_key: str,
    guest: User | None = None,
) -> User:
    """Yeni hesap açar; misafir oturumundaysa o misafiri yerinde hesaba çevirir."""
    if register_rate_limiter.is_blocked(client_key):
        raise TooManyRequestsError(
            "Çok fazla kayıt denemesi. Lütfen bir dakika sonra tekrar deneyin."
        )
    register_rate_limiter.record_failure(client_key)
    if guest is not None:
        return _claim_guest(db, guest, email=email, full_name=full_name, password=password)
    return users.create_user(
        db,
        email=email,
        full_name=full_name,
        password=password,
        role=UserRole.MEMBER,
        actor_id=None,
    )


def _claim_guest(db: Session, guest: User, *, email: str, full_name: str, password: str) -> User:
    # Aynı satır kalır: ilanlar ve değerlendirmeler sahiplik değişmeden hesaba geçer.
    users.ensure_email_available(db, email)
    guest.email = email.lower()
    guest.full_name = full_name
    guest.password_hash = hash_password(password)
    guest.access_key_hash = None
    audit.record(db, actor_id=guest.id, action="user.claim", entity_type="user", entity_id=guest.id)
    db.commit()
    return guest


def create_guest(db: Session, *, client_key: str) -> tuple[User, str]:
    if guest_rate_limiter.is_blocked(client_key):
        raise TooManyRequestsError(
            "Bu ağdan çok fazla çalışma alanı açıldı. Lütfen bir saat sonra tekrar deneyin."
        )
    guest_rate_limiter.record_failure(client_key)
    access_key = generate_access_key()
    user = User(
        email=None,
        full_name="",
        password_hash=None,
        role=UserRole.MEMBER,
        is_active=True,
        access_key_hash=hash_access_key(access_key),
    )
    db.add(user)
    db.flush()
    audit.record(
        db, actor_id=user.id, action="user.guest_create", entity_type="user", entity_id=user.id
    )
    db.commit()
    return user, access_key


def authenticate_access_key(db: Session, *, access_key: str, client_key: str) -> User:
    # Anahtar tahmini de parola denemesidir; giriş sayacını paylaşır.
    if login_rate_limiter.is_blocked(client_key):
        raise TooManyRequestsError(TOO_MANY_LOGINS)
    user = db.scalar(select(User).where(User.access_key_hash == hash_access_key(access_key)))
    if user is None or not user.is_active or not user.is_guest or user.role != UserRole.MEMBER:
        login_rate_limiter.record_failure(client_key)
        raise AuthenticationError(INVALID_ACCESS_KEY)
    audit.record(db, actor_id=user.id, action="auth.login", entity_type="user", entity_id=user.id)
    db.commit()
    return user


def rotate_access_key(db: Session, user: User) -> str:
    if not user.is_guest:
        raise ConflictError("Hesabı olan kullanıcının çalışma alanı bağlantısı yoktur")
    access_key = generate_access_key()
    user.access_key_hash = hash_access_key(access_key)
    audit.record(
        db, actor_id=user.id, action="user.access_key_rotate", entity_type="user", entity_id=user.id
    )
    db.commit()
    return access_key
