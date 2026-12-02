import hashlib
import secrets
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings

BCRYPT_COST = 12
ACCESS_TOKEN_TTL = timedelta(hours=8)
# Misafirin hesabı olmadığından oturum düşerse çalışma alanına yalnızca gizli bağlantıyla döner.
GUEST_TOKEN_TTL = timedelta(days=30)
JWT_ALGORITHM = "HS256"
AUTH_COOKIE_NAME = "access_token"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=BCRYPT_COST)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


# Bilinmeyen e-postada da bcrypt çalıştırılır; yanıt süresinden kayıtlı e-posta anlaşılmasın.
_DUMMY_HASH = hash_password("timing-equalizer-password")


def verify_password_or_dummy(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        verify_password(password, _DUMMY_HASH)
        return False
    return verify_password(password, password_hash)


def create_access_token(
    user_id: int, now: datetime | None = None, ttl: timedelta = ACCESS_TOKEN_TTL
) -> str:
    issued_at = now or datetime.now(UTC)
    payload = {"sub": str(user_id), "iat": issued_at, "exp": issued_at + ttl}
    secret = get_settings().jwt_secret.get_secret_value()
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token_claims(token: str) -> tuple[int, datetime] | None:
    """Geçerli token'daki (kullanıcı id'si, verilme zamanı); süresi dolmuş/bozuk token için None."""
    secret = get_settings().jwt_secret.get_secret_value()
    try:
        payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
        return int(payload["sub"]), datetime.fromtimestamp(int(payload["iat"]), UTC)
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def decode_access_token(token: str) -> int | None:
    """Geçerli token'daki kullanıcı id'sini döner; süresi dolmuş/bozuk token için None."""
    claims = decode_access_token_claims(token)
    return claims[0] if claims else None


def generate_access_key() -> str:
    return secrets.token_urlsafe(32)


def hash_access_key(access_key: str) -> str:
    # Anahtar 256 bit rastgele olduğundan yavaş hash gerekmez; özet aramaya da izin verir.
    return hashlib.sha256(access_key.encode()).hexdigest()


class LoginRateLimiter:
    """IP başına kayan pencerede başarısız giriş sayacı (tek süreç, bellek içi — ISKELET §5)."""

    def __init__(self, max_failures: int = 10, window_seconds: float = 60.0) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        attempts = self._failures.setdefault(key, deque())
        while attempts and now - attempts[0] >= self.window_seconds:
            attempts.popleft()
        return attempts

    def is_blocked(self, key: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._lock:
            return len(self._prune(key, current)) >= self.max_failures

    def record_failure(self, key: str, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        with self._lock:
            self._prune(key, current).append(current)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()


login_rate_limiter = LoginRateLimiter()
# Herkese açık kayıt ucu: başarılı ya da başarısız her deneme sayılır (toplu hesap açmayı keser).
register_rate_limiter = LoginRateLimiter(max_failures=5)
# Misafir açma herkese açık: her açılış sayılır.
guest_rate_limiter = LoginRateLimiter(max_failures=10, window_seconds=3600.0)


IP_QUOTA_MESSAGE = "Bu ağdan bugün çok fazla istek geldi. Lütfen yarın tekrar deneyin."


class IpQuota:
    """IP başına kayan pencerede kullanım kotası (bellek içi; IP ne DB'ye ne loga yazılır).

    Hesapsız kullanımda kullanıcı başına sınır yeni misafir açılarak aşılabildiği için LLM
    kotası ağ başına da korunur.
    """

    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._usage: dict[str, deque[tuple[float, int]]] = {}
        self._lock = threading.Lock()

    def _used(self, key: str, now: float) -> int:
        entries = self._usage.setdefault(key, deque())
        while entries and now - entries[0][0] >= self.window_seconds:
            entries.popleft()
        return sum(amount for _, amount in entries)

    def allows(self, key: str, amount: int, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._lock:
            return self._used(key, current) + amount <= self.limit

    def record(self, key: str, amount: int, now: float | None = None) -> None:
        if amount <= 0:
            return
        current = time.monotonic() if now is None else now
        with self._lock:
            self._used(key, current)
            self._usage[key].append((current, amount))

    def reset(self) -> None:
        with self._lock:
            self._usage.clear()


DAY_SECONDS = 24 * 3600.0
upload_ip_quota = IpQuota(limit=200, window_seconds=DAY_SECONDS)
cv_check_ip_quota = IpQuota(limit=20, window_seconds=DAY_SECONDS)
