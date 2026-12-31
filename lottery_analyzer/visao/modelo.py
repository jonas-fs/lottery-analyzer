"""Modelos de volante: a foto de um volante vazio e a posição de cada célula.

Cada pasta em `modelos/` é um layout. Um volante novo entra como mais uma pasta, sem mudar
o código. As posições são centros de célula, em pixels da imagem de referência.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import cv2
import numpy as np

PASTA_MODELOS = Path(__file__).resolve().parent / "modelos"
ESCALA = 2
PONTOS_MODELO = 8000
# Abaixo desta fração do tom do papel, o pixel conta como tinta de caneta.
LIMITE_TINTA = 0.6
# O mesmo, no canal vermelho da imagem.
LIMITE_TINTA_VERMELHO = 0.68
MEIA_CELULA = (17, 10)
MARGEM_VIZINHANCA = 60


@dataclass(frozen=True)
class Campo:
    # Um centro (x, y) por célula, já na escala de leitura.
    centros: np.ndarray
    valores: tuple[int, ...]


@dataclass(frozen=True)
class ModeloVolante:
    codigo: str
    nome: str
    loteria: str
    jogos: int
    # Volante vazio, em cores.
    referencia: np.ndarray
    # Só os números impressos, para comparar com a foto sem as marcas de caneta.
    impresso: np.ndarray
    # Cantos do papel, no sentido horário a partir do superior esquerdo.
    papel: np.ndarray
    campos: dict[str, Campo]
    # Campo -> fração escura de cada célula no volante vazio.
    tinta_impressa: dict[str, np.ndarray]
    pontos: np.ndarray
    descritores: np.ndarray


def criar_sift(maximo: int = 15_000) -> cv2.SIFT:
    return cv2.SIFT_create(nfeatures=maximo, contrastThreshold=0.02)


def realcar_impresso(cinza: np.ndarray) -> np.ndarray:
    """Divide a imagem pelo tom do papel e apaga a caneta.

    Sobra o texto impresso em vermelho, sem a sombra da foto e sem as marcas do jogador.
    """
    cinza = cv2.GaussianBlur(cinza, (0, 0), 1)
    nucleo = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25))
    papel = cv2.blur(cv2.dilate(cinza, nucleo), (41, 41)).astype(np.float32)
    relativo = cinza / np.maximum(papel, 1)
    caneta = cv2.dilate((relativo < LIMITE_TINTA).astype(np.uint8), np.ones((7, 7), np.uint8))
    relativo[caneta > 0] = 0.9
    return np.clip(relativo, LIMITE_TINTA, 1).astype(np.float32)


def fracao_escura(canal: np.ndarray, centro: np.ndarray, limite: float) -> float:
    """Fração de pixels bem mais escuros que o papel em volta da célula."""
    x, y = np.rint(centro).astype(int)
    mx, my = MEIA_CELULA
    v = MARGEM_VIZINHANCA
    celula = canal[y - my : y + my + 1, x - mx : x + mx + 1]
    papel = np.percentile(canal[max(y - v, 0) : y + v, max(x - v, 0) : x + v], 80)
    return float((celula < limite * papel).mean())


def _centros(campo: dict) -> np.ndarray:
    sup_esq, sup_dir, inf_esq, inf_dir = np.array(campo["cantos"], dtype=np.float64)
    centros = []
    for v in np.linspace(0, 1, campo["linhas"]):
        for u in np.linspace(0, 1, campo["colunas"]):
            cima = (1 - u) * sup_esq + u * sup_dir
            baixo = (1 - u) * inf_esq + u * inf_dir
            centros.append((1 - v) * cima + v * baixo)
    return np.array(centros) * ESCALA


def _carregar(pasta: Path) -> ModeloVolante:
    dados = json.loads((pasta / "modelo.json").read_text(encoding="utf-8"))
    # imdecode em vez de imread: no Windows, o imread falha em pastas com acento.
    bruto = np.frombuffer((pasta / "referencia.jpg").read_bytes(), np.uint8)
    referencia = cv2.imdecode(bruto, cv2.IMREAD_COLOR)
    referencia = cv2.resize(referencia, None, fx=ESCALA, fy=ESCALA, interpolation=cv2.INTER_CUBIC)
    papel = np.array(dados["papel"], dtype=np.float32) * ESCALA
    cinza = cv2.cvtColor(referencia, cv2.COLOR_BGR2GRAY)
    mascara = np.zeros_like(cinza)
    cv2.fillConvexPoly(mascara, papel.astype(np.int32), 255)
    pontos, descritores = criar_sift(PONTOS_MODELO).detectAndCompute(cinza, mascara)
    # Do mais forte para o mais fraco, para que os primeiros bastem no ajuste fino.
    ordem = np.argsort([-p.response for p in pontos])
    campos = {
        nome: Campo(_centros(campo), tuple(campo["valores"]))
        for nome, campo in dados["campos"].items()
    }
    vermelho = cv2.GaussianBlur(referencia[..., 2], (0, 0), 1)
    return ModeloVolante(
        codigo=pasta.name,
        nome=dados["nome"],
        loteria=dados["loteria"],
        jogos=dados["jogos"],
        referencia=referencia,
        impresso=realcar_impresso(cinza),
        papel=papel,
        campos=campos,
        tinta_impressa={
            nome: np.array(
                [fracao_escura(vermelho, c, LIMITE_TINTA_VERMELHO) for c in campo.centros]
            )
            for nome, campo in campos.items()
        },
        pontos=np.float32([p.pt for p in pontos])[ordem],
        descritores=descritores[ordem],
    )


@cache
def carregar_modelos() -> tuple[ModeloVolante, ...]:
    return tuple(_carregar(p.parent) for p in sorted(PASTA_MODELOS.glob("*/modelo.json")))
