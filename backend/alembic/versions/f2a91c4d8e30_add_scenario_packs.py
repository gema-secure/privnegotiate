from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2a91c4d8e30"
down_revision: Union[str, None] = "bd65754d2340"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_default = "('{}')" if op.get_bind().dialect.name == "mysql" else "'{}'"
    op.add_column(
        "negotiation",
        sa.Column("scenario_key", sa.String(length=32), nullable=False, server_default="generic"),
    )
    op.add_column(
        "negotiation",
        sa.Column("scenario_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "negotiation",
        sa.Column("domain_config", sa.JSON(), nullable=False, server_default=sa.text(json_default)),
    )


def downgrade() -> None:
    op.drop_column("negotiation", "domain_config")
    op.drop_column("negotiation", "scenario_version")
    op.drop_column("negotiation", "scenario_key")