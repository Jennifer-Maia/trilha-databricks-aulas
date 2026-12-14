# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 2 · Exercícios: arrume e prove (gabarito)
# MAGIC
# MAGIC Este é o gabarito dos exercícios. Tente primeiro em `exercicio/aula02_exercicios`.
# MAGIC
# MAGIC Você vai repetir a aula numa amostra menor (os eventos de **novembro**), com as suas tabelas, e provar cada correção com números.
# MAGIC
# MAGIC | # | Exercício | Correção |
# MAGIC |---|---|---|
# MAGIC | 1 | Juntar os arquivos | `OPTIMIZE` |
# MAGIC | 2 | Agrupar pela coluna do filtro | Liquid Clustering |
# MAGIC | 3 | A chave errada | Liquid Clustering pela coluna que não está no filtro |
# MAGIC | 4 | O que o `VACUUM` apagaria | `VACUUM ... DRY RUN` |
# MAGIC
# MAGIC Escreva o código onde está ✏️ e rode a célula **Conferir**: ✅ certo, ❌ errado (com o motivo), ⏳ ainda não fez.
# MAGIC
# MAGIC Antes: rode o setup e a aula 1. O gabarito está em `solucao/aula02_exercicios_gabarito`.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

# COMMAND ----------

# MAGIC %run ../../setup/funcoes_medicao

# COMMAND ----------

def conferir(exercicio, casos):
    tudo_certo = True
    for descricao, teste in casos:
        try:
            ok, detalhe = bool(teste()), ""
        except Exception as e:
            ok, detalhe = False, f"  →  {type(e).__name__}: {str(e).splitlines()[0][:150]}"
        print(("✅ " if ok else "❌ ") + descricao + detalhe)
        tudo_certo = tudo_certo and ok
    print(f"\n🎉 {exercicio}: tudo certo!" if tudo_certo else f"\n{exercicio}: ainda não. Releia a dica e tente de novo.")

def existe(tabela):
    return spark.catalog.tableExists(f"{CAT}.performance.{tabela}")

def detalhe(tabela):
    return spark.sql(f"DESCRIBE DETAIL performance.{tabela}").first()

# Preparação (só rodar): uma tabela ruim menor, só com novembro, para o exercício ficar rápido.
spark.sql("""
CREATE OR REPLACE TABLE performance.ex02_ruim
TBLPROPERTIES ('delta.autoOptimize.autoCompact'='false', 'delta.autoOptimize.optimizeWrite'='false')
AS SELECT /*+ REPARTITION(800) */ * FROM performance.eventos_pedido_ruim
WHERE event_timestamp >= TIMESTAMP'2026-11-01'""")
print("Preparação pronta: performance.ex02_ruim com", detalhe("ex02_ruim").numFiles, "arquivos")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 1 · Juntar os arquivos
# MAGIC
# MAGIC Crie `performance.ex02_otimizada` como **cópia** de `performance.ex02_ruim` (`DEEP CLONE`) e rode `OPTIMIZE` nela.
# MAGIC
# MAGIC **Dica:** são dois comandos SQL. Use `spark.sql(...)` duas vezes.

# COMMAND ----------

spark.sql("CREATE OR REPLACE TABLE performance.ex02_otimizada DEEP CLONE performance.ex02_ruim")
spark.sql("OPTIMIZE performance.ex02_otimizada")

# COMMAND ----------

if not existe("ex02_otimizada"):
    print("⏳ Exercício 1: crie performance.ex02_otimizada e rode de novo.")
else:
    conferir("Exercício 1", [
        ("tem as mesmas linhas da ruim", lambda: spark.table("performance.ex02_otimizada").count() == spark.table("performance.ex02_ruim").count()),
        ("tem bem menos arquivos (menos de 10% da ruim)", lambda: detalhe("ex02_otimizada").numFiles < detalhe("ex02_ruim").numFiles * 0.1),
        ("o histórico mostra um OPTIMIZE", lambda: spark.sql("DESCRIBE HISTORY performance.ex02_otimizada").where("operation = 'OPTIMIZE'").count() > 0),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 2 · Agrupar pela coluna do filtro
# MAGIC
# MAGIC Crie `performance.ex02_por_data` a partir de `performance.ex02_ruim` com **Liquid Clustering pela coluna que a consulta
# MAGIC de referência filtra**, e rode `OPTIMIZE` nela. Depois meça com `medir("ex02_por_data", "ex02 por data")` e guarde em `medicao_data`.
# MAGIC
# MAGIC **Dica:** `CREATE OR REPLACE TABLE ... CLUSTER BY (coluna) AS SELECT ...`. Qual coluna está no `WHERE` da consulta de referência
# MAGIC e muda a cada evento?

# COMMAND ----------

spark.sql("""CREATE OR REPLACE TABLE performance.ex02_por_data CLUSTER BY (event_timestamp)
             AS SELECT * FROM performance.ex02_ruim""")
spark.sql("OPTIMIZE performance.ex02_por_data")
medicao_data = medir("ex02_por_data", "ex02 por data")

# COMMAND ----------

if medicao_data is None:
    print("⏳ Exercício 2: crie a tabela, meça e guarde em medicao_data.")
else:
    conferir("Exercício 2", [
        ("a chave de clustering é event_timestamp", lambda: "event_timestamp" in detalhe("ex02_por_data").clusteringColumns),
        ("a consulta pulou arquivos", lambda: medicao_data["arquivos_pulados"] > 0),
        ("não veio do cache", lambda: not medicao_data["do_cache"]),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 3 · A chave errada
# MAGIC
# MAGIC Repita o exercício 2 com a chave **`regiao`**: crie `performance.ex02_por_regiao` com `CLUSTER BY (regiao)`, rode `OPTIMIZE`
# MAGIC e meça com a etapa `"ex02 por regiao"`. Guarde em `medicao_regiao`.
# MAGIC
# MAGIC Antes de rodar, aposte: a consulta de referência vai pular arquivos?

# COMMAND ----------

spark.sql("""CREATE OR REPLACE TABLE performance.ex02_por_regiao CLUSTER BY (regiao)
             AS SELECT * FROM performance.ex02_ruim""")
spark.sql("OPTIMIZE performance.ex02_por_regiao")
medicao_regiao = medir("ex02_por_regiao", "ex02 por regiao")

# COMMAND ----------

if medicao_regiao is None or medicao_data is None:
    print("⏳ Exercício 3: faça o exercício 2 e este, e rode de novo.")
else:
    conferir("Exercício 3", [
        ("a chave de clustering é regiao", lambda: "regiao" in detalhe("ex02_por_regiao").clusteringColumns),
        ("por região, a consulta lê mais dados do que por data",
         lambda: medicao_regiao["mb_lidos"] > medicao_data["mb_lidos"]),
    ])
    print("A consulta filtra por data. Agrupar por região deixa cada arquivo com todas as datas: a etiqueta de data volta a ser inútil.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 4 · O que o `VACUUM` apagaria
# MAGIC
# MAGIC Rode `VACUUM performance.ex02_otimizada DRY RUN` e guarde **quantos arquivos** ele listou em `para_apagar`.
# MAGIC
# MAGIC **Dica:** `spark.sql("VACUUM ... DRY RUN").count()`. Antes de conferir, responda para você: por que o número é esse,
# MAGIC se o `OPTIMIZE` acabou de tirar centenas de arquivos da tabela?

# COMMAND ----------

para_apagar = spark.sql("VACUUM performance.ex02_otimizada DRY RUN").count()
print(para_apagar)

# COMMAND ----------

if para_apagar is None:
    print("⏳ Exercício 4: preencha para_apagar e rode de novo.")
else:
    conferir("Exercício 4", [
        ("nenhum arquivo pode ser apagado ainda", lambda: para_apagar == 0),
    ])
    print("Os arquivos saíram da tabela há minutos; a retenção padrão é 7 dias. Até lá, a volta no tempo continua funcionando.")
