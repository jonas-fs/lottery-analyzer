import re
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from sintetico import fotografar, marcar, modelo, preencher, volante_vazio

from lottery_analyzer.dominio.volante import CampoMedido, interpretar_volante
from lottery_analyzer.servicos.volantes import ler_foto
from lottery_analyzer.visao.leitor import FotoInvalida, abrir_foto

LIMITES = SimpleNamespace(min_dezenas_jogo=6, max_dezenas_volante=15)
JOGOS = [[1, 10, 28, 33, 51, 60], [7, 14, 23, 29, 48, 53], [5, 6, 15, 16, 45, 46]]


def medir(**marcas):
    """Campos vazios e nítidos, com a tinta indicada em `campo={valor: tinta}`."""
    return {
        nome: CampoMedido({v: 0.0 for v in campo.valores} | marcas.get(nome, {}), 0.9)
        for nome, campo in modelo().campos.items()
    }


def interpretar(**marcas):
    return interpretar_volante(medir(**marcas), 3, 6, 15)


SEIS = {d: 0.9 for d in range(1, 7)}


def test_volante_completo():
    leitura = interpretar(
        jogo_1=SEIS, jogo_3=SEIS, quantidade={6: 1}, cotas_dezena={1: 1}, cotas_unidade={2: 1}
    )
    assert [j.indice for j in leitura.validos] == [1, 3]
    assert leitura.jogos[1].vazio
    assert (leitura.quantidade, leitura.cotas, leitura.precisa_revisao) == (6, 12, False)


def test_volante_vazio():
    leitura = interpretar()
    assert (leitura.validos, leitura.cotas, leitura.precisa_revisao) == ([], None, False)
    assert all(j.vazio for j in leitura.jogos)


def test_jogo_anulado_nao_e_valido():
    leitura = interpretar(jogo_1=SEIS, jogo_2=SEIS, anular_1={1: 1}, quantidade={6: 1})
    assert [j.indice for j in leitura.validos] == [2]


@pytest.mark.parametrize(
    ("marcas", "trecho"),
    [
        ({"jogo_1": SEIS}, "quantidade de números não está marcada"),
        ({"jogo_1": SEIS, "quantidade": {7: 1}}, "o volante indica 7"),
        ({"jogo_1": {1: 1}, "quantidade": {6: 1}}, "de 6 a 15"),
        ({"jogo_1": {d: 1 for d in range(1, 17)}}, "São 16 dezenas"),
        ({"jogo_1": SEIS | {60: 0.2}, "quantidade": {6: 1}}, "não incluída: 60"),
        ({"jogo_1": {60: 0.1}}, "não incluída: 60"),
        ({"jogo_1": SEIS, "quantidade": {6: 1}, "anular_1": {1: 0.2}}, "anular"),
        ({"quantidade": {6: 1, 7: 1}}, "mais de uma marca"),
        ({"surpresinha": {3: 1}}, "Surpresinha"),
        ({"teimosinha": {2: 1}, "cotas_unidade": {5: 1}}, "Teimosinha junto com bolão"),
        ({"cota_limite": {100: 1}, "cotas_unidade": {5: 1}}, "cota limite"),
        ({"cotas_dezena": {5: 1}}, "Falta a unidade"),
    ],
)
def test_situacoes_que_pedem_revisao(marcas, trecho):
    leitura = interpretar(**marcas)
    avisos = leitura.avisos + [a for j in leitura.jogos for a in j.avisos]
    assert any(trecho in a for a in avisos), avisos


def test_cota_limite():
    assert interpretar(cota_limite={100: 1}).cotas == 100


@pytest.mark.parametrize(
    "defeitos",
    [
        {},
        {"giro": 100, "perspectiva": 0.06, "sombra": 0.5, "ruido": 6},
        {"borrao": 2, "brilho": 0.5, "escala": 0.5, "qualidade": 50},
    ],
)
def test_foto_com_defeitos(defeitos):
    sorte = np.random.default_rng(7)
    foto = fotografar(preencher(JOGOS, sorte, quantidade=6), sorte, **defeitos)
    [lido] = ler_foto(foto, LIMITES)
    assert [j.dezenas for j in lido.leitura.jogos] == JOGOS
    assert not lido.leitura.precisa_revisao


def test_todos_os_campos_e_marca_fraca():
    sorte = np.random.default_rng(3)
    imagem = preencher(JOGOS[:2], sorte, quantidade=6)
    for campo, valor in [("anular_2", 1), ("cotas_dezena", 9), ("cotas_unidade", 9)]:
        marcar(imagem, campo, valor, sorte=sorte)
    for campo, valor in [("surpresinha", 7), ("teimosinha", 8)]:
        marcar(imagem, campo, valor, "x", sorte)
    marcar(imagem, "jogo_1", 40, "risco", sorte)
    [lido] = ler_foto(fotografar(imagem, sorte), LIMITES)
    leitura = lido.leitura
    assert (leitura.cotas, leitura.surpresinha, leitura.teimosinha) == (99, 7, 8)
    assert leitura.jogos[0].duvidosas == [40]
    assert [j.dezenas for j in leitura.validos] == JOGOS[:1]


def test_dois_volantes_na_ordem_da_foto():
    sorte = np.random.default_rng(5)
    lado_a_lado = np.hstack([preencher([j], sorte, 6) for j in JOGOS[:2]])
    lidos = ler_foto(fotografar(lado_a_lado, sorte, giro=3), LIMITES)
    assert [v.leitura.jogos[0].dezenas for v in lidos] == JOGOS[:2]


def test_volante_cortado_avisa():
    sorte = np.random.default_rng(5)
    imagem = preencher(JOGOS, sorte, 6)[:1250]
    _, foto = cv2.imencode(".png", imagem)
    [lido] = ler_foto(foto.tobytes(), LIMITES)
    assert [j.dezenas for j in lido.leitura.jogos] == [*JOGOS[:2], []]
    assert "cortado" in lido.leitura.jogos[2].avisos[0]


def test_foto_muito_desfocada_nao_e_lida_sem_aviso():
    sorte = np.random.default_rng(5)
    foto = fotografar(preencher(JOGOS, sorte, 6), sorte, borrao=7)
    assert all(v.leitura is None or v.leitura.precisa_revisao for v in ler_foto(foto, LIMITES))


def test_foto_sem_volante():
    ruido = np.random.default_rng(0).integers(0, 255, (600, 600, 3)).astype(np.uint8)
    for imagem in (ruido, np.zeros((50, 50, 3), np.uint8)):
        assert ler_foto(cv2.imencode(".png", imagem)[1].tobytes(), LIMITES) == []


@pytest.mark.parametrize("conteudo", [b"", b"GIF89a", b"\xff\xd8\xff corrompido"])
def test_arquivo_que_nao_e_foto(conteudo):
    with pytest.raises(FotoInvalida):
        abrir_foto(conteudo)


def test_png_gigante_e_recusado():
    cabecalho = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + (60_000).to_bytes(4, "big") * 2
    with pytest.raises(FotoInvalida):
        abrir_foto(cabecalho + b"\x08\x02\x00\x00\x00" + b"\0" * 64)


def test_da_foto_aos_jogos_salvos(web):
    sorte = np.random.default_rng(9)
    foto = fotografar(preencher(JOGOS, sorte, 6), sorte)
    resposta = web.post("/volantes", files={"foto": ("v.jpg", foto, "image/jpeg")})
    assert resposta.status_code == 200
    marcadas = re.findall(r'name="dezena" value="(\S+)" checked', resposta.text)
    assert marcadas == [f"1-{i}-{d}" for i, jogo in enumerate(JOGOS, 1) for d in jogo]
    assert "img-src 'self' data:" in resposta.headers["content-security-policy"]
    corrigidas = ["1-1-2" if m == "1-1-1" else m for m in marcadas]
    previa = web.post("/jogos/do-volante", data={"dezena": corrigidas, "incluir": ["1-1", "1-2"]})
    assert "02 10 28 33 51 60\n07 14 23 29 48 53<" in previa.text
    assert 'name="origem" value="imagem"' in previa.text


def test_envio_invalido(web):
    assert web.get("/volantes").status_code == 200
    assert web.post("/volantes").status_code == 422
    vazia = cv2.imencode(".png", np.zeros((80, 80, 3), np.uint8))[1].tobytes()
    resposta = web.post("/volantes", files={"foto": ("v.png", vazia, "image/png")})
    assert "Nenhum volante conhecido" in resposta.text


def test_modelo_vazio_nao_tem_marcas():
    [lido] = ler_foto(cv2.imencode(".png", volante_vazio())[1].tobytes(), LIMITES)
    assert lido.leitura.validos == [] and not lido.leitura.precisa_revisao


def test_grade_vazia_ou_adulterada(web):
    assert web.post("/jogos/do-volante", data={"incluir": "1-1"}).status_code == 422
    dados = {"incluir": "1-1", "dezena": ["1-1-x"]}
    assert web.post("/jogos/do-volante", data=dados).status_code == 422


@pytest.mark.parametrize("defeitos", [{}, {"giro": 30, "perspectiva": 0.05, "borrao": 1.5}])
def test_mega_da_virada(defeitos):
    sorte = np.random.default_rng(11)
    codigo = "mega-da-virada"
    imagem = preencher(JOGOS, sorte, 6, codigo=codigo)
    marcar(imagem, "cota_limite", 100, sorte=sorte, codigo=codigo)
    [lido] = ler_foto(fotografar(imagem, sorte, **defeitos), LIMITES)
    assert lido.modelo == "Mega da Virada"
    assert [j.dezenas for j in lido.leitura.jogos] == JOGOS
    assert (lido.leitura.cotas, lido.leitura.precisa_revisao) == (100, False)
