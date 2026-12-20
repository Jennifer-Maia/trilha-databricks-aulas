# Databricks notebook source
# MAGIC %md
# MAGIC # Módulo 02 · Setup da aula 3: a conta não é só sua
# MAGIC
# MAGIC **O que esta etapa faz:** cria as tabelas de **três outros times** da loja (marketing, financeiro e logística) e simula
# MAGIC uma semana de uso: cada time roda as próprias consultas, e o painel comercial roda a consulta de referência na tabela
# MAGIC ruim e na tabela corrigida. Cada consulta sai com uma **etiqueta** (`query tag`) dizendo de que time ela é.
# MAGIC Por fim, cria o diário de cargas dos pedidos (`operacao.cargas_pedidos`), que a aula 3 usa para medir o frescor.
# MAGIC
# MAGIC **Por quê:** na vida real, a fatura mistura o trabalho de todo mundo. Na aula 3 você vai descobrir, só olhando as
# MAGIC system tables, **quem** lê mais dados, sem ninguém te contar. Etiquetas de consulta: [query tags](https://docs.databricks.com/aws/en/sql/user/queries/query-tags).
# MAGIC
# MAGIC **Quando rodar:** depois das aulas 1 e 2, e **pelo menos 1 hora antes da aula 3**. O histórico de consultas
# MAGIC (`system.query.history`) demora para mostrar as consultas novas.
# MAGIC
# MAGIC Tempo aproximado: ~3 min. Não mexe nas tabelas das aulas 1 e 2 (só lê).

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")
for schema, comentario in [
    ("outros_times", "Módulo 02: tabelas de outros times da loja (para a aula 3)"),
    ("operacao", "Módulo 02: custo, frescor e monitoramento"),
]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CAT}.{schema} COMMENT '{comentario}'")

faltando = [t for t in ["eventos_pedido_ruim", "eventos_pedido"]
            if not spark.catalog.tableExists(f"{CAT}.performance.{t}")]
assert not faltando, f"Rode antes o setup e as aulas 1 e 2. Faltam: {faltando}"
print(f"Catálogo: {CAT}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · As tabelas dos outros times
# MAGIC
# MAGIC Tabelas pequenas, como a maioria das tabelas de uma empresa. Dados gerados com hash (sempre os mesmos).
# MAGIC
# MAGIC | Tabela | Time | Linhas |
# MAGIC |---|---|---|
# MAGIC | `outros_times.campanhas` | marketing | 2 mil |
# MAGIC | `outros_times.notas_fiscais` | financeiro | 300 mil |
# MAGIC | `outros_times.entregas` | logística | 500 mil |

# COMMAND ----------

def h(salt, modulo):
    return f"pmod(xxhash64(id, {salt}), {modulo})"

spark.sql(f"""
CREATE OR REPLACE TABLE outros_times.campanhas
COMMENT 'Time de marketing: campanhas e quanto custaram'
AS SELECT id + 1 AS campanha_id,
  element_at(array('site', 'app', 'marketplace'), CAST({h(1, 3)} AS INT) + 1) AS canal,
  DATE'2026-09-01' + CAST({h(2, 89)} AS INT)                                  AS inicio,
  CAST(({h(3, 500000)} + 10000) / 100 AS DECIMAL(10, 2))                      AS investimento
FROM range(2000)""")

spark.sql(f"""
CREATE OR REPLACE TABLE outros_times.notas_fiscais
COMMENT 'Time financeiro: notas fiscais emitidas'
AS SELECT id + 1 AS nota_id,
  {h(1, 50000000)} + 1                                    AS order_id,
  DATE'2026-09-01' + CAST({h(2, 89)} AS INT)              AS emitida_em,
  CAST(({h(3, 60000)} + 1500) / 100 AS DECIMAL(10, 2))    AS valor
FROM range(300000)""")

spark.sql(f"""
CREATE OR REPLACE TABLE outros_times.entregas
COMMENT 'Time de logística: prazo de cada entrega'
AS SELECT id + 1 AS entrega_id,
  CASE WHEN {h(1, 100)} < 42 THEN 'Sudeste' WHEN {h(1, 100)} < 68 THEN 'Nordeste'
       WHEN {h(1, 100)} < 83 THEN 'Sul' WHEN {h(1, 100)} < 92 THEN 'Centro-Oeste' ELSE 'Norte' END AS regiao,
  DATE'2026-09-01' + CAST({h(2, 89)} AS INT) AS enviada_em,
  CAST({h(3, 12)} AS INT) + 1                AS dias_para_entregar
FROM range(500000)""")

for t in ["campanhas", "notas_fiscais", "entregas"]:
    d = spark.sql(f"DESCRIBE DETAIL outros_times.{t}").first()
    print(f"outros_times.{t}: {d.numFiles} arquivo(s), {d.sizeInBytes / 1e6:.1f} MB")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · Uma semana de uso, com etiqueta por time
# MAGIC
# MAGIC `SET QUERY_TAGS['time'] = '...'` marca todas as consultas seguintes desta sessão. A etiqueta aparece na coluna
# MAGIC `query_tags` de `system.query.history`. Funciona em notebook serverless e no SQL warehouse.
# MAGIC
# MAGIC Os outros times rodam **mais** consultas que o painel comercial. Guarde isso: na aula você vai ver se quem roda mais
# MAGIC é quem lê mais.
# MAGIC
# MAGIC `rand() >= 0` é o mesmo truque das aulas 1 e 2: impede que a consulta venha pronta do cache de resultado.
# MAGIC
# MAGIC Uma segunda etiqueta, `query_tags['tabela']`, diz qual tabela cada consulta leu. Por que não procurar o nome da
# MAGIC tabela no texto da consulta? Porque, quando a consulta sai de Python (`spark.sql(...)`), o `statement_text` do
# MAGIC histórico guarda a **linha de Python**, não o SQL.
# MAGIC
# MAGIC **Rode este setup uma vez só.** Cada rodada soma mais consultas no histórico e muda as contagens da aula.

# COMMAND ----------

USO = [
    # (time, tabela lida, quantas vezes, consulta)
    ("marketing", "campanhas", 12,
     "SELECT canal, ROUND(SUM(investimento), 2) FROM outros_times.campanhas "
     "WHERE inicio >= DATE'2026-11-01' AND rand() >= 0 GROUP BY canal"),
    ("financeiro", "notas_fiscais", 10,
     "SELECT date_trunc('week', emitida_em) AS semana, ROUND(SUM(valor), 2) "
     "FROM outros_times.notas_fiscais WHERE rand() >= 0 GROUP BY 1"),
    ("logistica", "entregas", 10,
     "SELECT regiao, ROUND(AVG(dias_para_entregar), 1) FROM outros_times.entregas "
     "WHERE enviada_em >= DATE'2026-11-01' AND rand() >= 0 GROUP BY regiao"),
    # O painel comercial: a consulta de referência, na tabela ruim (antes) e na corrigida (depois).
    ("comercial", "eventos_pedido_ruim", 4,
     "SELECT regiao, ROUND(SUM(valor_liquido), 2), COUNT(*) FROM performance.eventos_pedido_ruim "
     "WHERE event_timestamp >= TIMESTAMP'2026-11-23' AND status = 'entregue' AND rand() >= 0 GROUP BY regiao"),
    ("comercial", "eventos_pedido", 4,
     "SELECT regiao, ROUND(SUM(valor_liquido), 2), COUNT(*) FROM performance.eventos_pedido "
     "WHERE event_timestamp >= TIMESTAMP'2026-11-23' AND status = 'entregue' AND rand() >= 0 GROUP BY regiao"),
]

for time_, tabela, vezes, sql in USO:
    spark.sql(f"SET QUERY_TAGS['time'] = '{time_}', QUERY_TAGS['tabela'] = '{tabela}', "
              "QUERY_TAGS['origem'] = 'm02_uso_dos_times'")
    for _ in range(vezes):
        spark.sql(sql).collect()
    print(f"{time_:<10} rodou {vezes} consultas em {tabela}")

# Troca a origem: o resto do setup não é "uso dos times" e não entra nas contas da aula.
spark.sql("SET QUERY_TAGS['time'] = 'setup', QUERY_TAGS['tabela'] = 'operacao', QUERY_TAGS['origem'] = 'm02_setup'")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · O diário de cargas dos pedidos
# MAGIC
# MAGIC Todo pipeline sério anota cada carga: quando rodou, quantas linhas trouxe e se deu certo. É essa tabela que responde
# MAGIC “há quanto tempo não chega pedido novo?”. Aqui ela nasce com a última semana de cargas, **uma por dia, todas com dado**,
# MAGIC e a mais recente há 1 hora (horários relativos ao momento em que você roda este setup).
# MAGIC
# MAGIC Na aula 4, o job do pipeline passa a escrever nesta mesma tabela a cada execução.

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE operacao.cargas_pedidos (
  carregado_em  TIMESTAMP COMMENT 'quando a carga terminou',
  linhas_novas  BIGINT    COMMENT 'quantos pedidos novos a carga trouxe',
  resultado     STRING    COMMENT 'SUCESSO ou FALHA, como o job registrou',
  origem        STRING    COMMENT 'quem fez a carga (setup, simulação, job)'
) COMMENT 'Módulo 02: diário de cargas de pedidos (base do alerta de frescor)'""")

spark.sql("""
INSERT INTO operacao.cargas_pedidos
SELECT current_timestamp() - make_interval(0, 0, 0, dia, 1, 0, 0) AS carregado_em,
       180 + pmod(xxhash64(dia), 60)                               AS linhas_novas,
       'SUCESSO', 'setup'
FROM (SELECT explode(sequence(0, 6)) AS dia)""")

display(spark.sql("SELECT * FROM operacao.cargas_pedidos ORDER BY carregado_em DESC"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint

# COMMAND ----------

n = spark.table("operacao.cargas_pedidos").count()
assert n == 7, f"Esperava 7 cargas no diário, achei {n}."
assert spark.catalog.tableExists(f"{CAT}.outros_times.entregas"), "As tabelas dos outros times não foram criadas."
print("✅ Setup da aula 3 pronto. Espere ~1 hora antes de abrir a aula 3 (o histórico de consultas atrasa).")
