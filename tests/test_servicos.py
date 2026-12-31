import httpx
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, select

from lottery_analyzer.adaptadores.banco import Base, Concurso, migrar
from lottery_analyzer.adaptadores.cliente_caixa import CaixaIndisponivel
from lottery_analyzer.dominio.resultado import ResultadoInvalido, montar_resultado_manual
from lottery_analyzer.servicos import configuracoes, resultados
from lottery_analyzer.servicos.resultados import Situacao


def manual(loteria, dezenas="28 30 33 43 51 57", numero="3099"):
    return montar_resultado_manual(dezenas, numero, "", loteria.regras())


def total(sessao):
    return sessao.scalar(select(func.count()).select_from(Concurso))


def test_migracao_corresponde_aos_modelos_e_pode_repetir(sessao):
    engine = sessao.get_bind()
    migrar(engine)
    with engine.connect() as conexao:
        assert compare_metadata(MigrationContext.configure(conexao), Base.metadata) == []


def test_loteria_semeada(loteria):
    assert (loteria.codigo, loteria.max_dezenas_jogo, loteria.max_dezenas_volante) == (
        "MEGA_SENA",
        20,
        15,
    )


def test_importa_ultimo_e_guarda_json_bruto(sessao, loteria, caixa):
    concurso, situacao = resultados.importar(sessao, loteria, caixa.cliente(), None)
    assert situacao == Situacao.NOVO
    assert caixa.urls == [loteria.url_api]
    assert '"numero": 3099' in concurso.json_bruto


def test_concurso_importado_nao_consulta_a_caixa_de_novo(sessao, loteria, caixa):
    resultados.importar(sessao, loteria, caixa.cliente(), 3099)
    _, situacao = resultados.importar(sessao, loteria, caixa.cliente(), 3099)
    assert situacao == Situacao.IGUAL
    assert caixa.urls == [f"{loteria.url_api}/3099"]


def test_atualizar_so_cria_versao_se_algo_relevante_mudou(sessao, loteria, caixa, dados_caixa):
    primeiro, _ = resultados.importar(sessao, loteria, caixa.cliente(), 3099)
    caixa.respostas = [dados_caixa | {"ultimoConcurso": False}]
    _, situacao = resultados.importar(sessao, loteria, caixa.cliente(), 3099, atualizar=True)
    assert (situacao, total(sessao)) == (Situacao.IGUAL, 1)

    caixa.respostas = [dados_caixa | {"valorArrecadado": 1.5}]
    novo, situacao = resultados.importar(sessao, loteria, caixa.cliente(), 3099, atualizar=True)
    assert (situacao, novo.versao, novo.arrecadado_centavos) == (Situacao.ATUALIZADO, 2, 150)
    assert resultados.historico(novo) == [primeiro]
    assert (primeiro.vigente, primeiro.arrecadado_centavos) == (False, 3592548000)


@pytest.mark.parametrize(
    ("dezenas", "esperada"),
    [("28 30 33 43 51 57", Situacao.ATUALIZADO), ("1 2 3 4 5 6", Situacao.DIVERGENTE)],
)
def test_caixa_substitui_o_manual_e_guarda_historico(sessao, loteria, caixa, dezenas, esperada):
    antigo = resultados.cadastrar_manual(sessao, loteria, manual(loteria, dezenas))
    novo, situacao = resultados.importar(sessao, loteria, caixa.cliente(), 3099)
    assert situacao == esperada
    assert (novo.origem, novo.versao, antigo.vigente) == ("api", 2, False)


def test_numero_repetido_e_recusado(sessao, loteria):
    resultados.cadastrar_manual(sessao, loteria, manual(loteria))
    with pytest.raises(ResultadoInvalido, match="já está cadastrado"):
        resultados.cadastrar_manual(sessao, loteria, manual(loteria, "1 2 3 4 5 6"))


def test_indice_do_banco_barra_gravacao_simultanea(sessao, loteria, monkeypatch):
    resultados.cadastrar_manual(sessao, loteria, manual(loteria))
    monkeypatch.setattr(resultados, "vigente_por_numero", lambda *_: None)
    with pytest.raises(ResultadoInvalido, match="já está cadastrado"):
        resultados.cadastrar_manual(sessao, loteria, manual(loteria))
    assert total(sessao) == 1


def test_correcao_manual(sessao, loteria):
    um = resultados.cadastrar_manual(sessao, loteria, manual(loteria))
    outro = resultados.cadastrar_manual(sessao, loteria, manual(loteria, numero="3098"))
    assert resultados.corrigir_manual(sessao, um, manual(loteria)) is um
    with pytest.raises(ResultadoInvalido, match="3098"):
        resultados.corrigir_manual(sessao, um, manual(loteria, numero="3098"))
    dois = resultados.corrigir_manual(sessao, um, manual(loteria, "1 2 3 4 5 6"))
    assert (dois.versao, um.dezenas) == (2, [28, 30, 33, 43, 51, 57])
    with pytest.raises(ResultadoInvalido, match="substituída"):
        resultados.corrigir_manual(sessao, um, manual(loteria))
    itens, quantidade = resultados.listar(sessao, loteria, 1)
    assert (itens, quantidade) == ([dois, outro], 2)


def test_importado_nao_aceita_correcao_manual(sessao, loteria, caixa):
    concurso, _ = resultados.importar(sessao, loteria, caixa.cliente(), 3099)
    with pytest.raises(ResultadoInvalido, match="Caixa"):
        resultados.corrigir_manual(sessao, concurso, manual(loteria, "1 2 3 4 5 6"))


def test_cliente_tenta_de_novo_em_falha_temporaria(caixa, dados_caixa):
    caixa.respostas = [httpx.ConnectTimeout("lento"), 503, dados_caixa]
    assert "3099" in caixa.cliente().buscar("https://caixa.test", 3099, timeout=1, tentativas=3)
    assert caixa.esperas == [1, 2]


@pytest.mark.parametrize(("resposta", "consultas"), [(403, 1), (404, 1), (429, 3), (500, 3)])
def test_cliente_desiste(caixa, resposta, consultas):
    caixa.respostas = [resposta]
    with pytest.raises(CaixaIndisponivel, match=str(resposta)):
        caixa.cliente().buscar("https://caixa.test", None, timeout=1, tentativas=3)
    assert len(caixa.urls) == consultas


def test_configuracoes(sessao):
    assert configuracoes.ler(sessao) == {"api_timeout_segundos": 10, "api_tentativas": 3}
    with pytest.raises(configuracoes.ConfiguracaoInvalida):
        configuracoes.salvar(sessao, {"api_timeout_segundos": "20", "api_tentativas": "9"})
    assert configuracoes.ler(sessao)["api_timeout_segundos"] == 10
    configuracoes.salvar(sessao, {"api_timeout_segundos": "20", "api_tentativas": "1"})
    assert configuracoes.ler(sessao) == {"api_timeout_segundos": 20, "api_tentativas": 1}
