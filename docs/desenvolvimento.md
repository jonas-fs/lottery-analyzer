# Build, execução e testes

Os comandos são executados na raiz do repositório.

## Preparar o ambiente

É preciso Python 3.12.

Linux:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

## Executar

```sh
python -m lottery_analyzer
```

| Opção | Padrão | Uso |
|---|---|---|
| `--host` | `127.0.0.1` | Endereço de escuta |
| `--porta` | `8000` | Porta de escuta |
| `--dados` | `dados` | Pasta do banco SQLite, criada se não existir |

O banco é criado e migrado ao iniciar. O endereço `/saude` responde se o sistema está no ar e qual é a versão.

## Testar

```sh
pytest                 # todos os testes
pytest --cov           # com cobertura; falha abaixo de 85%
ruff check .           # análise do código
ruff format .          # formatação
```

Os testes não acessam a internet: a API da Caixa é simulada com o JSON real em `tests/fixtures`.

## Gerar o pacote

```sh
python scripts/gerar_zip.py
python scripts/testar_pacote.py dist/lottery-analyzer-0.5.0.zip
```

O primeiro comando cria o `.zip` em `dist/`. O segundo extrai o pacote em uma pasta temporária, instala, inicia e confere se responde. A versão vem de `lottery_analyzer/__init__.py`.

O CI (`.github/workflows/ci.yml`) faz tudo isso em Linux e Windows a cada pull request, e guarda o `.zip` como artefato. Ele também inicia os contêineres e testa o acesso com senha.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `lottery_analyzer/dominio` | Regras, leitura do JSON e dos jogos, conferência, sem banco e sem rede |
| `lottery_analyzer/servicos` | Casos de uso: resultados, jogos, conferência e configurações |
| `lottery_analyzer/adaptadores` | Banco SQLite e cliente da Caixa |
| `lottery_analyzer/visao` | Leitura da foto e modelos de volante |
| `lottery_analyzer/web` | Rotas, páginas e estilo |
| `lottery_analyzer/migracoes` | Migrações do banco |

## Mudar o banco

Altere os modelos em `adaptadores/banco.py` e crie a migração:

```sh
alembic -x dados=dados upgrade head
alembic -x dados=dados revision --autogenerate -m "descricao"
```

Revise o arquivo gerado. Um teste falha se os modelos e as migrações ficarem diferentes.

## Mudar dependências

Edite `requirements.in` ou `requirements-dev.in` e gere as versões fixas com o [uv](https://docs.astral.sh/uv/):

```sh
uv pip compile --universal --python-version 3.12 --no-header requirements.in -o requirements.txt
uv pip compile --universal --python-version 3.12 --no-header requirements-dev.in -o requirements-dev.txt
```
