# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 3 · Quanto custa e quando quebra
# MAGIC
# MAGIC **O que esta etapa faz:** responde duas das três reclamações da Marina com consultas, não com opinião:
# MAGIC
# MAGIC | Reclamação | Onde está a resposta | Passos |
# MAGIC |---|---|---|
# MAGIC | “A fatura subiu. Quem está gastando?” | `system.billing.usage`, `system.billing.list_prices`, `system.query.history` | 1 a 4 |
# MAGIC | “O número não mudou o dia inteiro e ninguém percebeu” | `operacao.cargas_pedidos` + alerta de frescor | 5 a 8 |
# MAGIC
# MAGIC **Por quê:** “acho que é o painel” não convence o financeiro. Uma consulta que mostra quanto, em quê e de quem, convence.
# MAGIC E um job que fica verde sem trazer dado é o pior tipo de quebra: ninguém é avisado.
# MAGIC
# MAGIC **Antes:** rode o setup, as aulas 1 e 2 e o `setup/02_outros_times` (pelo menos 1 hora antes desta aula).
# MAGIC
# MAGIC **Atrasos das system tables:** as tabelas de custo podem levar algumas horas (às vezes mais de um dia) para mostrar o
# MAGIC consumo; o histórico de consultas, até ~1 hora. Se algum número de hoje não aparecer, não é erro seu.
# MAGIC Doc: [system tables](https://docs.databricks.com/aws/en/admin/system-tables/).

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")
print(f"Catálogo: {CAT}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · Em que a conta gastou
# MAGIC
# MAGIC `system.billing.usage` tem uma linha por pedaço de consumo: quando, quanto, de qual tipo (`sku_name`) e de qual
# MAGIC produto (`billing_origin_product`). A unidade de computação é a **DBU** (Databricks Unit); a de armazenamento, **DSU**.
# MAGIC
# MAGIC | Produto | O que é |
# MAGIC |---|---|
# MAGIC | `SQL` | SQL warehouse: editor SQL, painéis, consultas pela API |
# MAGIC | `JOBS` | jobs e notebooks rodando como job |
# MAGIC | `INTERACTIVE` | notebook serverless aberto por você |
# MAGIC | `PREDICTIVE_OPTIMIZATION` | a manutenção automática da aula 2 |
# MAGIC | `DEFAULT_STORAGE` | o espaço que as tabelas ocupam |
# MAGIC
# MAGIC Doc: [billing system tables](https://docs.databricks.com/aws/en/admin/system-tables/billing).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT billing_origin_product AS produto,
# MAGIC        usage_unit             AS unidade,
# MAGIC        ROUND(SUM(usage_quantity), 2) AS quantidade
# MAGIC FROM system.billing.usage
# MAGIC WHERE usage_date >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL
# MAGIC ORDER BY quantidade DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · De DBU para dólar: a view `operacao.custo_diario`
# MAGIC
# MAGIC Custo ≈ quantidade × preço de lista do SKU. O preço muda com o tempo, então o `JOIN` com `system.billing.list_prices`
# MAGIC precisa usar **a janela de validade do preço** (`price_start_time` até `price_end_time`), senão o mesmo consumo conta
# MAGIC duas vezes.
# MAGIC
# MAGIC - O preço vem em **dólar** e é o preço **de lista** (sem desconto). Não convertemos para real.
# MAGIC - Na Free Edition você não paga nada: este valor é **quanto custaria** numa conta paga. É assim que se fala com o financeiro.
# MAGIC - Alguns produtos gratuitos não têm preço na tabela e aparecem com dólar vazio.

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE VIEW operacao.custo_diario
# MAGIC COMMENT 'Módulo 02: consumo e custo aproximado (preço de lista, USD) por dia e por produto'
# MAGIC AS
# MAGIC SELECT u.usage_date                                        AS dia,
# MAGIC        u.billing_origin_product                            AS produto,
# MAGIC        u.usage_unit                                        AS unidade,
# MAGIC        ROUND(SUM(u.usage_quantity), 3)                     AS quantidade,
# MAGIC        ROUND(SUM(u.usage_quantity * p.pricing.default), 4) AS usd_lista
# MAGIC FROM system.billing.usage u
# MAGIC LEFT JOIN system.billing.list_prices p
# MAGIC   ON  u.sku_name   = p.sku_name
# MAGIC   AND u.cloud      = p.cloud
# MAGIC   AND u.usage_unit = p.usage_unit
# MAGIC   AND u.usage_end_time >= p.price_start_time
# MAGIC   AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
# MAGIC WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT dia, produto, quantidade, usd_lista
# MAGIC FROM operacao.custo_diario
# MAGIC WHERE quantidade > 0
# MAGIC ORDER BY dia DESC, usd_lista DESC NULLS LAST

# COMMAND ----------

# MAGIC %md
# MAGIC **Repare:** nos dias em que você rodou as aulas 1 e 2 aparecem `JOBS`/`INTERACTIVE` (notebooks), `SQL` (as medições
# MAGIC no warehouse) e um salto em `DEFAULT_STORAGE` (a tabela ruim, a otimizada e a com clustering ocupam espaço,
# MAGIC e os arquivos velhos só saem com `VACUUM`).

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · Custo por job
# MAGIC
# MAGIC Quando o consumo vem de um job, `usage_metadata` diz qual. É assim que se responde “quanto custa o pipeline diário?”
# MAGIC (na aula 4 o seu pipeline vira um job e aparece aqui).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT usage_metadata.job_name           AS job,
# MAGIC        COUNT(DISTINCT usage_metadata.job_run_id) AS execucoes,
# MAGIC        ROUND(SUM(usage_quantity), 3)     AS dbus
# MAGIC FROM system.billing.usage
# MAGIC WHERE usage_metadata.job_id IS NOT NULL
# MAGIC   AND usage_date >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL
# MAGIC ORDER BY dbus DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 4 · Quem lê mais dados?
# MAGIC
# MAGIC A conta não mostra custo **por tabela**. Mas `system.query.history` mostra cada consulta: quem rodou, quanto tempo
# MAGIC levou e **quantos bytes leu**. Ler muito dado é o que puxa a computação para cima.
# MAGIC
# MAGIC No `setup/02_outros_times`, cada consulta saiu com uma etiqueta: `query_tags['time']`. Agrupando por ela:
# MAGIC Doc: [query history](https://docs.databricks.com/aws/en/admin/system-tables/query-history) ·
# MAGIC [query tags](https://docs.databricks.com/aws/en/sql/user/queries/query-tags).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT query_tags['time']                    AS time,
# MAGIC        COUNT(*)                              AS consultas,
# MAGIC        ROUND(SUM(read_bytes) / 1e9, 2)       AS gb_lidos,
# MAGIC        SUM(read_files)                       AS arquivos_lidos,
# MAGIC        ROUND(SUM(total_duration_ms) / 1000, 1) AS segundos
# MAGIC FROM system.query.history
# MAGIC WHERE query_tags['origem'] = 'm02_uso_dos_times'
# MAGIC   AND statement_type = 'SELECT'
# MAGIC   AND start_time >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL
# MAGIC ORDER BY gb_lidos DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Erro de propósito · Achar que quem roda mais é quem gasta mais
# MAGIC
# MAGIC Marketing rodou **12** consultas, o comercial só **8**. Pelo número de consultas, a culpa seria do marketing.
# MAGIC Pela coluna `gb_lidos`, o comercial lê **centenas de vezes mais**. Será que o comercial faz algo errado, ou o
# MAGIC problema é a tabela? Metade das 8 consultas rodou na tabela ruim e metade na que você arrumou na aula 2. Separe pela
# MAGIC etiqueta `query_tags['tabela']`:

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT CASE query_tags['tabela'] WHEN 'eventos_pedido_ruim' THEN 'antes: eventos_pedido_ruim'
# MAGIC                                  ELSE 'depois: eventos_pedido (Liquid)' END AS tabela,
# MAGIC        COUNT(*)                                    AS consultas,
# MAGIC        ROUND(AVG(read_bytes) / 1e6, 1)             AS mb_lidos_por_consulta,
# MAGIC        ROUND(AVG(read_files), 0)                   AS arquivos_por_consulta,
# MAGIC        ROUND(AVG(pruned_files), 0)                 AS pulados_por_consulta
# MAGIC FROM system.query.history
# MAGIC WHERE query_tags['origem'] = 'm02_uso_dos_times'
# MAGIC   AND query_tags['time'] = 'comercial'
# MAGIC   AND statement_type = 'SELECT'
# MAGIC   AND start_time >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL
# MAGIC ORDER BY tabela

# COMMAND ----------

# MAGIC %md
# MAGIC A vilã é a **tabela de eventos ruim**, não o time comercial: a mesma pergunta, na tabela corrigida da aula 2, lê uma
# MAGIC fração dos bytes, abre poucos arquivos e pula quase todos (`pruned_files`, o data skipping da aula 1).
# MAGIC Na sua empresa não vai ter etiqueta pronta: comece pelas consultas que mais leem.
# MAGIC
# MAGIC **Cuidado com `statement_text`:** consulta de célula `%sql` ou do editor SQL aparece com o SQL. Consulta que saiu de
# MAGIC Python (`spark.sql(...)`) aparece com a **linha de Python**. Por isso a tabela foi separada pela etiqueta, não
# MAGIC procurando o nome dela no texto.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT executed_by,
# MAGIC        ROUND(read_bytes / 1e6, 1) AS mb_lidos,
# MAGIC        read_files                 AS arquivos_lidos,
# MAGIC        total_duration_ms          AS ms,
# MAGIC        left(statement_text, 120)  AS consulta
# MAGIC FROM system.query.history
# MAGIC WHERE start_time >= current_date() - INTERVAL 7 DAYS
# MAGIC   AND statement_type = 'SELECT'
# MAGIC   AND execution_status = 'FINISHED'
# MAGIC ORDER BY read_bytes DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC ### E a manutenção automática?
# MAGIC
# MAGIC A Predictive Optimization também consome (produto `PREDICTIVE_OPTIMIZATION` no Passo 1). O que ela fez, em quais
# MAGIC tabelas, fica em `system.storage.predictive_optimization_operations_history`. No schema `performance` ela está
# MAGIC desligada desde o setup; nas outras tabelas, pode ter rodado.
# MAGIC Doc: [predictive optimization system table](https://docs.databricks.com/aws/en/admin/system-tables/predictive-optimization).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT catalog_name, schema_name, table_name, operation_type,
# MAGIC        COUNT(*) AS vezes,
# MAGIC        ROUND(SUM(usage_quantity), 3) AS dbus
# MAGIC FROM system.storage.predictive_optimization_operations_history
# MAGIC WHERE start_time >= current_date() - INTERVAL 30 DAYS
# MAGIC GROUP BY ALL
# MAGIC ORDER BY dbus DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 5 · Dois jeitos de quebrar
# MAGIC
# MAGIC | | O job falhou | O job deu certo, mas o dado não chegou |
# MAGIC |---|---|---|
# MAGIC | Cor no Databricks | 🔴 vermelho | 🟢 verde |
# MAGIC | Quem avisa | a notificação de falha do job (aula 4) | **ninguém**, até você criar um alerta de frescor |
# MAGIC | Onde aparece | `system.lakeflow.job_run_timeline` | só olhando o dado |
# MAGIC
# MAGIC A reclamação da Marina é a segunda. Veja as execuções de job da conta: elas só sabem dizer se o código rodou,
# MAGIC não se trouxe dado. Doc: [jobs system tables](https://docs.databricks.com/aws/en/admin/system-tables/jobs).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT job_id, run_id, period_start_time, result_state,
# MAGIC        ROUND((unix_timestamp(period_end_time) - unix_timestamp(period_start_time)) / 60, 1) AS minutos
# MAGIC FROM system.lakeflow.job_run_timeline
# MAGIC WHERE period_start_time >= current_date() - INTERVAL 7 DAYS
# MAGIC   AND result_state IS NOT NULL
# MAGIC ORDER BY period_start_time DESC
# MAGIC LIMIT 10

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 6 · Frescor: há quanto tempo não chega pedido novo?
# MAGIC
# MAGIC O diário `operacao.cargas_pedidos` (criado no setup) anota cada carga. A view `operacao.frescor` responde, numa linha,
# MAGIC quantas horas faz desde a última carga **que trouxe dado**. Repare: “a última carga” e “a última carga com dado”
# MAGIC são perguntas diferentes, e é aí que mora a quebra silenciosa.

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE VIEW operacao.frescor
# MAGIC COMMENT 'Módulo 02: horas desde a última carga de pedidos que trouxe dado (base do alerta)'
# MAGIC AS
# MAGIC SELECT MAX(carregado_em)                                                    AS ultima_carga,
# MAGIC        MAX(carregado_em) FILTER (WHERE linhas_novas > 0 AND resultado = 'SUCESSO') AS ultima_carga_com_dado,
# MAGIC        ROUND((unix_timestamp(current_timestamp())
# MAGIC               - unix_timestamp(MAX(carregado_em) FILTER (WHERE linhas_novas > 0 AND resultado = 'SUCESSO'))) / 3600, 1)
# MAGIC                                                                             AS horas_sem_dado_novo
# MAGIC FROM operacao.cargas_pedidos

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM operacao.frescor

# COMMAND ----------

# MAGIC %md
# MAGIC Combinado com a Marina: a carga é diária, então **mais de 24 horas sem dado novo** é problema. Esse número
# MAGIC (o limite do alerta) é uma decisão de negócio, igual à retenção do `VACUUM` na aula 2.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 7 · Erro de propósito: o dia em que o job ficou verde
# MAGIC
# MAGIC Vamos simular o dia da reclamação: **um dia passa** e a carga roda, termina com `SUCESSO`… e traz **0 linhas**
# MAGIC (a fonte veio vazia). Como não dá para esperar um dia na aula, a função empurra o diário 24 horas para trás e
# MAGIC registra a carga vazia de “hoje”.

# COMMAND ----------

def simular_dia_sem_dado():
    """Faz de conta que passou um dia e a carga de hoje terminou verde, mas sem nenhum pedido."""
    spark.sql("UPDATE operacao.cargas_pedidos SET carregado_em = carregado_em - INTERVAL 1 DAY")
    spark.sql("INSERT INTO operacao.cargas_pedidos VALUES (current_timestamp(), 0, 'SUCESSO', 'simulacao')")

simular_dia_sem_dado()
display(spark.sql("SELECT * FROM operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 3"))
display(spark.sql("SELECT * FROM operacao.frescor"))

# COMMAND ----------

# MAGIC %md
# MAGIC Olhe a primeira linha do diário: `resultado = SUCESSO`. Se você só olhasse a cor do job, estaria tudo bem.
# MAGIC O frescor diz outra coisa: **mais de 24 horas** sem pedido novo. É exatamente o “número parado o dia inteiro”.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 8 · O alerta de frescor
# MAGIC
# MAGIC Um **alerta SQL** roda uma consulta num horário, compara o resultado com um limite e avisa por e-mail quando passa.
# MAGIC Doc: [alertas SQL](https://docs.databricks.com/aws/en/sql/user/alerts/).
# MAGIC
# MAGIC **Pela interface (é o que fazemos na aula):** menu **Alertas** → **Criar alerta** →
# MAGIC
# MAGIC 1. Consulta: `SELECT horas_sem_dado_novo FROM <catalogo>.operacao.frescor`
# MAGIC 2. Condição: coluna `horas_sem_dado_novo` **>** `24`
# MAGIC 3. Agenda: a cada hora (ou a cada 5 min, só para a aula)
# MAGIC 4. Notificação: o seu e-mail (na Free Edition, a conta é só sua)
# MAGIC 5. Salvar e clicar em **Executar agora**: o estado vira **Disparado** (`TRIGGERED`).
# MAGIC
# MAGIC **Pelo código (mesmo resultado):** a célula abaixo cria o alerta pela API, já com o seu e-mail.

# COMMAND ----------

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
NOME_ALERTA = f"{CAT} · dado de pedidos atrasado"
warehouse_id = list(w.warehouses.list())[0].id
email = w.current_user.me().user_name

corpo = {
    "display_name": NOME_ALERTA,
    "query_text": f"SELECT horas_sem_dado_novo FROM {CAT}.operacao.frescor",
    "warehouse_id": warehouse_id,
    "evaluation": {
        "source": {"name": "horas_sem_dado_novo"},
        "comparison_operator": "GREATER_THAN",
        "threshold": {"value": {"double_value": 24}},
        "notification": {"notify_on_ok": True, "subscriptions": [{"user_email": email}]},
    },
    "schedule": {"quartz_cron_schedule": "0 0/5 * * * ?", "timezone_id": "America/Sao_Paulo"},
}

existentes = [a for a in w.api_client.do("GET", "/api/2.0/alerts").get("alerts", [])
              if a.get("display_name") == NOME_ALERTA and a.get("lifecycle_state") == "ACTIVE"]
if existentes:
    alerta = w.api_client.do("PATCH", f"/api/2.0/alerts/{existentes[0]['id']}",
                             query={"update_mask": "query_text,evaluation,schedule"}, body=corpo)
    print("Alerta já existia, atualizado:", NOME_ALERTA)
else:
    alerta = w.api_client.do("POST", "/api/2.0/alerts", body=corpo)
    print("Alerta criado:", NOME_ALERTA)
print("Ele roda a cada 5 minutos. Abra em Alertas e acompanhe o estado.")

# COMMAND ----------

# MAGIC %md
# MAGIC Em até 5 minutos o estado vira **Disparado** e chega um e-mail. A célula abaixo acompanha o estado e, quando ele
# MAGIC dispara, troca a agenda para **de hora em hora** (a cada 5 minutos o warehouse liga o tempo todo e gasta a cota do dia).
# MAGIC Se criou pela interface, faça essa troca você mesmo depois de ver o alerta disparado.

# COMMAND ----------

import time
for _ in range(20):
    a = w.api_client.do("GET", f"/api/2.0/alerts/{alerta['id']}")
    estado = a.get("evaluation", {}).get("state", "ainda não avaliado")
    print(time.strftime("%H:%M:%S"), "→", estado)
    if estado == "TRIGGERED":
        print("🔔 O alerta disparou: mais de 24 horas sem pedido novo.")
        break
    time.sleep(30)

# Já provou que funciona: volta a agenda para de hora em hora.
# A cada 5 minutos, o alerta liga o SQL warehouse o tempo todo e gasta a cota diária da Free Edition.
w.api_client.do("PATCH", f"/api/2.0/alerts/{alerta['id']}", query={"update_mask": "schedule"},
                body={"schedule": {"quartz_cron_schedule": "0 0 * * * ?", "timezone_id": "America/Sao_Paulo"}})
print("Agenda do alerta trocada para de hora em hora.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 9 · O runbook
# MAGIC
# MAGIC O alerta avisou. E agora? O **runbook** é a página que diz o que fazer, para qualquer pessoa do time conseguir resolver
# MAGIC às 7h da manhã sem te ligar. Preencha o modelo `docs/runbook.md` da pasta da aula (sintoma, como confirmar, causa
# MAGIC provável, o que fazer, quem avisar). Para o “dado atrasado”, as consultas de confirmação são as desta aula:
# MAGIC
# MAGIC 1. `SELECT * FROM operacao.frescor` → quantas horas sem dado novo?
# MAGIC 2. `SELECT * FROM operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 5` → a carga rodou? trouxe linhas?
# MAGIC 3. `system.lakeflow.job_run_timeline` → o job ficou verde ou vermelho?

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint
# MAGIC
# MAGIC - [ ] `operacao.custo_diario` mostra DBUs e dólar por dia e por produto.
# MAGIC - [ ] Você sabe dizer, com números, qual time lê mais dados e por quê (a tabela ruim).
# MAGIC - [ ] `operacao.frescor` mostra mais de 24 horas sem dado novo depois da simulação.
# MAGIC - [ ] O alerta está **Disparado**.
# MAGIC - [ ] O runbook do dado atrasado está preenchido.
# MAGIC
# MAGIC Para conferir tudo de uma vez: `teste/aula03_conferir_custo_e_alerta`.
