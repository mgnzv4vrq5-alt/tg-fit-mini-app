"""training features

Revision ID: 0002_training_features
Revises: 0001_init
Create Date: 2026-02-06 17:45:46

"""
from alembic import op
import sqlalchemy as sa

revision = "0002_training_features"
down_revision = "0001_init"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "exercises",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("muscles", sa.String(length=200), nullable=True),
        sa.Column("equipment", sa.String(length=120), nullable=True),
        sa.Column("youtube_url", sa.String(length=512), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ex_owner_name", "exercises", ["owner_user_id", "name"])

    op.create_table(
        "programs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("is_public", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "workout_templates",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("program_id", sa.String(length=36), sa.ForeignKey("programs.id"), nullable=True),
        sa.Column("owner_user_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )

    with op.batch_alter_table("workout_sessions") as b:
        b.add_column(sa.Column("template_id", sa.String(length=36), nullable=True))
        b.create_foreign_key("fk_workout_template", "workout_templates", ["template_id"], ["id"])

    op.create_table(
        "template_exercises",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("template_id", sa.String(length=36), sa.ForeignKey("workout_templates.id"), nullable=False),
        sa.Column("exercise_id", sa.String(length=36), sa.ForeignKey("exercises.id"), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("planned_sets", sa.Integer(), nullable=True),
        sa.Column("planned_reps", sa.String(length=40), nullable=True),
        sa.Column("rest_seconds", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )

    op.create_table(
        "set_entries",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("session_id", sa.String(length=36), sa.ForeignKey("workout_sessions.id"), nullable=False),
        sa.Column("exercise_id", sa.String(length=36), sa.ForeignKey("exercises.id"), nullable=False),
        sa.Column("set_no", sa.Integer(), nullable=False),
        sa.Column("reps", sa.Integer(), nullable=True),
        sa.Column("weight", sa.Float(), nullable=True),
        sa.Column("rpe", sa.Float(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_set_session_ex", "set_entries", ["session_id", "exercise_id"])

def downgrade():
    op.drop_index("ix_set_session_ex", table_name="set_entries")
    op.drop_table("set_entries")
    op.drop_table("template_exercises")
    with op.batch_alter_table("workout_sessions") as b:
        b.drop_constraint("fk_workout_template", type_="foreignkey")
        b.drop_column("template_id")
    op.drop_table("workout_templates")
    op.drop_table("programs")
    op.drop_index("ix_ex_owner_name", table_name="exercises")
    op.drop_table("exercises")
