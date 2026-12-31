"""Regras de uma loteria. O domínio não conhece nenhuma loteria pelo nome."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class RegrasLoteria:
    codigo: str
    nome: str
    menor_dezena: int
    maior_dezena: int
    dezenas_sorteadas: int
    min_dezenas_jogo: int
    max_dezenas_jogo: int
    # Acertos -> nome da faixa, da mais alta para a mais baixa.
    faixas: Mapping[int, str]
    url_api: str
