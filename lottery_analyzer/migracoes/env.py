"""Ambiente do Alembic. A conexão vem de `banco.migrar` ou, na linha de comando, de -x dados=."""

from pathlib import Path

from alembic import context

from lottery_analyzer.adaptadores.banco import Base, criar_engine


def executar(conexao) -> None:
    context.configure(connection=conexao, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


conexao = context.config.attributes.get("connection")
if conexao is not None:
    executar(conexao)
else:
    pasta = Path(context.get_x_argument(as_dictionary=True).get("dados", "dados"))
    with criar_engine(pasta).begin() as nova:
        executar(nova)
