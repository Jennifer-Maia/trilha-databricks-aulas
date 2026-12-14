# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 2 · Arrumar e medir
# MAGIC
# MAGIC **O que esta etapa faz:** aplica uma correção por vez na tabela da aula 1 e mede a consulta de referência depois
# MAGIC de cada uma: `OPTIMIZE` (juntar arquivos), Liquid Clustering (agrupar por data) e `VACUUM` (limpar o que sobrou).
# MAGIC
# MAGIC **Por quê:** cada problema tem a sua correção. Aplicando tudo junto, você não sabe o que funcionou; medindo uma
# MAGIC de cada vez, você prova o efeito de cada uma.
# MAGIC
# MAGIC | Passo | Correção | Ataca |
# MAGIC |---|---|---|
# MAGIC | 1 | `OPTIMIZE` | arquivos pequenos |
# MAGIC | 2 | Liquid Clustering por data | dado espalhado |
# MAGIC | 3 | `VACUUM` | arquivos velhos ocupando espaço |
# MAGIC | 4 | Predictive Optimization | quem faz isso no dia a dia |
# MAGIC
# MAGIC Antes: rode a aula 1 (a linha `antes` precisa estar em `performance.medicoes`).

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 0 · Parâmetros e funções de medição

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")
print(f"Catálogo: {CAT}")

# COMMAND ----------

# MAGIC %run ../../setup/funcoes_medicao

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · `OPTIMIZE`: juntar os arquivos pequenos
# MAGIC
# MAGIC Para medir cada correção separadamente, trabalhamos numa **cópia** da tabela ruim (`DEEP CLONE` copia dados e
# MAGIC propriedades). Doc: [OPTIMIZE](https://docs.databricks.com/aws/en/delta/optimize).

# COMMAND ----------

spark.sql("CREATE OR REPLACE TABLE performance.eventos_pedido_otimizada DEEP CLONE performance.eventos_pedido_ruim")
print("Antes do OPTIMIZE:", spark.sql("DESCRIBE DETAIL performance.eventos_pedido_otimizada").first().numFiles, "arquivos")

# COMMAND ----------

# MAGIC %sql
# MAGIC OPTIMIZE performance.eventos_pedido_otimizada

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT version, operation,
# MAGIC        operationMetrics.numRemovedFiles AS arquivos_que_sairam,
# MAGIC        operationMetrics.numAddedFiles   AS arquivos_que_entraram
# MAGIC FROM (DESCRIBE HISTORY performance.eventos_pedido_otimizada)
# MAGIC ORDER BY version

# COMMAND ----------

# MAGIC %md
# MAGIC O `OPTIMIZE` também é uma **escrita**: virou uma versão nova, com milhares de arquivos saindo e dezenas entrando.
# MAGIC Os arquivos velhos **não foram apagados**: continuam na pasta, só marcados no diário como “não valem mais” (Passo 3).

# COMMAND ----------

otimizada = medir("eventos_pedido_otimizada", "optimize")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Erro de propósito · Comemorar cedo
# MAGIC
# MAGIC Os arquivos caíram de 4.000 para dezenas. Mas olhe a coluna **pulados**: continua **0**, e a consulta ainda lê a maior
# MAGIC parte da tabela. Por quê? As estatísticas de cada arquivo novo continuam indo de 01/09 a 28/11:

# COMMAND ----------

display(estatisticas_por_arquivo("eventos_pedido_otimizada"))

# COMMAND ----------

# MAGIC %md
# MAGIC O `OPTIMIZE` juntou os envelopes, mas cada envelope continua com todas as datas misturadas. Resolveu os **arquivos pequenos**;
# MAGIC o **dado espalhado** continua lá.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · Liquid Clustering: agrupar por data
# MAGIC
# MAGIC `CLUSTER BY (event_timestamp)` organiza a tabela para que eventos de datas próximas fiquem nos mesmos arquivos.
# MAGIC As estatísticas de cada arquivo ficam estreitas e o data skipping volta a funcionar.
# MAGIC
# MAGIC - A chave é a coluna do **filtro** da consulta (`WHERE event_timestamp >= ...`), não uma coluna qualquer.
# MAGIC - Depois de criar, rode `OPTIMIZE` para agrupar os dados (ou deixe a Predictive Optimization fazer).
# MAGIC - As chaves podem ser trocadas depois com `ALTER TABLE ... CLUSTER BY`, sem reescrever tudo de uma vez.
# MAGIC - Liquid Clustering substitui partição e `ZORDER` e não pode ser usado junto com eles.
# MAGIC
# MAGIC Doc: [Liquid clustering](https://docs.databricks.com/aws/en/tables/clustering).

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE performance.eventos_pedido
# MAGIC CLUSTER BY (event_timestamp)
# MAGIC COMMENT 'Módulo 02: eventos de pedido com Liquid Clustering pela data (a tabela que o painel deve usar)'
# MAGIC AS SELECT * FROM performance.eventos_pedido_ruim

# COMMAND ----------

# MAGIC %sql
# MAGIC OPTIMIZE performance.eventos_pedido

# COMMAND ----------

display(estatisticas_por_arquivo("eventos_pedido"))

# COMMAND ----------

# MAGIC %md
# MAGIC Agora cada arquivo cobre um **pedaço** do período. Para a última semana, só os arquivos do fim de novembro interessam.

# COMMAND ----------

liquid = medir("eventos_pedido", "liquid")

# COMMAND ----------

# MAGIC %md
# MAGIC Esperado (200 milhões, ensaio de 07/12): **~5 arquivos lidos, ~59 pulados, ~75 MB** (o número exato de arquivos varia: o Databricks ajusta o tamanho deles). Contra 4.000 arquivos e ~2.230 MB no antes.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · `VACUUM`: limpar o que o diário já descartou
# MAGIC
# MAGIC O `VACUUM` apaga de verdade os arquivos que saíram da tabela **e** estão mais velhos que a retenção (padrão: **7 dias**).
# MAGIC Depois disso, as versões que dependiam deles não podem mais ser lidas pela volta no tempo.
# MAGIC Doc: [VACUUM](https://docs.databricks.com/aws/en/delta/vacuum).
# MAGIC
# MAGIC O `DRY RUN` só **lista** o que seria apagado, sem apagar nada:

# COMMAND ----------

# MAGIC %sql
# MAGIC VACUUM performance.eventos_pedido_otimizada DRY RUN

# COMMAND ----------

# MAGIC %md
# MAGIC Os 4.000 arquivos pequenos saíram da tabela agora há pouco, no `OPTIMIZE`. Como ainda não passaram 7 dias,
# MAGIC o `VACUUM` não pode apagá-los: é a proteção que garante a volta no tempo e não quebra quem ainda está lendo.
# MAGIC
# MAGIC **Retenção é decisão de negócio:** quanto tempo de histórico a empresa precisa recuperar? Reduzir abaixo de 7 dias
# MAGIC exige desligar uma checagem de segurança e pode quebrar leituras em andamento. Não faça isso “para economizar”.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 4 · Quem faz isso no dia a dia: Predictive Optimization
# MAGIC
# MAGIC Em tabelas gerenciadas do Unity Catalog, a **Predictive Optimization** roda `OPTIMIZE`, `VACUUM` e `ANALYZE` sozinha,
# MAGIC quando vale a pena. No setup, desligamos no schema `performance` (para a tabela ruim continuar ruim).
# MAGIC Doc: [Predictive optimization](https://docs.databricks.com/aws/en/optimizations/predictive-optimization).

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE SCHEMA EXTENDED performance

# COMMAND ----------

# MAGIC %md
# MAGIC O que ela já fez no seu catálogo (o histórico é uma **system table**, assunto da aula 3; pode levar algumas horas para aparecer):

# COMMAND ----------

try:
    display(spark.sql(f"""
        SELECT operation_type, COUNT(*) AS vezes, MAX(start_time) AS ultima
        FROM system.storage.predictive_optimization_operations_history
        WHERE catalog_name = '{CAT}'
        GROUP BY operation_type ORDER BY vezes DESC"""))
except Exception as e:
    print("Sem acesso à system table agora:", str(e).splitlines()[0][:150])

# COMMAND ----------

# MAGIC %md
# MAGIC **Quando ainda vale rodar na mão:** logo depois de uma carga muito grande, quando você precisa da tabela rápida agora;
# MAGIC depois de trocar as chaves de clustering; e em tabelas externas, onde ela não atua.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint · O antes × depois

# COMMAND ----------

relatorio = spark.sql("""
    SELECT etapa, tabela, arquivos_tabela, arquivos_lidos, arquivos_pulados, mb_lidos, tempo_ms
    FROM performance.medicoes
    WHERE NOT do_cache AND etapa IN ('antes', 'optimize', 'liquid')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY etapa ORDER BY medido_em DESC) = 1
    ORDER BY CASE etapa WHEN 'antes' THEN 1 WHEN 'optimize' THEN 2 ELSE 3 END""")
display(relatorio)

# COMMAND ----------

antes = relatorio.where("etapa = 'antes'").first()
assert antes is not None, "Falta a medição 'antes': rode a aula 1."
assert otimizada["arquivos_lidos"] < antes["arquivos_lidos"], "O OPTIMIZE deveria reduzir os arquivos lidos."
assert otimizada["arquivos_pulados"] == 0, "Depois só do OPTIMIZE, nada deveria ser pulado."
assert liquid["arquivos_pulados"] > 0, "Com o clustering por data, a consulta deveria pular arquivos."
assert liquid["mb_lidos"] < antes["mb_lidos"] * 0.2, "Com o clustering, a consulta deveria ler bem menos dados."
print(f"✅ Dados lidos: {antes['mb_lidos']:.0f} MB → {otimizada['mb_lidos']:.0f} MB (OPTIMIZE) → {liquid['mb_lidos']:.0f} MB (Liquid).")
print("Juntar resolveu os arquivos pequenos; agrupar resolveu o dado espalhado.")
