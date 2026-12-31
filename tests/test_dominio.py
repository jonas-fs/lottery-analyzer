import json
from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lottery_analyzer.dominio.caixa import interpretar_resposta
from lottery_analyzer.dominio.loteria import RegrasLoteria
from lottery_analyzer.dominio.resultado import (
    ResultadoInvalido,
    hoje_em_brasilia,
    montar_resultado_manual,
    separar_dezenas,
)

FAIXAS = {6: "Sena", 5: "Quina", 4: "Quadra"}
MEGA = RegrasLoteria("MEGA_SENA", "Mega-Sena", 1, 60, 6, 6, 20, FAIXAS, "")


@given(
    st.lists(st.integers(1, 60), min_size=6, max_size=6, unique=True),
    st.lists(
        st.sampled_from([" ", ",", "-", "\t", ", ", " - ", "\r\n", ";"]), min_size=5, max_size=5
    ),
)
def test_qualquer_separador_recupera_as_dezenas(dezenas, separadores):
    texto = "".join(f"{d:02d}{s}" for d, s in zip(dezenas, [*separadores, ""], strict=True))
    assert separar_dezenas(texto) == dezenas
    assert montar_resultado_manual(texto, "", "", MEGA).dezenas == tuple(sorted(dezenas))


@pytest.mark.parametrize(
    ("dezenas", "trecho"),
    [
        ("", "foram informadas 0"),
        ("1 2 3 4 5", "foram informadas 5"),
        ("1 2 3 4 5 6 7", "foram informadas 7"),
        ("1 2 3 4 5 5", "repetida: 05"),
        ("0 2 3 4 5 61", "00, 61"),
        ("1 2 3 4 5 x", "“x”"),
        ("1 2 3 4 5 ²", "“²”"),
    ],
)
def test_dezenas_invalidas(dezenas, trecho):
    with pytest.raises(ResultadoInvalido, match=trecho):
        montar_resultado_manual(dezenas, "", "", MEGA)


def test_numero_e_data_opcionais():
    completo = montar_resultado_manual("1 2 3 4 5 6", " 3099 ", "2026-12-15", MEGA)
    assert (completo.numero, completo.data) == (3099, date(2026, 12, 15))
    vazio = montar_resultado_manual("1 2 3 4 5 6", " ", "", MEGA)
    assert (vazio.numero, vazio.data) == (None, None)


@pytest.mark.parametrize("numero", ["0", "-1", "abc", "1234567", "1.5"])
def test_numero_invalido(numero):
    with pytest.raises(ResultadoInvalido, match="número"):
        montar_resultado_manual("1 2 3 4 5 6", numero, "", MEGA)


def test_data_invalida_ou_futura():
    amanha = (hoje_em_brasilia() + timedelta(days=1)).isoformat()
    for texto in ("15/12/2026", "2026-02-30", amanha):
        with pytest.raises(ResultadoInvalido, match="data"):
            montar_resultado_manual("1 2 3 4 5 6", "", texto, MEGA)


def test_json_real_da_caixa(dados_caixa):
    r = interpretar_resposta(json.dumps(dados_caixa), MEGA, 3099)
    assert r.dezenas == (28, 30, 33, 43, 51, 57)
    assert r.ordem_sorteio == (28, 33, 43, 57, 51, 30)
    assert (r.numero, r.data, r.acumulado) == (3099, date(2026, 12, 15), False)
    assert r.arrecadado_centavos == 3592548000
    assert r.acumulado_proximo_centavos == 19892867122
    assert r.estimado_proximo_centavos == 100000000000
    assert [(f.faixa, f.ganhadores, f.premio_centavos) for f in r.rateio] == [
        (1, 1, 1531703635),
        (2, 18, 5823121),
        (3, 1883, 79520),
    ]


@pytest.mark.parametrize("rateio", [None, [], "x", [None, {"faixa": 1}]])
def test_rateio_ausente_nao_impede_a_importacao(dados_caixa, rateio):
    dados_caixa["listaRateioPremio"] = rateio
    assert interpretar_resposta(json.dumps(dados_caixa), MEGA).rateio == ()


def test_campos_informativos_podem_faltar(dados_caixa):
    minimo = {k: dados_caixa[k] for k in ("numero", "dataApuracao", "listaDezenas")}
    r = interpretar_resposta(json.dumps(minimo), MEGA)
    assert r.arrecadado_centavos is None and r.acumulado is None and r.ordem_sorteio is None


@pytest.mark.parametrize(
    "mudanca",
    [
        {"numero": None},
        {"numero": 0},
        {"dataApuracao": None},
        {"dataApuracao": "2026-12-15"},
        {"listaDezenas": None},
        {"listaDezenas": ["28", "30", "33", "43", "51", "61"]},
        {"listaDezenas": ["28", "28", "33", "43", "51", "57"]},
        {"listaDezenas": ["28", "30", "33", "43", "51", None]},
        {"dezenasSorteadasOrdemSorteio": ["01", "33", "43", "57", "51", "30"]},
        {"tipoJogo": "QUINA"},
    ],
)
def test_resposta_inconsistente_e_recusada(dados_caixa, mudanca):
    with pytest.raises(ResultadoInvalido):
        interpretar_resposta(json.dumps(dados_caixa | mudanca), MEGA)


@pytest.mark.parametrize("texto", ["", "<html>bloqueado</html>", "[]", "null"])
def test_resposta_que_nao_e_o_json_esperado(texto):
    with pytest.raises(ResultadoInvalido):
        interpretar_resposta(texto, MEGA)


def test_concurso_diferente_do_pedido(dados_caixa):
    with pytest.raises(ResultadoInvalido, match="3098"):
        interpretar_resposta(json.dumps(dados_caixa), MEGA, 3098)
