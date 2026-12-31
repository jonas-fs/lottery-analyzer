"""Ponto de entrada: python -m lottery_analyzer"""

import argparse
import logging
from pathlib import Path

import uvicorn

from . import __version__
from .web.app import criar_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="lottery_analyzer", description="Lottery Analyzer")
    parser.add_argument("--host", default="127.0.0.1", help="endereço de escuta")
    parser.add_argument("--porta", type=int, default=8000, help="porta de escuta")
    parser.add_argument("--dados", type=Path, default=Path("dados"), help="pasta do banco SQLite")
    parser.add_argument("--version", action="version", version=__version__)
    opcoes = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # O httpx registra cada URL em INFO; o cliente da Caixa já registra as falhas.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    uvicorn.run(criar_app(opcoes.dados), host=opcoes.host, port=opcoes.porta)


if __name__ == "__main__":
    main()
