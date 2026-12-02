"""guest_users_and_member_role

Revision ID: 2bd7ca5c8b54
Revises: e61dc97e98e3
Create Date: 2026-10-20 12:12:57.934229

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '2bd7ca5c8b54'
down_revision: str | None = 'e61dc97e98e3'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Nullability değişikliği SQLite'ta tabloyu yeniden kurmayı gerektirir (batch); bağlı
# ilan/denetim kaydı varken DROP'un çalışması için env.py migration süresince FK'yi kapatır.
def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('access_key_hash', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.alter_column('email', existing_type=sa.VARCHAR(length=254), nullable=True)
        batch_op.alter_column('password_hash', existing_type=sa.VARCHAR(length=60), nullable=True)
        batch_op.create_unique_constraint('uq_users_access_key_hash', ['access_key_hash'])
        batch_op.drop_column('is_approved')

    op.execute("UPDATE users SET role = 'member' WHERE role IN ('recruiter', 'seeker')")


def downgrade() -> None:
    bind = op.get_bind()
    # Eski şemada e-posta ve şifre zorunlu; misafir satırları taşınamaz, sessizce silinmez.
    guests = bind.execute(sa.text("SELECT count(*) FROM users WHERE email IS NULL")).scalar()
    if guests:
        raise RuntimeError(
            f"{guests} misafir kullanıcı var; downgrade öncesi purge-guests ile silinmeli"
        )

    # Değerlendirmesi olup ilanı olmayan iş arayandır; diğer member'lar İK uzmanı olur.
    op.execute(
        "UPDATE users SET role = 'seeker' WHERE role = 'member'"
        " AND id IN (SELECT owner_id FROM cv_checks)"
        " AND id NOT IN (SELECT created_by FROM jobs)"
    )
    op.execute("UPDATE users SET role = 'recruiter' WHERE role = 'member'")

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('is_approved', sa.Boolean(), server_default=sa.true(), nullable=False)
        )
        batch_op.drop_constraint('uq_users_access_key_hash', type_='unique')
        batch_op.alter_column('password_hash', existing_type=sa.VARCHAR(length=60), nullable=False)
        batch_op.alter_column('email', existing_type=sa.VARCHAR(length=254), nullable=False)
        batch_op.drop_column('last_seen_at')
        batch_op.drop_column('access_key_hash')
