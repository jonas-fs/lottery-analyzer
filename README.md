# Lottery Analyzer

Sistema de análise de resultados, jogos e volantes das loterias da Caixa, começando pela Mega-Sena.

É um monolito em Python 3.12 com FastAPI, SQLite e páginas geradas no servidor com Jinja2. Roda em Linux e Windows, sem serviços externos obrigatórios. A leitura de volantes por foto usa OpenCV.

## Como iniciar

É preciso ter Python 3.12 ou mais novo. Na primeira vez, o script baixa as bibliotecas da internet.

- Linux: `./iniciar.sh`
- Windows: `iniciar.bat`
- Docker, com acesso pela rede local: `docker compose up -d --build` e [estas instruções](docs/docker.md)

Sem Docker, abra <http://127.0.0.1:8000>. Com Docker, abra <http://127.0.0.1:8080>.

## Documentação

- [O que foi feito em cada etapa](docs/etapas.md)
- [Decisões tomadas](docs/decisoes.md)
- [Build, execução e testes](docs/desenvolvimento.md)
- [Deploy no servidor](docs/deploy.md)
- [Uso com Docker e nginx](docs/docker.md)

O sistema não prevê sorteios e não comprova apostas. O único comprovante é o bilhete impresso pelo terminal da lotérica.
