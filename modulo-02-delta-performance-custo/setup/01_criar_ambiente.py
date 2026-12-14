# Databricks notebook source
# MAGIC %md
# MAGIC # Módulo 02 · Setup: a loja três meses depois
# MAGIC
# MAGIC **O que esta etapa faz:** cria os schemas do módulo e gera a tabela que vamos diagnosticar e consertar:
# MAGIC `performance.eventos_pedido_ruim`, com milhões de eventos de pedido da loja fictícia, guardados do **pior jeito possível**
# MAGIC (milhares de arquivos pequenos, dados de todos os dias misturados em todos os arquivos).
# MAGIC
# MAGIC **Por quê:** para enxergar um problema de performance, precisamos de volume e de uma tabela mal organizada.
# MAGIC O Databricks normalmente **se protege** contra arquivos pequenos (compactação automática e escrita otimizada).
# MAGIC Aqui desligamos essas proteções de propósito, só nesta tabela, para o problema aparecer. Na aula 1 você vê
# MAGIC o que elas fazem por você no dia a dia.
# MAGIC
# MAGIC **Funciona sozinho:** não precisa ter feito o Módulo 01. Se fez, use o mesmo catálogo.
# MAGIC
# MAGIC | Volume | Linhas | Tamanho | Tempo aproximado (Free Edition, 04/12/2026) |
# MAGIC |---|---|---|---|
# MAGIC | `200 milhões` (recomendado) | 200.000.000 | ~2,6 GB em 4.000 arquivos | ~2 a 3 min |
# MAGIC | `20 milhões` (modo leve) | 20.000.000 | ~250 MB em 2.000 arquivos | ~1 min |
# MAGIC
# MAGIC Use o modo leve se a sua conta da Free Edition estiver perto do limite de uso do dia.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.dropdown("volume", "200 milhões", ["200 milhões", "20 milhões"])
CAT = dbutils.widgets.get("catalogo")
VOLUME = dbutils.widgets.get("volume")

LINHAS, ARQUIVOS = (200_000_000, 4000) if VOLUME.startswith("200") else (20_000_000, 2000)

spark.sql(f"CREATE CATALOG IF NOT EXISTS {CAT} COMMENT 'Trilha Databricks: produto de dados de vendas da loja fictícia'")
spark.sql(f"USE CATALOG {CAT}")
for schema, comentario in [
    ("performance", "Módulo 02: tabelas para diagnosticar e otimizar"),
    ("operacao", "Módulo 02: custo, frescor e monitoramento"),
]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CAT}.{schema} COMMENT '{comentario}'")
print(f"Catálogo: {CAT} · volume: {LINHAS:,} linhas em {ARQUIVOS:,} arquivos".replace(",", "."))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · Desligar a manutenção automática no schema `performance`
# MAGIC
# MAGIC Em tabelas gerenciadas, a **Predictive Optimization** roda `OPTIMIZE` e `VACUUM` sozinha quando acha que vale a pena.
# MAGIC Ótimo na vida real, péssimo para a aula: ela poderia consertar a tabela ruim antes de você diagnosticar.
# MAGIC Desligamos só neste schema. Doc: [Predictive optimization](https://docs.databricks.com/aws/en/optimizations/predictive-optimization).

# COMMAND ----------

try:
    spark.sql(f"ALTER SCHEMA {CAT}.performance DISABLE PREDICTIVE OPTIMIZATION")
    estado = [r for r in spark.sql(f"DESCRIBE SCHEMA EXTENDED {CAT}.performance").collect()
              if "Predictive" in r[0]]
    print("Predictive Optimization no schema performance:", estado[0][1] if estado else "(não informado)")
except Exception as e:
    print("⚠️ Não deu para desligar a Predictive Optimization:", str(e).splitlines()[0][:200])
    print("   O lab funciona, mas a tabela ruim pode ser otimizada sozinha antes da aula. Rode a aula 1 logo depois do setup.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · Gerar a tabela ruim
# MAGIC
# MAGIC Cada linha é um evento de pedido (criado, pago, enviado, entregue, cancelado), entre 01/09 e 28/11/2026,
# MAGIC com região, canal e valor. Os valores saem de um **hash** do número do evento, então quem rodar o setup
# MAGIC de novo recebe exatamente os mesmos dados.
# MAGIC
# MAGIC Duas escolhas deixam a tabela ruim de propósito:
# MAGIC
# MAGIC - `REPARTITION({ARQUIVOS})` espalha as linhas ao acaso em milhares de pedaços: é como se a tabela tivesse
# MAGIC   recebido milhares de cargas pequenas, e cada arquivo fica com eventos de **todos** os dias;
# MAGIC - `delta.autoOptimize.autoCompact = false` e `delta.autoOptimize.optimizeWrite = false` desligam as proteções
# MAGIC   que juntariam esses arquivos. Doc: [tamanho de arquivo](https://docs.databricks.com/aws/en/delta/tune-file-size).

# COMMAND ----------

def h(salt, modulo):
    """Número pseudoaleatório estável entre 0 e modulo-1, derivado do id do evento."""
    return f"pmod(xxhash64(id, {salt}), {modulo})"

spark.sql(f"""
CREATE OR REPLACE TABLE {CAT}.performance.eventos_pedido_ruim
COMMENT 'Módulo 02: eventos de pedido da loja crescida, guardados do pior jeito (lab de performance)'
TBLPROPERTIES (
  'delta.autoOptimize.autoCompact'  = 'false',
  'delta.autoOptimize.optimizeWrite' = 'false'
)
AS SELECT /*+ REPARTITION({ARQUIVOS}) */
  id                                                       AS event_id,
  {h(1, LINHAS // 4)} + 1                                  AS order_id,
  {h(2, 250000)} + 1                                       AS customer_id,
  CASE WHEN {h(3, 100)} < 30 THEN 'criado'
       WHEN {h(3, 100)} < 55 THEN 'pago'
       WHEN {h(3, 100)} < 75 THEN 'enviado'
       WHEN {h(3, 100)} < 95 THEN 'entregue'
       ELSE 'cancelado' END                                AS status,
  TIMESTAMP'2026-09-01 00:00:00'
    + make_interval(0, 0, 0, 0, 0, 0, {h(4, 89 * 86400)}) AS event_timestamp,
  CASE WHEN {h(5, 100)} < 42 THEN 'Sudeste'
       WHEN {h(5, 100)} < 68 THEN 'Nordeste'
       WHEN {h(5, 100)} < 83 THEN 'Sul'
       WHEN {h(5, 100)} < 92 THEN 'Centro-Oeste'
       ELSE 'Norte' END                                    AS regiao,
  element_at(array('site', 'app', 'marketplace'), CAST({h(6, 3)} AS INT) + 1) AS canal,
  CAST(({h(7, 60000)} + 1500) / 100 AS DECIMAL(10, 2))    AS valor_liquido
FROM range({LINHAS})
""")
print("Tabela criada: performance.eventos_pedido_ruim")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · Tabela de medições
# MAGIC
# MAGIC Toda medição das aulas 1 e 2 vira uma linha aqui. É ela que vai para o relatório de antes × depois.

# COMMAND ----------

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {CAT}.performance.medicoes (
  medido_em        TIMESTAMP COMMENT 'quando a medição rodou',
  etapa            STRING    COMMENT 'antes, optimize, liquid...',
  tabela           STRING    COMMENT 'tabela consultada',
  versao_tabela    BIGINT    COMMENT 'versão Delta da tabela no momento da medição',
  arquivos_tabela  BIGINT    COMMENT 'numFiles do DESCRIBE DETAIL',
  arquivos_lidos   BIGINT    COMMENT 'arquivos que a consulta abriu',
  arquivos_pulados BIGINT    COMMENT 'arquivos que o data skipping evitou',
  mb_lidos         DOUBLE    COMMENT 'megabytes lidos pela consulta',
  tempo_ms         BIGINT    COMMENT 'duração total (varia: olhe por último)',
  do_cache         BOOLEAN   COMMENT 'true = resultado veio do cache, a medição não vale',
  query_id         STRING    COMMENT 'id para abrir o Query Profile'
) COMMENT 'Módulo 02: medições da consulta de referência, antes e depois de cada correção'
""")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint

# COMMAND ----------

d = spark.sql(f"DESCRIBE DETAIL {CAT}.performance.eventos_pedido_ruim").first()
linhas = spark.table(f"{CAT}.performance.eventos_pedido_ruim").count()
print(f"Linhas:   {linhas:,}".replace(",", "."))
print(f"Arquivos: {d.numFiles:,}".replace(",", "."))
print(f"Tamanho:  {d.sizeInBytes / 1e9:.2f} GB  (média de {d.sizeInBytes / d.numFiles / 1e6:.2f} MB por arquivo)")
assert linhas == LINHAS, "O número de linhas não bate com o volume escolhido."
assert d.numFiles >= ARQUIVOS * 0.9, "Poucos arquivos: as proteções contra arquivos pequenos parecem ligadas."
print("\n✅ Setup pronto. Próximo passo: aula 1.")
