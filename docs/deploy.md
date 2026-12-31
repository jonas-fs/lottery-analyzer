# Deploy no servidor

Este guia instala o sistema direto na máquina. Para usar contêineres e acessar de outros computadores da rede, veja [docker.md](docker.md).

O pacote precisa de Python 3.12 ou mais novo e de internet na instalação, para baixar as bibliotecas. Depois disso, só a importação de resultados usa a internet, para acessar `servicebus2.caixa.gov.br`.

## Segurança

**O sistema não tem login: quem alcança a porta pode ver e alterar tudo.** Por isso ele só atende o próprio servidor (`127.0.0.1`) por padrão. Para usar de outro computador, escolha uma destas formas:

- **Túnel SSH**, a mais simples: `ssh -L 8000:127.0.0.1:8000 usuario@servidor`, e abra <http://127.0.0.1:8000> no seu computador.
- **VPN**, com `--host` no endereço da VPN.
- **Proxy com senha e HTTPS**, como no exemplo do nginx abaixo.

Não use `--host 0.0.0.0` em um servidor exposto à internet.

## Linux com systemd

Exemplo para a versão 0.5.0. No Debian e no Ubuntu, instale antes `python3-venv` e `unzip`.

```sh
sudo useradd --system --home /var/lib/lottery-analyzer --shell /usr/sbin/nologin lottery
sudo mkdir -p /opt/lottery-analyzer
sudo unzip lottery-analyzer-0.5.0.zip -d /opt/lottery-analyzer
cd /opt/lottery-analyzer/lottery-analyzer-0.5.0
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo ln -sfn /opt/lottery-analyzer/lottery-analyzer-0.5.0 /opt/lottery-analyzer/atual
sudo cp deploy/lottery-analyzer.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now lottery-analyzer
```

Confira:

```sh
curl http://127.0.0.1:8000/saude
sudo journalctl -u lottery-analyzer -n 50
```

O banco fica em `/var/lib/lottery-analyzer`, fora da pasta da versão.

## Windows

1. Instale o Python 3.12 e marque a opção de adicioná-lo ao PATH.
2. Extraia o `.zip`, por exemplo em `C:\lottery-analyzer`.
3. Execute `iniciar.bat --dados C:\lottery-analyzer\dados` na pasta da versão.

Para iniciar junto com o Windows, crie uma tarefa no Agendador de Tarefas com o disparador **Ao iniciar o computador** e esse mesmo comando. Desmarque a opção que interrompe a tarefa após um tempo de execução.

## Atualizar a versão

1. Pare o sistema e copie a pasta de dados inteira. No Linux:

   ```sh
   sudo systemctl stop lottery-analyzer
   sudo cp -a /var/lib/lottery-analyzer /var/lib/lottery-analyzer-copia
   ```

2. Extraia a nova versão ao lado da atual, crie o `.venv` dela e troque o atalho `atual`, como na instalação.
3. Inicie de novo. O banco é atualizado sozinho.

Para voltar atrás, pare o sistema, aponte `atual` para a versão antiga e restaure a cópia dos dados. Uma versão antiga pode não abrir um banco já atualizado.

No Windows, use sempre a mesma pasta em `--dados`. Sem essa opção, o banco fica dentro da pasta da versão e não acompanha a próxima.

## Exemplo com nginx

```nginx
server {
    listen 443 ssl;
    server_name loteria.exemplo.com.br;
    ssl_certificate     /caminho/fullchain.pem;
    ssl_certificate_key /caminho/privkey.pem;

    auth_basic "Lottery Analyzer";
    auth_basic_user_file /etc/nginx/lottery.htpasswd;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $http_host;
        proxy_read_timeout 360s;
        client_max_body_size 21m;
    }
}
```

O cabeçalho `Host` é necessário para a proteção contra formulários de outros sites. O tempo de leitura alto cobre a consulta à Caixa com o máximo de espera e tentativas. O limite de envio permite fotos de até 20 MB.

## Problemas comuns

| Sintoma | O que verificar |
|---|---|
| “Não foi possível conectar à Caixa” | Acesso do servidor a `servicebus2.caixa.gov.br` na porta 443 |
| “A Caixa respondeu com o erro 403” | A Caixa recusou o endereço do servidor, o que pode ocorrer em servidores fora do Brasil. Cadastre o resultado manualmente |
| “Requisição de outra origem recusada” | O proxy precisa repassar o `Host` original |
| Porta em uso | Inicie com outra `--porta` |
