# Decisões

Registro das escolhas do projeto e dos motivos. Uma decisão que mudar ganha uma nova entrada, sem apagar a antiga.

## Produto (31/12/2026)

| Decisão | Motivo |
|---|---|
| Uso individual, sem login | Definido pelo dono do projeto. Vários usuários seriam uma melhoria futura |
| Conferência de jogos antes da leitura de fotos | É a necessidade mais urgente |
| Leitura de volantes calibrada com as fotos que já existem | Mais fotos virão depois da primeira versão. Até lá, a revisão humana é obrigatória |
| Uma versão, um pull request para `dev` e um `.zip` por etapa | Pedido do dono do projeto, para instalar no servidor a cada etapa |

## Diferenças em relação à especificação

| Especificação | Adotado | Motivo |
|---|---|---|
| Jogos de 6 a 15 dezenas | 6 a 20 nos jogos, 6 a 15 no volante de papel | A Caixa aceita [de 6 a 20 dezenas](https://www.infomoney.com.br/guias/mega-sena/), mas o volante fotografado só tem campo até 15 |
| 6 a 15 dezenas por volante (RF11) | 6 a 15 dezenas por jogo do volante | Cada volante tem até 3 jogos |
| Meta de 98% de acerto por célula | Nenhuma dezena errada aceita sem pedido de revisão | Com 180 células nos 3 jogos, 98% por célula deixaria só uns 3% dos volantes sem erro |
| OCR com Tesseract | Sem OCR | O volante tem posições fixas; basta alinhar a foto e medir a tinta |
| HTMX desde o início | HTMX a partir da etapa 2, se a prévia dos jogos precisar | As telas da etapa 1 são formulários simples |
| Playwright desde a base | Testes de tela pelo cliente HTTP na etapa 1 | Ainda não há comportamento que dependa do navegador |

## Técnicas da etapa 1

**Resultados não mudam depois de salvos.** Uma correção cria uma nova versão, ligada à anterior. O banco garante uma única versão vigente por concurso com um índice único.

**A Caixa prevalece sobre o cadastro manual.** Se as dezenas forem diferentes, o resultado da Caixa passa a valer, a tela avisa e o manual fica no histórico. Um resultado importado não aceita correção manual, só atualização pela Caixa.

**O banco serve de cache.** Pedir um concurso que já veio da Caixa não gera nova consulta. O botão **Atualizar pela Caixa** força a consulta e só cria uma versão se um dado relevante mudou.

**O leitor do JSON exige pouco.** A API não é documentada. Número, data e dezenas são obrigatórios e conferidos entre si. Os outros campos podem faltar. O JSON recebido é guardado como veio, para auditoria.

**Valores em centavos inteiros.** Evita erro de arredondamento com números de ponto flutuante.

**Regras da loteria no banco.** O código usa os limites da tabela `loteria` e não conhece a Mega-Sena pelo nome, exceto na escolha da loteria exibida.

**Migrações automáticas.** O sistema atualiza o banco ao iniciar, para simplificar a troca de versão no servidor.

**Pasta de dados fora do banco.** O caminho do banco é uma opção de linha de comando (`--dados`), porque não pode ser lido do próprio banco.

**Proteção contra formulários de outros sites (CSRF).** O servidor confere a origem informada pelo navegador, sem precisar de sessão nem de token.
