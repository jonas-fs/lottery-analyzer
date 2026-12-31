# Uso com Docker e nginx

O nginx recebe os acessos da rede e os repassa à aplicação. É preciso ter o Docker com o Compose: o Docker Engine no Linux ou o Docker Desktop no Windows.

## Iniciar

Na pasta do pacote extraído, ou na raiz do repositório:

```sh
docker compose up -d --build
```

A primeira vez baixa as imagens e as bibliotecas da internet. Depois, o sistema volta sozinho quando o Docker inicia.

- Na própria máquina: <http://127.0.0.1:8080>
- De outro computador ou celular da mesma rede: `http://IP-DO-SERVIDOR:8080`, por exemplo `http://192.168.0.10:8080`

Para descobrir o IP, use `hostname -I` no Linux ou `ipconfig` no Windows.

## Segurança

**Sem senha, qualquer pessoa da rede pode ver e alterar os dados.** Em uma rede que outras pessoas usam, defina uma senha, como na seção seguinte.

O acesso é por HTTP, sem criptografia, inclusive o envio da senha. Use só em uma rede de confiança, e não redirecione a porta no roteador para a internet. Para acesso de fora, use uma VPN ou um nginx com HTTPS, como em [deploy.md](deploy.md).

## Opções

Crie um arquivo `.env` ao lado do `compose.yaml` com o que quiser mudar:

```sh
USUARIO=jonas
SENHA='troque por uma senha longa'
PORTA=8080
ENDERECO=0.0.0.0
```

| Opção | Padrão | Uso |
|---|---|---|
| `USUARIO` e `SENHA` | vazios | Pedem usuário e senha no navegador. Defina os dois juntos |
| `PORTA` | `8080` | Porta de acesso. Com `80`, o endereço dispensa a porta |
| `ENDERECO` | `0.0.0.0` | Endereço de escuta. Use `127.0.0.1` para bloquear a rede |

Deixe a senha entre aspas simples, para que caracteres como `$` e `#` sejam lidos como estão. Depois de mudar o arquivo, rode `docker compose up -d` de novo.

## Atualizar a versão

1. Faça uma cópia dos dados, como abaixo.
2. Extraia o novo pacote e copie o seu `.env` para a pasta dele.
3. Na pasta nova, rode `docker compose up -d --build`.

Os dados ficam em um volume do Docker, fora da pasta da versão, e o banco é atualizado sozinho.

## Copiar e restaurar os dados

Copiar para a pasta `copia`:

```sh
docker compose stop app
docker compose cp app:/dados/. ./copia
docker compose start app
```

Restaurar:

```sh
docker compose stop app
docker compose run --rm --no-deps --user root -v ./copia:/copia:ro app sh -c "rm -f /dados/lottery.db* && cp /copia/lottery.db* /dados/ && chown lottery /dados/lottery.db*"
docker compose start app
```

O mesmo comando de restauração traz os dados de uma instalação sem Docker: pare aquela instalação e coloque o conteúdo da pasta de dados dela em `copia`.

**`docker compose down -v` apaga os dados.** Para parar sem apagar, use `docker compose down`, sem o `-v`.

## Problemas comuns

| Sintoma | O que verificar |
|---|---|
| Abre no servidor, mas não em outro aparelho | O firewall do servidor precisa liberar a porta. No Windows, a rede deve estar como **Privada**. Alguns roteadores isolam os aparelhos do Wi-Fi de visitantes |
| “port is already allocated” | Outra aplicação usa a porta. Mude `PORTA` |
| O nginx fica reiniciando | Veja `docker compose logs nginx`. Definir só `USUARIO` ou só `SENHA` causa isso |
| Erro 502 | Veja `docker compose logs app` |
