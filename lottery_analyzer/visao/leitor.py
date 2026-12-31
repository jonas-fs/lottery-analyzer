"""Leitura da foto: localiza os volantes, alinha cada um ao modelo e mede a tinta."""

import os
from dataclasses import dataclass

# Recusa imagens gigantes antes de decodificá-las. Precisa vir antes do import do OpenCV.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(80_000_000))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from .modelo import (  # noqa: E402
    LIMITE_TINTA,
    LIMITE_TINTA_VERMELHO,
    Campo,
    ModeloVolante,
    carregar_modelos,
    criar_sift,
    fracao_escura,
    realcar_impresso,
)

MAIOR_LADO = 2400
MAXIMO_VOLANTES = 8
MINIMO_CORRESPONDENCIAS = 40
RAZAO_LOWE = 0.75
TOLERANCIA_RANSAC = 5.0
RAIO_REFINO = 60
PONTOS_REFINO = 4000
AJUSTE_MAXIMO = 16
MEIO_BLOCO = (70, 35)
MINIMO_BLOCOS = 40
COBERTURA_DE_OUTRA_COR = 0.3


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

    @property
    def nota(self) -> float:
        """Semelhança média de todos os campos com o modelo."""
        return sum(self.semelhanca.values()) / len(self.semelhanca)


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
        limite = len(achados) + MAXIMO_VOLANTES
        while len(origem) >= MINIMO_CORRESPONDENCIAS and len(achados) < limite:
            matriz, dentro = cv2.findHomography(
                destino, origem, cv2.RANSAC, TOLERANCIA_RANSAC, maxIters=5000
            )
            if matriz is None or int(dentro.sum()) < MINIMO_CORRESPONDENCIAS:
                break
            contorno = cv2.perspectiveTransform(modelo.papel[None], matriz)[0]
            if _contorno_plausivel(contorno, foto.shape):
                achados.append((contorno, _ler(foto, modelo, matriz)))
                resto = [
                    cv2.pointPolygonTest(contorno, tuple(map(float, p)), False) < 0 for p in origem
                ]
            else:
                resto = ~dentro.ravel().astype(bool)
            origem, destino = origem[resto], destino[resto]
    return [volante for _, volante in _ordenar(_sem_sobreposicao(achados))]


def _sem_sobreposicao(achados: list) -> list:
    """Fica com o modelo mais parecido quando dois reconhecem o mesmo volante."""
    escolhidos: list = []
    for contorno, volante in sorted(achados, key=lambda a: -a[1].nota):
        if not any(_mesmo_lugar(contorno, outro) for outro, _ in escolhidos):
            escolhidos.append((contorno, volante))
    return escolhidos


def _mesmo_lugar(a: np.ndarray, b: np.ndarray) -> bool:
    def contem(contorno: np.ndarray, outro: np.ndarray) -> bool:
        x, y = map(float, outro.mean(axis=0))
        return cv2.pointPolygonTest(contorno, (x, y), False) >= 0

    return contem(a, b) or contem(b, a)


def _correspondencias(
    posicoes: np.ndarray, descritores: np.ndarray, modelo: ModeloVolante
) -> tuple[np.ndarray, np.ndarray]:
    vizinho, seguro = _vizinhos_seguros(descritores, modelo.descritores)
    origem, destino = posicoes[seguro], modelo.pontos[vizinho[seguro]]
    return origem, destino


def _vizinhos_seguros(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Para cada descritor de `a`, o mais próximo em `b` e se ele é bem melhor que o segundo.

    Faz o mesmo que o BFMatcher com a razão de Lowe, várias vezes mais rápido. Trabalha em
    partes para não ocupar centenas de megabytes.
    """
    normas_b = (b**2).sum(axis=1)
    vizinho = np.empty(len(a), dtype=np.int64)
    seguro = np.empty(len(a), dtype=bool)
    for inicio in range(0, len(a), 1000):
        parte = a[inicio : inicio + 1000]
        distancias = (parte**2).sum(axis=1)[:, None] + normas_b - 2 * (parte @ b.T)
        linhas = np.arange(len(parte))
        melhor = distancias.argmin(axis=1)
        menor = distancias[linhas, melhor]
        distancias[linhas, melhor] = np.inf
        segundo = distancias.min(axis=1)
        vizinho[inicio : inicio + 1000] = melhor
        seguro[inicio : inicio + 1000] = menor < RAZAO_LOWE**2 * segundo
    return vizinho, seguro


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


def _ler(foto: np.ndarray, modelo: ModeloVolante, matriz: np.ndarray) -> VolanteLocalizado:
    altura, largura = modelo.impresso.shape

    def planificar(matriz: np.ndarray) -> np.ndarray:
        return cv2.warpPerspective(
            foto, matriz, (largura, altura), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
        )

    matriz = matriz @ _refinar(planificar(matriz), modelo)
    plana = planificar(matriz)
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
            nome: medida if inteiros[nome] else np.zeros_like(medida)
            for nome, medida in _medir_campos(imagem, modelo).items()
        },
        semelhanca={
            nome: _semelhanca(impresso, modelo.impresso, campo) if inteiros[nome] else 0.0
            for nome, campo in modelo.campos.items()
        },
    )


def _refinar(plana: np.ndarray, modelo: ModeloVolante) -> np.ndarray:
    """Melhora a transformação, agora comparando só pontos que já estão próximos.

    O volante repete textos, como os três quadros iguais. Na foto inteira, essas repetições
    confundem a busca; com a posição aproximada, cada ponto tem um único par possível.
    """
    pontos, descritores = criar_sift(PONTOS_REFINO).detectAndCompute(
        cv2.cvtColor(plana, cv2.COLOR_BGR2GRAY), None
    )
    if descritores is None:
        return np.eye(3)
    aqui = np.float32([p.pt for p in pontos])
    la, descritores_la = modelo.pontos[:PONTOS_REFINO], modelo.descritores[:PONTOS_REFINO]
    # Os descritores SIFT têm quase a mesma norma: o maior produto é o mais parecido.
    produto = descritores @ descritores_la.T
    longe = np.abs(aqui[:, :1] - la[:, 0]) > RAIO_REFINO
    longe |= np.abs(aqui[:, 1:] - la[:, 1]) > RAIO_REFINO
    produto[longe] = -1
    melhor = produto.argmax(axis=1)
    com_par = produto[np.arange(len(aqui)), melhor] >= 0
    origem, destino = aqui[com_par], la[melhor[com_par]]
    if len(origem) < MINIMO_CORRESPONDENCIAS:
        return np.eye(3)
    ajuste, dentro = cv2.findHomography(
        destino, origem, cv2.RANSAC, TOLERANCIA_RANSAC, maxIters=5000
    )
    if ajuste is None or int(dentro.sum()) < MINIMO_CORRESPONDENCIAS:
        return np.eye(3)
    return ajuste


def _desfazer_ondulacao(imagem: np.ndarray, modelo: ModeloVolante) -> np.ndarray:
    """Corrige o que a perspectiva não explica: papel curvo ou dobrado.

    Pequenos blocos do texto impresso são procurados em volta da posição prevista. Os
    deslocamentos encontrados definem uma superfície suave, que ignora blocos discrepantes.
    """
    altura, largura = modelo.impresso.shape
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


def _medir_campos(imagem: np.ndarray, modelo: ModeloVolante) -> dict[str, np.ndarray]:
    """Fração de cada célula coberta de caneta, de 0 a 1.

    A medida usa o canal vermelho, em que o texto impresso em vermelho quase some e a caneta
    azul ou preta continua escura. O que resta do impresso é descontado, com a medida da
    mesma célula no volante vazio.
    """
    # Um leve desfoque tira o ruído da câmera sem afetar marcas de caneta.
    vermelho = cv2.GaussianBlur(imagem[..., 2], (0, 0), 1)
    cinza = cv2.GaussianBlur(cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY), (0, 0), 1)
    medidas = {}
    for nome, campo in modelo.campos.items():
        impresso = modelo.tinta_impressa[nome]
        medida = np.array(
            [fracao_escura(vermelho, c, LIMITE_TINTA_VERMELHO) for c in campo.centros]
        )
        medida = np.clip((medida - impresso) / (1 - impresso), 0, 1)
        # Célula cheia, mas de caneta avermelhada: pede revisão em vez de passar por vazia.
        cheia = np.array([fracao_escura(cinza, c, LIMITE_TINTA) for c in campo.centros]) > 0.5
        medidas[nome] = np.where(cheia, np.maximum(medida, COBERTURA_DE_OUTRA_COR), medida)
    return medidas
