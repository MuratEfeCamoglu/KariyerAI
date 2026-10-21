from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from app.core import db as db_module
from app.core.db import create_db_engine

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_alembic_upgrade_head_on_empty_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}")
    # env.py bağlantıyı app.core.db.engine'den alır.
    monkeypatch.setattr(db_module, "engine", engine)

    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {"users", "audit_logs", "jobs", "candidates", "applications"} <= tables


def test_is_approved_migration_keeps_existing_users_and_their_jobs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # foreign_keys=ON iken users tablosunu yeniden kuran bir migration, ona bağlı ilanlar
    # varsa DROP TABLE'da patlar; boş veritabanı testi bunu yakalamaz.
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(config, "47ea6a49099d")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role, is_active,"
                " created_at) VALUES (1, 'ik@example.com', 'Mehmet Uzman', 'x', 'recruiter',"
                " 1, '2026-10-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO jobs (id, title, department, description, required_skills,"
                " preferred_skills, min_experience_years, min_education, languages, status,"
                " created_by, created_at, updated_at) VALUES (1, 'Backend', '', '',"
                " '[\"Python\"]', '[]', 0, 'none', '[]', 'open', 1, '2026-10-01 00:00:00',"
                " '2026-10-01 00:00:00')"
            )
        )

    # Sonraki migration is_approved'u kaldırır; bu test yalnızca kendi revizyonunu sınar.
    command.upgrade(config, "e61dc97e98e3")

    with engine.connect() as conn:
        assert conn.execute(text("SELECT is_approved FROM users WHERE id = 1")).scalar() == 1
        assert conn.execute(text("SELECT created_by FROM jobs WHERE id = 1")).scalar() == 1

    command.downgrade(config, "47ea6a49099d")

    columns = {column["name"] for column in inspect(engine).get_columns("users")}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM jobs")).scalar() == 1
    engine.dispose()
    assert "is_approved" not in columns


PRE_GUEST_REVISION = "e61dc97e98e3"


def _seed_pre_guest_database(engine: Engine) -> None:
    """b799d41 şeması: ilanı ve denetim kaydı olan İK uzmanı + değerlendirmesi olan iş arayan."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role, is_active,"
                " is_approved, created_at) VALUES"
                " (1, 'ik@example.com', 'Mehmet Uzman', 'hash-ik', 'recruiter', 1, 1,"
                " '2026-10-01 00:00:00'),"
                " (2, 'aday@example.com', 'Can Aday', 'hash-aday', 'seeker', 1, 1,"
                " '2026-10-01 00:00:00'),"
                " (3, 'admin@example.com', 'Ayşe Yönetici', 'hash-admin', 'admin', 1, 1,"
                " '2026-10-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO jobs (id, title, department, description, required_skills,"
                " preferred_skills, min_experience_years, min_education, languages, status,"
                " created_by, created_at, updated_at) VALUES (1, 'Backend', '', '',"
                " '[\"Python\"]', '[]', 0, 'none', '[]', 'open', 1, '2026-10-01 00:00:00',"
                " '2026-10-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO audit_logs (id, actor_id, action, entity_type, entity_id, payload,"
                " created_at) VALUES (1, 1, 'job.create', 'job', 1, '{}',"
                " '2026-10-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO cv_checks (id, owner_id, title, job_text, required_skills,"
                " preferred_skills, min_experience_years, min_education, languages,"
                " original_filename, stored_path, file_hash, cv_text, parse_status,"
                " score_status, created_at, updated_at) VALUES (1, 2, 'Hedef', '',"
                " '[\"Python\"]', '[]', 0, 'none', '[]', 'cv.pdf', 'x.pdf', :hash, 'metin',"
                " 'done', 'done', '2026-10-01 00:00:00', '2026-10-01 00:00:00')"
            ),
            {"hash": "a" * 64},
        )


def test_guest_migration_on_populated_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(config, PRE_GUEST_REVISION)
    _seed_pre_guest_database(engine)

    command.upgrade(config, "head")

    columns = {c["name"]: c for c in inspect(engine).get_columns("users")}
    assert "is_approved" not in columns
    assert columns["email"]["nullable"] and columns["password_hash"]["nullable"]
    assert {"access_key_hash", "last_seen_at"} <= set(columns)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT id, email, password_hash, role FROM users ORDER BY id")
        ).all()
        assert [tuple(r) for r in rows] == [
            (1, "ik@example.com", "hash-ik", "member"),
            (2, "aday@example.com", "hash-aday", "member"),
            (3, "admin@example.com", "hash-admin", "admin"),
        ]
        assert conn.execute(text("SELECT created_by FROM jobs")).scalar() == 1
        assert conn.execute(text("SELECT owner_id FROM cv_checks")).scalar() == 2
        assert conn.execute(text("SELECT actor_id FROM audit_logs")).scalar() == 1
        assert conn.execute(text("PRAGMA foreign_key_check")).all() == []

    command.downgrade(config, PRE_GUEST_REVISION)

    columns = {c["name"]: c for c in inspect(engine).get_columns("users")}
    assert "access_key_hash" not in columns and "last_seen_at" not in columns
    assert not columns["email"]["nullable"]
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, role, is_approved FROM users ORDER BY id")).all()
        assert [tuple(r) for r in rows] == [(1, "recruiter", 1), (2, "seeker", 1), (3, "admin", 1)]
        assert conn.execute(text("SELECT count(*) FROM jobs")).scalar() == 1
        assert conn.execute(text("SELECT count(*) FROM cv_checks")).scalar() == 1
        assert conn.execute(text("SELECT count(*) FROM audit_logs")).scalar() == 1
    engine.dispose()


def test_guest_migration_downgrade_refuses_guest_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}")
    monkeypatch.setattr(db_module, "engine", engine)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(config, "head")
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (id, email, full_name, password_hash, role, is_active,"
                " created_at) VALUES (1, NULL, '', NULL, 'member', 1, '2026-10-01 00:00:00')"
            )
        )

    with pytest.raises(RuntimeError, match="misafir"):
        command.downgrade(config, PRE_GUEST_REVISION)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM users")).scalar() == 1
    engine.dispose()
