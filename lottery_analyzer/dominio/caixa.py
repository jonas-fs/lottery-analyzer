"""Conversão do JSON da Caixa em um Resultado validado.

O formato não é documentado publicamente. Só número, data e dezenas são exigidos; os
campos informativos ausentes ou nulos não impedem a importação.
"""

import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .loteria import RegrasLoteria
from .resultado import (
    MAIOR_NUMERO_CONCURSO,
    FaixaRateio,
    Resultado,
    ResultadoInvalido,
    validar_dezenas,
)


def interpretar_resposta(
    texto: str, regras: RegrasLoteria, numero_pedido: int | None = None
) -> Resultado:
    try:
        # Decimal evita erro de arredondamento nos valores em reais.
        dados = json.loads(texto, parse_float=Decimal)
    except ValueError:
        raise ResultadoInvalido("A resposta da Caixa não é um JSON válido.") from None
    if not isinstance(dados, dict):
        raise ResultadoInvalido("A resposta da Caixa não tem o formato esperado.")

    tipo = dados.get("tipoJogo")
    if tipo is not None and tipo != regras.codigo:
        raise ResultadoInvalido(f"A Caixa devolveu outra loteria: {str(tipo)[:40]}.")

    numero = _inteiro(dados.get("numero"))
    if numero is None or not 0 < numero <= MAIOR_NUMERO_CONCURSO:
        raise ResultadoInvalido("A resposta da Caixa não traz o número do concurso.")
    if numero_pedido is not None and numero != numero_pedido:
        raise ResultadoInvalido(
            f"Foi pedido o concurso {numero_pedido}, mas a Caixa devolveu o {numero}."
        )

    dezenas = validar_dezenas(_dezenas(dados.get("listaDezenas")), regras)
    ordem = None
    if dados.get("dezenasSorteadasOrdemSorteio"):
        ordem = tuple(_dezenas(dados["dezenasSorteadasOrdemSorteio"]))
        if tuple(sorted(ordem)) != dezenas:
            raise ResultadoInvalido(
                "As duas listas de dezenas da Caixa não são iguais; o resultado foi recusado."
            )

    acumulado = dados.get("acumulado")
    return Resultado(
        dezenas=dezenas,
        numero=numero,
        data=_data(dados.get("dataApuracao")),
        ordem_sorteio=ordem,
        acumulado=acumulado if isinstance(acumulado, bool) else None,
        arrecadado_centavos=_centavos(dados.get("valorArrecadado")),
        acumulado_proximo_centavos=_centavos(dados.get("valorAcumuladoProximoConcurso")),
        estimado_proximo_centavos=_centavos(dados.get("valorEstimadoProximoConcurso")),
        rateio=_rateio(dados.get("listaRateioPremio")),
    )


def _inteiro(valor: Any) -> int | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.isascii() and valor.isdigit() and len(valor) <= 12:
        return int(valor)
    return None


def _dezenas(valor: Any) -> list[int]:
    if not isinstance(valor, list) or not valor:
        raise ResultadoInvalido("A resposta da Caixa não traz as dezenas sorteadas.")
    dezenas = [_inteiro(item) for item in valor]
    if None in dezenas:
        raise ResultadoInvalido("A resposta da Caixa traz uma dezena inválida.")
    return [d for d in dezenas if d is not None]


def _data(valor: Any) -> date:
    try:
        return datetime.strptime(valor, "%d/%m/%Y").date()
    except (TypeError, ValueError):
        raise ResultadoInvalido("A resposta da Caixa não traz uma data válida.") from None


def _centavos(valor: Any) -> int | None:
    if valor is None or isinstance(valor, bool):
        return None
    try:
        return int((Decimal(str(valor)) * 100).to_integral_value())
    except (InvalidOperation, ValueError, OverflowError):
        return None


def _rateio(valor: Any) -> tuple[FaixaRateio, ...]:
    if not isinstance(valor, list):
        return ()
    faixas = []
    for item in valor:
        if not isinstance(item, dict):
            continue
        faixa = _inteiro(item.get("faixa"))
        ganhadores = _inteiro(item.get("numeroDeGanhadores"))
        premio = _centavos(item.get("valorPremio"))
        if faixa is None or ganhadores is None or premio is None:
            continue
        descricao = str(item.get("descricaoFaixa") or f"Faixa {faixa}").replace("\0", "").strip()
        faixas.append(FaixaRateio(faixa, descricao, ganhadores, premio))
    return tuple(sorted(faixas, key=lambda f: f.faixa))
