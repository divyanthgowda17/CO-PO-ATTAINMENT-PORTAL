"""Best-of groups, scaling, CO shares and declared CO maxima; provisional instead of demo.

Revision ID: a7c1d2e4f901
Revises: 94d864855484
"""
import sqlalchemy as sa
from alembic import op

revision = "a7c1d2e4f901"
down_revision = "94d864855484"
branch_labels = None
depends_on = None

STATUS = "ck_calculation_configs_config_status_valid"


def upgrade() -> None:
    op.add_column("assessments", sa.Column("scale_factor", sa.Float(), server_default="1", nullable=False))
    op.add_column("assessments", sa.Column("best_of_group", sa.String(length=50), nullable=True))
    op.add_column("assessments", sa.Column("best_of_count", sa.Integer(), nullable=True))
    op.add_column("question_co_mappings", sa.Column("share", sa.Float(), nullable=True))
    op.add_column("course_outcomes", sa.Column("cie_max_marks", sa.Float(), nullable=True))
    op.alter_column("calculation_runs", "is_demo", new_column_name="is_provisional")
    op.alter_column("generated_reports", "is_demo", new_column_name="is_provisional")
    op.execute("UPDATE calculation_configs SET status = 'draft' WHERE status = 'demo'")
    op.execute("UPDATE calculation_runs SET config_status = 'draft' WHERE config_status = 'demo'")
    op.drop_constraint(op.f(STATUS), "calculation_configs", type_="check")
    op.create_check_constraint(op.f(STATUS), "calculation_configs", "status IN ('draft', 'approved', 'archived')")
    op.drop_index(op.f("ix_courses_code"), table_name="courses")
    op.create_index(op.f("ix_courses_code"), "courses", ["code"], unique=False)
    op.create_unique_constraint(op.f("uq_courses_code_title"), "courses", ["code", "title"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_courses_code_title"), "courses", type_="unique")
    op.drop_index(op.f("ix_courses_code"), table_name="courses")
    op.create_index(op.f("ix_courses_code"), "courses", ["code"], unique=True)
    op.drop_constraint(op.f(STATUS), "calculation_configs", type_="check")
    op.create_check_constraint(op.f(STATUS), "calculation_configs", "status IN ('draft', 'demo', 'approved', 'archived')")
    op.alter_column("generated_reports", "is_provisional", new_column_name="is_demo")
    op.alter_column("calculation_runs", "is_provisional", new_column_name="is_demo")
    op.drop_column("course_outcomes", "cie_max_marks")
    op.drop_column("question_co_mappings", "share")
    op.drop_column("assessments", "best_of_count")
    op.drop_column("assessments", "best_of_group")
    op.drop_column("assessments", "scale_factor")
