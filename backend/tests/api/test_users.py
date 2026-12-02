import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, CVCheck, Job, User
from app.models.job import EducationLevel, JobStatus
from tests.conftest import RECRUITER_PASSWORD, LoginFn

NEW_USER = {
    "email": "Yeni@Example.com",
    "full_name": "Zeynep Yeni",
    "password": "gecici-sifre-1",
    "role": "member",
}


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", "/api/users"), ("post", "/api/users"), ("patch", "/api/users/1")],
)
def test_users_endpoints_return_403_for_recruiter(
    recruiter_client: TestClient, method: str, path: str
) -> None:
    response = recruiter_client.request(method, path, json=NEW_USER)

    assert response.status_code == 403
    assert response.json() == {"detail": "Bu işlem için yetkiniz yok"}


def test_users_endpoints_return_401_without_session(client: TestClient) -> None:
    assert client.get("/api/users").status_code == 401


def test_admin_lists_users(admin_client: TestClient, admin: User, recruiter: User) -> None:
    response = admin_client.get("/api/users")

    assert response.status_code == 200
    assert [u["id"] for u in response.json()] == [admin.id, recruiter.id]
    assert all("password_hash" not in u for u in response.json())


@pytest.mark.real_bcrypt
def test_admin_creates_user_who_can_login(admin_client: TestClient, db: Session) -> None:
    response = admin_client.post("/api/users", json=NEW_USER)

    assert response.status_code == 201
    created = response.json()
    assert created["email"] == "yeni@example.com"
    assert created["role"] == "member"
    assert created["is_active"] is True

    stored = db.get(User, created["id"])
    assert stored is not None
    assert stored.password_hash.startswith("$2b$12$")
    assert NEW_USER["password"] not in stored.password_hash

    audit_entry = db.scalars(select(AuditLog).where(AuditLog.action == "user.create")).all()[-1]
    assert audit_entry.payload == {"role": "member"}


def test_create_user_rejects_short_password(admin_client: TestClient) -> None:
    response = admin_client.post("/api/users", json={**NEW_USER, "password": "kisa12345"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "password"]
    assert "en az 10 karakter" in response.json()["detail"][0]["msg"]


def test_create_user_rejects_invalid_email(admin_client: TestClient) -> None:
    response = admin_client.post("/api/users", json={**NEW_USER, "email": "gecersiz"})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "email"]


def test_create_user_rejects_duplicate_email(admin_client: TestClient, recruiter: User) -> None:
    response = admin_client.post("/api/users", json={**NEW_USER, "email": recruiter.email.upper()})

    assert response.status_code == 409


def test_admin_changes_role(admin_client: TestClient, recruiter: User) -> None:
    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_deactivated_user_cannot_login(
    admin_client: TestClient, recruiter: User, client: TestClient
) -> None:
    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"is_active": False})
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    client.cookies.clear()
    login = client.post(
        "/api/auth/login", json={"email": recruiter.email, "password": RECRUITER_PASSWORD}
    )

    assert login.status_code == 401
    assert login.json() == {"detail": "E-posta veya şifre hatalı"}


def test_deactivation_invalidates_existing_session(
    recruiter_client: TestClient, recruiter: User, db: Session
) -> None:
    recruiter.is_active = False
    db.commit()

    assert recruiter_client.get("/api/auth/me").status_code == 401


def test_admin_cannot_deactivate_self(admin_client: TestClient, admin: User) -> None:
    response = admin_client.patch(f"/api/users/{admin.id}", json={"is_active": False})

    assert response.status_code == 400
    assert response.json() == {"detail": "Kendi hesabınızı pasifleştiremezsiniz"}


def test_admin_resets_password(
    admin_client: TestClient, recruiter: User, client: TestClient
) -> None:
    response = admin_client.patch(
        f"/api/users/{recruiter.id}", json={"password": "yeni-sifre-9876"}
    )
    assert response.status_code == 200

    client.cookies.clear()
    old = client.post(
        "/api/auth/login", json={"email": recruiter.email, "password": RECRUITER_PASSWORD}
    )
    new = client.post(
        "/api/auth/login", json={"email": recruiter.email, "password": "yeni-sifre-9876"}
    )
    assert old.status_code == 401
    assert new.status_code == 200


def test_update_unknown_user_returns_404(admin_client: TestClient) -> None:
    response = admin_client.patch("/api/users/9999", json={"role": "admin"})

    assert response.status_code == 404


# --- Admin onayının kaldırılması ve misafirler ---


def test_list_users_excludes_guests(
    admin_client: TestClient, admin: User, recruiter: User, guest: User
) -> None:
    response = admin_client.get("/api/users")

    assert [u["id"] for u in response.json()] == [admin.id, recruiter.id]
    assert all(u["is_guest"] is False for u in response.json())
    assert all("is_approved" not in u for u in response.json())


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_approve_reject_endpoints_removed(
    admin_client: TestClient, recruiter: User, action: str
) -> None:
    response = admin_client.post(f"/api/users/{recruiter.id}/{action}")

    assert response.status_code in (404, 405)


# --- Son aktif yöneticinin korunması ---


def test_last_admin_cannot_demote_self(admin_client: TestClient, admin: User) -> None:
    response = admin_client.patch(f"/api/users/{admin.id}", json={"role": "member"})

    assert response.status_code == 409
    assert response.json() == {"detail": "Sistemde en az bir aktif yönetici kalmalı"}


def test_admin_can_be_demoted_when_another_active_admin_exists(
    admin_client: TestClient, admin: User, recruiter: User
) -> None:
    admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})

    response = admin_client.patch(f"/api/users/{admin.id}", json={"role": "member"})

    assert response.status_code == 200
    assert response.json()["role"] == "member"


def test_inactive_admins_do_not_count_as_remaining_admins(
    admin_client: TestClient, admin: User, recruiter: User
) -> None:
    # İkinci admin pasif olduğu sürece son aktif admin yine korunur.
    admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})
    admin_client.patch(f"/api/users/{recruiter.id}", json={"is_active": False})

    response = admin_client.patch(f"/api/users/{admin.id}", json={"role": "member"})

    assert response.status_code == 409


def test_other_admin_cannot_deactivate_last_active_admin(
    admin_client: TestClient, admin: User, recruiter: User, login: LoginFn, db: Session
) -> None:
    admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})
    second = login(recruiter.email, RECRUITER_PASSWORD)
    # İlk admin pasifleştirilince ikinci admin son aktif admin olur.
    assert second.patch(f"/api/users/{admin.id}", json={"is_active": False}).status_code == 200

    db.expire_all()
    assert second.patch(f"/api/users/{recruiter.id}", json={"role": "member"}).status_code == 409


def _add_job(db: Session, owner: User) -> None:
    db.add(
        Job(
            title="Eski ilan",
            required_skills=["Python"],
            min_education=EducationLevel.NONE,
            status=JobStatus.OPEN,
            created_by=owner.id,
        )
    )
    db.commit()


DATA_OWNER_CONFLICT = (
    "Verisi olan kullanıcı yönetici yapılamaz; önce ilanları aktarın (transfer-jobs)"
)


def _add_cv_check(db: Session, owner: User) -> None:
    db.add(
        CVCheck(
            owner_id=owner.id,
            title="Hedef iş",
            required_skills=["Python"],
            min_education=EducationLevel.NONE,
            original_filename="cv.pdf",
            stored_path="x.pdf",
            file_hash="a" * 64,
            cv_text="metin",
        )
    )
    db.commit()


def test_member_with_jobs_cannot_become_admin(
    admin_client: TestClient, db: Session, recruiter: User
) -> None:
    _add_job(db, recruiter)

    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})

    assert response.status_code == 409
    assert response.json()["detail"] == DATA_OWNER_CONFLICT
    db.refresh(recruiter)
    assert recruiter.role.value == "member"


def test_member_with_cv_checks_cannot_become_admin(
    admin_client: TestClient, db: Session, seeker: User
) -> None:
    _add_cv_check(db, seeker)

    response = admin_client.patch(f"/api/users/{seeker.id}", json={"role": "admin"})

    assert response.status_code == 409
    assert response.json()["detail"] == DATA_OWNER_CONFLICT


def test_member_with_jobs_can_still_be_deactivated(
    admin_client: TestClient, db: Session, recruiter: User
) -> None:
    _add_job(db, recruiter)

    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"is_active": False})

    assert response.status_code == 200


def test_member_with_jobs_other_updates_ok(
    admin_client: TestClient, db: Session, recruiter: User
) -> None:
    _add_job(db, recruiter)

    response = admin_client.patch(
        f"/api/users/{recruiter.id}", json={"role": "member", "full_name": "Yeni Ad"}
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Yeni Ad"


def test_member_without_data_becomes_admin(admin_client: TestClient, recruiter: User) -> None:
    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"role": "admin"})

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


@pytest.mark.parametrize("role", ["recruiter", "seeker"])
def test_old_roles_rejected(admin_client: TestClient, recruiter: User, role: str) -> None:
    response = admin_client.patch(f"/api/users/{recruiter.id}", json={"role": role})

    assert response.status_code == 422


def test_admin_cannot_update_guest_404(admin_client: TestClient, guest: User, db: Session) -> None:
    # Misafirler listede görünmez; yönetilebilir hesap değildir (gizli bağlantıyla admin olmasın).
    response = admin_client.patch(f"/api/users/{guest.id}", json={"role": "admin"})

    assert response.status_code == 404
    db.expire_all()
    refreshed = db.get(User, guest.id)
    assert refreshed is not None and refreshed.role.value == "member"
