"""Extrai o .zip em uma pasta nova, inicia pelo script de início e confere se responde."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

PORTA = 8765
LIMITE_SEGUNDOS = 240


def extrair(pacote: Path, destino: Path) -> Path:
    with zipfile.ZipFile(pacote) as z:
        z.extractall(destino)
    # O extractall do Python descarta permissões; o unzip as preserva.
    pasta = next(destino.iterdir())
    (pasta / "iniciar.sh").chmod(0o755)
    return pasta


def main() -> None:
    windows = os.name == "nt"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporaria:
        pasta = extrair(Path(sys.argv[1]).resolve(), Path(temporaria))
        inicio = (
            ["cmd", "/c", str(pasta / "iniciar.bat")] if windows else [str(pasta / "iniciar.sh")]
        )
        processo = subprocess.Popen(
            [*inicio, "--porta", str(PORTA)], env={**os.environ, "PYTHON": sys.executable}
        )
        try:
            fim = time.monotonic() + LIMITE_SEGUNDOS
            while True:
                if processo.poll() is not None:
                    raise SystemExit(f"O sistema encerrou com o código {processo.returncode}")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{PORTA}/saude", timeout=5) as r:
                        print(json.load(r))
                        break
                except OSError:
                    if time.monotonic() > fim:
                        raise SystemExit("O sistema não respondeu a tempo") from None
                    time.sleep(1)
            assert (pasta / "dados" / "lottery.db").exists()
        finally:
            if windows:
                subprocess.run(["taskkill", "/f", "/t", "/pid", str(processo.pid)], check=False)
            else:
                processo.send_signal(signal.SIGTERM)
            processo.wait(timeout=30)


if __name__ == "__main__":
    main()
