"""Lotes e jogos."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lote",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("loteria_id", sa.Integer, nullable=False),
        sa.Column("nome", sa.String, nullable=False),
        sa.Column("origem", sa.String, nullable=False),
        sa.Column("quantidade", sa.Integer, nullable=False),
        sa.Column("criado_em", sa.DateTime, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_lote"),
        sa.ForeignKeyConstraint(["loteria_id"], ["loteria.id"], name="fk_lote_loteria_id"),
    )
    op.create_table(
        "jogo",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("lote_id", sa.Integer, nullable=False),
        sa.Column("posicao", sa.Integer, nullable=False),
        sa.Column("dezenas", sa.JSON, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_jogo"),
        sa.ForeignKeyConstraint(["lote_id"], ["lote.id"], name="fk_jogo_lote_id"),
    )
    op.create_index("uq_jogo_lote_posicao", "jogo", ["lote_id", "posicao"], unique=True)


def downgrade() -> None:
    op.drop_table("jogo")
    op.drop_table("lote")
