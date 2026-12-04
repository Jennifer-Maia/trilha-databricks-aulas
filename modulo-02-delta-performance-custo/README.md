# Módulo 02 · Por que minha tabela ficou lenta e cara?

> Dezembro/2026 · 3 aulas + abertura · apoia a certificação **Data Engineer Associate** · **em preparação**

**Promessa:** entender o que acontece por dentro de uma tabela Delta para diagnosticar lentidão com números, corrigir do jeito certo, saber quanto o pipeline custa e descobrir quando ele quebrou antes de a gerente descobrir.

Este módulo é a porta de entrada da trilha de **Engenharia de Dados** de 2027.

## O cenário

Três meses depois do Módulo 01, a loja fictícia cresceu. O produto de dados que você entregou virou rotina, e a tabela de eventos de pedido passou de alguns milhares para milhões de linhas. A gerente comercial manda três mensagens na mesma semana:

> “O painel de vendas está demorando quase um minuto para abrir.”
>
> “A fatura do Databricks subiu. Quem está gastando?”
>
> “Ontem o número não mudou o dia inteiro e ninguém percebeu.”

O laboratório começa com uma versão **propositalmente ruim** do pipeline: carga em pedacinhos, milhares de arquivos pequenos e nenhuma manutenção. Nas três aulas, você mede, entende a causa, corrige e mede de novo. No fim, tem um relatório de **antes × depois** com números de verdade para o portfólio.

Fez o Módulo 01? Ótimo, o cenário continua de onde ele parou. Não fez? Tudo bem: o setup deste módulo cria os dados do zero.

![Visão geral do Módulo 02](img/visao-geral.svg)

Versão editável: [`diagramas/visao-geral.excalidraw`](diagramas/visao-geral.excalidraw) (abra em https://excalidraw.com).

## Aulas

As aulas são publicadas aos poucos, conforme forem gravadas. Cada pasta de aula terá o próprio README com o passo a passo, o exercício, a solução e o quiz.

| # | Aula | O que você faz | Status |
|---|---|---|---|
| 0 | Abertura: o painel ficou lento e caro | Conhece o cenário, o pipeline ruim e o que vai medir | ⚪ em breve |
| 1 | Por dentro da tabela: por que ela ficou lenta | Entende arquivos Parquet e `_delta_log`, lê o Query Profile e acha a causa da lentidão | ⚪ em breve |
| 2 | Arrumar e medir | Aplica `OPTIMIZE`, Liquid Clustering e `VACUUM` e prova a melhora com números | ⚪ em breve |
| 3 | Quanto custa e quando quebra | Consulta custo e execuções nas system tables, cria alertas, escreve um runbook e fecha o relatório antes × depois | ⚪ em breve |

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
- **Por que não particionar por dia?** Particionar divide a tabela em pastas fixas. Com pouco dado por dia, cada pasta fica com arquivos pequenos, e você volta ao problema da aula 1. Além disso, trocar a partição depois exige reescrever tudo. As chaves do Liquid Clustering podem ser trocadas sem esse custo. Você compara as duas abordagens com o mesmo dado.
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

**Cuidado com a medição:** se a mesma consulta roda duas vezes, a segunda pode vir do **cache de resultado** e parecer milagrosamente rápida. Você aprende a desligar esse cache para medir de forma honesta, e a olhar **bytes lidos e arquivos lidos**, que não dependem de sorte, além do tempo.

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
| `system.query.history` | Cada consulta: quem rodou, quanto tempo levou e quanto leu |

- **Dois jeitos diferentes de quebrar:**
  1. **O job falhou.** Ficou vermelho. A notificação de falha do próprio job avisa por e-mail.
  2. **O job deu certo, mas o dado não chegou.** Ficou verde, só que a fonte veio vazia ou atrasada. Essa é a quebra silenciosa da reclamação da gerente, e nenhuma notificação de falha pega. Para isso você cria um **alerta de atraso** (freshness): uma consulta que pergunta “há quanto tempo a tabela não recebe pedido novo?” e avisa se passar do limite.
- **Runbook** é um roteiro de uma página para quem estiver de plantão: sintoma, como confirmar, causa provável, o que fazer e quem avisar. A ideia é que qualquer pessoa do time consiga resolver às 7h da manhã sem precisar de você.

**Exemplo da aula**

- A consulta de custo mostra, por dia, quanto o pipeline consumiu antes e depois das correções da aula 2.
- Você simula a quebra silenciosa: o job roda, termina verde, mas não carrega nada. O alerta de atraso dispara. Você segue o runbook para achar a causa.

**O que você entrega (fechamento do portfólio):** um **relatório de uma página** com:

- o diagnóstico do “antes” (aula 1);
- as correções e o efeito de cada uma (aula 2);
- o custo antes × depois e como o pipeline é monitorado (aula 3);
- o runbook.

É o tipo de documento que mostra numa entrevista que você não só faz o pipeline funcionar, mas sabe operar e melhorar um pipeline com números.

---

## Em cada aula

- **Passo a passo** no README da aula, com diagramas.
- **Exercício** com conferência automática ✅/❌ e **gabarito** separado.
- **Quiz** no [site do quiz](../quiz/), com perguntas no estilo da prova **Data Engineer Associate** (selo 🏅).
- **Tarefa** para o portfólio.

O conteúdo pode mudar até o lançamento. Lab, slides e diagramas de cada aula entram nesta pasta conforme forem publicados.
