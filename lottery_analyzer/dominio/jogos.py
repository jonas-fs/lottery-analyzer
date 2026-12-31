"""Leitura de jogos em texto e conferência. Funções puras, sem banco e sem rede."""

import re
import secrets
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import comb

from .loteria import RegrasLoteria
from .resultado import ResultadoInvalido, recusar_fora_ou_repetidas, separar_dezenas

MAXIMO_JOGOS = 10_000
MAXIMO_GERADOS = 1_000
MAXIMO_DIVERGENCIAS = 1_000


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


def gerar_jogos(
    quantidade: int,
    dezenas_por_jogo: int,
    regras: RegrasLoteria,
    evitar: Iterable[tuple[int, ...]] = (),
) -> list[tuple[int, ...]]:
    """Sorteia jogos diferentes entre si e dos que estão em `evitar`."""
    if not regras.min_dezenas_jogo <= dezenas_por_jogo <= regras.max_dezenas_jogo:
        raise ResultadoInvalido(
            f"Escolha de {regras.min_dezenas_jogo} a {regras.max_dezenas_jogo} dezenas por jogo."
        )
    if not 1 <= quantidade <= MAXIMO_GERADOS:
        raise ResultadoInvalido(f"Gere de 1 a {MAXIMO_GERADOS} jogos por vez.")
    sorteador = secrets.SystemRandom()
    todas = range(regras.menor_dezena, regras.maior_dezena + 1)
    usados = {j for j in evitar if len(j) == dezenas_por_jogo}
    if comb(len(todas), dezenas_por_jogo) - len(usados) < quantidade:
        raise ResultadoInvalido("Não há tantos jogos diferentes para gerar.")
    gerados: list[tuple[int, ...]] = []
    while len(gerados) < quantidade:
        jogo = tuple(sorted(sorteador.sample(todas, dezenas_por_jogo)))
        if jogo not in usados:
            usados.add(jogo)
            gerados.append(jogo)
    return gerados


@dataclass(frozen=True)
class Divergencia:
    """Um par de jogos parecidos, ou um jogo sem par do outro lado."""

    a: tuple[int, ...] | None
    b: tuple[int, ...] | None

    @property
    def so_em_a(self) -> list[int]:
        return sorted(set(self.a or ()) - set(self.b or ()))

    @property
    def so_em_b(self) -> list[int]:
        return sorted(set(self.b or ()) - set(self.a or ()))


@dataclass(frozen=True)
class Comparacao:
    iguais: int
    divergencias: list[Divergencia]


def comparar_jogos(
    lista_a: Sequence[tuple[int, ...]], lista_b: Sequence[tuple[int, ...]]
) -> Comparacao:
    """Casa os jogos iguais, sem depender da ordem, e aproxima os que sobraram.

    Dois jogos que sobraram formam par se pelo menos metade das dezenas do maior coincide.
    Os pares mais parecidos são formados primeiro.
    """
    restam_a, restam_b = Counter(lista_a), Counter(lista_b)
    comuns = restam_a & restam_b
    sobra_a = sorted((restam_a - comuns).elements())
    sobra_b = sorted((restam_b - comuns).elements())
    if max(len(sobra_a), len(sobra_b)) > MAXIMO_DIVERGENCIAS:
        raise ResultadoInvalido(
            f"As listas têm mais de {MAXIMO_DIVERGENCIAS} jogos diferentes. Confira se são as "
            "listas certas."
        )
    candidatos = []
    for i, a in enumerate(sobra_a):
        conjunto = set(a)
        for k, b in enumerate(sobra_b):
            coincidem = len(conjunto.intersection(b))
            if coincidem * 2 >= max(len(a), len(b)):
                diferentes = len(a) + len(b) - 2 * coincidem
                candidatos.append((diferentes, i, k))
    livres_a, livres_b = set(range(len(sobra_a))), set(range(len(sobra_b)))
    divergencias = []
    for _, i, k in sorted(candidatos):
        if i in livres_a and k in livres_b:
            livres_a.remove(i)
            livres_b.remove(k)
            divergencias.append(Divergencia(sobra_a[i], sobra_b[k]))
    divergencias += [Divergencia(sobra_a[i], None) for i in sorted(livres_a)]
    divergencias += [Divergencia(None, sobra_b[k]) for k in sorted(livres_b)]
    return Comparacao(comuns.total(), divergencias)
