"""Phase 3 smart scheduling tables (leaves, unavailability, rescheduling, locks, calendar, templates, notifications, substitutes).

Revision ID: 0002_phase3_smart_scheduling
Revises: 0001_initial_schema
Create Date: 2026-12-29
"""
from __future__ import annotations

from alembic import op
from backend.app.database.session import Base
import backend.app.models.db_models  # noqa: F401

revision = "0002_phase3_smart_scheduling"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for table_name in [
        "substitute_faculty_assignments",
        "notifications",
        "scheduling_templates",
        "academic_calendar_events",
        "timetable_locks",
        "timetable_changes",
        "rescheduling_proposals",
        "rescheduling_requests",
        "resource_unavailability",
        "faculty_leave_requests",
    ]:
        op.drop_table(table_name)
