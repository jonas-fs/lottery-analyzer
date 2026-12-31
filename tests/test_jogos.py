import re
import time
from html import unescape
from itertools import combinations
from math import comb

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from lottery_analyzer.adaptadores.banco import Concurso
from lottery_analyzer.dominio.jogos import JogoLido, conferir, interpretar_jogos
from lottery_analyzer.dominio.loteria import RegrasLoteria
from lottery_analyzer.dominio.resultado import ResultadoInvalido
from lottery_analyzer.servicos import jogos

FAIXAS = {6: "Sena", 5: "Quina", 4: "Quadra"}
MEGA = RegrasLoteria("MEGA_SENA", "Mega-Sena", 1, 60, 6, 6, 20, FAIXAS, "")
SORTEIO = (28, 30, 33, 43, 51, 57)

jogo = st.lists(st.integers(1, 60), min_size=6, max_size=20, unique=True)


@given(
    st.lists(jogo, min_size=1, max_size=8),
    st.sampled_from([" ", ",", "-", "\t", ", ", " - ", "  ", "–"]),
    st.sampled_from([";", "\n", "\r\n", " ; ", "\n\n", ";\n"]),
)
def test_qualquer_separador_recupera_os_jogos(lista, entre_dezenas, entre_jogos):
    texto = entre_jogos.join(entre_dezenas.join(f"{d:02d}" for d in j) for j in lista)
    leitura = interpretar_jogos(texto, MEGA)
    assert leitura.erros == []
    assert [j.dezenas for j in leitura.jogos] == [tuple(sorted(j)) for j in lista]


@given(st.text(max_size=200))
def test_nenhum_texto_derruba_o_leitor(texto):
    for lido in interpretar_jogos(texto, MEGA).jogos:
        assert 6 <= len(set(lido.dezenas)) == len(lido.dezenas) <= 20


def test_erros_trazem_linha_e_motivo_sem_perder_os_validos():
    vinte_e_um = " ".join(str(n) for n in range(1, 22))
    texto = f"1 2 3 4 5 6\n\n1 2 3 4 5\n1 2 3 4 5 61\n1 2 3 4 5 5\n1 2 3 4 5 x\n{vinte_e_um}"
    leitura = interpretar_jogos(texto, MEGA)
    assert [j.linha for j in leitura.jogos] == [1]
    assert [e.linha for e in leitura.erros] == [3, 4, 5, 6, 7]
    trechos = ["este tem 5", "61", "repetida: 05", "“x”", "este tem 21"]
    for erro, trecho in zip(leitura.erros, trechos, strict=True):
        assert trecho in erro.motivo


@pytest.mark.parametrize(
    "texto", ["01-10", "01-10 15 20 30 40", "1 2 3 4 05 - 10", "01–10,2,3,4,5"]
)
def test_intervalo_e_recusado(texto):
    leitura = interpretar_jogos(texto, MEGA)
    assert leitura.jogos == [] and "intervalo" in leitura.erros[0].motivo


@pytest.mark.parametrize("texto", ["05-10-20-30-40-50", "01-02 03-04 05-06", "10-20-30 40,50 60"])
def test_traco_sem_ambiguidade_e_aceito(texto):
    assert len(interpretar_jogos(texto, MEGA).jogos) == 1


def test_repetidos_sao_sinalizados_e_ponto_e_virgula_e_explicado():
    leitura = interpretar_jogos("1 2 3 4 5 6;6 5 4 3 2 1", MEGA)
    assert [j.repetido for j in leitura.jogos] == [False, True]
    assert "separa jogos" in interpretar_jogos("1;2;3;4;5;6", MEGA).erros[0].motivo


def test_limite_de_jogos(monkeypatch):
    monkeypatch.setattr("lottery_analyzer.dominio.jogos.MAXIMO_JOGOS", 2)
    leitura = interpretar_jogos("1 2 3 4 5 6\n" * 3, MEGA)
    assert len(leitura.jogos) == 2 and "limite" in leitura.erros[0].motivo


@settings(max_examples=40, deadline=None)
@given(st.lists(st.integers(1, 60), min_size=6, max_size=10, unique=True))
def test_combinacoes_iguais_a_contagem_uma_a_uma(dezenas):
    sorteio = (1, 2, 3, 4, 5, 6)
    # Metade das dezenas sorteadas entra à força, para que haja premiação com frequência.
    dezenas = sorted({*dezenas[:5], *sorteio[:4]})
    contagem = {k: 0 for k in FAIXAS}
    for aposta in combinations(dezenas, 6):
        acertos = len(set(aposta) & set(sorteio))
        if acertos in contagem:
            contagem[acertos] += 1
    assert conferir(dezenas, sorteio, MEGA).combinacoes == {k: v for k, v in contagem.items() if v}


@given(jogo)
def test_soma_de_todas_as_faixas_e_o_total_de_apostas(dezenas):
    todas = RegrasLoteria("X", "X", 1, 60, 6, 6, 20, {k: str(k) for k in range(6, -1, -1)}, "")
    assert sum(conferir(dezenas, SORTEIO, todas).combinacoes.values()) == comb(len(dezenas), 6)


@pytest.mark.parametrize(
    ("dezenas", "faixa", "combinacoes"),
    [
        ([28, 30, 33, 43, 51, 57], "Sena", {6: 1}),
        ([28, 30, 33, 43, 51, 1], "Quina", {5: 1}),
        ([28, 30, 33, 43, 51, 1, 2], "Quina", {5: 2, 4: 5}),
        ([28, 30, 33, 43, 1, 2], "Quadra", {4: 1}),
        ([28, 30, 33, 1, 2, 3], None, {}),
        ([28, 30, 33, 43, 51, 57, 1], "Sena", {6: 1, 5: 6}),
    ],
)
def test_exemplos_de_conferencia(dezenas, faixa, combinacoes):
    c = conferir(dezenas, SORTEIO, MEGA)
    assert (c.faixa, c.combinacoes) == (faixa, combinacoes)


@pytest.mark.parametrize("codificacao", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_arquivo_em_varias_codificacoes(codificacao):
    assert "1–2 ç" in jogos.ler_arquivo("1–2 ç".encode(codificacao))


@pytest.mark.parametrize("conteudo", [b"PK\x03\x04abc", b"%PDF-1.7", b"1\x002", b"1" * 900_001])
def test_arquivo_recusado(conteudo):
    with pytest.raises(ResultadoInvalido):
        jogos.ler_arquivo(conteudo)


def test_dez_mil_jogos_em_menos_de_dois_segundos(sessao, loteria):
    lidos = [JogoLido(1, tuple(range(1 + i % 40, 21 + i % 40))) for i in range(10_000)]
    lote = jogos.salvar(sessao, loteria, "", "texto", lidos)
    concurso = Concurso(
        loteria_id=loteria.id, dezenas=list(SORTEIO), rateio=[], origem="manual", versao=1
    )
    sessao.add(concurso)
    sessao.commit()
    inicio = time.perf_counter()
    resumo = jogos.conferir_lote(sessao, lote, concurso)
    assert time.perf_counter() - inicio < 2
    acertos = [len(j.conferencia.acertadas) for j in resumo.jogos]
    assert len(acertos) == 10_000 and acertos == sorted(acertos, reverse=True)


def campos(html: str) -> dict[str, str]:
    """Lê a prévia como o navegador a enviaria."""
    texto = re.search(r"<textarea[^>]*>\n(.*?)</textarea>", html, re.S)[1]
    ocultos = dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', html))
    return {"texto": unescape(texto).replace("\r\n", "\n").replace("\n", "\r\n"), **ocultos}


def test_previa_salvar_e_conferir(web):
    web.post("/resultados/importar", data={"numero": "3099"})
    previa = web.post(
        "/jogos/previa", data={"texto": "28 30 33 43 51 1 2\r\n1-2-3-4-5-6", "nome": "Bolão <A>"}
    )
    assert "2 jogos válidos" in previa.text
    assert "Nenhum jogo salvo" in web.get("/jogos").text

    salvo = web.post("/jogos/salvar", data=campos(previa.text) | {"nome": "Bolão <A>"})
    assert salvo.url.path == "/jogos/1"
    assert "Bolão &lt;A&gt;" in salvo.text and "Concurso 3099, 15/12/2026" in salvo.text

    conferencia = web.get("/jogos/1/conferir?concurso=1").text
    assert "2 de quina, 5 de quadra" in conferencia
    assert conferencia.count('class="acerto"') == 5


def test_nao_salva_com_erro_nem_texto_que_mudou(web):
    previa = web.post("/jogos/previa", data={"texto": "1 2 3 4 5 6\n1 2 3"})
    assert ">Salvar" not in previa.text
    assert web.post("/jogos/salvar", data=campos(previa.text)).status_code == 422

    previa = web.post("/jogos/previa", data={"texto": "1 2 3 4 5 6"})
    mudou = web.post("/jogos/salvar", data=campos(previa.text) | {"texto": "1 2 3 4 5 7"})
    assert mudou.status_code == 409 and "mudou depois da prévia" in mudou.text
    assert "Nenhum jogo salvo" in web.get("/jogos").text
    assert web.post("/jogos/salvar", data=campos(mudou.text)).url.path == "/jogos/1"


def test_arquivo_e_entradas_vazias(web):
    arquivo = {"arquivo": ("jogos.txt", b"1,2,3,4,5,6\r\n7,8,9,10,11,12", "text/plain")}
    previa = web.post("/jogos/previa", files=arquivo)
    assert "2 jogos válidos" in previa.text and campos(previa.text)["origem"] == "arquivo"
    assert web.post("/jogos/previa", files=arquivo, data={"texto": "1"}).status_code == 422
    assert web.post("/jogos/previa", data={"texto": " \n "}).status_code == 422


@pytest.mark.parametrize("caminho", ["/jogos/9", "/jogos/9/conferir?concurso=1"])
def test_lote_inexistente(web, caminho):
    assert web.get(caminho).status_code == 404
