import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from lottery_analyzer.adaptadores.banco import Loteria, criar_engine, migrar
from lottery_analyzer.adaptadores.cliente_caixa import ClienteCaixa
from lottery_analyzer.dominio.loteria import RegrasLoteria
from lottery_analyzer.web.app import criar_app

FIXTURE = Path(__file__).parent / "fixtures" / "mega_sena_3099.json"


class CaixaFalsa:
    """Faz o papel da API: guarda as URLs pedidas e responde o que o teste definir."""

    def __init__(self):
        self.urls: list[str] = []
        self.esperas: list[float] = []
        self.respostas: list = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        resposta = self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]
        if isinstance(resposta, Exception):
            raise resposta
        if isinstance(resposta, int):
            return httpx.Response(resposta)
        return httpx.Response(200, text=json.dumps(resposta))

    def cliente(self) -> ClienteCaixa:
        return ClienteCaixa(httpx.MockTransport(self), self.esperas.append)


@pytest.fixture
def dados_caixa() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def caixa(dados_caixa) -> CaixaFalsa:
    falsa = CaixaFalsa()
    falsa.respostas = [dados_caixa]
    return falsa


@pytest.fixture
def mega() -> RegrasLoteria:
    return RegrasLoteria("MEGA_SENA", "Mega-Sena", 1, 60, 6, "https://caixa.test/megasena")


@pytest.fixture
def sessao(tmp_path):
    engine = criar_engine(tmp_path)
    migrar(engine)
    with Session(engine) as s:
        yield s
    engine.dispose()


@pytest.fixture
def loteria(sessao) -> Loteria:
    return sessao.scalars(select(Loteria)).one()


@pytest.fixture
def web(tmp_path, caixa):
    app = criar_app(tmp_path, caixa.cliente())
    with TestClient(app) as cliente:
        yield cliente
    app.state.engine.dispose()
