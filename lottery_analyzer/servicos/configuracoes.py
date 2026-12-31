"""Parâmetros guardados na tabela `configuracao`, com valor padrão no código."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..adaptadores.banco import Configuracao


class ConfiguracaoInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Parametro:
    chave: str
    rotulo: str
    padrao: int
    minimo: int
    maximo: int


PARAMETROS = (
    Parametro("api_timeout_segundos", "Tempo máximo de espera pela Caixa (segundos)", 10, 1, 60),
    Parametro("api_tentativas", "Tentativas por consulta à Caixa", 3, 1, 5),
)


def ler(sessao: Session) -> dict[str, int]:
    valores = {}
    for parametro in PARAMETROS:
        registro = sessao.get(Configuracao, parametro.chave)
        valores[parametro.chave] = int(registro.valor) if registro else parametro.padrao
    return valores


def salvar(sessao: Session, enviados: dict[str, str]) -> None:
    """Valida tudo antes de gravar, para não salvar pela metade."""
    novos = {}
    for p in PARAMETROS:
        texto = enviados.get(p.chave, "").strip()
        valido = texto.isascii() and texto.isdigit() and len(texto) <= 9
        if not valido or not p.minimo <= int(texto) <= p.maximo:
            raise ConfiguracaoInvalida(
                f"{p.rotulo}: informe um inteiro de {p.minimo} a {p.maximo}."
            )
        novos[p.chave] = str(int(texto))
    for chave, valor in novos.items():
        sessao.merge(Configuracao(chave=chave, valor=valor, tipo="inteiro"))
    sessao.commit()
