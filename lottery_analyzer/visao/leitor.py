"""Leitura da foto: localiza os volantes, alinha cada um ao modelo e mede a tinta."""

import os
from dataclasses import dataclass

# Recusa imagens gigantes antes de decodificá-las. Precisa vir antes do import do OpenCV.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(80_000_000))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from .modelo import (  # noqa: E402
    LIMITE_TINTA,
    Campo,
    ModeloVolante,
    carregar_modelos,
    criar_sift,
    realcar_impresso,
)

MAIOR_LADO = 2400
MAXIMO_VOLANTES = 8
MINIMO_CORRESPONDENCIAS = 40
RAZAO_LOWE = 0.75
TOLERANCIA_RANSAC = 5.0
MEIA_CELULA = (17, 10)
AJUSTE_MAXIMO = 16
MEIO_BLOCO = (70, 35)
MINIMO_BLOCOS = 40
MARGEM_VIZINHANCA = 60


class FotoInvalida(ValueError):
    """A mensagem pode ser mostrada ao usuário."""


@dataclass(frozen=True)
class VolanteLocalizado:
    modelo: ModeloVolante
    # Volante em cores, alinhado à referência.
    imagem: np.ndarray
    # Campo -> fração de tinta de cada célula, de 0 a 1.
    tinta: dict[str, np.ndarray]
    # Campo -> semelhança com o volante vazio na mesma área, de -1 a 1.
    semelhanca: dict[str, float]
    # Pixels da foto por pixel da referência; abaixo de 1 a foto foi ampliada.
    resolucao: float


def abrir_foto(conteudo: bytes) -> np.ndarray:
    if not conteudo.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        raise FotoInvalida("Envie uma foto em JPEG ou PNG.")
    try:
        # O OpenCV já corrige a orientação gravada pelo celular (EXIF).
        foto = cv2.imdecode(np.frombuffer(conteudo, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        foto = None
    if foto is None:
        raise FotoInvalida(
            "Não foi possível abrir a foto. Ela pode estar corrompida ou ser grande demais."
        )
    maior = max(foto.shape[:2])
    if maior > MAIOR_LADO:
        fator = MAIOR_LADO / maior
        foto = cv2.resize(foto, None, fx=fator, fy=fator, interpolation=cv2.INTER_AREA)
    return foto


def localizar_volantes(foto: np.ndarray) -> list[VolanteLocalizado]:
    """Encontra todos os volantes, de cima para baixo e da esquerda para a direita.

    Cada volante é um grupo de pontos da foto que casa com o modelo por uma mesma
    transformação. Achado um grupo, seus pontos saem e a busca continua.
    """
    cinza = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY)
    pontos, descritores = criar_sift().detectAndCompute(cinza, None)
    if descritores is None or len(pontos) < MINIMO_CORRESPONDENCIAS:
        return []
    posicoes = np.float32([p.pt for p in pontos])

    achados: list[tuple[np.ndarray, VolanteLocalizado]] = []
    for modelo in carregar_modelos():
        origem, destino = _correspondencias(posicoes, descritores, modelo)
        while len(origem) >= MINIMO_CORRESPONDENCIAS and len(achados) < MAXIMO_VOLANTES:
            matriz, dentro = cv2.findHomography(
                destino, origem, cv2.RANSAC, TOLERANCIA_RANSAC, maxIters=5000
            )
            if matriz is None or int(dentro.sum()) < MINIMO_CORRESPONDENCIAS:
                break
            contorno = cv2.perspectiveTransform(modelo.papel[None], matriz)[0]
            if _contorno_plausivel(contorno, foto.shape):
                achados.append((contorno, _ler(foto, modelo, matriz, contorno)))
                resto = [
                    cv2.pointPolygonTest(contorno, tuple(map(float, p)), False) < 0 for p in origem
                ]
            else:
                resto = ~dentro.ravel().astype(bool)
            origem, destino = origem[resto], destino[resto]
    return [volante for _, volante in _ordenar(achados)]


def _correspondencias(
    posicoes: np.ndarray, descritores: np.ndarray, modelo: ModeloVolante
) -> tuple[np.ndarray, np.ndarray]:
    pares = cv2.BFMatcher(cv2.NORM_L2).knnMatch(descritores, modelo.descritores, k=2)
    bons = [p[0] for p in pares if len(p) == 2 and p[0].distance < RAZAO_LOWE * p[1].distance]
    origem = np.float32([posicoes[m.queryIdx] for m in bons]).reshape(-1, 2)
    destino = np.float32([modelo.pontos[m.trainIdx] for m in bons]).reshape(-1, 2)
    return origem, destino


def _contorno_plausivel(contorno: np.ndarray, formato: tuple[int, ...]) -> bool:
    """Recusa transformações degeneradas, espelhadas ou pequenas demais."""
    if not np.isfinite(contorno).all() or not cv2.isContourConvex(contorno):
        return False
    area = cv2.contourArea(contorno, oriented=True)
    altura, largura = formato[:2]
    return 0.01 * altura * largura < area < 4 * altura * largura


def _ordenar(achados: list) -> list:
    """Agrupa em linhas os volantes cujos centros têm alturas próximas."""
    achados = sorted(achados, key=lambda a: a[0][:, 1].mean())
    linhas: list[list] = []
    for achado in achados:
        contorno = achado[0]
        altura = np.ptp(contorno[:, 1])
        if linhas and contorno[:, 1].mean() - linhas[-1][0][0][:, 1].mean() < altura / 2:
            linhas[-1].append(achado)
        else:
            linhas.append([achado])
    return [a for linha in linhas for a in sorted(linha, key=lambda a: a[0][:, 0].mean())]


def _ler(
    foto: np.ndarray, modelo: ModeloVolante, matriz: np.ndarray, contorno: np.ndarray
) -> VolanteLocalizado:
    altura, largura = modelo.referencia.shape
    plana = cv2.warpPerspective(
        foto, matriz, (largura, altura), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    )
    imagem = _desfazer_ondulacao(plana, modelo)
    cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY)
    impresso = realcar_impresso(cinza)
    # Um campo cortado pela foto conta como vazio e ilegível; a borda não vira marca.
    inteiros = {
        nome: _dentro_da_foto(campo, matriz, foto.shape) for nome, campo in modelo.campos.items()
    }
    return VolanteLocalizado(
        modelo=modelo,
        imagem=imagem,
        tinta={
            nome: np.array([_medir_tinta(cinza, centro) for centro in campo.centros])
            if inteiros[nome]
            else np.zeros(len(campo.centros))
            for nome, campo in modelo.campos.items()
        },
        semelhanca={
            nome: _semelhanca(impresso, modelo.impresso, campo) if inteiros[nome] else 0.0
            for nome, campo in modelo.campos.items()
        },
        resolucao=float(np.sqrt(cv2.contourArea(contorno) / cv2.contourArea(modelo.papel))),
    )


def _desfazer_ondulacao(imagem: np.ndarray, modelo: ModeloVolante) -> np.ndarray:
    """Corrige o que a perspectiva não explica: papel curvo ou dobrado.

    Pequenos blocos do texto impresso são procurados em volta da posição prevista. Os
    deslocamentos encontrados definem uma superfície suave, que ignora blocos discrepantes.
    """
    altura, largura = modelo.referencia.shape
    impresso = realcar_impresso(cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY))
    centros, deslocamentos, pesos = _procurar_blocos(impresso, modelo)
    if len(centros) < MINIMO_BLOCOS:
        return imagem

    base = _polinomio(centros[:, 0] / largura, centros[:, 1] / altura)
    coeficientes = np.zeros((base.shape[1], 2))
    robustos = pesos
    for _ in range(5):
        raiz = np.sqrt(robustos)[:, None]
        coeficientes = np.linalg.lstsq(base * raiz, deslocamentos * raiz, rcond=None)[0]
        residuo = np.linalg.norm(base @ coeficientes - deslocamentos, axis=1)
        robustos = pesos / (1 + (residuo / 2) ** 2)

    # A superfície é suave: basta calculá-la em poucos pontos e ampliar.
    passo = 8
    x, y = np.meshgrid(np.arange(0, largura, passo), np.arange(0, altura, passo))
    campo = _polinomio(x.ravel() / largura, y.ravel() / altura) @ coeficientes
    campo = np.clip(campo, -AJUSTE_MAXIMO, AJUSTE_MAXIMO).reshape(*x.shape, 2)
    mapa_x, mapa_y = np.meshgrid(
        np.arange(largura, dtype=np.float32), np.arange(altura, dtype=np.float32)
    )
    amostra = cv2.remap(
        campo.astype(np.float32),
        mapa_x / passo,
        mapa_y / passo,
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return cv2.remap(
        imagem,
        mapa_x + amostra[..., 0],
        mapa_y + amostra[..., 1],
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _polinomio(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.stack([x**i * y**j for i in range(4) for j in range(4 - i)], axis=1)


def _procurar_blocos(
    impresso: np.ndarray, modelo: ModeloVolante
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    altura, largura = impresso.shape
    todos = np.concatenate([campo.centros for campo in modelo.campos.values()])
    (x0, y0), (x1, y1) = todos.min(axis=0), todos.max(axis=0)
    bx, by = MEIO_BLOCO
    m = AJUSTE_MAXIMO
    centros, deslocamentos, pesos = [], [], []
    for y in np.arange(y0, y1 + 1, 30).astype(int):
        for x in np.arange(x0, x1 + 1, 60).astype(int):
            esquerda, direita, cima, baixo = x - bx, x + bx, y - by, y + by
            if min(esquerda, cima) < m or direita + m > largura or baixo + m > altura:
                continue
            bloco = modelo.impresso[cima:baixo, esquerda:direita]
            if bloco.std() < 0.02:
                continue
            busca = impresso[cima - m : baixo + m, esquerda - m : direita + m]
            mapa = cv2.matchTemplate(busca, bloco, cv2.TM_CCOEFF_NORMED)
            _, nota, _, (dx, dy) = cv2.minMaxLoc(mapa)
            if nota > 0.4 and 0 < dx < 2 * m and 0 < dy < 2 * m:
                centros.append((x, y))
                deslocamentos.append((dx - m, dy - m))
                pesos.append(nota**2)
    return np.array(centros), np.array(deslocamentos), np.array(pesos)


def _dentro_da_foto(campo: Campo, matriz: np.ndarray, formato: tuple[int, ...]) -> bool:
    """Falso se a foto cortou alguma célula do campo."""
    pontos = cv2.perspectiveTransform(campo.centros[None].astype(np.float64), matriz)[0]
    altura, largura = formato[:2]
    return bool((pontos >= 0).all() and (pontos < (largura, altura)).all())


def _semelhanca(impresso: np.ndarray, referencia: np.ndarray, campo: Campo) -> float:
    x0, y0 = (campo.centros.min(axis=0) - 30).astype(int)
    x1, y1 = (campo.centros.max(axis=0) + 30).astype(int)
    a, b = impresso[y0:y1, x0:x1], referencia[y0:y1, x0:x1]
    return float(cv2.matchTemplate(a, b, cv2.TM_CCOEFF_NORMED)[0, 0])


def _medir_tinta(cinza: np.ndarray, centro: np.ndarray) -> float:
    """Fração de pixels bem mais escuros que o papel em volta da célula."""
    x, y = np.rint(centro).astype(int)
    mx, my = MEIA_CELULA
    v = MARGEM_VIZINHANCA
    celula = cinza[y - my : y + my + 1, x - mx : x + mx + 1]
    vizinhanca = cinza[max(y - v, 0) : y + v, max(x - v, 0) : x + v]
    papel = np.percentile(vizinhanca, 80)
    return float((celula < LIMITE_TINTA * papel).mean())
