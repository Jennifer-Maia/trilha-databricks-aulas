# Aula 3 · Anotações

> Minhas notas sobre o notebook da aula, passo a passo. Use junto com o notebook aberto: cada seção aqui tem o mesmo nome do passo lá.

## Em uma frase

A fatura se responde com **`system.billing.usage` × preço de lista**; o culpado se acha por **bytes lidos**, não por número de consultas; e o job verde sem dado só é pego por um **alerta de frescor**.

```
system.billing.usage ── × list_prices (janela de validade) ──► operacao.custo_diario
system.query.history ── por query_tags['time'], soma read_bytes ──► quem lê mais
operacao.cargas_pedidos ── horas desde a última carga com dado ──► operacao.frescor ──► alerta (> 24 h)
```

---

## Antes da aula · `setup/02_outros_times`

Rode **1 hora antes**. Ele faz três coisas:

| O que | Onde |
|---|---|
| tabelas pequenas de marketing, financeiro e logística | `outros_times.campanhas`, `notas_fiscais`, `entregas` |
| uma “semana de uso”: 12 + 10 + 10 consultas dos outros times e 8 do painel comercial (4 na tabela ruim, 4 na corrigida) | `system.query.history`, com `query_tags['time']` |
| o diário de cargas, com 7 cargas diárias, todas com dado, a última há 1 hora | `operacao.cargas_pedidos` |

A etiqueta sai de uma linha só, que vale para todas as consultas seguintes da sessão:

```sql
SET QUERY_TAGS['time'] = 'marketing', QUERY_TAGS['tabela'] = 'campanhas', QUERY_TAGS['origem'] = 'm02_uso_dos_times'
```

Duas pegadinhas do histórico, e por que a aula filtra `statement_type = 'SELECT'` e separa a tabela pela etiqueta:

- O próprio `SET QUERY_TAGS` vira uma linha no histórico (tipo `OTHER`, 0 bytes) e sai com a etiqueta **anterior**. Sem o filtro, ele entra na contagem do time.
- Em consulta que saiu de Python (`spark.sql(...)`), o `statement_text` guarda a **linha de Python**, não o SQL. Procurar o nome da tabela com `LIKE` no texto não funciona; a etiqueta `tabela` resolve.

## Passo 1 · Em que a conta gastou

Produtos que aparecem depois das aulas 1 e 2 (os nomes são estes; as quantidades variam):

```
produto                   unidade  quantidade
DEFAULT_STORAGE           DSU      ...
JOBS / INTERACTIVE        DBU      ...
SQL                       DBU      ...
PREDICTIVE_OPTIMIZATION   DBU      ...
```

- **DBU** é a unidade de computação; **DSU**, a de armazenamento.
- `DEFAULT_STORAGE` sobe nos dias em que você criou a tabela ruim, a otimizada e a com clustering (e os arquivos velhos só saem com `VACUUM`).

## Passo 2 · `operacao.custo_diario`

O ponto principal é o `JOIN` com o preço:

```sql
LEFT JOIN system.billing.list_prices p
  ON  u.sku_name   = p.sku_name
  AND u.cloud      = p.cloud
  AND u.usage_unit = p.usage_unit
  AND u.usage_end_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
```

Um SKU pode ter várias linhas de preço (uma por período). Sem as duas últimas condições, cada consumo é multiplicado por **todos** os preços que o SKU já teve, e o total sai inflado. `price_end_time IS NULL` é o preço que vale hoje.

Preço de lista em **USD**, sem desconto. Na Free Edition é “quanto custaria”.

## Passo 3 · Custo por job

`usage_metadata.job_name` e `job_run_id` dizem de qual job veio cada consumo. Na aula 4, o seu pipeline aparece aqui.

## Passo 4 · Quem lê mais dados?

Saída esperada (a ordem é o que importa; os números variam):

```
time        consultas  gb_lidos  arquivos_lidos
comercial   8          ~9        ~16.000     ← 4 × (4.000 arquivos, 2,2 GB) na ruim + 4 × (~5, ~75 MB) na Liquid
logistica   10         < 0,1     poucos
financeiro  10         < 0,1     poucos
marketing   12         < 0,1     poucos
```

(Estimativa a partir das medições da aula 2; conferir com a saída real no ensaio.)

E as 8 do comercial, separadas pela tabela:

```
tabela                            consultas  mb_lidos_por_consulta  arquivos  pulados
antes: eventos_pedido_ruim        4          ~2.200                 4.000     0
depois: eventos_pedido (Liquid)   4          ~75                    ~5        ~59
```

Leitura: o time comercial não é o vilão; a **tabela ruim** é. A mesma pergunta, na tabela da aula 2, lê uma fração.

Na sua empresa não vai ter etiqueta pronta. Comece pela última consulta do passo: as 10 que mais leram bytes na semana.

### Predictive Optimization

`system.storage.predictive_optimization_operations_history`: operação (`COMPACTION`, `VACUUM`, `ANALYZE`...), tabela e quanto consumiu. No schema `performance` ela está desligada; em outras tabelas do catálogo pode ter rodado.

## Passo 5 · Dois jeitos de quebrar

`system.lakeflow.job_run_timeline` tem `result_state` (`SUCCEEDED`, `FAILED`...). Ela diz se o **código** rodou, não se o **dado** chegou.

## Passo 6 · `operacao.frescor`

```
ultima_carga             ultima_carga_com_dado    horas_sem_dado_novo
<1 hora atrás>           <1 hora atrás>           1.0
```

“Última carga” e “última carga **com dado**” são perguntas diferentes. A segunda é a que importa para o painel.

## Passo 7 · O dia em que o job ficou verde

`simular_dia_sem_dado()` empurra o diário 24 horas para trás e registra uma carga `SUCESSO` com 0 linhas:

```
carregado_em   linhas_novas  resultado  origem
<agora>        0             SUCESSO    simulacao
<ontem>        2xx           SUCESSO    setup
```

```
horas_sem_dado_novo
25.0
```

Cada vez que você roda a função, “passa mais um dia” (49, 73...). Para recomeçar, rode o Passo 3 do setup de novo.

## Passo 8 · O alerta de frescor

| Campo | Valor |
|---|---|
| Consulta | `SELECT horas_sem_dado_novo FROM <catalogo>.operacao.frescor` |
| Condição | `horas_sem_dado_novo` > `24` |
| Agenda | a cada 5 min na aula; **de hora em hora** depois |
| Notificação | o seu e-mail; avisar também quando voltar ao normal |

Estados: **OK** (abaixo do limite), **Disparado** (`TRIGGERED`, acima), **Erro** (a consulta falhou). Testado na Free Edition em 08/12/2026: o alerta ficou `TRIGGERED` na primeira avaliação da agenda.

A célula de código cria o mesmo alerta pela API (`POST /api/2.0/alerts`). Se o alerta com o mesmo nome já existir, ela atualiza em vez de criar outro.

## Passo 9 · O runbook

Modelo em `docs/runbook.md`: sintoma → como confirmar → causa provável → o que fazer → quem avisar. As consultas de confirmação são as desta aula. O teste do runbook: alguém que não fez a aula consegue seguir às 7h da manhã?

## Checkpoint

```
custo_diario            OK
preço contado uma vez   OK
frescor                 OK
carga verde e vazia     OK
alerta                  OK
```
