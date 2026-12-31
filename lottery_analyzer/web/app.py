"""Aplicação FastAPI: rotas e páginas."""

import mimetypes
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi import Path as Caminho
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from .. import __version__
from ..adaptadores.banco import Concurso, Loteria, criar_engine, migrar
from ..adaptadores.cliente_caixa import CaixaIndisponivel, ClienteCaixa
from ..dominio.resultado import (
    FUSO_BRASILIA,
    ResultadoInvalido,
    hoje_em_brasilia,
    interpretar_numero,
    montar_resultado_manual,
)
from ..servicos import configuracoes, resultados
from .rotas_jogos import criar_rotas
from .rotas_volantes import criar_rotas_volantes

# No Windows, o tipo de um arquivo vem do registro do sistema e pode estar errado.
mimetypes.add_type("text/css", ".css")

PASTA = Path(__file__).resolve().parent
LOTERIA_PADRAO = "MEGA_SENA"
METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}

# A URL leva só o código do aviso, para que um link não possa injetar texto na página.
AVISOS = {
    "cadastrado": ("ok", "Resultado cadastrado."),
    "corrigido": ("ok", "Correção salva. A versão anterior continua no histórico."),
    "importado": ("ok", "Resultado importado da Caixa."),
    "sem_mudanca": ("ok", "Este resultado já estava importado e não mudou."),
    "atualizado": ("ok", "Resultado completado ou atualizado com os dados da Caixa."),
    "divergente": (
        "alerta",
        "As dezenas da Caixa eram diferentes das cadastradas. O resultado da Caixa passou a "
        "valer, e o anterior ficou no histórico.",
    ),
    "jogos_salvos": ("ok", "Jogos salvos."),
    "configuracao_salva": ("ok", "Configurações salvas."),
}


def _reais(centavos: int | None) -> str:
    if centavos is None:
        return "não informado"
    return "R$ " + f"{centavos / 100:,.2f}".translate(str.maketrans(",.", ".,"))


def _data(valor: date | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "sem data"


def _momento(valor: datetime) -> str:
    return valor.replace(tzinfo=UTC).astimezone(FUSO_BRASILIA).strftime("%d/%m/%Y %H:%M")


def _mesma_origem(request: Request) -> bool:
    """Proteção contra CSRF: o navegador informa de onde partiu o formulário."""
    busca = request.headers.get("sec-fetch-site")
    if busca is not None:
        return busca in {"same-origin", "none"}
    origem = request.headers.get("origin")
    return origem is None or urlsplit(origem).netloc == request.headers.get("host")


def criar_app(pasta_dados: Path, cliente: ClienteCaixa | None = None) -> FastAPI:
    engine = criar_engine(pasta_dados)
    migrar(engine)
    fabrica = sessionmaker(engine)
    cliente = cliente or ClienteCaixa()

    app = FastAPI(
        title="Lottery Analyzer",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.engine = engine
    app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")
    templates = Jinja2Templates(directory=PASTA / "templates")
    templates.env.filters.update(reais=_reais, data=_data, momento=_momento)
    templates.env.globals["versao"] = __version__

    def abrir_sessao() -> Iterator[Session]:
        with fabrica() as sessao:
            yield sessao

    Sessao = Annotated[Session, Depends(abrir_sessao)]
    Campo = Annotated[str, Form(max_length=500)]
    Id = Annotated[int, Caminho(ge=1, le=2**31)]

    def loteria_padrao(sessao: Session) -> Loteria:
        return sessao.scalars(select(Loteria).where(Loteria.codigo == LOTERIA_PADRAO)).one()

    def buscar_concurso(sessao: Session, concurso_id: int) -> Concurso:
        concurso = sessao.get(Concurso, concurso_id)
        if concurso is None:
            raise HTTPException(404)
        return concurso

    def pagina(request: Request, modelo: str, status: int = 200, **contexto) -> HTMLResponse:
        contexto["aviso"] = AVISOS.get(request.query_params.get("aviso", ""))
        return templates.TemplateResponse(request, modelo, contexto, status_code=status)

    def ir_para(caminho: str, aviso: str) -> RedirectResponse:
        return RedirectResponse(f"{caminho}?aviso={aviso}", status_code=303)

    def pagina_lista(
        request: Request, sessao: Session, numero_pagina: int = 1, status: int = 200, **contexto
    ) -> HTMLResponse:
        loteria = loteria_padrao(sessao)
        itens, total = resultados.listar(sessao, loteria, numero_pagina)
        return pagina(
            request,
            "lista.html",
            status,
            loteria=loteria,
            itens=itens,
            total=total,
            pagina=numero_pagina,
            paginas=max(1, -(-total // resultados.POR_PAGINA)),
            **contexto,
        )

    @app.middleware("http")
    async def seguranca(request: Request, seguir):
        if request.method not in METODOS_SEGUROS and not _mesma_origem(request):
            return PlainTextResponse("Requisição de outra origem recusada.", status_code=403)
        resposta = await seguir(request)
        resposta.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
            "form-action 'self'; base-uri 'none'"
        )
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["Referrer-Policy"] = "same-origin"
        return resposta

    @app.exception_handler(404)
    async def nao_encontrado(request: Request, _erro):
        return pagina(request, "erro.html", 404, mensagem="Página não encontrada.")

    @app.exception_handler(RequestValidationError)
    async def entrada_invalida(request: Request, _erro):
        return pagina(request, "erro.html", 422, mensagem="Endereço ou dados inválidos.")

    @app.get("/saude")
    def saude(sessao: Sessao) -> JSONResponse:
        sessao.execute(text("SELECT 1"))
        return JSONResponse({"situacao": "ok", "versao": __version__})

    @app.get("/")
    def lista(
        request: Request,
        sessao: Sessao,
        p: Annotated[int, Query(ge=1, le=100_000)] = 1,
    ):
        return pagina_lista(request, sessao, p)

    @app.post("/resultados/importar")
    def importar(request: Request, sessao: Sessao, numero: Campo = "", atualizar: Campo = ""):
        try:
            concurso, situacao = resultados.importar(
                sessao,
                loteria_padrao(sessao),
                cliente,
                interpretar_numero(numero),
                atualizar=bool(atualizar),
            )
        except CaixaIndisponivel as erro:
            mensagem = f"{erro} Você pode tentar de novo ou cadastrar o resultado manualmente."
            return pagina_lista(request, sessao, status=502, erro=mensagem, numero=numero)
        except ResultadoInvalido as erro:
            return pagina_lista(request, sessao, status=422, erro=str(erro), numero=numero)
        return ir_para(f"/resultados/{concurso.id}", situacao)

    def formulario(
        request: Request, sessao: Session, atual: Concurso | None, status: int = 200, **contexto
    ) -> HTMLResponse:
        return pagina(
            request,
            "formulario.html",
            status,
            loteria=atual.loteria if atual else loteria_padrao(sessao),
            atual=atual,
            hoje=hoje_em_brasilia().isoformat(),
            **contexto,
        )

    @app.get("/resultados/novo")
    def novo(request: Request, sessao: Sessao):
        return formulario(request, sessao, None, valores={})

    @app.post("/resultados/novo")
    def cadastrar(
        request: Request, sessao: Sessao, dezenas: Campo = "", numero: Campo = "", data: Campo = ""
    ):
        loteria = loteria_padrao(sessao)
        try:
            resultado = montar_resultado_manual(dezenas, numero, data, loteria.regras())
            concurso = resultados.cadastrar_manual(sessao, loteria, resultado)
        except ResultadoInvalido as erro:
            valores = {"dezenas": dezenas, "numero": numero, "data": data}
            return formulario(request, sessao, None, 422, valores=valores, erro=str(erro))
        return ir_para(f"/resultados/{concurso.id}", "cadastrado")

    @app.get("/resultados/{concurso_id}")
    def detalhe(request: Request, sessao: Sessao, concurso_id: Id):
        concurso = buscar_concurso(sessao, concurso_id)
        substituto = sessao.scalar(select(Concurso).where(Concurso.substitui_id == concurso.id))
        return pagina(
            request,
            "detalhe.html",
            c=concurso,
            historico=resultados.historico(concurso),
            substituto=substituto,
        )

    @app.get("/resultados/{concurso_id}/corrigir")
    def corrigir(request: Request, sessao: Sessao, concurso_id: Id):
        atual = buscar_concurso(sessao, concurso_id)
        if not atual.vigente or atual.origem != "manual":
            raise HTTPException(404)
        valores = {
            "dezenas": " ".join(f"{d:02d}" for d in atual.dezenas),
            "numero": atual.numero or "",
            "data": atual.data.isoformat() if atual.data else "",
        }
        return formulario(request, sessao, atual, valores=valores)

    @app.post("/resultados/{concurso_id}/corrigir")
    def salvar_correcao(
        request: Request,
        sessao: Sessao,
        concurso_id: Id,
        dezenas: Campo = "",
        numero: Campo = "",
        data: Campo = "",
    ):
        atual = buscar_concurso(sessao, concurso_id)
        try:
            resultado = montar_resultado_manual(dezenas, numero, data, atual.loteria.regras())
            corrigido = resultados.corrigir_manual(sessao, atual, resultado)
        except ResultadoInvalido as erro:
            valores = {"dezenas": dezenas, "numero": numero, "data": data}
            return formulario(request, sessao, atual, 422, valores=valores, erro=str(erro))
        return ir_para(f"/resultados/{corrigido.id}", "corrigido")

    @app.get("/configuracoes")
    def ver_configuracoes(request: Request, sessao: Sessao):
        return pagina(
            request,
            "configuracoes.html",
            parametros=configuracoes.PARAMETROS,
            valores=configuracoes.ler(sessao),
            loteria=loteria_padrao(sessao),
        )

    @app.post("/configuracoes")
    def salvar_configuracoes(
        request: Request,
        sessao: Sessao,
        api_timeout_segundos: Campo = "",
        api_tentativas: Campo = "",
    ):
        enviados = {
            "api_timeout_segundos": api_timeout_segundos,
            "api_tentativas": api_tentativas,
        }
        try:
            configuracoes.salvar(sessao, enviados)
        except configuracoes.ConfiguracaoInvalida as erro:
            return pagina(
                request,
                "configuracoes.html",
                422,
                parametros=configuracoes.PARAMETROS,
                valores=enviados,
                loteria=loteria_padrao(sessao),
                erro=str(erro),
            )
        return ir_para("/configuracoes", "configuracao_salva")

    app.include_router(criar_rotas(Sessao, pagina, ir_para, loteria_padrao))
    app.include_router(criar_rotas_volantes(Sessao, pagina, loteria_padrao))
    return app
