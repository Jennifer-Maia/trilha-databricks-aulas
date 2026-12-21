# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline · 4 · Publicar a gold (só roda se o portão abriu)
# MAGIC
# MAGIC **O que esta tarefa faz:** troca o conteúdo das duas golds pelo da candidata e anota a carga no diário
# MAGIC `operacao.cargas_pedidos` (o mesmo que o alerta de frescor da aula 3 vigia).
# MAGIC
# MAGIC **Por que `INSERT OVERWRITE` e não `CREATE OR REPLACE`?** `INSERT OVERWRITE` troca **só os dados**: a tabela continua
# MAGIC a mesma, com comentários, etiquetas, permissões, filtro de linha e máscaras da aula 5 do Módulo 01.
# MAGIC Cada publicação vira uma versão nova no histórico, então dá para ver (e voltar) o que o painel mostrava antes.
# MAGIC
# MAGIC **Idempotente:** rodar duas vezes seguidas dá o mesmo resultado. Nada é somado em cima do que já estava lá.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.text("linhas", "-1")
CAT, LINHAS = dbutils.widgets.get("catalogo"), int(dbutils.widgets.get("linhas") or -1)
spark.sql(f"USE CATALOG {CAT}")

for tabela in ["pedidos_concluidos", "vendas_por_regiao"]:
    if spark.catalog.tableExists(f"{CAT}.gold.{tabela}"):
        # INSERT OVERWRITE mantém filtro de linha e máscaras da aula 5 do Módulo 01 (testado na Free Edition em 15/12)
        spark.sql(f"INSERT OVERWRITE gold.{tabela} SELECT * FROM gold_candidata.{tabela}")
    else:
        spark.sql(f"CREATE TABLE gold.{tabela} AS SELECT * FROM gold_candidata.{tabela}")
    versao = spark.sql(f"DESCRIBE HISTORY gold.{tabela} LIMIT 1").first()["version"]
    print(f"gold.{tabela} publicada (versão {versao})")

# COMMAND ----------

spark.sql("""
CREATE TABLE IF NOT EXISTS operacao.cargas_pedidos (
  carregado_em TIMESTAMP, linhas_novas BIGINT, resultado STRING, origem STRING
) COMMENT 'Módulo 02: diário de cargas de pedidos (base do alerta de frescor)'""")
spark.sql(f"INSERT INTO operacao.cargas_pedidos VALUES (current_timestamp(), {LINHAS}, 'SUCESSO', 'job')")
dbutils.notebook.exit(f"publicada; carga anotada com {LINHAS} linhas")
