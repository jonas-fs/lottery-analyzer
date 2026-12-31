"""Gera dist/lottery-analyzer-<versão>.zip com o que o servidor precisa."""

import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from lottery_analyzer import __version__  # noqa: E402

ITENS = (
    "lottery_analyzer",
    "deploy",
    "docs",
    "Dockerfile",
    ".dockerignore",
    "compose.yaml",
    "iniciar.sh",
    "iniciar.bat",
    "requirements.txt",
    "README.md",
)


def arquivos():
    for item in ITENS:
        caminho = RAIZ / item
        if caminho.is_file():
            yield caminho
        elif caminho.is_dir():
            yield from (
                p
                for p in sorted(caminho.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts
            )
        else:
            raise SystemExit(f"Falta {item}")


def main() -> None:
    nome = f"lottery-analyzer-{__version__}"
    destino = RAIZ / "dist" / f"{nome}.zip"
    destino.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as pacote:
        for caminho in arquivos():
            conteudo = caminho.read_bytes()
            # O .bat precisa de CRLF e o .sh de LF, seja qual for o sistema que gera o pacote.
            if caminho.suffix in {".sh", ".bat"}:
                conteudo = conteudo.replace(b"\r\n", b"\n")
            if caminho.suffix == ".bat":
                conteudo = conteudo.replace(b"\n", b"\r\n")
            info = zipfile.ZipInfo(f"{nome}/{caminho.relative_to(RAIZ).as_posix()}")
            info.create_system = 3  # Unix, para valer a permissão de execução do .sh.
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100755 if caminho.suffix == ".sh" else 0o100644) << 16
            pacote.writestr(info, conteudo)
    print(destino)


if __name__ == "__main__":
    main()
