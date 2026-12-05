from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "g4b82d1f6c20"
down_revision: Union[str, None] = "f2a91c4d8e30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("round_result") as batch:
        batch.drop_constraint("uq_result_round", type_="unique")
    op.create_index(
        "ix_result_negotiation_round",
        "round_result",
        ["negotiation_id", "round_no"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_result_negotiation_round", table_name="round_result")
    with op.batch_alter_table("round_result") as batch:
        batch.create_unique_constraint("uq_result_round", ["negotiation_id", "round_no"])