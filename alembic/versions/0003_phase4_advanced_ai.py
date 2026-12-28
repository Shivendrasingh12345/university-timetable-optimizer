"""Phase 4 Advanced AI tables (knowledge_documents, simulation_scenarios, agent_execution_runs).

Revision ID: 0003_phase4_advanced_ai
Revises: 0002_phase3_smart_scheduling
Create Date: 2026-12-29
"""
from __future__ import annotations

from alembic import op
from backend.app.database.session import Base
import backend.app.models.db_models  # noqa: F401

revision = "0003_phase4_advanced_ai"
down_revision = "0002_phase3_smart_scheduling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in ["agent_execution_runs", "simulation_scenarios", "knowledge_documents"]:
        op.drop_table(tbl)
