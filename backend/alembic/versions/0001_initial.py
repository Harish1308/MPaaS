"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-28 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role = postgresql.ENUM("user", "admin", name="user_role")
    user_role.create(op.get_bind(), checkfirst=True)

    task_kind = postgresql.ENUM("resize", "thumbnail", "convert", name="task_kind")
    task_kind.create(op.get_bind(), checkfirst=True)

    task_priority = postgresql.ENUM("high_priority", "bulk", name="task_priority")
    task_priority.create(op.get_bind(), checkfirst=True)

    task_status = postgresql.ENUM(
        "pending", "queued", "running", "success", "failed", "cancelled",
        name="task_status",
    )
    task_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255)),
        sa.Column(
            "role",
            postgresql.ENUM(name="user_role", create_type=False),
            nullable=False,
            server_default="user",
        ),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "media_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("celery_task_id", sa.String(64)),
        sa.Column(
            "kind",
            postgresql.ENUM(name="task_kind", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "priority",
            postgresql.ENUM(name="task_priority", create_type=False),
            nullable=False,
            server_default="high_priority",
        ),
        sa.Column(
            "status",
            postgresql.ENUM(name="task_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("source_bucket", sa.String(128), nullable=False),
        sa.Column("source_key", sa.String(512), nullable=False),
        sa.Column("source_filename", sa.String(512), nullable=False),
        sa.Column("source_size_bytes", sa.Integer(), nullable=False),
        sa.Column("result_bucket", sa.String(128)),
        sa.Column("result_key", sa.String(512)),
        sa.Column(
            "params",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "progress", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("error_message", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            ondelete="CASCADE",
            name="fk_media_tasks_owner_id_users",
        ),
    )
    op.create_index("ix_media_tasks_owner_id", "media_tasks", ["owner_id"])
    op.create_index("ix_media_tasks_status", "media_tasks", ["status"])
    op.create_index(
        "ix_media_tasks_celery_task_id", "media_tasks", ["celery_task_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_media_tasks_celery_task_id", table_name="media_tasks")
    op.drop_index("ix_media_tasks_status", table_name="media_tasks")
    op.drop_index("ix_media_tasks_owner_id", table_name="media_tasks")
    op.drop_table("media_tasks")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    for enum_name in ("task_status", "task_priority", "task_kind", "user_role"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
