"""etapas da sessão planejada (issue #96, ADR 0022)

Coluna opcional com as etapas (aquecimento, tiros, desaquecimento) para avaliar intervalados tiro a tiro.
Só acrescenta a coluna: nenhuma linha muda e nada é apagado.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-08
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("planned_sessions", sa.Column("steps", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("planned_sessions") as batch_op:
        batch_op.drop_column("steps")
