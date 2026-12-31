# Etapas

Cada etapa gera uma versão, um pull request para a branch `dev` e um pacote `.zip`.

| Etapa | Versão | Conteúdo | Situação |
|---|---|---|---|
| 1. Base e resultados | 0.1.0 | Cadastro manual e importação de resultados pela Caixa | Pronta |
| 2. Jogos e conferência | 0.2.0 | Digitar, colar ou enviar jogos, ver a prévia e conferir acertos | Pronta |
| 3. Leitura de volantes | 0.3.0 | Ler a foto de um ou mais volantes comuns e revisar os jogos lidos | Pronta |
| 4. Volantes completos e geração | 0.4.0 | Mega da Virada, correção das dezenas em grade, comparação de jogos e geração de jogos | Pronta |

## Versão 0.5.0: Docker com nginx

Melhoria pedida depois das quatro etapas. O sistema pode rodar em contêineres, com o nginx na frente e acesso por outros computadores e celulares da mesma rede. Uma senha é opcional. As instruções estão em [docker.md](docker.md).

O restante do sistema não mudou, e a instalação sem Docker continua valendo.

## Versão 0.4.0: volantes completos e geração

**O que dá para fazer**

- Ler também o volante da Mega da Virada.
- Corrigir a leitura tocando nas dezenas, em uma grade ao lado da foto, e deixar um jogo de fora.
- Gerar de 1 a 1.000 jogos aleatórios, com 6 a 20 dezenas, sem repetir os que já estão salvos.
- Comparar dois conjuntos de jogos salvos, por exemplo os da foto com os digitados. A tela mostra os jogos iguais, os parecidos com as dezenas que diferem e os que só existem de um lado.

**Requisitos atendidos:** RF09 e RF14. Com isso, só o RF15 continua parcial: as regras de cada loteria ficam no banco, mas não há tela para cadastrar outra loteria.

**Medições da leitura (31/12/2026)**

A medição da tinta mudou nesta versão, então os testes da versão 0.3.0 foram refeitos.

| Teste | Resultado |
|---|---|
| Foto real com 2 volantes e 5 jogos, e 9 variações com defeitos | Todas as dezenas e cotas corretas |
| 60 volantes comuns preenchidos por computador, sem defeito ou com 14 tipos de defeito, como desfoque de até 3 pixels | Todos corretos |
| 4 volantes comuns com desfoque de 4 pixels | 2 corretos e 2 recusados |
| 48 volantes da Mega da Virada preenchidos por computador, sem defeito ou com 11 tipos de defeito | Todos corretos |
| 4 volantes da Mega da Virada com desfoque de 2 pixels | 3 corretos e 1 com erro, com aviso |
| 12 volantes da Mega da Virada muito desfocados ou muito pequenos na foto | Nenhum encontrado |
| 8 volantes marcados com X, 4 de cada modelo | Todos corretos |
| 8 volantes marcados só com um risco fino, 4 de cada modelo | Nenhum lido sem aviso |
| Imagem de um volante vazio da Mega da Virada | Reconhecido, sem nenhuma marca |

**Estes números não são uma taxa de acerto.** Continua havendo só uma foto real de volantes preenchidos, e nenhuma da Mega da Virada. A revisão humana é obrigatória.

**Limitações conhecidas**

- A quantidade de cotas do bolão é mostrada na revisão, mas não é gravada com os jogos.
- Uma caneta vermelha não é lida com segurança. Quando a célula está bem preenchida, o sistema pede revisão. O volante pede caneta azul ou preta.
- Uma foto de 2 volantes levou cerca de 5 segundos na máquina de desenvolvimento.

## Versão 0.3.0: leitura de volantes

**O que dá para fazer**

- Enviar uma foto com um ou mais volantes comuns da Mega-Sena, em qualquer posição.
- Comparar os jogos lidos com a imagem de cada volante, com as marcas em destaque.
- Corrigir os jogos em texto e seguir para a prévia e a gravação da etapa 2.

O sistema lê os três jogos, a anulação, a quantidade de números, a Surpresinha, a Teimosinha e as cotas do bolão. Ele avisa quando uma marca é fraca, a contagem não bate, os campos se contradizem ou parte do volante está cortada.

**Requisitos atendidos:** RF10, RF11, RF12 e RF13. A quantidade de cotas é mostrada na revisão, mas ainda não é gravada com os jogos.

**Medições (31/12/2026)**

| Teste | Resultado |
|---|---|
| Foto real com 2 volantes e 5 jogos | Todas as dezenas e cotas corretas |
| A mesma foto reduzida até 40%, desfocada, escurecida, girada e com ruído | Todas as dezenas e cotas corretas nas 9 variações |
| 60 volantes preenchidos por computador, sem defeito ou com 14 tipos de defeito, como desfoque de até 3 pixels | Todos corretos |
| 4 volantes com desfoque de 4 pixels | 3 recusados e 1 correto, com aviso |
| 4 volantes marcados com X | Todos corretos |
| 4 volantes marcados só com um risco fino | Nenhum lido sem aviso |
| Volante da Mega da Virada | Recusado, por ser outro modelo |

**Estes números não são uma taxa de acerto.** Só há uma foto real de volantes preenchidos, com uma caneta e uma câmera. Os volantes de computador usam a mesma imagem do modelo, o que facilita a leitura. Por isso a revisão humana continua obrigatória. Novas fotos servem para recalibrar os limites em `dominio/volante.py`.

**Limitações conhecidas**

- Só o volante comum é reconhecido. O da Mega da Virada entrou na versão 0.4.0.
- Uma marca que cobre até 8% da célula é tratada como célula vazia.

## Versão 0.2.0: jogos e conferência

**O que dá para fazer**

- Digitar, colar ou enviar jogos em um arquivo `.txt` ou `.csv`, com 6 a 20 dezenas cada.
- Ver a prévia antes de salvar, com os erros por linha e os jogos repetidos sinalizados, e editar o texto ali mesmo.
- Conferir os jogos salvos com qualquer resultado cadastrado: acertos, dezenas acertadas, faixa e quantidade de apostas simples premiadas.

**Requisitos atendidos:** RF04, RF05, RF06, RF07 e RF08.

**Como o texto é lido**

- Um jogo por linha, ou jogos separados por ponto e vírgula.
- Dezenas separadas por espaço, vírgula, traço ou tabulação.
- `01-10` é recusado, porque pode ser um intervalo ou duas dezenas. `01-10-20-30-40-50` é aceito.
- O limite é de 10.000 jogos ou 900 KB por vez.

**Limitações conhecidas**

- Um `.csv` com as dezenas separadas por ponto e vírgula, como o Excel em português costuma gravar, é recusado, porque a especificação reserva esse sinal para separar jogos.
- Ainda não há como apagar jogos salvos.
- A conferência não calcula o valor do prêmio.

## Versão 0.1.0: base e resultados

**O que dá para fazer**

- Importar um resultado da Mega-Sena pelo número do concurso, ou o último concurso.
- Cadastrar um resultado à mão. Só as dezenas são obrigatórias; número e data são opcionais.
- Ver a premiação, a arrecadação e a estimativa do próximo prêmio dos resultados importados.
- Corrigir um resultado manual ou completá-lo com os dados da Caixa. As versões anteriores ficam no histórico.
- Ajustar o tempo de espera e o número de tentativas da consulta à Caixa em **Configurações**.

**Requisitos atendidos:** RF01, RF02 e RF03. O RF15 está atendido em parte: as regras de cada loteria ficam no banco, mas ainda não há tela para cadastrar outra loteria.

**Limitações conhecidas**

- A importação foi testada com o JSON real do concurso 3099 e com respostas simuladas. Em 31/12/2026, a API da Caixa recusou as consultas do ambiente de desenvolvimento, que fica fora do Brasil, com o erro 403. Falta confirmar a importação a partir do servidor.
- Não há login. Leia a seção de segurança em [deploy.md](deploy.md) antes de abrir o sistema na rede.
