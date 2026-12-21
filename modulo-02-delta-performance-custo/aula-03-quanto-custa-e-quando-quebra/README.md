# Aula 3 · Quanto custa e quando quebra

> Módulo 02 · Por que minha tabela ficou lenta e cara? · Databricks Free Edition (custo R$ 0)

**Nesta aula você responde à fatura com uma consulta, descobre pelas system tables quem lê mais dados e cria o alerta que pega a quebra silenciosa: o job verde que não trouxe nada.**

| | |
|---|---|
| Você vai precisar de | as aulas [1](../aula-01-por-dentro-da-tabela/) e [2](../aula-02-arrumar-e-medir/) feitas, e o [`setup/02_outros_times`](../setup/02_outros_times.py) rodado **pelo menos 1 hora antes** |
| Você sai com | as views `operacao.custo_diario` e `operacao.frescor`, um alerta de frescor disparado e o seu runbook |
| Material | [slides](slides.html) · [anotações passo a passo](anotacoes.md) · [quiz](https://jennifer-maia.github.io/trilha-databricks-aulas/quiz/?aula=m2-03) · [diagramas](diagramas/) · [modelo de runbook](docs/runbook.md) |

## O que você vai aprender

- Como o Databricks cobra: **DBU**, preço de lista e por que o `JOIN` com o preço precisa da **janela de validade**.
- O que são as **system tables** e quais respondem custo, consultas, jobs e manutenção automática.
- Como descobrir **quem lê mais dados** com `system.query.history` e **etiquetas de consulta** (query tags).
- A diferença entre **job que falhou** e **job verde sem dado**, e por que só um alerta de **frescor** pega o segundo.
- Como criar um **alerta SQL** e escrever um **runbook** de uma página.

## Os conceitos, em desenho

### Quem roda mais não é quem gasta mais

![Marketing, financeiro e logística rodam mais consultas em tabelas pequenas; o painel comercial roda menos, mas na tabela de eventos ruim, e é quem mais lê dados](img/aula-03-quem-gasta.svg)

### Dois jeitos de quebrar

![Job vermelho é pego pela notificação de falha; job verde com zero pedidos novos só é pego pelo alerta de frescor](img/aula-03-dois-jeitos-de-quebrar.svg)

## As system tables desta aula

| Tabela | Responde | Atraso típico |
|---|---|---|
| `system.billing.usage` | quanto foi consumido, em quê, quando, por qual job ou warehouse | horas (às vezes mais de um dia) |
| `system.billing.list_prices` | o preço de lista (USD) de cada SKU, com a janela de validade | — |
| `system.query.history` | cada consulta: quem rodou, quanto leu, quanto demorou, com quais etiquetas | até ~1 hora |
| `system.lakeflow.job_run_timeline` | cada execução de job: início, fim, resultado | minutos |
| `system.storage.predictive_optimization_operations_history` | o que a manutenção automática fez e quanto consumiu | horas |

Na Free Edition você não paga nada: o valor em dólar é **quanto custaria** numa conta paga, pelo preço de lista. É o número que o financeiro entende.

## O laboratório

### O que tem nesta pasta

| Arquivo | Para quê |
|---|---|
| [`solucao/aula03_quanto_custa_e_quando_quebra.py`](solucao/aula03_quanto_custa_e_quando_quebra.py) | o notebook da aula, completo |
| [`exercicio/aula03_exercicios.py`](exercicio/aula03_exercicios.py) | 4 exercícios com conferência ✅/❌ |
| [`solucao/aula03_exercicios_gabarito.py`](solucao/aula03_exercicios_gabarito.py) | o gabarito dos exercícios |
| [`teste/aula03_conferir_custo_e_alerta.py`](teste/aula03_conferir_custo_e_alerta.py) | prova que o custo tem resposta e que o alerta disparou |
| [`docs/runbook.md`](docs/runbook.md) | o modelo de runbook para você preencher |
| [`anotacoes.md`](anotacoes.md) | notas passo a passo, com as saídas esperadas |

### Passo a passo

1. **Uma hora antes:** rode `setup/02_outros_times` com o mesmo `catalogo`. Ele cria as tabelas de três outros times, simula uma semana de consultas (cada uma com a etiqueta do time) e cria o diário de cargas `operacao.cargas_pedidos`.
2. Abra `solucao/aula03_quanto_custa_e_quando_quebra` e rode célula por célula.
3. No Passo 8, crie o alerta pela interface (menu **Alertas**) **ou** pela célula de código. Os dois dão no mesmo.
4. Espere o alerta ficar **Disparado** (até 5 minutos) e confira o e-mail.
5. Rode `teste/aula03_conferir_custo_e_alerta`: tudo tem que dar `OK`.
6. **Depois de ver o alerta disparado:** a agenda precisa voltar para **de hora em hora** (a célula de código já faz isso; pela interface, faça você). A cada 5 minutos, o alerta liga o SQL warehouse o tempo todo e gasta a cota diária da Free Edition.

### Agora é com você: os exercícios

| # | Exercício | Tabela |
|---|---|---|
| 1 | Em que a conta gastou nos últimos 30 dias | `system.billing.usage` |
| 2 | Quanto isso custaria em dólar (sem contar preço duas vezes) | `system.billing.list_prices` |
| 3 | Qual time lê mais dados, e qual roda mais consultas | `system.query.history` |
| 4 | Um alerta que não fica cego quando não existe carga nenhuma | `operacao.cargas_pedidos` |

### Erro de propósito

Confiar na cor do job. Na simulação do Passo 7, a carga de “hoje” termina com `resultado = SUCESSO`, mas traz **0 pedidos**. Pelo job, está tudo bem; pelo frescor, faz mais de 24 horas que não chega pedido novo. É exatamente o “número parado o dia inteiro” da Marina.

Um segundo, nos números: o marketing roda **mais** consultas que o painel comercial, mas o comercial **lê centenas de vezes mais dados**. Contar consultas aponta o culpado errado.

## Checkpoint

`teste/aula03_conferir_custo_e_alerta` todo `OK`:

```
custo_diario            OK
preço contado uma vez   OK
frescor                 OK
carga verde e vazia     OK
alerta                  OK
```

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| A consulta por time (Passo 4) volta vazia | o histórico de consultas atrasa até ~1 hora: espere e rode de novo. Confira se o `setup/02_outros_times` rodou no mesmo catálogo |
| O custo de hoje não aparece | normal: `system.billing.usage` atrasa horas. Use os dias anteriores |
| `usd_lista` vazio em alguma linha | produto sem preço de lista (por exemplo, uso gratuito). Não é erro |
| O total em dólar ficou maior que o esperado | o `JOIN` com `list_prices` está sem a janela `price_start_time` / `price_end_time`: o mesmo consumo foi multiplicado por vários preços |
| O alerta continua sem estado | ele roda na agenda (a cada 5 min). Na interface, use **Executar agora** |
| Não chegou e-mail | confira a caixa de spam. Se mesmo assim não chegar, o estado **Disparado** na interface já prova que o alerta funciona |
| `Triggering new runs ... is currently disabled temporarily` ou o warehouse recusa consultas | a conta bateu o limite de uso do dia da Free Edition. Espere até o dia seguinte. Para evitar: não rode as aulas 1, 2 e 3 no mesmo dia e não deixe alerta de 5 em 5 minutos ligado |
| `horas_sem_dado_novo` passou de 48 | você rodou a simulação mais de uma vez (cada vez passa “mais um dia”). Para recomeçar, rode o Passo 3 do `setup/02_outros_times` de novo |

## Sua tarefa

1. Preencha o [`docs/runbook.md`](docs/runbook.md) para o “dado de pedidos atrasado”.
2. Escreva, em três linhas, a resposta para o financeiro: quanto o módulo consumiu, em quê, e qual tabela puxava o consumo de leitura (com o antes × depois da aula 2).

As duas coisas vão para o case do portfólio na aula 4.

## Próxima aula

[Aula 4 · Projeto final: um pipeline de respeito](../aula-04-pipeline-de-respeito/). O diário `operacao.cargas_pedidos` passa a ser escrito pelo job de verdade, e o alerta desta aula continua vigiando.

## Fontes

[System tables](https://docs.databricks.com/aws/en/admin/system-tables/) · [Billing](https://docs.databricks.com/aws/en/admin/system-tables/billing) · [Query history](https://docs.databricks.com/aws/en/admin/system-tables/query-history) · [Query tags](https://docs.databricks.com/aws/en/sql/user/queries/query-tags) · [Jobs system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs) · [Predictive optimization system table](https://docs.databricks.com/aws/en/admin/system-tables/predictive-optimization) · [Alertas SQL](https://docs.databricks.com/aws/en/sql/user/alerts/)
