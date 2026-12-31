"""Regras de uma loteria. O domínio não conhece nenhuma loteria pelo nome."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RegrasLoteria:
    codigo: str
    nome: str
    menor_dezena: int
    maior_dezena: int
    dezenas_sorteadas: int
    url_api: str
