# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline · 5 · Barrar (só roda se o portão fechou)
# MAGIC
# MAGIC **O que esta tarefa faz:** anota a carga como `FALHA` no diário e **falha de propósito**, com a lista dos testes que
# MAGIC não passaram.
# MAGIC
# MAGIC **Por quê falhar?** Se o portão só pulasse a publicação, o job terminaria **verde** e ninguém saberia que a gold
# MAGIC ficou velha: a quebra silenciosa da aula 3. Falhando, o job fica vermelho e a **notificação de falha** manda e-mail.
# MAGIC A gold publicada continua com o último dado bom.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.text("falhas", "")
dbutils.widgets.text("linhas", "-1")
CAT = dbutils.widgets.get("catalogo")
FALHAS, LINHAS = dbutils.widgets.get("falhas"), int(dbutils.widgets.get("linhas") or -1)
spark.sql(f"USE CATALOG {CAT}")

spark.sql("""
CREATE TABLE IF NOT EXISTS operacao.cargas_pedidos (
  carregado_em TIMESTAMP, linhas_novas BIGINT, resultado STRING, origem STRING
) COMMENT 'Módulo 02: diário de cargas de pedidos (base do alerta de frescor)'""")
spark.sql(f"INSERT INTO operacao.cargas_pedidos VALUES (current_timestamp(), {LINHAS}, 'FALHA', 'job')")

raise RuntimeError(f"Portão fechado: testes que falharam = [{FALHAS}]. A gold NÃO foi publicada; o painel continua "
                   f"com o último dado bom. Veja qualidade.resultados_testes, corrija e repare a execução.")
