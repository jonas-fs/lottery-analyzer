"""Rotas da leitura de volantes por foto. A foto não é gravada."""

from base64 import b64encode
from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile

from ..servicos import volantes
from ..visao.leitor import FotoInvalida


def criar_rotas_volantes(SessaoDep, pagina, loteria_padrao) -> APIRouter:
    rotas = APIRouter(prefix="/volantes")

    @rotas.get("")
    def formulario(request: Request):
        return pagina(request, "volantes_foto.html")

    @rotas.post("")
    def ler(
        request: Request,
        sessao: SessaoDep,
        foto: Annotated[UploadFile | None, File()] = None,
    ):
        try:
            if foto is None or not foto.filename:
                raise FotoInvalida("Escolha uma foto.")
            conteudo = foto.file.read(volantes.MAXIMO_BYTES_FOTO + 1)
            if len(conteudo) > volantes.MAXIMO_BYTES_FOTO:
                raise FotoInvalida("A foto é grande demais. O limite é de 20 MB.")
            lidos = volantes.ler_foto(conteudo, loteria_padrao(sessao))
            if not lidos:
                raise FotoInvalida(
                    "Nenhum volante conhecido foi encontrado. Fotografe o volante inteiro, de "
                    "perto e com boa luz."
                )
        except FotoInvalida as erro:
            return pagina(request, "volantes_foto.html", 422, erro=str(erro))
        return pagina(
            request,
            "volantes_leitura.html",
            volantes=[(v, b64encode(v.imagem).decode()) for v in lidos],
            texto=volantes.texto_dos_jogos(lidos),
        )

    return rotas
