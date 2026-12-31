"""Gravação, consulta e conferência de lotes de jogos."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from ..adaptadores.banco import Concurso, Jogo, Lote, Loteria
from ..dominio.jogos import (
    Comparacao,
    Conferencia,
    JogoLido,
    comparar_jogos,
    conferir,
    gerar_jogos,
)
from ..dominio.resultado import ResultadoInvalido

MAXIMO_BYTES_ARQUIVO = 900_000


@dataclass(frozen=True)
class JogoConferido:
    posicao: int
    dezenas: list[int]
    conferencia: Conferencia


@dataclass(frozen=True)
class ResumoConferencia:
    # Todos os jogos, dos que mais acertaram para os que menos acertaram.
    jogos: list[JogoConferido]
    # Nome da faixa -> jogos cuja melhor faixa é essa.
    jogos_por_faixa: dict[str, int]
    # Nome da faixa -> apostas simples premiadas, somando todos os jogos.
    combinacoes_por_faixa: dict[str, int]


def ler_arquivo(conteudo: bytes) -> str:
    """Decodifica um .txt ou .csv salvo no Linux ou no Windows."""
    if len(conteudo) > MAXIMO_BYTES_ARQUIVO:
        raise ResultadoInvalido("O arquivo é grande demais. O limite é de 900 KB.")
    if conteudo.startswith((b"\xff\xfe", b"\xfe\xff")):
        codificacoes = ("utf-16",)
    else:
        codificacoes = ("utf-8-sig", "cp1252")
    for codificacao in codificacoes:
        try:
            texto = conteudo.decode(codificacao)
        except UnicodeDecodeError:
            continue
        if "\0" not in texto and not conteudo.startswith((b"PK\x03\x04", b"%PDF")):
            return texto
    raise ResultadoInvalido("O arquivo não é de texto. Envie um .txt ou .csv.")


def salvar(
    sessao: Session, loteria: Loteria, nome: str, origem: str, jogos: Sequence[JogoLido]
) -> Lote:
    if not jogos:
        raise ResultadoInvalido("Não há jogos para salvar.")
    lote = Lote(
        loteria_id=loteria.id,
        nome=nome.strip() or f"{len(jogos)} jogo{'s' if len(jogos) > 1 else ''}",
        origem=origem,
        quantidade=len(jogos),
    )
    sessao.add(lote)
    sessao.flush()
    sessao.execute(
        insert(Jogo),
        [
            {"lote_id": lote.id, "posicao": posicao, "dezenas": list(jogo.dezenas)}
            for posicao, jogo in enumerate(jogos, start=1)
        ],
    )
    sessao.commit()
    return lote


def listar_lotes(
    sessao: Session, loteria: Loteria, pagina: int, por_pagina: int
) -> tuple[list[Lote], int]:
    filtro = Lote.loteria_id == loteria.id
    total = sessao.scalar(select(func.count()).select_from(Lote).where(filtro)) or 0
    lotes = sessao.scalars(
        select(Lote)
        .where(filtro)
        .order_by(Lote.id.desc())
        .limit(por_pagina)
        .offset((pagina - 1) * por_pagina)
    )
    return list(lotes), total


def listar_jogos(sessao: Session, lote: Lote, pagina: int, por_pagina: int) -> list[Jogo]:
    return list(
        sessao.scalars(
            select(Jogo)
            .where(Jogo.lote_id == lote.id)
            .order_by(Jogo.posicao)
            .limit(por_pagina)
            .offset((pagina - 1) * por_pagina)
        )
    )


def conferir_lote(sessao: Session, lote: Lote, concurso: Concurso) -> ResumoConferencia:
    if lote.loteria_id != concurso.loteria_id:
        raise ResultadoInvalido("Os jogos e o concurso são de loterias diferentes.")
    regras = lote.loteria.regras()
    linhas = sessao.execute(select(Jogo.posicao, Jogo.dezenas).where(Jogo.lote_id == lote.id))
    conferidos = [
        JogoConferido(posicao, dezenas, conferir(dezenas, concurso.dezenas, regras))
        for posicao, dezenas in linhas
    ]
    conferidos.sort(key=lambda j: (-len(j.conferencia.acertadas), j.posicao))
    por_faixa = Counter(j.conferencia.faixa for j in conferidos)
    combinacoes: Counter[int] = Counter()
    for jogo in conferidos:
        combinacoes.update(jogo.conferencia.combinacoes)
    return ResumoConferencia(
        jogos=conferidos,
        jogos_por_faixa={nome: por_faixa[nome] for nome in regras.faixas.values()},
        combinacoes_por_faixa={nome: combinacoes[k] for k, nome in regras.faixas.items()},
    )


def _dezenas_do_lote(sessao: Session, lote: Lote) -> list[tuple[int, ...]]:
    consulta = select(Jogo.dezenas).where(Jogo.lote_id == lote.id)
    return [tuple(dezenas) for dezenas in sessao.scalars(consulta)]


def comparar_lotes(sessao: Session, a: Lote, b: Lote) -> Comparacao:
    if a.loteria_id != b.loteria_id:
        raise ResultadoInvalido("Os jogos são de loterias diferentes.")
    return comparar_jogos(_dezenas_do_lote(sessao, a), _dezenas_do_lote(sessao, b))


def gerar(
    sessao: Session, loteria: Loteria, quantidade: int, dezenas: int, evitar_salvos: bool
) -> list[tuple[int, ...]]:
    salvos: set[tuple[int, ...]] = set()
    if evitar_salvos:
        consulta = select(Jogo.dezenas).join(Lote).where(Lote.loteria_id == loteria.id)
        salvos = {tuple(d) for d in sessao.scalars(consulta)}
    return gerar_jogos(quantidade, dezenas, loteria.regras(), salvos)
