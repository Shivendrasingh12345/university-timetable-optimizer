"""Phase 5 University Management & Multi-Tenant SaaS tables (12 new tables).

Revision ID: 0004_phase5_university_saas
Revises: 0003_phase4_advanced_ai
Create Date: 2026-12-29
"""
from __future__ import annotations

from alembic import op
from backend.app.database.session import Base
import backend.app.models.db_models  # noqa: F401

revision = "0004_phase5_university_saas"
down_revision = "0003_phase4_advanced_ai"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in [
        "support_tickets",
        "subscriptions",
        "announcements",
        "resource_bookings",
        "attendance_records",
        "attendance_sessions",
        "invigilator_assignments",
        "student_seat_allocations",
        "exam_assignments",
        "exam_sessions",
        "academic_programs",
        "campuses",
    ]:
        op.drop_table(tbl)
