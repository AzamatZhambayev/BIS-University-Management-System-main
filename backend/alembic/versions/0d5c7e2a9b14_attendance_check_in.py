"""attendance self check-in

Revision ID: 0d5c7e2a9b14
Revises: 35a60c469e0c
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0d5c7e2a9b14"
down_revision: str | Sequence[str] | None = "35a60c469e0c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "attendance",
        sa.Column("source", sa.String(length=7), server_default="TEACHER", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_attendance_source"), "attendance", "source IN ('TEACHER','SELF')"
    )
    op.create_table(
        "attendance_check_ins",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("meeting_id", sa.Integer(), nullable=False),
        sa.Column("class_date", sa.Date(), nullable=False),
        sa.Column("secret", sa.String(length=64), nullable=False),
        sa.Column("opened_by", sa.Integer(), nullable=True),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["section_meetings.id"],
            name=op.f("fk_attendance_check_ins_meeting_id_section_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["opened_by"],
            ["users.id"],
            name=op.f("fk_attendance_check_ins_opened_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance_check_ins")),
        sa.UniqueConstraint(
            "meeting_id", "class_date", name=op.f("uq_attendance_check_ins_meeting_id")
        ),
    )
    op.create_index(
        op.f("ix_attendance_check_ins_meeting_id"), "attendance_check_ins", ["meeting_id"]
    )


def downgrade() -> None:
    op.drop_table("attendance_check_ins")
    op.drop_constraint(op.f("ck_attendance_source"), "attendance", type_="check")
    op.drop_column("attendance", "source")
