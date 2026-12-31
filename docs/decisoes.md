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
| HTMX desde o início | Sem HTMX até a etapa 2 | A prévia dos jogos funciona com formulários simples, sem JavaScript |
| Playwright desde a base | Testes de tela pelo cliente HTTP até a etapa 2 | Ainda não há comportamento que dependa do navegador. A revisão de volantes deve mudar isso |
| Dezenas de cada jogo na tabela `jogo_dezena` | Lista em uma coluna da tabela `jogo` | A conferência lê o jogo inteiro, e uma linha por jogo é mais simples e rápida |
| Conferências gravadas na tabela `conferencia` | Conferência calculada na hora | Jogos e resultados não mudam, então o cálculo sempre dá o mesmo resultado |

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

## Técnicas da etapa 2

**Só se salva o que foi visto na prévia.** Se o texto mudar depois da prévia, o sistema mostra uma nova prévia em vez de salvar. Com algum erro na lista, nada é salvo, para que um jogo não seja perdido sem aviso.

**Traço entre duas dezenas é recusado quando parece intervalo.** Vale também no meio de um jogo, como em `01-10 15 20 30 40`, que de outra forma seria aceito com dezenas talvez erradas. Dezenas seguidas, como `01-02`, são aceitas, porque as duas leituras dão no mesmo.

**Jogos repetidos são aceitos, com aviso.** Apostar o mesmo jogo duas vezes é válido.

**A contagem de apostas premiadas usa a fórmula da especificação.** Os testes a comparam com a contagem uma a uma.

## Técnicas da etapa 3

**Localização pelo desenho do volante, não pela borda do papel.** O sistema procura na foto os pontos do modelo vazio (SIFT). Assim funciona com o volante girado e com vários volantes na mesma foto, sem depender do fundo.

**Correção do papel curvo.** Só com a perspectiva, as colunas da direita ficavam até 14 pixels fora do lugar. O sistema compara pequenos blocos do texto impresso e corrige a imagem inteira por uma superfície suave.

**A caneta não atrapalha o alinhamento.** As marcas são apagadas antes da comparação com o modelo.

**Limites da marca.** Com 35% ou mais da célula coberta, é marca. Entre 8% e 35%, é duvidosa, fica fora do jogo e gera aviso. O limite inferior era de 12% na especificação da leitura. As células vazias mediram no máximo 2% na foto real, então foi possível pedir revisão mais cedo.

**A foto não é gravada.** Ela é lida e descartada, o que dispensa a política de retenção prevista. Se for preciso guardar fotos no futuro, a política volta à pauta.

**Cada modelo de volante é uma pasta.** `lottery_analyzer/visao/modelos/` guarda a imagem de referência e as posições das células.

**A foto real preenchida não está no repositório.** O repositório é público, e a foto mostra jogos do dono. Os testes usam volantes preenchidos por computador.
