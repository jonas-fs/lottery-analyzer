#!/bin/sh
# Prepara o ambiente na primeira vez e inicia o sistema. Repassa as opções recebidas.
set -e
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
    echo "É preciso Python 3.12 ou mais novo. Indique outro com PYTHON=/caminho/python3.12" >&2
    exit 1
}
if ! cmp -s requirements.txt .venv/instalado.txt; then
    "$PYTHON" -m venv .venv
    .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
    cp requirements.txt .venv/instalado.txt
fi
exec .venv/bin/python -m lottery_analyzer "$@"
