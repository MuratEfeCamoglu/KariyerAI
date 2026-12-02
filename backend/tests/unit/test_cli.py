from collections.abc import Iterator

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.models import Job, User, UserRole
from app.storage.files import FileStorage


@pytest.fixture(autouse=True)
def _use_test_db(monkeypatch: pytest.MonkeyPatch, session_factory: sessionmaker[Session]) -> None:
    monkeypatch.setattr(cli, "SessionLocal", session_factory)


def _fake_getpass(answers: list[str]) -> Iterator[str]:
    return iter(answers)


@pytest.mark.real_bcrypt
def test_create_admin_prompts_hidden_password_and_creates_admin(
    monkeypatch: pytest.MonkeyPatch, db: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _fake_getpass(["kisa", "guclu-sifre-123", "guclu-sifre-123"])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))

    exit_code = cli.main(["create-admin", "--email", "admin@example.com"])

    assert exit_code == 0
    user = db.scalars(select(User)).one()
    assert user.email == "admin@example.com"
    assert user.role == UserRole.ADMIN
    assert user.password_hash.startswith("$2b$12$")
    output = capsys.readouterr()
    assert "en az 10 karakter" in output.err
    assert "guclu-sifre-123" not in output.out + output.err


def test_create_admin_retries_when_confirmation_differs(
    monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    answers = _fake_getpass(
        ["guclu-sifre-123", "farkli-sifre-1", "guclu-sifre-123", "guclu-sifre-123"]
    )
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))

    assert cli.main(["create-admin", "--email", "admin@example.com"]) == 0
    assert db.scalars(select(User)).one().role == UserRole.ADMIN


def test_create_admin_fails_for_existing_email(
    monkeypatch: pytest.MonkeyPatch, admin: User
) -> None:
    answers = _fake_getpass(["guclu-sifre-123", "guclu-sifre-123"])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))

    assert cli.main(["create-admin", "--email", admin.email]) == 1


def test_bootstrap_admin_creates_admin_from_env(
    monkeypatch: pytest.MonkeyPatch, db: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "ilk@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "guclu-sifre-123")

    assert cli.main(["bootstrap-admin"]) == 0

    user = db.scalars(select(User)).one()
    assert (user.email, user.role) == ("ilk@example.com", UserRole.ADMIN)
    output = capsys.readouterr()
    assert "guclu-sifre-123" not in output.out + output.err


def test_bootstrap_admin_skips_when_admin_exists(
    monkeypatch: pytest.MonkeyPatch, db: Session, admin: User
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "baska@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "guclu-sifre-123")

    assert cli.main(["bootstrap-admin"]) == 0

    assert [user.email for user in db.scalars(select(User))] == [admin.email]


def test_bootstrap_admin_without_env_does_not_block_startup(
    monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)

    assert cli.main(["bootstrap-admin"]) == 0
    assert db.scalars(select(User)).first() is None


def test_bootstrap_admin_rejects_short_password(
    monkeypatch: pytest.MonkeyPatch, db: Session
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "ilk@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "kisa")

    assert cli.main(["bootstrap-admin"]) == 1
    assert db.scalars(select(User)).first() is None


@pytest.fixture
def _demo_storage(monkeypatch: pytest.MonkeyPatch, storage: FileStorage) -> None:
    monkeypatch.setattr(cli, "get_storage", lambda: storage)


@pytest.mark.usefixtures("_demo_storage")
def test_bootstrap_demo_does_nothing_without_demo_mode(
    monkeypatch: pytest.MonkeyPatch, db: Session, admin: User
) -> None:
    monkeypatch.delenv("DEMO_MODE", raising=False)

    assert cli.main(["bootstrap-demo"]) == 0
    assert db.scalars(select(Job)).first() is None


@pytest.mark.usefixtures("_demo_storage")
def test_bootstrap_demo_seeds_empty_db_and_creates_demo_recruiter(
    monkeypatch: pytest.MonkeyPatch, db: Session, admin: User
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("DEMO_EMAIL", "demo@example.com")
    monkeypatch.setenv("DEMO_PASSWORD", "demo-sifre-123")

    assert cli.main(["bootstrap-demo"]) == 0

    demo_user = db.scalars(select(User).where(User.email == "demo@example.com")).one()
    assert demo_user.role == UserRole.RECRUITER
    assert len(db.scalars(select(Job)).all()) == 1


@pytest.mark.usefixtures("_demo_storage")
def test_bootstrap_demo_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, db: Session, admin: User
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("DEMO_EMAIL", "demo@example.com")
    monkeypatch.setenv("DEMO_PASSWORD", "demo-sifre-123")

    assert cli.main(["bootstrap-demo"]) == 0
    assert cli.main(["bootstrap-demo"]) == 0

    assert len(db.scalars(select(Job)).all()) == 1
    assert len(db.scalars(select(User).where(User.email == "demo@example.com")).all()) == 1
