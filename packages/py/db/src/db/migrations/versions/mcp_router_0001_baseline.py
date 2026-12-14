"""MCP router baseline: provider registry and model registry tables.

Revision ID: mcp_router_0001
Revises:
Create Date: 2026-12-14

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "mcp_router_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = "mcp_router"
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "router_providers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("base_url", sa.String(), nullable=False),
        sa.Column("api_key_env", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_router_providers_name"), "router_providers", ["name"], unique=True)
    op.create_table(
        "router_models",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider_name", sa.String(), nullable=False),
        sa.Column("model_id", sa.String(), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("context_window", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_name", "model_id"),
    )
    op.create_index(op.f("ix_router_models_provider_name"), "router_models", ["provider_name"], unique=False)
    op.create_index(op.f("ix_router_models_model_id"), "router_models", ["model_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_router_models_model_id"), table_name="router_models")
    op.drop_index(op.f("ix_router_models_provider_name"), table_name="router_models")
    op.drop_table("router_models")
    op.drop_index(op.f("ix_router_providers_name"), table_name="router_providers")
    op.drop_table("router_providers")
