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
# Abaixo desta fração do tom do papel, o pixel conta como tinta de caneta.
LIMITE_TINTA = 0.6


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
    referencia: np.ndarray
    # Só os números impressos, para comparar com a foto sem as marcas de caneta.
    impresso: np.ndarray
    # Cantos do papel, no sentido horário a partir do superior esquerdo.
    papel: np.ndarray
    campos: dict[str, Campo]
    pontos: np.ndarray
    descritores: np.ndarray


def criar_sift() -> cv2.SIFT:
    return cv2.SIFT_create(nfeatures=15_000, contrastThreshold=0.02)


def realcar_impresso(cinza: np.ndarray) -> np.ndarray:
    """Divide a imagem pelo tom do papel e apaga a caneta.

    Sobra o texto impresso em vermelho, sem a sombra da foto e sem as marcas do jogador.
    """
    nucleo = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25))
    papel = cv2.blur(cv2.dilate(cinza, nucleo), (41, 41)).astype(np.float32)
    relativo = cinza / np.maximum(papel, 1)
    caneta = cv2.dilate((relativo < LIMITE_TINTA).astype(np.uint8), np.ones((7, 7), np.uint8))
    relativo[caneta > 0] = 0.9
    return np.clip(relativo, LIMITE_TINTA, 1).astype(np.float32)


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
    bruto = np.frombuffer((pasta / "referencia.png").read_bytes(), np.uint8)
    referencia = cv2.imdecode(bruto, cv2.IMREAD_GRAYSCALE)
    referencia = cv2.resize(referencia, None, fx=ESCALA, fy=ESCALA, interpolation=cv2.INTER_CUBIC)
    papel = np.array(dados["papel"], dtype=np.float32) * ESCALA
    mascara = np.zeros_like(referencia)
    cv2.fillConvexPoly(mascara, papel.astype(np.int32), 255)
    pontos, descritores = criar_sift().detectAndCompute(referencia, mascara)
    return ModeloVolante(
        codigo=pasta.name,
        nome=dados["nome"],
        loteria=dados["loteria"],
        jogos=dados["jogos"],
        referencia=referencia,
        impresso=realcar_impresso(referencia),
        papel=papel,
        campos={
            nome: Campo(_centros(campo), tuple(campo["valores"]))
            for nome, campo in dados["campos"].items()
        },
        pontos=np.float32([p.pt for p in pontos]),
        descritores=descritores,
    )


@cache
def carregar_modelos() -> tuple[ModeloVolante, ...]:
    return tuple(_carregar(p.parent) for p in sorted(PASTA_MODELOS.glob("*/modelo.json")))
