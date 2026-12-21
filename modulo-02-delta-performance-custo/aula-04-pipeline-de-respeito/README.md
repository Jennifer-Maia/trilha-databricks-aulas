# Aula 4 · Projeto final: um pipeline de respeito

> Módulo 02 · Por que minha tabela ficou lenta e cara? · Databricks Free Edition (custo R$ 0)

**Nesta aula você junta os dois módulos num único Lakeflow Job, agendado, com retentativa, portão de qualidade e aviso de falha. Depois quebra o pipeline de três jeitos e vê cada proteção funcionar. No fim, publica o case completo no seu GitHub.**

| | |
|---|---|
| Você vai precisar de | a [aula 3](../aula-03-quanto-custa-e-quando-quebra/) feita (o diário `operacao.cargas_pedidos` e o alerta de frescor). Fez o Módulo 01? Ótimo, a gold é a mesma. Não fez? O job cria tudo do zero |
| Você sai com | o job `jornada_pipeline_diario` agendado, uma execução que se recuperou sozinha, uma vermelha reparada, e o case no GitHub |
| Material | [slides](slides.html) · [anotações passo a passo](anotacoes.md) · [quiz](https://jennifer-maia.github.io/trilha-databricks-aulas/quiz/?aula=m2-04) · [diagramas](diagramas/) |

## O que você vai aprender

- A diferença entre **notebook de aula** e **código de pipeline** (faz uma coisa só, para quando dá errado e diz por quê).
- **Parâmetros do job** e **valores de tarefa** (task values): como uma tarefa conta algo para a próxima.
- **Retentativas** e **timeout**: o que elas resolvem e o que não resolvem.
- **Portão de qualidade** com a tarefa **If/else**: a gold só muda se os testes passarem.
- **Agendamento**, **notificação de falha** e **reparo** de execução.
- Por que a publicação precisa ser **idempotente** (rodar duas vezes dá o mesmo resultado).

O básico de jobs (criar tarefa, dependência, rodar) é pré-requisito: Jornada, Módulo 1, aula 5.

## Os conceitos, em desenho

![Ingestão com 3 tentativas, transformação para a gold candidata, testes, portão If/else; se passou, publicar; se não, barrar e avisar](img/aula-04-o-job.svg)

## O que tem nesta pasta

| Arquivo | Para quê |
|---|---|
| [`pipeline/01_ingestao.py`](pipeline/01_ingestao.py) | tarefa 1: API (ou plano B) → landing, com manifesto |
| [`pipeline/02_transformacao.py`](pipeline/02_transformacao.py) | tarefa 2: bronze → silver → **gold candidata** |
| [`pipeline/03_testes.py`](pipeline/03_testes.py) | tarefa 3: os testes do contrato + T10; devolve `testes_ok` |
| [`pipeline/04_publicar.py`](pipeline/04_publicar.py) | tarefa 5 (se passou): `INSERT OVERWRITE` na gold + diário de cargas |
| [`pipeline/05_barrar.py`](pipeline/05_barrar.py) | tarefa 6 (se não passou): anota `FALHA` e falha de propósito |
| [`job/jornada_pipeline_diario.json`](job/jornada_pipeline_diario.json) | o job inteiro, escrito (o mesmo que a interface mostra em **Ver como código**) |
| [`job/criar_job.py`](job/criar_job.py) | cria ou atualiza o job a partir do JSON |
| [`solucao/aula04_pipeline_de_respeito.py`](solucao/aula04_pipeline_de_respeito.py) | o notebook da aula: roda o job e as três provocações |
| [`exercicio/aula04_exercicios.py`](exercicio/aula04_exercicios.py) | 4 exercícios com conferência ✅/❌ |
| [`solucao/aula04_exercicios_gabarito.py`](solucao/aula04_exercicios_gabarito.py) | o gabarito |
| [`teste/aula04_conferir_pipeline.py`](teste/aula04_conferir_pipeline.py) | prova que o pipeline aguenta o dia ruim |
| [`docs/modelo_case.md`](docs/modelo_case.md) | o roteiro do README do case de portfólio |

## Passo a passo

### Passo 1 · Montar o job pela interface

**Jobs e pipelines** → **Criar** → **Job**. Nome: `jornada_pipeline_diario`.

| Tarefa | Tipo | Caminho / configuração | Depende de |
|---|---|---|---|
| `ingestao` | Notebook | `pipeline/01_ingestao` · **Retentativas: 2**, intervalo 30 s · timeout 30 min | — |
| `transformacao` | Notebook | `pipeline/02_transformacao` · timeout 20 min | `ingestao` |
| `testes` | Notebook | `pipeline/03_testes` · parâmetro `execucao` = `{{job.run_id}}` | `transformacao` |
| `portao` | **If/else** | `{{tasks.testes.values.testes_ok}}` **==** `true` | `testes` |
| `publicar` | Notebook | `pipeline/04_publicar` · parâmetro `linhas` = `{{tasks.ingestao.values.linhas}}` | `portao` (**true**) |
| `barrar` | Notebook | `pipeline/05_barrar` · parâmetros `linhas` (igual) e `falhas` = `{{tasks.testes.values.testes_que_falharam}}` | `portao` (**false**) |

> **Na tarefa `barrar`, desligue a nova tentativa automática.** No serverless, a *auto-otimização* vem ligada e tenta de novo, sozinha, uma tarefa que falhou, mesmo sem retentativa configurada ([doc](https://docs.databricks.com/aws/en/jobs/run-serverless-jobs#retry)). Como `barrar` falha de propósito, ela roda de novo à toa e anota `FALHA` duas vezes no diário (aconteceu nos nossos testes). Em **Retentativas → Adicionar**, desmarque **Enable serverless auto-optimization (may include additional retries)**. No JSON: `"disable_auto_optimization": true`.

No painel do job (à direita):

- **Parâmetros do job:** `catalogo` = o seu catálogo, `fonte` = `api`, `simular` = `nenhum`.
- **Agenda:** todo dia às 6h (America/Sao_Paulo).
- **Notificações:** e-mail **em caso de falha**.
- Computação: **Serverless** (o padrão na Free Edition).

Perdeu-se? Rode `job/criar_job` com o mesmo `catalogo`: ele cria (ou corrige) o job igualzinho.

### Passo 2 · Rodar e provocar

Abra `solucao/aula04_pipeline_de_respeito` e rode célula por célula. Cada execução do job leva alguns minutos.

| Provocação (`simular`) | O que acontece | Quem pega | Cor do job |
|---|---|---|---|
| `nenhum` | o dia bom | — | 🟢 |
| `falha_api` | a API recusa a primeira chamada | **retentativa** da ingestão | 🟢 (ingestão na tentativa 2) |
| `valor_invalido` | um pedido com valor negativo | **portão**: a gold não muda; `barrar` falha e manda e-mail | 🔴 → reparada 🟢 |
| `fonte_vazia` | a carga roda, mas sem dado | o **alerta de frescor** da aula 3 (no dia seguinte) | 🟢 (0 linhas no diário) |

### Passo 3 · Conferir

Rode `teste/aula04_conferir_pipeline`: tudo `OK`.

### Passo 4 · Publicar o case

Na raiz do repositório, com o Claude Code: `/aula-m02-04-case`. Ele junta os números dos dois módulos (performance, custo, testes, job) num README de case, seguindo [`docs/modelo_case.md`](docs/modelo_case.md). Você revisa, põe os prints e sobe no seu GitHub.

### Depois do módulo

**Pause a agenda do job** (botão **Pausar** na página do job) e do alerta da aula 3. Rodando todo dia, eles consomem a cota diária da Free Edition.

## Agora é com você: os exercícios

| # | Exercício | Proteção |
|---|---|---|
| 1 | O teste que faltava: valor de venda maior que zero (e o `NULL`) | portão de qualidade |
| 2 | Publicar duas vezes dá o mesmo resultado | idempotência |
| 3 | O histórico de execuções do job numa tabela | operação |
| 4 | Por que a última execução vermelha falhou | runbook |

## Erro de propósito

Um portão que só **pula** a publicação. O job termina verde, a gold fica velha e ninguém é avisado: a quebra silenciosa da aula 3, criada pela própria proteção. Por isso o lado `false` do portão tem a tarefa `barrar`, que falha de propósito e dispara o e-mail.

## Checkpoint

```
desenho              OK
retentativa          OK
agenda e aviso       OK
recuperou sozinho    OK
portão segurou       OK
carga vazia anotada  OK
gold certa           OK
```

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| `ingestao` falha com `HTTP 429` nas três tentativas | a API limitou as chamadas. Espere alguns minutos e rode de novo, ou use o parâmetro `fonte = plano_b` |
| `ingestao` falha com erro de rede / `ConnectionError` | a lista de sites liberados da Free Edition mudou. Use `fonte = plano_b` |
| `plano_b`: arquivo não encontrado | o repositório precisa estar inteiro no workspace (pasta Git): o plano B lê `modulo-01-analytics-engineering/setup/plano_b` |
| O portão sempre vai para `false` | abra a execução da tarefa `testes`: o valor `testes_ok` aparece na saída. Confira em `qualidade.resultados_testes` qual teste falhou |
| `publicar` falha com erro de filtro de linha ou máscara | rode de novo o notebook da aula 5 do Módulo 01 para reaplicar o filtro e as máscaras na gold |
| `Triggering new runs ... is currently disabled temporarily` | a conta bateu o limite de uso do dia da Free Edition. Espere até o dia seguinte |
| O reparo não aceita trocar o parâmetro | rode o job de novo com `simular = nenhum` (perde só a vantagem de não refazer a ingestão) |

## Sua tarefa

1. Publique o case no seu GitHub (Passo 4).
2. Escreva no README do case, em três linhas, o que o pipeline faz sozinho e quando ele chama alguém.

## Desafios extras

1. Acrescente uma tarefa `manutencao` (`OPTIMIZE` + `VACUUM` nas golds) que rode só aos domingos. Dica: uma segunda tarefa **If/else** comparando `{{job.start_time.iso_weekday}}` com `7`. No README, justifique quando isso é melhor que a Predictive Optimization.
2. Troque a agenda por um gatilho de **atualização de tabela** (table update) e explique a diferença.
3. Acrescente uma regra de **saúde** (health rule) que avise quando o job passar de 20 minutos.

## Fontes

[Lakeflow Jobs](https://docs.databricks.com/aws/en/jobs/) · [Configurar tarefas (retentativas, timeout)](https://docs.databricks.com/aws/en/jobs/configure-task) · [Parâmetros](https://docs.databricks.com/aws/en/jobs/parameters) · [Task values](https://docs.databricks.com/aws/en/jobs/task-values) · [If/else](https://docs.databricks.com/aws/en/jobs/if-else) · [Run if](https://docs.databricks.com/aws/en/jobs/run-if) · [Agendamento](https://docs.databricks.com/aws/en/jobs/scheduled) · [Notificações](https://docs.databricks.com/aws/en/jobs/notifications) · [Reparar execução](https://docs.databricks.com/aws/en/jobs/repair-job-failures) · [INSERT OVERWRITE](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-dml-insert-into)
