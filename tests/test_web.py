import httpx
import pytest


def test_saude_e_estaticos(web):
    assert web.get("/saude").json()["situacao"] == "ok"
    resposta = web.get("/static/estilo.css")
    assert resposta.headers["content-type"].startswith("text/css")


def test_importar_e_ver(web):
    assert "Nenhum resultado" in web.get("/").text
    resposta = web.post("/resultados/importar", data={"numero": ""})
    assert resposta.url.path == "/resultados/1"
    for trecho in ("Concurso 3099", "15/12/2026", "R$ 15.317.036,35", "1.883", "importado"):
        assert trecho in resposta.text
    assert ">3099<" in web.get("/").text


def test_manual_funciona_com_a_caixa_fora_do_ar(web, caixa):
    caixa.respostas = [httpx.ConnectError("sem rede")]
    falha = web.post("/resultados/importar", data={"numero": "3099"})
    assert falha.status_code == 502
    assert "manualmente" in falha.text and 'value="3099"' in falha.text

    ok = web.post("/resultados/novo", data={"dezenas": "1,2,3,4,5,6", "numero": "", "data": ""})
    assert "Resultado sem número" in ok.text and "sem data" in ok.text


def test_erro_mantem_o_que_foi_digitado_e_escapa_html(web):
    resposta = web.post("/resultados/novo", data={"dezenas": '"><script>x', "numero": "7"})
    assert resposta.status_code == 422
    assert "<script>" not in resposta.text
    assert 'value="7"' in resposta.text


def test_corrigir(web):
    web.post("/resultados/novo", data={"dezenas": "1 2 3 4 5 6", "numero": "10"})
    assert 'value="01 02 03 04 05 06"' in web.get("/resultados/1/corrigir").text
    resposta = web.post("/resultados/1/corrigir", data={"dezenas": "1 2 3 4 5 7", "numero": "10"})
    assert resposta.url.path == "/resultados/2"
    assert "Versões anteriores" in resposta.text
    assert "foi substituída" in web.get("/resultados/1").text
    assert web.get("/resultados/1/corrigir").status_code == 404


def test_paginacao(web):
    for numero in range(1, 52):
        web.post(
            "/resultados/novo",
            data={"dezenas": "1 2 3 4 5 6", "numero": str(numero)},
            follow_redirects=False,
        )
    assert "Página 1 de 2" in web.get("/").text
    assert ">1</a>" in web.get("/?p=2").text


def test_configuracoes(web):
    ruim = web.post("/configuracoes", data={"api_timeout_segundos": "0", "api_tentativas": "1"})
    assert ruim.status_code == 422
    boa = web.post("/configuracoes", data={"api_timeout_segundos": "5", "api_tentativas": "1"})
    assert "Configurações salvas" in boa.text and 'value="5"' in boa.text


@pytest.mark.parametrize(
    ("caminho", "status"),
    [
        ("/x", 404),
        ("/resultados/9", 404),
        ("/resultados/abc", 422),
        ("/?p=0", 422),
        (f"/resultados/{10**30}", 422),
    ],
)
def test_enderecos_invalidos(web, caminho, status):
    resposta = web.get(caminho)
    assert resposta.status_code == status
    assert "Voltar aos resultados" in resposta.text


@pytest.mark.parametrize(
    ("cabecalhos", "aceito"),
    [
        ({"sec-fetch-site": "cross-site"}, False),
        ({"sec-fetch-site": "same-site"}, False),
        ({"sec-fetch-site": "same-origin"}, True),
        ({"origin": "https://outro.test"}, False),
        ({"origin": "null"}, False),
        ({"origin": "http://testserver"}, True),
    ],
)
def test_formulario_de_outro_site_e_recusado(web, cabecalhos, aceito):
    dados = {"dezenas": "1 2 3 4 5 6"}
    resposta = web.post("/resultados/novo", data=dados, headers=cabecalhos)
    assert resposta.status_code == (200 if aceito else 403)
