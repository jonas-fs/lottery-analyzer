"""Leitura de jogos em texto e conferência. Funções puras, sem banco e sem rede."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import comb

from .loteria import RegrasLoteria
from .resultado import ResultadoInvalido, recusar_fora_ou_repetidas, separar_dezenas

MAXIMO_JOGOS = 10_000


@dataclass(frozen=True)
class JogoLido:
    linha: int
    dezenas: tuple[int, ...]
    repetido: bool = False


@dataclass(frozen=True)
class ErroJogo:
    linha: int
    texto: str
    motivo: str


@dataclass(frozen=True)
class Leitura:
    jogos: list[JogoLido]
    erros: list[ErroJogo]


@dataclass(frozen=True)
class Conferencia:
    acertadas: tuple[int, ...]
    # Nome da melhor faixa alcançada, ou None.
    faixa: str | None
    # Acertos da faixa -> quantas apostas simples do jogo foram premiadas nela.
    combinacoes: dict[int, int]


def normalizar_texto(texto: str) -> str:
    """Unifica quebras de linha e os traços que editores de texto trocam."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\ufeff", "")
    return re.sub("[\u2010-\u2015\u2212]", "-", texto)


def interpretar_jogos(texto: str, regras: RegrasLoteria) -> Leitura:
    jogos: list[JogoLido] = []
    erros: list[ErroJogo] = []
    vistos: set[tuple[int, ...]] = set()
    for numero, linha in enumerate(normalizar_texto(texto).split("\n"), start=1):
        for trecho in linha.split(";"):
            if not trecho.strip(" \t,-\xa0"):
                continue
            if len(jogos) + len(erros) >= MAXIMO_JOGOS:
                motivo = f"O limite é de {MAXIMO_JOGOS} jogos por vez. O restante não foi lido."
                erros.append(ErroJogo(numero, "", motivo))
                return Leitura(jogos, erros)
            try:
                dezenas = _interpretar_jogo(trecho, regras)
            except ResultadoInvalido as erro:
                motivo = str(erro)
                if ";" in linha:
                    motivo += " Lembre que o ponto e vírgula separa jogos, não dezenas."
                erros.append(ErroJogo(numero, trecho.strip()[:80], motivo))
                continue
            jogos.append(JogoLido(numero, dezenas, dezenas in vistos))
            vistos.add(dezenas)
    return Leitura(jogos, erros)


def _interpretar_jogo(trecho: str, regras: RegrasLoteria) -> tuple[int, ...]:
    dezenas = separar_dezenas(trecho)
    _recusar_intervalo(trecho)
    recusar_fora_ou_repetidas(dezenas, regras)
    if not regras.min_dezenas_jogo <= len(dezenas) <= regras.max_dezenas_jogo:
        raise ResultadoInvalido(
            f"Um jogo tem de {regras.min_dezenas_jogo} a {regras.max_dezenas_jogo} dezenas; "
            f"este tem {len(dezenas)}."
        )
    return tuple(sorted(dezenas))


def _recusar_intervalo(trecho: str) -> None:
    """Recusa “01-10”, que pode ser um intervalo ou duas dezenas.

    Três ou mais dezenas ligadas por traço, como “01-10-20”, não deixam dúvida.
    """
    for grupo in re.findall(r"[0-9]+(?:\s*-+\s*[0-9]+)+", trecho):
        numeros = [int(n) for n in re.findall(r"[0-9]+", grupo)]
        if len(numeros) == 2 and numeros[1] - numeros[0] > 1:
            raise ResultadoInvalido(
                f"“{grupo}” parece um intervalo. Escreva todas as dezenas ou troque o traço "
                "por espaço."
            )


def conferir(jogo: Iterable[int], sorteadas: Sequence[int], regras: RegrasLoteria) -> Conferencia:
    """Conta os acertos e as apostas simples premiadas dentro de um jogo.

    Um jogo de n dezenas equivale a C(n, 6) apostas simples na Mega-Sena. Com h acertos,
    as que têm exatamente k acertos são C(h, k) × C(n − h, 6 − k).
    """
    dezenas = set(jogo)
    acertadas = tuple(sorted(dezenas.intersection(sorteadas)))
    acertos, erradas = len(acertadas), len(dezenas) - len(acertadas)
    combinacoes = {}
    for k in regras.faixas:
        quantidade = comb(acertos, k) * comb(erradas, regras.dezenas_sorteadas - k)
        if quantidade:
            combinacoes[k] = quantidade
    melhor = regras.faixas[max(combinacoes)] if combinacoes else None
    return Conferencia(acertadas, melhor, combinacoes)
