"""Rotas de jogos: entrada com prévia, consulta e conferência."""

import hashlib
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi import Path as Caminho
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..adaptadores.banco import Concurso, Lote
from ..dominio.jogos import Leitura, interpretar_jogos, normalizar_texto
from ..dominio.resultado import ResultadoInvalido
from ..servicos import jogos

POR_PAGINA = 100
LINHAS_NA_PREVIA = 200
CONCURSOS_NA_LISTA = 300
MAXIMO_TEXTO = 1_000_000


def _assinatura(texto: str) -> str:
    return hashlib.sha256(normalizar_texto(texto).encode()).hexdigest()


def criar_rotas(SessaoDep, pagina, ir_para, loteria_padrao) -> APIRouter:
    rotas = APIRouter(prefix="/jogos")
    Texto = Annotated[str, Form(max_length=MAXIMO_TEXTO)]
    Nome = Annotated[str, Form(max_length=80)]
    Id = Annotated[int, Caminho(ge=1, le=2**31)]
    Pagina = Annotated[int, Query(ge=1, le=100_000)]

    def buscar_lote(sessao: Session, lote_id: int) -> Lote:
        lote = sessao.get(Lote, lote_id)
        if lote is None:
            raise HTTPException(404)
        return lote

    def paginas(total: int) -> int:
        return max(1, -(-total // POR_PAGINA))

    def mostrar_previa(
        request: Request, texto: str, nome: str, origem: str, leitura: Leitura, **contexto
    ):
        return pagina(
            request,
            "jogos_previa.html",
            texto=texto,
            nome=nome,
            origem=origem,
            leitura=leitura,
            limite=LINHAS_NA_PREVIA,
            assinatura=_assinatura(texto),
            **contexto,
        )

    @rotas.get("")
    def lista(request: Request, sessao: SessaoDep, p: Pagina = 1):
        lotes, total = jogos.listar_lotes(sessao, loteria_padrao(sessao), p, POR_PAGINA)
        return pagina(request, "jogos_lista.html", lotes=lotes, pagina=p, paginas=paginas(total))

    @rotas.get("/novo")
    def novo(request: Request, sessao: SessaoDep):
        return pagina(request, "jogos_novo.html", loteria=loteria_padrao(sessao), texto="", nome="")

    @rotas.post("/previa")
    def previa(
        request: Request,
        sessao: SessaoDep,
        texto: Texto = "",
        nome: Nome = "",
        origem: Annotated[str, Form(pattern="^(texto|arquivo|imagem)$")] = "texto",
        arquivo: Annotated[UploadFile | None, File()] = None,
    ):
        loteria = loteria_padrao(sessao)
        try:
            if arquivo is not None and arquivo.filename:
                if texto.strip():
                    raise ResultadoInvalido("Use o texto ou o arquivo, não os dois juntos.")
                texto = jogos.ler_arquivo(arquivo.file.read(jogos.MAXIMO_BYTES_ARQUIVO + 1))
                origem = "arquivo"
            leitura = interpretar_jogos(texto, loteria.regras())
            if not leitura.jogos and not leitura.erros:
                raise ResultadoInvalido("Informe pelo menos um jogo.")
        except ResultadoInvalido as erro:
            return pagina(
                request,
                "jogos_novo.html",
                422,
                loteria=loteria,
                texto=texto,
                nome=nome,
                erro=str(erro),
            )
        return mostrar_previa(request, texto, nome, origem, leitura)

    @rotas.post("/salvar")
    def salvar(
        request: Request,
        sessao: SessaoDep,
        texto: Texto = "",
        nome: Nome = "",
        origem: Annotated[str, Form(pattern="^(texto|arquivo|imagem)$")] = "texto",
        assinatura: Annotated[str, Form(max_length=64)] = "",
    ):
        loteria = loteria_padrao(sessao)
        leitura = interpretar_jogos(texto, loteria.regras())
        if assinatura != _assinatura(texto):
            alerta = "O texto mudou depois da prévia. Confira os jogos abaixo e salve de novo."
            return mostrar_previa(request, texto, nome, origem, leitura, erro=alerta, status=409)
        if leitura.erros or not leitura.jogos:
            alerta = "Corrija ou apague as linhas com erro antes de salvar."
            return mostrar_previa(request, texto, nome, origem, leitura, erro=alerta, status=422)
        lote = jogos.salvar(sessao, loteria, nome, origem, leitura.jogos)
        return ir_para(f"/jogos/{lote.id}", "jogos_salvos")

    @rotas.get("/{lote_id}")
    def detalhe(request: Request, sessao: SessaoDep, lote_id: Id, p: Pagina = 1):
        lote = buscar_lote(sessao, lote_id)
        concursos = sessao.scalars(
            select(Concurso)
            .where(Concurso.loteria_id == lote.loteria_id, Concurso.vigente)
            .order_by(Concurso.numero.desc().nulls_last(), Concurso.id.desc())
            .limit(CONCURSOS_NA_LISTA)
        ).all()
        return pagina(
            request,
            "jogos_lote.html",
            lote=lote,
            jogos=jogos.listar_jogos(sessao, lote, p, POR_PAGINA),
            concursos=concursos,
            pagina=p,
            paginas=paginas(lote.quantidade),
        )

    @rotas.get("/{lote_id}/conferir")
    def conferir(
        request: Request,
        sessao: SessaoDep,
        lote_id: Id,
        concurso: Annotated[int, Query(ge=1, le=2**31)],
        p: Pagina = 1,
    ):
        lote = buscar_lote(sessao, lote_id)
        sorteio = sessao.get(Concurso, concurso)
        if sorteio is None or sorteio.loteria_id != lote.loteria_id:
            raise HTTPException(404)
        resumo = jogos.conferir_lote(sessao, lote, sorteio)
        inicio = (p - 1) * POR_PAGINA
        return pagina(
            request,
            "jogos_conferencia.html",
            lote=lote,
            c=sorteio,
            faixas=lote.loteria.regras().faixas,
            resumo=resumo,
            jogos=resumo.jogos[inicio : inicio + POR_PAGINA],
            pagina=p,
            paginas=paginas(lote.quantidade),
        )

    return rotas
