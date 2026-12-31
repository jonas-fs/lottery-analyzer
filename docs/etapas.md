# Etapas

Cada etapa gera uma versão, um pull request para a branch `dev` e um pacote `.zip`.

| Etapa | Versão | Conteúdo | Situação |
|---|---|---|---|
| 1. Base e resultados | 0.1.0 | Cadastro manual e importação de resultados pela Caixa | Pronta |
| 2. Jogos e conferência | 0.2.0 | Digitar, colar ou enviar jogos, ver a prévia e conferir acertos | Pronta |
| 3. Leitura de volantes | 0.3.0 | Medir e calibrar a leitura com as fotos disponíveis | Próxima |
| 4. Volantes completos e geração | 0.4.0 | Vários volantes por foto, bolão, revisão, comparação e geração de jogos | Planejada |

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
