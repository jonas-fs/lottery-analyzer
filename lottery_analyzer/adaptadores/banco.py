"""Modelos SQLAlchemy, conexão com o SQLite e migrações."""

from datetime import UTC, date, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, ForeignKey, Index, MetaData, create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from ..dominio.loteria import RegrasLoteria

ARQUIVO_BANCO = "lottery.db"
PASTA_MIGRACOES = Path(__file__).resolve().parent.parent / "migracoes"


def agora() -> datetime:
    """Horário UTC sem fuso, como o SQLite guarda."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Loteria(Base):
    __tablename__ = "loteria"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(unique=True)
    nome: Mapped[str]
    menor_dezena: Mapped[int]
    maior_dezena: Mapped[int]
    dezenas_sorteadas: Mapped[int]
    min_dezenas_jogo: Mapped[int]
    max_dezenas_jogo: Mapped[int]
    max_dezenas_volante: Mapped[int]
    # Acertos -> nome da faixa, por exemplo {"6": "Sena"}.
    faixas: Mapped[dict[str, str]] = mapped_column(JSON)
    url_api: Mapped[str]

    def regras(self) -> RegrasLoteria:
        return RegrasLoteria(
            codigo=self.codigo,
            nome=self.nome,
            menor_dezena=self.menor_dezena,
            maior_dezena=self.maior_dezena,
            dezenas_sorteadas=self.dezenas_sorteadas,
            min_dezenas_jogo=self.min_dezenas_jogo,
            max_dezenas_jogo=self.max_dezenas_jogo,
            faixas={
                int(acertos): nome
                for acertos, nome in sorted(self.faixas.items(), key=lambda f: -int(f[0]))
            },
            url_api=self.url_api,
        )


class Concurso(Base):
    """Uma versão de um resultado. Versões salvas não mudam; só `vigente` é desligado."""

    __tablename__ = "concurso"
    __table_args__ = (
        Index(
            "uq_concurso_vigente",
            "loteria_id",
            "numero",
            unique=True,
            sqlite_where=text("vigente = 1"),
        ),
        Index("uq_concurso_substitui", "substitui_id", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    loteria_id: Mapped[int] = mapped_column(ForeignKey("loteria.id"))
    numero: Mapped[int | None]
    data: Mapped[date | None]
    dezenas: Mapped[list[int]] = mapped_column(JSON)
    dezenas_ordem_sorteio: Mapped[list[int] | None] = mapped_column(JSON(none_as_null=True))
    acumulado: Mapped[bool | None]
    arrecadado_centavos: Mapped[int | None]
    acumulado_proximo_centavos: Mapped[int | None]
    estimado_proximo_centavos: Mapped[int | None]
    rateio: Mapped[list[dict]] = mapped_column(JSON)
    origem: Mapped[str]
    json_bruto: Mapped[str | None]
    versao: Mapped[int] = mapped_column(default=1)
    vigente: Mapped[bool] = mapped_column(default=True)
    substitui_id: Mapped[int | None] = mapped_column(ForeignKey("concurso.id"))
    criado_em: Mapped[datetime] = mapped_column(default=agora)

    loteria: Mapped[Loteria] = relationship()
    anterior: Mapped["Concurso | None"] = relationship(remote_side=[id])


class Lote(Base):
    """Jogos salvos juntos, a partir de um mesmo texto ou arquivo."""

    __tablename__ = "lote"

    id: Mapped[int] = mapped_column(primary_key=True)
    loteria_id: Mapped[int] = mapped_column(ForeignKey("loteria.id"))
    nome: Mapped[str]
    origem: Mapped[str]
    quantidade: Mapped[int]
    criado_em: Mapped[datetime] = mapped_column(default=agora)

    loteria: Mapped[Loteria] = relationship()


class Jogo(Base):
    __tablename__ = "jogo"
    __table_args__ = (Index("uq_jogo_lote_posicao", "lote_id", "posicao", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lote.id"))
    posicao: Mapped[int]
    dezenas: Mapped[list[int]] = mapped_column(JSON)


class Configuracao(Base):
    __tablename__ = "configuracao"

    chave: Mapped[str] = mapped_column(primary_key=True)
    valor: Mapped[str]
    tipo: Mapped[str]


def criar_engine(pasta_dados: Path) -> Engine:
    pasta_dados.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{(pasta_dados / ARQUIVO_BANCO).resolve().as_posix()}")

    @event.listens_for(engine, "connect")
    def _ao_conectar(conexao, _registro):
        conexao.execute("PRAGMA foreign_keys = ON")
        conexao.execute("PRAGMA journal_mode = WAL")

    return engine


def migrar(engine: Engine) -> None:
    config = Config()
    # O Alembic trata "%" como interpolação; pastas com esse caractere precisam do escape.
    config.set_main_option("script_location", str(PASTA_MIGRACOES).replace("%", "%%"))
    with engine.begin() as conexao:
        config.attributes["connection"] = conexao
        command.upgrade(config, "head")
