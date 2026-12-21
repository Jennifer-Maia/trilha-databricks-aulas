# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline · 2 · Transformação: bronze → silver → **gold candidata**
# MAGIC
# MAGIC **O que esta tarefa faz:** as mesmas regras do contrato (Módulo 01, aula 3), com uma diferença que muda tudo:
# MAGIC a gold sai em `gold_candidata`, **não** em `gold`. A gold que o painel lê só é trocada depois que os testes passarem
# MAGIC (tarefas `testes` → `portao` → `publicar`).
# MAGIC
# MAGIC **Por quê:** se a transformação gravasse direto na gold, um dado errado chegaria ao painel antes de qualquer teste.
# MAGIC Com a candidata, o painel continua mostrando o último dado bom enquanto a nova versão é conferida.
# MAGIC
# MAGIC Provocação `simular = valor_invalido`: entra um pedido com valor negativo na candidata. Os testes têm que pegar.

# COMMAND ----------

import json
from pyspark.sql import functions as F

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.dropdown("simular", "nenhum", ["nenhum", "falha_api", "valor_invalido", "fonte_vazia"])
CAT, SIMULAR = dbutils.widgets.get("catalogo"), dbutils.widgets.get("simular")
LANDING = f"/Volumes/{CAT}/raw/landing"
spark.sql(f"USE CATALOG {CAT}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bronze: a carga completa mais recente de cada tabela

# COMMAND ----------

def ultima_carga_completa(tabela):
    cargas = [a.path.replace("dbfs:", "").rstrip("/") for a in dbutils.fs.ls(f"{LANDING}/{tabela}") if a.name.startswith("carga_")]
    completas = {}
    for pasta in cargas:
        if any(a.name == "_manifesto.json" for a in dbutils.fs.ls(pasta)):
            with open(f"{pasta}/_manifesto.json") as f:
                completas[pasta] = json.load(f)
    if not completas:
        raise RuntimeError(f"{tabela}: nenhuma carga completa na landing. A tarefa de ingestão rodou?")
    return max(completas.items(), key=lambda kv: kv[1]["inicio_utc"])

for tabela in ["clientes", "produtos", "pedidos", "eventos_pedido"]:
    pasta, manifesto = ultima_carga_completa(tabela)
    (spark.read.json(f"{pasta}/pagina_*.json")
     .select(F.explode("rows").alias("r"), F.col("_metadata.file_path").alias("_arquivo"))
     .select("r.row.*", F.col("r.row_idx").alias("_row_idx"), "_arquivo")
     .withColumn("_carga_id", F.lit(manifesto["carga_id"]))
     .withColumn("_ingerido_em", F.current_timestamp())
     .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"bronze.{tabela}"))
    print(f"bronze.{tabela} ← carga {manifesto['carga_id']}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Silver: RN-07, RN-01, RN-02, RN-03 e RN-06

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE silver.quarentena AS
# MAGIC SELECT e.event_id, e.order_id, e.status, e.event_ts AS event_timestamp,
# MAGIC        CASE WHEN e.event_ts IS NULL THEN 'sem_data' ELSE 'pedido_inexistente' END AS motivo,
# MAGIC        'RN-07' AS regra, e._carga_id
# MAGIC FROM bronze.eventos_pedido e
# MAGIC LEFT JOIN bronze.pedidos p ON p.order_id = e.order_id
# MAGIC WHERE e.event_ts IS NULL OR p.order_id IS NULL;
# MAGIC
# MAGIC CREATE OR REPLACE TABLE silver.eventos_pedido AS
# MAGIC WITH validos AS (
# MAGIC   SELECT e.* FROM bronze.eventos_pedido e
# MAGIC   JOIN bronze.pedidos p ON p.order_id = e.order_id
# MAGIC   WHERE e.event_ts IS NOT NULL
# MAGIC ),
# MAGIC normalizados AS (
# MAGIC   SELECT event_id, order_id,
# MAGIC          CASE lower(trim(status)) WHEN 'delivered' THEN 'entregue' WHEN 'canceled' THEN 'cancelado'
# MAGIC               ELSE lower(trim(status)) END AS status,
# MAGIC          status AS status_original,
# MAGIC          CAST(event_ts AS TIMESTAMP) AS event_timestamp,
# MAGIC          canal, _carga_id
# MAGIC   FROM validos
# MAGIC )
# MAGIC SELECT * FROM normalizados
# MAGIC QUALIFY ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY event_timestamp) = 1;
# MAGIC
# MAGIC CREATE OR REPLACE TABLE silver.status_atual AS
# MAGIC SELECT order_id, status, event_timestamp AS status_desde, event_id
# MAGIC FROM silver.eventos_pedido
# MAGIC QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_timestamp DESC, event_id DESC) = 1;
# MAGIC
# MAGIC CREATE OR REPLACE TABLE silver.clientes AS
# MAGIC SELECT customer_id, nome, email, telefone, cidade, upper(trim(uf)) AS uf,
# MAGIC        CASE
# MAGIC          WHEN upper(trim(uf)) IN ('AC', 'AM', 'AP', 'PA', 'RO', 'RR', 'TO')             THEN 'Norte'
# MAGIC          WHEN upper(trim(uf)) IN ('AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE') THEN 'Nordeste'
# MAGIC          WHEN upper(trim(uf)) IN ('DF', 'GO', 'MS', 'MT')                               THEN 'Centro-Oeste'
# MAGIC          WHEN upper(trim(uf)) IN ('ES', 'MG', 'RJ', 'SP')                               THEN 'Sudeste'
# MAGIC          WHEN upper(trim(uf)) IN ('PR', 'RS', 'SC')                                     THEN 'Sul'
# MAGIC          ELSE 'Não informada'
# MAGIC        END AS regiao,
# MAGIC        CAST(cadastrado_em AS TIMESTAMP) AS cadastrado_em
# MAGIC FROM bronze.clientes;
# MAGIC
# MAGIC CREATE OR REPLACE TABLE silver.pedidos AS
# MAGIC SELECT order_id, customer_id, CAST(criado_em AS TIMESTAMP) AS criado_em, itens, valor_bruto, valor_liquido
# MAGIC FROM bronze.pedidos;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gold candidata: RN-04 e RN-05

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE gold_candidata.pedidos_concluidos AS
# MAGIC SELECT s.order_id, p.customer_id, c.nome, c.email, c.telefone, c.uf, c.regiao,
# MAGIC        s.status_desde AS entregue_em,
# MAGIC        CAST(date_trunc('MONTH', s.status_desde) AS DATE) AS mes,
# MAGIC        p.valor_liquido AS valor_venda
# MAGIC FROM silver.status_atual s
# MAGIC JOIN silver.pedidos  p ON p.order_id = s.order_id
# MAGIC JOIN silver.clientes c ON c.customer_id = p.customer_id
# MAGIC WHERE s.status = 'entregue'
# MAGIC   AND s.status_desde >= '2026-08-01'
# MAGIC   AND s.status_desde <  '2026-11-01'

# COMMAND ----------

if SIMULAR == "valor_invalido":
    # Provocação: um pedido que já existe entra de novo, com valor negativo (erro de digitação na fonte).
    spark.sql("""
        INSERT INTO gold_candidata.pedidos_concluidos
        SELECT order_id, customer_id, nome, email, telefone, uf, regiao, entregue_em, mes, -valor_venda
        FROM gold_candidata.pedidos_concluidos ORDER BY order_id LIMIT 1""")
    print("⚠️ Simulação: entrou um pedido com valor negativo na gold candidata.")

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE gold_candidata.vendas_por_regiao AS
# MAGIC SELECT regiao, mes,
# MAGIC        COUNT(*)                              AS quantidade_pedidos,
# MAGIC        ROUND(SUM(valor_venda), 2)            AS valor_vendas,
# MAGIC        ROUND(SUM(valor_venda) / COUNT(*), 2) AS ticket_medio
# MAGIC FROM gold_candidata.pedidos_concluidos
# MAGIC GROUP BY regiao, mes

# COMMAND ----------

n = spark.table("gold_candidata.pedidos_concluidos").count()
dbutils.notebook.exit(f"gold_candidata pronta: {n} pedidos concluídos")
