"""remove sign-in

Drops the email, password hash and token version. Profiles keep their name, currency and all their data.

Revision ID: 7d1b6e0f42a9
Revises: ca4921a20c68
Create Date: 2026-12-29 11:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '7d1b6e0f42a9'
down_revision: str | None = 'ca4921a20c68'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_column('users', 'token_version')
    op.drop_column('users', 'password_hash')
    op.drop_column('users', 'email')


def downgrade() -> None:
    # The old values are gone. Each profile gets a placeholder that nobody can log in with.
    op.add_column('users', sa.Column('email', sa.String(length=320), nullable=True))
    op.add_column('users', sa.Column('password_hash', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('token_version', sa.Integer(), nullable=True))
    op.execute("UPDATE users SET email = id::text || '@invalid', password_hash = '', token_version = 0")
    for column in ('email', 'password_hash', 'token_version'):
        op.alter_column('users', column, nullable=False)
    op.create_index('uq_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True)
