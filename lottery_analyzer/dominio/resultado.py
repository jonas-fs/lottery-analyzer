"""Validação de resultados. Funções puras, sem banco e sem rede."""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from .loteria import RegrasLoteria

# O Brasil não tem horário de verão desde 2019. O deslocamento fixo dispensa a base de
# fusos horários, que não vem com o Windows.
FUSO_BRASILIA = timezone(timedelta(hours=-3))
MAIOR_NUMERO_CONCURSO = 999_999


class ResultadoInvalido(ValueError):
    """O resultado não obedece às regras. A mensagem pode ser mostrada ao usuário."""


@dataclass(frozen=True)
class FaixaRateio:
    faixa: int
    descricao: str
    ganhadores: int
    premio_centavos: int


@dataclass(frozen=True)
class Resultado:
    dezenas: tuple[int, ...]
    numero: int | None = None
    data: date | None = None
    ordem_sorteio: tuple[int, ...] | None = None
    acumulado: bool | None = None
    arrecadado_centavos: int | None = None
    acumulado_proximo_centavos: int | None = None
    estimado_proximo_centavos: int | None = None
    rateio: tuple[FaixaRateio, ...] = field(default=())


def hoje_em_brasilia() -> date:
    return datetime.now(FUSO_BRASILIA).date()


def separar_dezenas(texto: str) -> list[int]:
    """Separa por vírgula, espaço, traço, tabulação, ponto e vírgula ou quebra de linha."""
    partes = [p for p in re.split(r"[,;\-\s]+", texto) if p]
    for parte in partes:
        if not re.fullmatch(r"[0-9]{1,3}", parte):
            raise ResultadoInvalido(f"“{parte[:20]}” não é uma dezena.")
    return [int(p) for p in partes]


def recusar_fora_ou_repetidas(dezenas: Sequence[int], regras: RegrasLoteria) -> None:
    fora = [d for d in dezenas if not regras.menor_dezena <= d <= regras.maior_dezena]
    if fora:
        lista = ", ".join(f"{d:02d}" for d in fora)
        raise ResultadoInvalido(
            f"Fora do intervalo de {regras.menor_dezena:02d} a {regras.maior_dezena:02d}: {lista}."
        )
    repetidas = sorted(d for d, vezes in Counter(dezenas).items() if vezes > 1)
    if repetidas:
        lista = ", ".join(f"{d:02d}" for d in repetidas)
        raise ResultadoInvalido(f"Dezena repetida: {lista}.")


def validar_dezenas(dezenas: Sequence[int], regras: RegrasLoteria) -> tuple[int, ...]:
    """Devolve as dezenas em ordem crescente ou explica por que foram recusadas."""
    recusar_fora_ou_repetidas(dezenas, regras)
    if len(dezenas) != regras.dezenas_sorteadas:
        raise ResultadoInvalido(
            f"O resultado precisa de {regras.dezenas_sorteadas} dezenas; "
            f"foram informadas {len(dezenas)}."
        )
    return tuple(sorted(dezenas))


def interpretar_numero(texto: str) -> int | None:
    texto = texto.strip()
    if not texto:
        return None
    if not re.fullmatch(r"[0-9]{1,6}", texto) or int(texto) == 0:
        raise ResultadoInvalido("O número do concurso deve ser um inteiro positivo.")
    return int(texto)


def interpretar_data(texto: str) -> date | None:
    """Recebe a data do campo do navegador (AAAA-MM-DD)."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        data = date.fromisoformat(texto)
    except ValueError:
        raise ResultadoInvalido("A data informada não é válida.") from None
    if data > hoje_em_brasilia():
        raise ResultadoInvalido("A data do sorteio não pode estar no futuro.")
    return data


def montar_resultado_manual(
    dezenas: str, numero: str, data: str, regras: RegrasLoteria
) -> Resultado:
    return Resultado(
        dezenas=validar_dezenas(separar_dezenas(dezenas), regras),
        numero=interpretar_numero(numero),
        data=interpretar_data(data),
    )
