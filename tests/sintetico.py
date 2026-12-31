"""Volantes preenchidos por computador sobre o modelo vazio, com defeitos de foto."""

import cv2
import numpy as np

from lottery_analyzer.visao.modelo import carregar_modelos

TINTA = (90, 40, 50)


def modelo(codigo="mega-sena-comum"):
    return next(m for m in carregar_modelos() if m.codigo == codigo)


def marcar(imagem, campo, valor, estilo="cheia", sorte=None, codigo="mega-sena-comum"):
    """Desenha a marca de caneta como uma pessoa faria: fora do centro e irregular."""
    sorte = sorte or np.random.default_rng(0)
    celula = modelo(codigo).campos[campo]
    x, y = celula.centros[celula.valores.index(valor)] + sorte.normal(0, 2, 2)
    x, y = int(x), int(y)
    if estilo == "cheia":
        for k in range(-9, 10, 3):
            fim = (x + 20 + int(sorte.integers(-3, 4)), y + k + int(sorte.integers(-2, 3)))
            cv2.line(imagem, (x - 20 + int(sorte.integers(-3, 4)), y + k), fim, TINTA, 4)
    elif estilo == "x":
        cv2.line(imagem, (x - 15, y - 10), (x + 15, y + 10), TINTA, 4)
        cv2.line(imagem, (x - 15, y + 10), (x + 15, y - 10), TINTA, 4)
    elif estilo == "risco":
        cv2.line(imagem, (x - 14, y + 4), (x + 14, y - 4), TINTA, 3)
    else:
        raise ValueError(estilo)


def volante_vazio(codigo="mega-sena-comum"):
    return modelo(codigo).referencia.copy()


def preencher(jogos, sorte, quantidade=None, estilo="cheia", codigo="mega-sena-comum"):
    imagem = volante_vazio(codigo)
    for indice, dezenas in enumerate(jogos, start=1):
        for dezena in dezenas:
            marcar(imagem, f"jogo_{indice}", dezena, estilo, sorte, codigo)
    if quantidade:
        marcar(imagem, "quantidade", quantidade, "cheia", sorte, codigo)
    return imagem


def fotografar(
    imagem,
    sorte,
    *,
    escala=0.8,
    giro=0.0,
    perspectiva=0.0,
    sombra=0.0,
    brilho=1.0,
    borrao=0.0,
    ruido=0.0,
    qualidade=85,
):
    """Simula a câmera e devolve a cena sobre fundo escuro."""
    altura, largura = imagem.shape[:2]
    cantos = np.float32([[0, 0], [largura, 0], [largura, altura], [0, altura]])
    lado = float(np.hypot(altura, largura))
    destino = (cantos - cantos.mean(axis=0)) * escala
    destino *= 1 + sorte.uniform(-perspectiva, perspectiva, (4, 1))
    a = np.radians(giro)
    destino = destino @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    tamanho = int(lado * escala * (1.05 + perspectiva))
    destino = np.float32(destino + tamanho / 2)
    matriz = cv2.getPerspectiveTransform(cantos, destino)
    cena = cv2.warpPerspective(
        imagem, matriz, (tamanho, tamanho), flags=cv2.INTER_AREA, borderValue=(25, 20, 20)
    ).astype(np.float32)
    x = np.linspace(0, 1, tamanho)
    cena *= (brilho * (1 - sombra * x))[None, :, None]
    if borrao:
        cena = cv2.GaussianBlur(cena, (0, 0), borrao)
    if ruido:
        cena += sorte.normal(0, ruido, cena.shape)
    cena = np.clip(cena, 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", cena, [cv2.IMWRITE_JPEG_QUALITY, qualidade])[1].tobytes()
