"""Loterias, concursos e configurações."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    loteria = op.create_table(
        "loteria",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("codigo", sa.String, nullable=False),
        sa.Column("nome", sa.String, nullable=False),
        sa.Column("menor_dezena", sa.Integer, nullable=False),
        sa.Column("maior_dezena", sa.Integer, nullable=False),
        sa.Column("dezenas_sorteadas", sa.Integer, nullable=False),
        sa.Column("min_dezenas_jogo", sa.Integer, nullable=False),
        sa.Column("max_dezenas_jogo", sa.Integer, nullable=False),
        sa.Column("max_dezenas_volante", sa.Integer, nullable=False),
        sa.Column("faixas", sa.JSON, nullable=False),
        sa.Column("url_api", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_loteria"),
        sa.UniqueConstraint("codigo", name="uq_loteria_codigo"),
    )
    op.create_table(
        "concurso",
        sa.Column("id", sa.Integer, nullable=False),
        sa.Column("loteria_id", sa.Integer, nullable=False),
        sa.Column("numero", sa.Integer),
        sa.Column("data", sa.Date),
        sa.Column("dezenas", sa.JSON, nullable=False),
        sa.Column("dezenas_ordem_sorteio", sa.JSON),
        sa.Column("acumulado", sa.Boolean),
        sa.Column("arrecadado_centavos", sa.Integer),
        sa.Column("acumulado_proximo_centavos", sa.Integer),
        sa.Column("estimado_proximo_centavos", sa.Integer),
        sa.Column("rateio", sa.JSON, nullable=False),
        sa.Column("origem", sa.String, nullable=False),
        sa.Column("json_bruto", sa.String),
        sa.Column("versao", sa.Integer, nullable=False),
        sa.Column("vigente", sa.Boolean, nullable=False),
        sa.Column("substitui_id", sa.Integer),
        sa.Column("criado_em", sa.DateTime, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_concurso"),
        sa.ForeignKeyConstraint(["loteria_id"], ["loteria.id"], name="fk_concurso_loteria_id"),
        sa.ForeignKeyConstraint(["substitui_id"], ["concurso.id"], name="fk_concurso_substitui_id"),
    )
    op.create_index(
        "uq_concurso_vigente",
        "concurso",
        ["loteria_id", "numero"],
        unique=True,
        sqlite_where=sa.text("vigente = 1"),
    )
    op.create_index("uq_concurso_substitui", "concurso", ["substitui_id"], unique=True)
    op.create_table(
        "configuracao",
        sa.Column("chave", sa.String, nullable=False),
        sa.Column("valor", sa.String, nullable=False),
        sa.Column("tipo", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("chave", name="pk_configuracao"),
    )
    op.bulk_insert(
        loteria,
        [
            {
                "codigo": "MEGA_SENA",
                "nome": "Mega-Sena",
                "menor_dezena": 1,
                "maior_dezena": 60,
                "dezenas_sorteadas": 6,
                "min_dezenas_jogo": 6,
                "max_dezenas_jogo": 20,
                "max_dezenas_volante": 15,
                "faixas": {"6": "Sena", "5": "Quina", "4": "Quadra"},
                "url_api": "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena",
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("configuracao")
    op.drop_table("concurso")
    op.drop_table("loteria")
