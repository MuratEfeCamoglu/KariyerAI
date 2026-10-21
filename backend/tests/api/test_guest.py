import hashlib
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AUTH_COOKIE_NAME, GUEST_TOKEN_TTL, create_access_token
from app.main import app
from app.models import AuditLog, User, UserRole
from tests.conftest import RECRUITER_PASSWORD

INVALID_LINK = "Bağlantı geçersiz ya da yenilenmiş"
JOB = {"title": "Backend Geliştirici", "required_skills": ["Python"]}


def _start_guest(client: TestClient) -> tuple[int, str]:
    response = client.post("/api/auth/guest")
    assert response.status_code == 201, response.text
    body = response.json()
    return body["user"]["id"], body["access_key"]


def _other_client() -> TestClient:
    # Ayrı cookie kavanozu = başka cihaz; bağımlılık geçersiz kılmaları uygulamada paylaşılır.
    return TestClient(app)


def test_guest_opens_member_workspace_with_session(client: TestClient) -> None:
    response = client.post("/api/auth/guest")

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["is_guest"] is True
    assert body["user"]["role"] == "member"
    assert body["user"]["email"] is None
    assert len(body["access_key"]) >= 43
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


def test_guest_access_key_is_stored_only_as_hash(client: TestClient, db: Session) -> None:
    user_id, key = _start_guest(client)

    row = db.execute(select(User.__table__).where(User.id == user_id)).one()
    assert row.access_key_hash == hashlib.sha256(key.encode()).hexdigest()
    assert key not in [str(value) for value in row]


def test_access_key_opens_same_workspace_on_another_device(client: TestClient) -> None:
    user_id, key = _start_guest(client)
    job_id = client.post("/api/jobs", json=JOB).json()["id"]

    other = _other_client()
    response = other.post("/api/auth/access-key", json={"access_key": key})

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert [job["id"] for job in other.get("/api/jobs").json()] == [job_id]


def test_invalid_access_key_401(client: TestClient) -> None:
    response = client.post("/api/auth/access-key", json={"access_key": "x" * 43})

    assert response.status_code == 401
    assert response.json()["detail"] == INVALID_LINK


def test_invalid_access_keys_share_login_rate_limit(client: TestClient) -> None:
    for _ in range(10):
        client.post("/api/auth/access-key", json={"access_key": "x" * 43})

    assert client.post("/api/auth/access-key", json={"access_key": "x" * 43}).status_code == 429


def test_rotate_invalidates_old_key(client: TestClient) -> None:
    _, old_key = _start_guest(client)

    response = client.post("/api/auth/access-key/rotate")

    assert response.status_code == 200
    new_key = response.json()["access_key"]
    assert new_key != old_key
    assert (
        _other_client().post("/api/auth/access-key", json={"access_key": old_key}).status_code
        == 401
    )
    assert (
        _other_client().post("/api/auth/access-key", json={"access_key": new_key}).status_code
        == 200
    )


def test_account_cannot_rotate_409(recruiter_client: TestClient) -> None:
    assert recruiter_client.post("/api/auth/access-key/rotate").status_code == 409


def test_guest_when_already_signed_in_409(client: TestClient) -> None:
    _start_guest(client)

    response = client.post("/api/auth/guest")

    assert response.status_code == 409
    assert response.json()["detail"] == "Zaten bir oturumunuz var"


def test_guest_creation_limited_per_ip(client: TestClient) -> None:
    for _ in range(10):
        _start_guest(client)
        client.cookies.clear()

    assert client.post("/api/auth/guest").status_code == 429


def test_register_converts_guest_and_keeps_data(client: TestClient) -> None:
    user_id, key = _start_guest(client)
    job_id = client.post("/api/jobs", json=JOB).json()["id"]

    response = client.post(
        "/api/auth/register",
        json={"email": "yeni@example.com", "full_name": "Yeni Kişi", "password": "cok-gizli-sifre"},
    )

    assert response.status_code == 201
    assert response.json()["id"] == user_id
    assert response.json()["is_guest"] is False
    assert [job["id"] for job in client.get("/api/jobs").json()] == [job_id]
    assert _other_client().post("/api/auth/access-key", json={"access_key": key}).status_code == 401
    client.cookies.clear()
    login = client.post(
        "/api/auth/login", json={"email": "yeni@example.com", "password": "cok-gizli-sifre"}
    )
    assert login.status_code == 200
    assert login.json()["id"] == user_id


def test_register_guest_with_taken_email_409(client: TestClient, recruiter: User) -> None:
    _start_guest(client)

    response = client.post(
        "/api/auth/register",
        json={"email": recruiter.email, "full_name": "Yeni Kişi", "password": RECRUITER_PASSWORD},
    )

    assert response.status_code == 409


def test_guest_cookie_lasts_30_days_account_cookie_8_hours(
    client: TestClient, recruiter: User
) -> None:
    guest = client.post("/api/auth/guest")
    assert "Max-Age=2592000" in guest.headers["set-cookie"]
    client.cookies.clear()

    login = client.post(
        "/api/auth/login", json={"email": recruiter.email, "password": RECRUITER_PASSWORD}
    )
    assert "Max-Age=28800" in login.headers["set-cookie"]


def test_old_guest_cookie_is_refreshed(client: TestClient, guest: User) -> None:
    issued = datetime.now(UTC) - timedelta(days=2)
    client.cookies.set(AUTH_COOKIE_NAME, create_access_token(guest.id, issued, GUEST_TOKEN_TTL))

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert "Max-Age=2592000" in response.headers["set-cookie"]


def test_fresh_guest_cookie_is_not_rewritten(client: TestClient, guest: User) -> None:
    client.cookies.set(AUTH_COOKIE_NAME, create_access_token(guest.id, ttl=GUEST_TOKEN_TTL))

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert "set-cookie" not in response.headers


def test_last_seen_at_is_recorded(client: TestClient, db: Session) -> None:
    user_id, _ = _start_guest(client)

    client.get("/api/auth/me")

    db.expire_all()
    user = db.get(User, user_id)
    assert user is not None and user.last_seen_at is not None


def test_guest_audit_payloads_never_contain_key(client: TestClient, db: Session) -> None:
    _, key = _start_guest(client)
    new_key = client.post("/api/auth/access-key/rotate").json()["access_key"]
    client.post(
        "/api/auth/register",
        json={"email": "yeni@example.com", "full_name": "Yeni Kişi", "password": "cok-gizli-sifre"},
    )

    logs = list(db.scalars(select(AuditLog)))
    actions = {log.action for log in logs}
    assert {"user.guest_create", "user.access_key_rotate", "user.claim"} <= actions
    for log in logs:
        assert key not in str(log.payload) and new_key not in str(log.payload)


def test_access_key_never_opens_admin_session(client: TestClient, db: Session) -> None:
    _, key = _start_guest(client)
    user = db.scalars(select(User).where(User.email.is_(None))).one()
    user.role = UserRole.ADMIN
    db.commit()

    response = _other_client().post("/api/auth/access-key", json={"access_key": key})

    assert response.status_code == 401
