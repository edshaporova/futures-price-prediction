"""Таблицы пользователей и прогнозов

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("candle_begin", sa.DateTime(), nullable=False),
        sa.Column("probability_up", sa.Float(), nullable=False),
        sa.Column("direction", sa.String(4), nullable=False),
        sa.Column("signal", sa.String(5), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("predictions")
    op.drop_table("users")
