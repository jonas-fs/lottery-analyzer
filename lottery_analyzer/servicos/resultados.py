"""Cadastro, importação, correção e consulta de resultados."""

from dataclasses import asdict
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..adaptadores.banco import Concurso, Loteria
from ..adaptadores.cliente_caixa import ClienteCaixa
from ..dominio.caixa import interpretar_resposta
from ..dominio.resultado import Resultado, ResultadoInvalido
from . import configuracoes

POR_PAGINA = 50


class Situacao(StrEnum):
    NOVO = "importado"
    IGUAL = "sem_mudanca"
    ATUALIZADO = "atualizado"
    DIVERGENTE = "divergente"


class ConcursoJaCadastrado(ResultadoInvalido):
    def __init__(self, numero: int | None):
        super().__init__(
            f"O concurso {numero} já está cadastrado. Abra o registro para corrigi-lo."
        )


def vigente_por_numero(sessao: Session, loteria: Loteria, numero: int) -> Concurso | None:
    return sessao.scalar(
        select(Concurso).where(
            Concurso.loteria_id == loteria.id, Concurso.numero == numero, Concurso.vigente
        )
    )


def listar(sessao: Session, loteria: Loteria, pagina: int) -> tuple[list[Concurso], int]:
    """Concursos vigentes, do maior número para o menor; os sem número vêm no fim."""
    filtro = (Concurso.loteria_id == loteria.id, Concurso.vigente)
    total = sessao.scalar(select(func.count()).select_from(Concurso).where(*filtro)) or 0
    itens = sessao.scalars(
        select(Concurso)
        .where(*filtro)
        .order_by(Concurso.numero.desc().nulls_last(), Concurso.id.desc())
        .limit(POR_PAGINA)
        .offset((pagina - 1) * POR_PAGINA)
    )
    return list(itens), total


def historico(concurso: Concurso) -> list[Concurso]:
    versoes = []
    anterior = concurso.anterior
    while anterior is not None:
        versoes.append(anterior)
        anterior = anterior.anterior
    return versoes


def cadastrar_manual(sessao: Session, loteria: Loteria, resultado: Resultado) -> Concurso:
    if resultado.numero is not None and vigente_por_numero(sessao, loteria, resultado.numero):
        raise ConcursoJaCadastrado(resultado.numero)
    return _gravar(sessao, loteria, resultado, origem="manual")


def corrigir_manual(sessao: Session, atual: Concurso, resultado: Resultado) -> Concurso:
    if not atual.vigente:
        raise ResultadoInvalido("Esta versão já foi substituída. Corrija a versão atual.")
    if atual.origem != "manual":
        raise ResultadoInvalido("Um resultado importado só pode ser atualizado pela Caixa.")
    if resultado.numero is not None and resultado.numero != atual.numero:
        if vigente_por_numero(sessao, atual.loteria, resultado.numero):
            raise ConcursoJaCadastrado(resultado.numero)
    if _iguais(atual, resultado):
        return atual
    return _gravar(sessao, atual.loteria, resultado, origem="manual", substitui=atual)


def importar(
    sessao: Session,
    loteria: Loteria,
    cliente: ClienteCaixa,
    numero: int | None,
    *,
    atualizar: bool = False,
) -> tuple[Concurso, Situacao]:
    """Importa um concurso, ou o último se não houver número.

    Um concurso que já veio da Caixa é lido do banco, sem nova consulta, a menos que
    `atualizar` seja verdadeiro.
    """
    if numero is not None and not atualizar:
        existente = vigente_por_numero(sessao, loteria, numero)
        if existente and existente.origem == "api":
            return existente, Situacao.IGUAL

    opcoes = configuracoes.ler(sessao)
    regras = loteria.regras()
    # Libera a conexão com o banco durante a consulta, que pode demorar.
    sessao.commit()
    texto = cliente.buscar(
        regras.url_api,
        numero,
        timeout=opcoes["api_timeout_segundos"],
        tentativas=opcoes["api_tentativas"],
    )
    resultado = interpretar_resposta(texto, regras, numero)

    existente = vigente_por_numero(sessao, loteria, resultado.numero)
    if existente is None:
        novo = _gravar(sessao, loteria, resultado, origem="api", json_bruto=texto)
        return novo, Situacao.NOVO
    if existente.origem == "api" and _iguais(existente, resultado):
        return existente, Situacao.IGUAL
    situacao = (
        Situacao.ATUALIZADO
        if tuple(existente.dezenas) == resultado.dezenas
        else Situacao.DIVERGENTE
    )
    novo = _gravar(sessao, loteria, resultado, origem="api", json_bruto=texto, substitui=existente)
    return novo, situacao


def _colunas(resultado: Resultado) -> dict:
    return {
        "numero": resultado.numero,
        "data": resultado.data,
        "dezenas": list(resultado.dezenas),
        "dezenas_ordem_sorteio": (
            list(resultado.ordem_sorteio) if resultado.ordem_sorteio is not None else None
        ),
        "acumulado": resultado.acumulado,
        "arrecadado_centavos": resultado.arrecadado_centavos,
        "acumulado_proximo_centavos": resultado.acumulado_proximo_centavos,
        "estimado_proximo_centavos": resultado.estimado_proximo_centavos,
        "rateio": [asdict(faixa) for faixa in resultado.rateio],
    }


def _iguais(concurso: Concurso, resultado: Resultado) -> bool:
    return all(getattr(concurso, c) == valor for c, valor in _colunas(resultado).items())


def _gravar(
    sessao: Session,
    loteria: Loteria,
    resultado: Resultado,
    *,
    origem: str,
    json_bruto: str | None = None,
    substitui: Concurso | None = None,
) -> Concurso:
    novo = Concurso(
        loteria_id=loteria.id,
        origem=origem,
        json_bruto=json_bruto,
        versao=substitui.versao + 1 if substitui else 1,
        substitui_id=substitui.id if substitui else None,
        **_colunas(resultado),
    )
    try:
        if substitui:
            # Antes do INSERT: só uma versão vigente por concurso.
            substitui.vigente = False
            sessao.flush()
        sessao.add(novo)
        sessao.commit()
    except IntegrityError:
        # Outra requisição gravou o mesmo concurso entre a consulta e a gravação.
        sessao.rollback()
        raise ConcursoJaCadastrado(resultado.numero) from None
    return novo
