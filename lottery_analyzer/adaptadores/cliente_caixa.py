"""Cliente HTTP da API de loterias da Caixa."""

import logging
import time
from collections.abc import Callable

import httpx

from .. import __version__

log = logging.getLogger(__name__)

CABECALHOS = {
    "Accept": "application/json",
    "User-Agent": f"Mozilla/5.0 (compatible; LotteryAnalyzer/{__version__})",
}


class CaixaIndisponivel(Exception):
    """A API não respondeu como esperado. A mensagem pode ser mostrada ao usuário."""


class ClienteCaixa:
    def __init__(
        self,
        transporte: httpx.BaseTransport | None = None,
        esperar: Callable[[float], None] = time.sleep,
    ):
        self._transporte = transporte
        self._esperar = esperar

    def buscar(self, url_base: str, numero: int | None, *, timeout: int, tentativas: int) -> str:
        """Devolve o texto do JSON. Sem número, busca o último concurso."""
        url = url_base if numero is None else f"{url_base}/{numero}"
        erro = CaixaIndisponivel("A Caixa não respondeu.")
        with httpx.Client(
            transport=self._transporte,
            timeout=timeout,
            headers=CABECALHOS,
            follow_redirects=True,
        ) as http:
            for tentativa in range(tentativas):
                if tentativa:
                    self._esperar(2 ** (tentativa - 1))
                try:
                    resposta = http.get(url)
                except httpx.HTTPError as falha:
                    log.warning("Falha ao consultar %s: %r", url, falha)
                    erro = CaixaIndisponivel("Não foi possível conectar à Caixa.")
                    continue
                if resposta.is_success:
                    return resposta.text
                log.warning("A Caixa respondeu %s para %s", resposta.status_code, url)
                erro = CaixaIndisponivel(f"A Caixa respondeu com o erro {resposta.status_code}.")
                if resposta.status_code < 500 and resposta.status_code != 429:
                    break
        raise erro
