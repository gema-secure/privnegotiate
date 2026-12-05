"""preparing stage, requirement and mediation tables

Revision ID: h5c93e2a7d41
Revises: g4b82d1f6c20
Create Date: 2026-12-01
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "h5c93e2a7d41"
down_revision: Union[str, None] = "g4b82d1f6c20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("negotiation") as batch:
        batch.add_column(
            sa.Column(
                "candidate_source", sa.String(length=16), nullable=False, server_default="provided"
            )
        )
        batch.add_column(
            sa.Column("candidate_version", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(
            sa.Column("requirements_version", sa.Integer(), nullable=False, server_default="1")
        )
        batch.add_column(
            sa.Column("input_revision", sa.Integer(), nullable=False, server_default="1")
        )
        batch.add_column(sa.Column("mediation_phase", sa.String(length=24), nullable=True))

    op.create_table(
        "requirement",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("negotiation_id", sa.Integer(), nullable=False),
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("issue_key", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False, server_default="personal"),
        sa.Column("strength", sa.String(length=8), nullable=False, server_default="hard"),
        sa.Column("operator", sa.String(length=16), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="confirmed"),
        sa.Column("share_scope", sa.String(length=16), nullable=False, server_default="private"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["member_id"], ["member.id"]),
        sa.ForeignKeyConstraint(["negotiation_id"], ["negotiation.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "negotiation_id", "member_id", "issue_key", name="uq_requirement_member_issue"
        ),
    )
    op.create_index(
        "ix_requirement_negotiation_member",
        "requirement",
        ["negotiation_id", "member_id"],
        unique=False,
    )
    with op.batch_alter_table("round_result") as batch:
        batch.add_column(
            sa.Column("candidate_version", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(
            sa.Column("input_revision", sa.Integer(), nullable=False, server_default="1")
        )
        batch.add_column(sa.Column("diff_summary", sa.JSON(), nullable=True))

    op.create_table(
        "candidate_draft",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("negotiation_id", sa.Integer(), nullable=False),
        sa.Column("created_by_member_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("scenario_key", sa.String(length=32), nullable=False),
        sa.Column("attributes", sa.JSON(), nullable=False),
        sa.Column("cost_cents", sa.BigInteger(), nullable=True),
        sa.Column("cost_status", sa.String(length=16), nullable=False, server_default="unknown"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("source_note", sa.String(length=200), nullable=True),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("degraded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("degraded_reason", sa.String(length=64), nullable=True),
        sa.Column("trace_id", sa.String(length=64), nullable=True),
        sa.Column("shared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_member_id"], ["member.id"]),
        sa.ForeignKeyConstraint(["negotiation_id"], ["negotiation.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_draft_negotiation_status",
        "candidate_draft",
        ["negotiation_id", "status"],
        unique=False,
    )

    op.create_table(
        "conflict_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("negotiation_id", sa.Integer(), nullable=False),
        sa.Column("conflict_key", sa.String(length=80), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("rule_evidence", sa.JSON(), nullable=False),
        sa.Column("member_ids", sa.JSON(), nullable=False),
        sa.Column("candidate_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("requirements_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["negotiation_id"], ["negotiation.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "negotiation_id", "conflict_key", name="uq_conflict_negotiation_key"
        ),
    )
    op.create_index(
        "ix_conflict_negotiation_status",
        "conflict_record",
        ["negotiation_id", "status"],
        unique=False,
    )

    op.create_table(
        "proposal_feedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("negotiation_id", sa.Integer(), nullable=False),
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("result_version", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("adjustment_request", sa.JSON(), nullable=False),
        sa.Column("revision_suggestion", sa.Text(), nullable=True),
        sa.Column("revision_source", sa.String(length=16), nullable=True),
        sa.Column("degraded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("degraded_reason", sa.String(length=64), nullable=True),
        sa.Column("share_scope", sa.String(length=16), nullable=False, server_default="private"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="recorded"),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["member_id"], ["member.id"]),
        sa.ForeignKeyConstraint(["negotiation_id"], ["negotiation.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("member_id", "request_id", name="uq_feedback_member_request"),
    )
    op.create_index(
        "ix_feedback_negotiation_version",
        "proposal_feedback",
        ["negotiation_id", "result_version"],
        unique=False,
    )


def downgrade() -> None:
    with op.batch_alter_table("round_result") as batch:
        batch.drop_column("diff_summary")
        batch.drop_column("input_revision")
        batch.drop_column("candidate_version")
    op.drop_index("ix_feedback_negotiation_version", table_name="proposal_feedback")
    op.drop_table("proposal_feedback")
    op.drop_index("ix_conflict_negotiation_status", table_name="conflict_record")
    op.drop_table("conflict_record")
    op.drop_index("ix_draft_negotiation_status", table_name="candidate_draft")
    op.drop_table("candidate_draft")
    op.drop_index("ix_requirement_negotiation_member", table_name="requirement")
    op.drop_table("requirement")
    with op.batch_alter_table("negotiation") as batch:
        batch.drop_column("mediation_phase")
        batch.drop_column("input_revision")
        batch.drop_column("requirements_version")
        batch.drop_column("candidate_version")
        batch.drop_column("candidate_source")