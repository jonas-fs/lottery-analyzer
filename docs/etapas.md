# Etapas

Cada etapa gera uma versão, um pull request para a branch `dev` e um pacote `.zip`.

| Etapa | Versão | Conteúdo | Situação |
|---|---|---|---|
| 1. Base e resultados | 0.1.0 | Cadastro manual e importação de resultados pela Caixa | Entregue |
| 2. Jogos e conferência | 0.2.0 | Digitar, colar ou enviar jogos, ver a prévia e conferir acertos | Próxima |
| 3. Leitura de volantes | 0.3.0 | Medir e calibrar a leitura com as fotos disponíveis | Planejada |
| 4. Volantes completos e geração | 0.4.0 | Vários volantes por foto, bolão, revisão, comparação e geração de jogos | Planejada |

## Versão 0.1.0: base e resultados

**O que dá para fazer**

- Importar um resultado da Mega-Sena pelo número do concurso, ou o último concurso.
- Cadastrar um resultado à mão. Só as dezenas são obrigatórias; número e data são opcionais.
- Ver a premiação, a arrecadação e a estimativa do próximo prêmio dos resultados importados.
- Corrigir um resultado manual ou completá-lo com os dados da Caixa. As versões anteriores ficam no histórico.
- Ajustar o tempo de espera e o número de tentativas da consulta à Caixa em **Configurações**.

**Requisitos atendidos:** RF01, RF02 e RF03. O RF15 está atendido em parte: as regras de cada loteria ficam no banco, mas ainda não há tela para cadastrar outra loteria.

**Limitações conhecidas**

- A importação foi testada com o JSON real do concurso 3099 e com respostas simuladas. Ela ainda não foi testada contra a API da Caixa no ar, porque o ambiente de desenvolvimento não tem acesso ao endereço.
- Não há login. Leia a seção de segurança em [deploy.md](deploy.md) antes de abrir o sistema na rede.
