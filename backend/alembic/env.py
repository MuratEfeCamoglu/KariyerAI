from logging.config import fileConfig
from typing import Any

from alembic import context
from alembic.autogenerate.api import AutogenContext
from sqlalchemy import Connection

from app.core.db import UTCDateTime, engine
from app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def render_item(type_: str, obj: Any, autogen_context: AutogenContext) -> str | bool:
    # Migration dosyaları uygulama koduna bağlı kalmasın: özel tip düz DateTime olarak yazılır.
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=str(engine.url),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def _set_sqlite_foreign_keys(connection: Connection, *, enabled: bool) -> None:
    # PRAGMA foreign_keys bir transaction içinde sessizce yok sayılır; bu yüzden açık
    # transaction kapatılıp değer geri okunarak gerçekten uygulandığı doğrulanır.
    connection.commit()
    connection.exec_driver_sql(f"PRAGMA foreign_keys={'ON' if enabled else 'OFF'}")
    actual = connection.exec_driver_sql("PRAGMA foreign_keys").scalar()
    connection.commit()
    if bool(actual) is not enabled:
        raise RuntimeError("SQLite foreign_keys ayarı değiştirilemedi")


def run_migrations_online() -> None:
    with engine.connect() as connection:
        # Batch modu bir tabloyu yeniden kurarken eskisini DROP eder; foreign_keys=ON iken
        # ona bağlı satırlar (ilan, denetim kaydı...) varsa bu başarısız olur. Migration
        # süresince FK kapatılır, sonunda bütünlük elle denetlenir.
        is_sqlite = connection.dialect.name == "sqlite"
        if is_sqlite:
            _set_sqlite_foreign_keys(connection, enabled=False)
        try:
            # SQLite'ın ALTER TABLE desteği sınırlı; batch modu tabloyu yeniden kurarak uygular.
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=True,
                render_item=render_item,
            )
            with context.begin_transaction():
                context.run_migrations()
            if is_sqlite:
                violations = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
                connection.commit()
                if violations:
                    raise RuntimeError(
                        f"Migration sonrası yabancı anahtar ihlali: {len(violations)} satır"
                    )
        finally:
            if is_sqlite:
                # Bağlantı havuza döner; uygulama FK açık bağlantı bekler.
                connection.rollback()
                _set_sqlite_foreign_keys(connection, enabled=True)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
