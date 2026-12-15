// Quiz da Aula 6 · Validar o consumo e publicar
// "porque" da alternativa certa: explica a resposta. Das erradas: diz por que está errada SEM entregar a certa.
// plataforma: true → selo 🎓 (conceito da plataforma Databricks, com link da doc oficial na explicação).
// prova: "..." → selo 🏅 (pergunta no estilo da certificação indicada).
// Padrão das perguntas: llm/prompts/padrao_quiz.md (revisado em 15/12/2026).
window.QUIZ = window.QUIZ || {};
window.QUIZ["06"] = {
  id: "06",
  titulo: "Aula 6 · Validar o consumo e publicar",
  aula_url: "https://github.com/Jennifer-Maia/trilha-databricks-aulas/tree/main/modulo-01-analytics-engineering/aula-06-validar-e-publicar",
  perguntas: [
    {
      pergunta: "No erro de propósito da aula, a ficha do projeto mostrou **528** pedidos concluídos, sem nenhum erro vermelho. Por quê?",
      alternativas: [
        { texto: "A aula 3 perdeu pedidos, e os testes não perceberam.",
          porque: "Os testes das aulas 3 e 4 continuavam verdes, e a gold tinha os 1.052. O número mudou por outro motivo." },
        { texto: "A máscara de e-mail tirou as linhas com e-mail mascarado.",
          porque: "A máscara muda o valor da coluna, não tira linhas." },
        { texto: "Seu perfil era vendas Sudeste, e o filtro agiu.", certa: true,
          porque: "Com filtro de linha, o número depende de **quem** consulta: 1.052 no financeiro, 528 no Sudeste. Por isso a ficha confere o perfil antes de contar." },
        { texto: "A ficha leu uma versão antiga da gold, guardada em cache.",
          porque: "O cache de resultado é invalidado quando a tabela muda. E a gold não mudou. Pense em quem estava consultando." },
      ],
    },
    {
      plataforma: true,
      prova: "Data Analyst Associate",
      pergunta: "Você publica um painel em cima de uma tabela com filtro de linha por região, com a opção padrão que embute as suas credenciais (*Share data permissions*). Um vendedor do Sudeste abre o painel. O que ele vê?",
      alternativas: [
        { texto: "Todas: a consulta roda com o acesso de quem publicou.", certa: true,
          porque: "Com *Share data permissions*, quem abre usa as permissões de quem publicou. Por isso a aula publica com *Individual data permissions* (`--embed-credentials=false`): cada pessoa vê com o próprio acesso. [Doc oficial](https://docs.databricks.com/aws/en/dashboards/share)" },
        { texto: "Só o Sudeste: o filtro de linha sempre usa quem abre o painel.",
          porque: "O filtro usa quem **roda** a consulta. Com credencial embutida, quem roda não é o vendedor." },
        { texto: "Erro de permissão, porque ele não tem acesso à tabela.",
          porque: "Com credencial embutida, o acesso dele à tabela nem é usado." },
        { texto: "Só o Sudeste, mas com o e-mail aparecendo sem máscara.",
          porque: "Filtro e máscara usam a mesma identidade. Não tem como um valer e o outro não." },
      ],
    },
    {
      plataforma: true,
      pergunta: "No comando 03, o agente (Genie) respondeu sobre todas as regiões no perfil financeiro e só sobre o Sudeste no perfil vendas Sudeste. Por quê?",
      alternativas: [
        { texto: "As instruções do agente mandam esconder as outras regiões.",
          porque: "As instruções não falam de perfil. Quem esconde está na própria tabela." },
        { texto: "O Genie guarda em cache a resposta de cada perfil.",
          porque: "A consulta é filtrada de novo a cada pergunta. Não é cache." },
        { texto: "O agente lê a tabela de acesso e filtra a resposta sozinho.",
          porque: "O agente nem sabe que a tabela de acesso existe. A regra age antes de ele ver o dado." },
        { texto: "O SQL roda como quem pergunta, e o filtro vale.", certa: true,
          porque: "A regra mora na tabela, não no agente. Todo consumidor que usa a identidade de quem consulta (SQL, painel sem credencial embutida, Genie) recebe o mesmo filtro da RN-08. [Doc oficial](https://docs.databricks.com/aws/en/tables/row-and-column-filters)" },
      ],
    },
    {
      pergunta: "Por que o comando 01 gera o `CONTEXTO.md` (contexto, regras e parâmetros) antes de qualquer outro comando?",
      alternativas: [
        { texto: "Porque o Claude Code não abre o projeto sem esse arquivo.",
          porque: "Ele funciona sem. A diferença está no que ele faz." },
        { texto: "Para a IA usar o contrato e saber o que não fazer.", certa: true,
          porque: "É o contrato da aula 1, agora para a IA: regras RN-01 a RN-09, catálogo e warehouse certos, e limites (nada de `DROP`, número só da ficha). Decidir antes de agir." },
        { texto: "Para guardar o login do Databricks num lugar só.",
          porque: "Nenhuma senha vai para esse arquivo. O login fica na CLI." },
        { texto: "Para o comando 04 já ter o texto pronto do README.",
          porque: "O README sai da ficha e do modelo. O `CONTEXTO.md` serve a todos os comandos, não a um." },
      ],
    },
    {
      pergunta: "Por que a ficha do projeto calcula os números a partir das tabelas, em vez de você digitar \"1.052\" no README?",
      alternativas: [
        { texto: "Porque número digitado à mão quebra o Markdown.",
          porque: "O Markdown aceita qualquer número. O motivo é outro." },
        { texto: "Para o número sair sempre no perfil financeiro.",
          porque: "A ficha confere o perfil, sim, mas isso não exige calcular. O motivo principal é outro." },
        { texto: "Porque o número digitado não acompanha o dado.", certa: true,
          porque: "Se algo mudar, o README continua dizendo o que era verdade ontem. A ficha é refeita a cada rodada, depois de conferir o perfil e comparar com o contrato." },
        { texto: "Porque a IA erra contas e não deve escrever números.",
          porque: "Ninguém pediu para a IA fazer contas: a ficha é um script. O problema existiria com uma pessoa digitando." },
      ],
    },
    {
      pergunta: "O agente respondeu \"1.052 pedidos\" (certo), mas justificou citando a RN-07, a regra da quarentena. O que você faz?",
      alternativas: [
        { texto: "Confere no contrato, corrige e, se repetir, ajusta as instruções.", certa: true,
          porque: "Número certo com motivo errado engana na próxima pergunta. Quem garante o número é a gold testada e o contrato; resposta convincente não é resposta provada." },
        { texto: "Nada: o número está certo, e é o que a Marina vai usar.",
          porque: "Na próxima pergunta, ela vai confiar na explicação também." },
        { texto: "Troca a regra da gold para bater com o que o agente disse.",
          porque: "Quem manda é o contrato, não o agente." },
        { texto: "Pede para o agente responder de novo até a explicação ficar certa.",
          porque: "Pode até sair certo, mas por sorte. A causa (as instruções) continua lá." },
      ],
    },
    {
      prova: "Data Analyst Associate",
      pergunta: "`vendas_por_regiao` tem uma linha por região e mês, com `quantidade_pedidos`, `valor_vendas` e `ticket_medio`. Como calcular o ticket médio de uma região nos três meses?",
      alternativas: [
        { texto: "`AVG(ticket_medio)`",
          porque: "Média de médias dá o mesmo peso a um mês com 10 pedidos e a um com 200." },
        { texto: "`AVG(valor_vendas / quantidade_pedidos)`",
          porque: "É a mesma média de médias, só escrita de outro jeito." },
        { texto: "`SUM(ticket_medio) / COUNT(DISTINCT mes)`",
          porque: "Continua sendo média de médias: cada mês pesa igual, tenha 10 ou 200 pedidos." },
        { texto: "`SUM(valor_vendas) / SUM(quantidade_pedidos)`", certa: true,
          porque: "Pondera cada mês pelo número de pedidos. É a definição do contrato e a medida `ticket_medio_geral` do painel." },
      ],
    },
    {
      plataforma: true,
      prova: "Data Analyst Associate",
      pergunta: "O agente da Marina responde \"não está no escopo do chamado\" quando perguntam sobre devoluções. De onde vem esse comportamento?",
      alternativas: [
        { texto: "Do Genie, que só responde sobre tabelas de vendas.",
          porque: "O Genie responde sobre o que as tabelas e as instruções permitem. Ele não sabe sozinho o que é o chamado." },
        { texto: "Das instruções do espaço, tiradas do contrato.", certa: true,
          porque: "As instruções em texto e as tabelas escolhidas guiam o agente, e o contrato deixa devoluções fora do escopo. Por isso o script tira as instruções do contrato. [Doc oficial](https://docs.databricks.com/aws/en/genie/best-practices)" },
        { texto: "Do filtro de linha, que esconde o que não é do chamado.",
          porque: "O filtro decide quais **regiões** cada pessoa vê, não quais assuntos." },
        { texto: "Do modelo de IA, que recusa assuntos fora de vendas.",
          porque: "O modelo não sabe o que é \"o chamado\". Alguém disse isso a ele." },
      ],
    },
    {
      pergunta: "Antes de publicar o post do LinkedIn sobre o projeto, o que **não** pode aparecer?",
      alternativas: [
        { texto: "O link do seu repositório público.",
          porque: "O link é justamente o que dá credibilidade ao post." },
        { texto: "Os números da ficha de uma loja que não existe.",
          porque: "Podem aparecer, com a frase \"dados fictícios\": deixa claro de onde vêm." },
        { texto: "Dados, nomes ou prints do seu trabalho real.", certa: true,
          porque: "O projeto usa uma loja fictícia de propósito. Dado de trabalho em post público pode expor a empresa e você." },
        { texto: "O nome do dataset público no Hugging Face.",
          porque: "É público e fictício: citar a fonte só ajuda." },
      ],
    },
    {
      pergunta: "Você esqueceu seu perfil em vendas Sudeste (aula 5) e abriu o painel da Marina, publicado **sem** credencial embutida. O que ele mostra?",
      alternativas: [
        { texto: "Todas as regiões: quem publicou o painel foi você, no financeiro.",
          porque: "Isso valeria **com** credencial embutida, que roda com o acesso de quem publicou. Sem ela, vale o acesso de quem abre, agora." },
        { texto: "Só a sua região, 528 pedidos: a consulta usa o seu acesso de agora.", certa: true,
          porque: "Sem credencial embutida, cada consulta roda com o acesso de quem abre, e o filtro de linha olha a tabela de acesso no momento. É o mesmo 528 do erro de propósito: nenhum erro, só um número diferente." },
        { texto: "Os 1.052: o painel guarda o resultado de quando foi publicado.",
          porque: "O painel não congela o resultado da publicação. E o filtro de linha é avaliado a cada consulta." },
        { texto: "Um erro de permissão, porque seu perfil mudou depois da publicação.",
          porque: "Você continua com `SELECT` na tabela. O filtro não bloqueia: ele esconde linhas." },
      ],
    },
  ],
};
