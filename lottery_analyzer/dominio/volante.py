"""Regras do volante de papel: das medidas de tinta aos jogos. Sem imagem e sem banco."""

from collections.abc import Mapping
from dataclasses import dataclass, field

# Fração de tinta na célula. Entre os dois limites, a célula é duvidosa.
TINTA_MARCADA = 0.35
TINTA_VAZIA = 0.08
# Abaixo desta semelhança com o volante vazio, a área não foi lida com segurança.
SEMELHANCA_MINIMA = 0.4
# Os campos pequenos têm pouco texto para comparar, então o limite é menor.
SEMELHANCA_MINIMA_CAMPO = 0.25


@dataclass(frozen=True)
class CampoMedido:
    # Valor impresso na célula -> fração de tinta.
    tinta: Mapping[int, float]
    semelhanca: float

    @property
    def marcadas(self) -> list[int]:
        return [v for v, t in self.tinta.items() if t >= TINTA_MARCADA]

    @property
    def duvidosas(self) -> list[int]:
        return [v for v, t in self.tinta.items() if TINTA_VAZIA < t < TINTA_MARCADA]


@dataclass
class JogoVolante:
    indice: int
    dezenas: list[int]
    duvidosas: list[int]
    anulado: bool
    avisos: list[str] = field(default_factory=list)

    @property
    def vazio(self) -> bool:
        """Sem nenhuma marca: um jogo que a pessoa não fez."""
        return not (self.dezenas or self.duvidosas or self.avisos)


@dataclass
class LeituraVolante:
    jogos: list[JogoVolante]
    quantidade: int | None = None
    surpresinha: int | None = None
    teimosinha: int | None = None
    cotas: int | None = None
    avisos: list[str] = field(default_factory=list)

    @property
    def validos(self) -> list[JogoVolante]:
        return [j for j in self.jogos if j.dezenas and not j.anulado]

    @property
    def precisa_revisao(self) -> bool:
        return bool(self.avisos) or any(j.avisos for j in self.jogos)


def reconhecido(campos: Mapping[str, CampoMedido], jogos: int) -> bool:
    """Falso se a maior parte dos quadros não se parece com o modelo."""
    boas = sum(campos[f"jogo_{i}"].semelhanca >= SEMELHANCA_MINIMA for i in range(1, jogos + 1))
    return boas * 2 > jogos


def interpretar_volante(
    campos: Mapping[str, CampoMedido], jogos: int, minimo: int, maximo: int
) -> LeituraVolante:
    leitura = LeituraVolante(jogos=[])
    leitura.quantidade = _escolha_unica(campos, "quantidade", "Quantidade de números", leitura)
    leitura.surpresinha = _escolha_unica(campos, "surpresinha", "Surpresinha", leitura)
    leitura.teimosinha = _escolha_unica(campos, "teimosinha", "Teimosinha", leitura)
    leitura.cotas = _cotas(campos, leitura)

    for indice in range(1, jogos + 1):
        jogo = _jogo(campos, indice)
        if jogo.dezenas and not jogo.anulado:
            _conferir_quantidade(jogo, leitura.quantidade, minimo, maximo)
        leitura.jogos.append(jogo)

    if leitura.validos and leitura.quantidade is None:
        leitura.avisos.append("A quantidade de números não está marcada no volante.")
    if leitura.surpresinha:
        leitura.avisos.append(
            f"Há {leitura.surpresinha} Surpresinha(s). Esses números são escolhidos pelo "
            "terminal e só aparecem no bilhete impresso."
        )
    if leitura.teimosinha and leitura.cotas:
        leitura.avisos.append("O volante não permite Teimosinha junto com bolão.")
    return leitura


def _lista(valores: list[int]) -> str:
    return ", ".join(f"{v:02d}" for v in valores)


def _jogo(campos: Mapping[str, CampoMedido], indice: int) -> JogoVolante:
    quadro, anular = campos[f"jogo_{indice}"], campos[f"anular_{indice}"]
    jogo = JogoVolante(indice, quadro.marcadas, quadro.duvidosas, bool(anular.marcadas))
    if quadro.semelhanca < SEMELHANCA_MINIMA:
        jogo.avisos.append(
            "Este quadro está pouco nítido ou cortado na foto. Confira todas as dezenas."
        )
    if jogo.duvidosas:
        jogo.avisos.append(f"Marca fraca ou parcial, não incluída: {_lista(jogo.duvidosas)}.")
    if anular.duvidosas:
        jogo.avisos.append("Há uma marca fraca no campo de anular este jogo.")
    return jogo


def _conferir_quantidade(
    jogo: JogoVolante, quantidade: int | None, minimo: int, maximo: int
) -> None:
    total = len(jogo.dezenas)
    if not minimo <= total <= maximo:
        jogo.avisos.append(f"São {total} dezenas; o volante aceita de {minimo} a {maximo}.")
    elif quantidade is not None and total != quantidade:
        jogo.avisos.append(f"São {total} dezenas, mas o volante indica {quantidade}.")


def _escolha_unica(
    campos: Mapping[str, CampoMedido], nome: str, rotulo: str, leitura: LeituraVolante
) -> int | None:
    campo = campos.get(nome)
    if campo is None:
        # O modelo não tem este campo: a Mega da Virada não tem Teimosinha.
        return None
    if campo.semelhanca < SEMELHANCA_MINIMA_CAMPO:
        leitura.avisos.append(f"{rotulo}: área pouco nítida ou cortada na foto.")
    if campo.duvidosas:
        leitura.avisos.append(f"{rotulo}: há marca fraca em {_lista(campo.duvidosas)}.")
    if len(campo.marcadas) > 1:
        leitura.avisos.append(f"{rotulo}: há mais de uma marca ({_lista(campo.marcadas)}).")
        return None
    return campo.marcadas[0] if campo.marcadas else None


def _cotas(campos: Mapping[str, CampoMedido], leitura: LeituraVolante) -> int | None:
    dezena = _escolha_unica(campos, "cotas_dezena", "Cotas (dezena)", leitura)
    unidade = _escolha_unica(campos, "cotas_unidade", "Cotas (unidade)", leitura)
    limite = _escolha_unica(campos, "cota_limite", "Cota limite", leitura)
    if limite and (dezena is not None or unidade is not None):
        leitura.avisos.append("A cota limite (100) está marcada junto com outra quantidade.")
        return None
    if limite:
        return limite
    if dezena is None and unidade is None:
        return None
    if unidade is None:
        leitura.avisos.append("Falta a unidade na quantidade de cotas.")
        return None
    return (dezena or 0) * 10 + unidade
