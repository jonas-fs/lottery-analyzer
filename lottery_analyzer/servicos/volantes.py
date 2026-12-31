"""Da foto enviada às leituras prontas para revisão. Nada é gravado."""

from dataclasses import dataclass

import cv2
import numpy as np

from ..adaptadores.banco import Loteria
from ..dominio.volante import (
    TINTA_MARCADA,
    TINTA_VAZIA,
    CampoMedido,
    LeituraVolante,
    interpretar_volante,
    reconhecido,
)
from ..visao.leitor import MEIA_CELULA, VolanteLocalizado, abrir_foto, localizar_volantes

MAXIMO_BYTES_FOTO = 20_000_000
VERDE = (60, 150, 0)
LARANJA = (0, 120, 255)


@dataclass(frozen=True)
class VolanteLido:
    modelo: str
    # None se o volante apareceu na foto, mas não corresponde a um modelo conhecido.
    leitura: LeituraVolante | None
    # JPEG do volante alinhado, com as células lidas em destaque.
    imagem: bytes


def ler_foto(conteudo: bytes, loteria: Loteria) -> list[VolanteLido]:
    return [_interpretar(v, loteria) for v in localizar_volantes(abrir_foto(conteudo))]


def _interpretar(volante: VolanteLocalizado, loteria: Loteria) -> VolanteLido:
    campos = {
        nome: CampoMedido(
            dict(zip(campo.valores, map(float, volante.tinta[nome]), strict=True)),
            volante.semelhanca[nome],
        )
        for nome, campo in volante.modelo.campos.items()
    }
    if not reconhecido(campos, volante.modelo.jogos):
        return VolanteLido(volante.modelo.nome, None, _jpeg(volante.imagem))
    leitura = interpretar_volante(
        campos, volante.modelo.jogos, loteria.min_dezenas_jogo, loteria.max_dezenas_volante
    )
    return VolanteLido(volante.modelo.nome, leitura, _jpeg(_destacar(volante)))


def _destacar(volante: VolanteLocalizado) -> np.ndarray:
    imagem = volante.imagem.copy()
    mx, my = MEIA_CELULA[0] + 6, MEIA_CELULA[1] + 6
    for nome, campo in volante.modelo.campos.items():
        for centro, tinta in zip(campo.centros, volante.tinta[nome], strict=True):
            if tinta <= TINTA_VAZIA:
                continue
            cor = VERDE if tinta >= TINTA_MARCADA else LARANJA
            x, y = np.rint(centro).astype(int)
            cv2.rectangle(imagem, (x - mx, y - my), (x + mx, y + my), cor, 3)
    return imagem


def _jpeg(imagem: np.ndarray) -> bytes:
    _, dados = cv2.imencode(".jpg", imagem, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return dados.tobytes()


def texto_dos_jogos(volantes: list[VolanteLido]) -> str:
    """Um jogo por linha, no formato da entrada de jogos."""
    return "\n".join(
        " ".join(f"{d:02d}" for d in jogo.dezenas)
        for volante in volantes
        if volante.leitura
        for jogo in volante.leitura.validos
        if jogo.dezenas
    )
