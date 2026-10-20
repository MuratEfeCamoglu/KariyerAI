"""add_users_is_approved

Revision ID: e61dc97e98e3
Revises: 47ea6a49099d
Create Date: 2026-10-20 10:06:22.729264

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'e61dc97e98e3'
down_revision: str | None = '47ea6a49099d'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Batch modu users tablosunu yeniden kurar; foreign_keys=ON iken ona bağlı ilan/denetim
# kaydı varsa eski tablonun DROP'u başarısız olur. SQLite sabit varsayılanlı NOT NULL
# sütun eklemeyi ve (3.35+) sütun silmeyi doğrudan desteklediği için batch kullanılmaz.
def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column('is_approved', sa.Boolean(), server_default=sa.true(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column('users', 'is_approved')
