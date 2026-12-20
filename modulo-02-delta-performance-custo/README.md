# Módulo 02 · Por que minha tabela ficou lenta e cara?

> Dezembro/2026 · 4 aulas + abertura · apoia a certificação **Data Engineer Associate** · **em preparação**

**Promessa:** entender o que acontece por dentro de uma tabela Delta para diagnosticar lentidão com números, corrigir do jeito certo, saber quanto o pipeline custa e descobrir quando ele quebrou antes de a gerente descobrir. No fim, você monta um pipeline completo, que roda sozinho todo dia, e publica o case no seu portfólio.

Este módulo é a porta de entrada da trilha de **Engenharia de Dados** de 2027.

## O cenário

Três meses depois do Módulo 01, a loja fictícia cresceu. O produto de dados que você entregou virou rotina, e a tabela de eventos de pedido passou de alguns milhares para milhões de linhas. A gerente comercial manda três mensagens na mesma semana:

> “O painel de vendas está lento, e cada dia parece pior.”
>
> “A fatura do Databricks subiu. Quem está gastando?”
>
> “Ontem o número não mudou o dia inteiro e ninguém percebeu.”

O laboratório começa com uma versão **propositalmente ruim** do pipeline: carga em pedacinhos, milhares de arquivos pequenos e nenhuma manutenção. Nas três aulas, você mede, entende a causa, corrige e mede de novo. Na última aula, junta tudo num pipeline de ponta a ponta, agendado e monitorado, e publica o case completo no GitHub.

Fez o Módulo 01? Ótimo, o cenário continua de onde ele parou. Não fez? Tudo bem: o setup deste módulo cria os dados do zero.

![Visão geral do Módulo 02](img/visao-geral.svg)

Versão editável: [`diagramas/visao-geral.excalidraw`](diagramas/visao-geral.excalidraw) (abra em https://excalidraw.com).

## Aulas

As aulas são publicadas aos poucos, conforme forem gravadas. Cada pasta de aula terá o próprio README com o passo a passo, o exercício, a solução e o quiz.

| # | Aula | O que você faz | Status |
|---|---|---|---|
| 0 | [Abertura: o painel ficou lento e caro](aula-00-abertura/) | Conhece o cenário, o pipeline ruim e o que vai medir | ✅ disponível |
| 1 | [Por dentro da tabela: por que ela ficou lenta](aula-01-por-dentro-da-tabela/) | Entende arquivos Parquet e `_delta_log`, lê o Query Profile e acha a causa da lentidão | ✅ disponível |
| 2 | [Arrumar e medir](aula-02-arrumar-e-medir/) | Aplica `OPTIMIZE`, Liquid Clustering e `VACUUM` e prova a melhora com números | ✅ disponível |
| 3 | [Quanto custa e quando quebra](aula-03-quanto-custa-e-quando-quebra/) | Consulta custo e consultas nas system tables, cria um alerta de atraso e escreve um runbook | ✅ disponível |
| 4 | Projeto final: um pipeline de respeito | Monta o pipeline inteiro num job agendado, com dependências, retentativas, portão de qualidade e alertas, e publica o case no portfólio | ⚪ em breve |

---

### Abertura · O painel ficou lento e caro

Uma conversa curta para montar o problema antes de qualquer código.

- As três reclamações da gerente viram três perguntas técnicas: **por que está lento?**, **quanto custa e quem gasta?** e **como eu fico sabendo quando algo para?**
- Você roda o setup que gera a loja “três meses depois” e o pipeline ruim.
- Você escolhe a **consulta de referência**: a mesma pergunta de negócio (por exemplo, “vendas por região na última semana”) que vai ser medida no começo e no fim do módulo. Medir sempre a mesma consulta é o que torna a comparação justa.

---

### Aula 1 · Por dentro da tabela: por que ela ficou lenta

**Pergunta da aula:** o que existe de fato quando eu digo “tabela Delta”, e por que o mesmo dado pode ficar rápido ou lento?

**Conceitos**

- **Uma tabela Delta é uma pasta com duas coisas:** os dados, em arquivos **Parquet**, e um diário de bordo, o **`_delta_log`**. Cada escrita (`INSERT`, `UPDATE`, `MERGE`, `OPTIMIZE`...) vira um novo registro nesse diário, numerado: versão 0, 1, 2...
- **Os arquivos de dados nunca são editados.** Um `UPDATE` não muda uma linha dentro do arquivo: ele escreve arquivos novos e anota no log quais arquivos antigos deixaram de valer. É isso que permite a volta no tempo que você usou no Módulo 01, e também explica por que a pasta só cresce se ninguém limpar.
- **Como o Databricks lê uma tabela:** primeiro o log (“quais arquivos valem agora?”), depois só os arquivos necessários. Para cada arquivo, o log guarda **estatísticas**, como o menor e o maior valor de cada coluna. Com elas, a consulta pode **pular arquivos** que com certeza não têm o que você procura. Isso se chama **data skipping**.
- **O problema dos arquivos pequenos:** carregar dados aos pedacinhos (a cada poucos minutos, poucas linhas por vez) gera milhares de arquivos de poucos KB. Abrir cada arquivo tem um custo fixo. Com milhares deles, a consulta gasta mais tempo **abrindo** arquivos do que **lendo** dados.
- **O Databricks já tenta se proteger:** depois de várias cargas pequenas, ele junta os arquivos sozinho (compactação automática). No laboratório, você desliga essa proteção de propósito para ver o problema acontecer, e entende o que ela faz por você no dia a dia.
- **O problema do dado espalhado:** se os pedidos de todos os dias estão misturados em todos os arquivos, cada arquivo tem um intervalo de datas enorme (do primeiro ao último dia). As estatísticas não ajudam a pular nada, e um filtro de “última semana” acaba lendo a tabela inteira.

**Exemplo da aula**

A consulta “vendas por região na última semana” lê 100% dos arquivos da tabela, mesmo precisando só de uma pequena parte dos dados. Você descobre isso em três lugares:

| Onde olhar | O que mostra |
|---|---|
| `DESCRIBE DETAIL` | Quantos arquivos a tabela tem e o tamanho total. Dá para calcular o tamanho médio por arquivo |
| `DESCRIBE HISTORY` | Quantas escritas aconteceram e de que tipo, o que mostra *como* os arquivos pequenos nasceram |
| **Query Profile** | Tempo total, linhas e bytes lidos, e quantos arquivos foram lidos × pulados na consulta |

**O que você entrega:** o **diagnóstico do “antes”**, uma tabela com os números da consulta de referência (tempo, arquivos lidos, bytes lidos) e uma frase explicando a causa.

---

### Aula 2 · Arrumar e medir

**Pergunta da aula:** qual correção ataca qual causa, e como eu provo que melhorou?

**Conceitos**

- **`OPTIMIZE`** junta arquivos pequenos em arquivos maiores. Ele ataca o problema dos arquivos pequenos. Repare: `OPTIMIZE` também é uma escrita. Ele cria uma versão nova, e os arquivos pequenos antigos continuam na pasta, só que marcados no log como “não valem mais”.
- **Liquid Clustering** (`CLUSTER BY`) organiza os dados pelas colunas que você mais usa em filtros, como a data do pedido. Dados parecidos ficam juntos nos mesmos arquivos, as estatísticas ficam “apertadas” e o data skipping passa a funcionar. Ele ataca o problema do dado espalhado.
- **Por que não particionar por dia?** Particionar divide a tabela em pastas fixas. Com pouco dado por dia, cada pasta fica com arquivos pequenos, e você volta ao problema da aula 1. Além disso, trocar a partição depois exige reescrever tudo. As chaves do Liquid Clustering podem ser trocadas sem esse custo.
- **Como escolher as chaves de clustering:** olhe os filtros das consultas que mais rodam. Pouca coluna, e só as que aparecem no `WHERE`.
- **`VACUUM`** apaga de verdade os arquivos que o log já marcou como “não valem mais” e que passaram do tempo de retenção. Libera espaço e reduz custo de armazenamento. O preço: as versões que dependiam desses arquivos **não podem mais ser recuperadas** pela volta no tempo. Retenção é uma decisão de negócio, não só técnica.
- **Manutenção automática:** em tabelas gerenciadas pelo Unity Catalog, o Databricks pode rodar essas manutenções sozinho (**Predictive Optimization**). Você vê como conferir se ela está ligada e quando ainda vale rodar na mão.

**Exemplo da aula**

Você aplica uma correção por vez e mede a consulta de referência depois de cada uma. Assim fica claro o efeito de cada correção:

| Etapa | Tempo | Arquivos lidos | Bytes lidos |
|---|---|---|---|
| Antes (pipeline ruim) | medido na aula 1 | | |
| Depois do `OPTIMIZE` | | | |
| Depois do Liquid Clustering | | | |

**Cuidado com a medição:** se a mesma consulta roda duas vezes, a segunda pode vir do **cache de resultado** e parecer milagrosamente rápida. Você aprende a desligar esse cache para medir de forma honesta, e a olhar **bytes lidos e arquivos lidos** além do tempo. O tempo varia de uma execução para outra (o Databricks também guarda dados recentes em cache de disco); bytes e arquivos lidos, não.

**O que você entrega:** a tabela de antes × depois preenchida e o pipeline corrigido.

---

### Aula 3 · Quanto custa e quando quebra

**Pergunta da aula:** quanto este pipeline custa, quem gasta, e como eu fico sabendo de um problema antes da gerente?

**Conceitos**

- **Como o Databricks cobra:** o consumo é medido em **DBUs** (Databricks Units). O valor em dinheiro é aproximadamente DBUs × preço do tipo de recurso usado (warehouse SQL, job, notebook serverless...).
- **System tables** são tabelas que o próprio Databricks preenche com o que aconteceu na conta. Você consulta como qualquer tabela:

| Tabela | Responde |
|---|---|
| `system.billing.usage` | Quanto foi consumido, em quê, quando e por qual job ou warehouse |
| `system.billing.list_prices` | O preço de cada tipo de recurso, para converter DBU em dinheiro |
| `system.lakeflow.job_run_timeline` | Cada execução de job: quando começou, quanto durou e se deu certo |
| `system.storage.predictive_optimization_operations_history` | O que a manutenção automática fez nas suas tabelas, e quanto custou |
| `system.query.history` | Cada consulta: quem rodou, quanto tempo levou e quanto leu |

- **Dois jeitos diferentes de quebrar:**
  1. **O job falhou.** Ficou vermelho. A notificação de falha do próprio job avisa por e-mail (você configura isso na aula 4).
  2. **O job deu certo, mas o dado não chegou.** Ficou verde, só que a fonte veio vazia ou atrasada. Essa é a quebra silenciosa da reclamação da gerente, e nenhuma notificação de falha pega. Para isso você cria um **alerta de atraso** (freshness): uma consulta que pergunta “há quanto tempo a tabela não recebe pedido novo?” e avisa se passar do limite.
- **Runbook** é um roteiro de uma página para quem estiver de plantão: sintoma, como confirmar, causa provável, o que fazer e quem avisar. A ideia é que qualquer pessoa do time consiga resolver às 7h da manhã sem precisar de você.

**Exemplo da aula**

- A consulta de custo mostra, por dia, quanto o pipeline consumiu antes e depois das correções da aula 2, e quanto a manutenção automática gastou.
- O histórico de consultas mostra quais consultas mais leem dados, ou seja, onde a próxima otimização vale mais.
- Você simula a quebra silenciosa: a carga roda, termina verde, mas não traz nada. O alerta de atraso dispara. Você segue o runbook para achar a causa.

**O que você entrega:** a consulta de custo, o alerta de atraso funcionando e o runbook de uma página.

---

### Aula 4 · Projeto final: um pipeline de respeito

**Pergunta da aula:** como transformar notebooks soltos num pipeline que roda sozinho todo dia, se recupera de falhas pequenas e avisa quando precisa de gente?

Até aqui cada etapa rodou na mão, uma de cada vez. Nesta aula você junta tudo o que construiu nos dois módulos num único **Lakeflow Job**, o orquestrador do Databricks, e sai com algo que pode mostrar com orgulho: “eu sei montar um pipeline de dados de ponta a ponta”.

**Conceitos**

- **Job e tarefas:** um job é uma sequência de tarefas (cada uma, um notebook ou uma consulta) com **dependências**: a silver só começa quando a bronze termina. O desenho dessas dependências é o **DAG**, o mapa do pipeline.
- **Parâmetros:** catálogo e data da carga entram como parâmetros do job, não fixos no código. O mesmo job serve para ensaio e para produção.
- **Retentativas:** a API às vezes demora ou recusa uma chamada. Em vez de acordar alguém, a tarefa de ingestão tenta de novo sozinha, com espera entre as tentativas.
- **Portão de qualidade:** os testes do Módulo 01 viram uma tarefa do job. Se algum teste falhar, o job **para antes de atualizar a gold**. O painel continua mostrando o último dado bom, em vez de um número errado.
- **Agendamento:** o job roda todo dia num horário fixo, sem ninguém apertar o botão.
- **Quando algo dá errado:** notificação de falha por e-mail, o alerta de atraso da aula 3 e o **reparo da execução**, que roda de novo só a tarefa que falhou, sem refazer o que já deu certo.
- **Manutenção no lugar certo:** onde entram `OPTIMIZE` e `VACUUM` no pipeline, ou por que deixar a manutenção automática cuidar disso.

**Exemplo da aula**

O pipeline completo, com um job:

```
ingestão da API → bronze → silver → gold → testes ─┬─ passou → atualiza o painel
                                                   └─ falhou → para e avisa
```

Durante a aula, você quebra o pipeline de três jeitos diferentes e vê cada proteção funcionar:

| O que você provoca | Quem pega |
|---|---|
| A API recusa a primeira chamada | A retentativa da tarefa de ingestão |
| Entra um pedido com valor inválido | O portão de qualidade: a gold não é atualizada |
| A carga roda, mas não traz dado novo | O alerta de atraso da aula 3 |

**O que você entrega (fechamento do portfólio):** um **case completo publicado no GitHub**, contando o produto de dados do começo ao fim:

| Capítulo do case | De onde vem |
|---|---|
| O problema e o contrato de dados | Módulo 01 |
| Ingestão, transformação e testes | Módulo 01 |
| Governança: quem vê o quê | Módulo 01 |
| Consumo: painel e agente | Módulo 01 |
| Performance: antes × depois com números | Aulas 1 e 2 |
| Custo, monitoramento e runbook | Aula 3 |
| O pipeline agendado, com o desenho do job | Aula 4 |

O case é montado com a ajuda do Claude Code, do mesmo jeito que o portfólio do Módulo 01. É o tipo de projeto que mostra numa entrevista que você não só faz o pipeline funcionar: sabe proteger, medir, otimizar e operar.

---

## Em cada aula

- **Passo a passo** no README da aula, com diagramas.
- **Exercício** com conferência automática ✅/❌ e **gabarito** separado.
- **Quiz** no [site do quiz](../quiz/), com perguntas no estilo da prova **Data Engineer Associate** (selo 🏅).
- **Tarefa** para o portfólio.

O conteúdo pode mudar até o lançamento. Lab, slides e diagramas de cada aula entram nesta pasta conforme forem publicados.
