from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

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

    command.upgrade(config, "head")

    with engine.connect() as conn:
        assert conn.execute(text("SELECT is_approved FROM users WHERE id = 1")).scalar() == 1
        assert conn.execute(text("SELECT created_by FROM jobs WHERE id = 1")).scalar() == 1

    command.downgrade(config, "47ea6a49099d")

    columns = {column["name"] for column in inspect(engine).get_columns("users")}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM jobs")).scalar() == 1
    engine.dispose()
    assert "is_approved" not in columns
