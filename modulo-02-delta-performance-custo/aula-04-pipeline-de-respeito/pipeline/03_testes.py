# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline · 3 · Testes da gold candidata
# MAGIC
# MAGIC **O que esta tarefa faz:** roda os testes do contrato (Módulo 01, aula 4) na **gold candidata**, guarda o resultado em
# MAGIC `qualidade.resultados_testes` e devolve ao job um valor: `testes_ok = true` ou `false`.
# MAGIC
# MAGIC **Por quê não falhar aqui?** Esta tarefa só **mede**. Quem decide é a próxima tarefa do job, o **portão**
# MAGIC (`If/else`), que lê `{{tasks.testes.values.testes_ok}}`. Assim o desenho do job mostra a decisão, e o resultado de
# MAGIC cada teste fica guardado mesmo quando a gold não é publicada.
# MAGIC
# MAGIC Novo em relação ao Módulo 01: **T10**, valor de venda tem que ser maior que zero.

# COMMAND ----------

from datetime import datetime, timezone

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.text("execucao", "manual")
CAT, EXECUCAO = dbutils.widgets.get("catalogo"), dbutils.widgets.get("execucao")
spark.sql(f"USE CATALOG {CAT}")

G = "gold_candidata"
TESTES = [
    ("T01", "RN-07", "regra de negócio", "silver.eventos_pedido",
     "SELECT COUNT(*) FROM silver.eventos_pedido "
     "WHERE event_timestamp IS NULL OR order_id NOT IN (SELECT order_id FROM silver.pedidos)"),
    ("T02", "RN-01", "domínio", "silver.eventos_pedido",
     "SELECT COUNT(*) FROM silver.eventos_pedido "
     "WHERE status IS NULL OR status NOT IN ('criado', 'pago', 'enviado', 'entregue', 'cancelado')"),
    ("T03", "RN-02", "unicidade", "silver.eventos_pedido",
     "SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM silver.eventos_pedido"),
    ("T04", "RN-03", "unicidade", "silver.status_atual",
     "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM silver.status_atual"),
    ("T05", "RN-04", "regra de negócio", f"{G}.pedidos_concluidos",
     f"SELECT COUNT(*) FROM {G}.pedidos_concluidos g JOIN silver.status_atual s ON s.order_id = g.order_id "
     "WHERE s.status <> 'entregue'"),
    ("T06", "RN-05", "reconciliação", f"{G}.pedidos_concluidos",
     f"SELECT COUNT(*) FROM {G}.pedidos_concluidos g JOIN silver.pedidos p ON p.order_id = g.order_id "
     "WHERE g.valor_venda <> p.valor_liquido"),
    ("T07", "RN-06", "não nulo", f"{G}.vendas_por_regiao",
     f"SELECT COUNT(*) FROM {G}.vendas_por_regiao WHERE regiao IS NULL"),
    ("T08", "RN-05", "reconciliação", f"{G}.vendas_por_regiao",
     f"SELECT CASE WHEN ABS((SELECT SUM(valor_vendas) FROM {G}.vendas_por_regiao) "
     f"- (SELECT SUM(valor_venda) FROM {G}.pedidos_concluidos)) < 0.01 THEN 0 ELSE 1 END"),
    ("T09", "RN-04", "regressão", f"{G}.pedidos_concluidos",
     f"SELECT ABS(COUNT(*) - 1052) FROM {G}.pedidos_concluidos"),
    ("T10", "RN-05", "domínio", f"{G}.pedidos_concluidos",
     f"SELECT COUNT(*) FROM {G}.pedidos_concluidos WHERE valor_venda IS NULL OR valor_venda <= 0"),
]

spark.sql("""
CREATE TABLE IF NOT EXISTS qualidade.resultados_testes (
  execucao_id STRING, executado_em TIMESTAMP, teste STRING, regra STRING,
  tipo STRING, tabela STRING, linhas_ruins BIGINT, resultado STRING
) COMMENT 'Histórico dos testes de qualidade. Uma linha por teste por execução.'""")

# COMMAND ----------

agora = datetime.now(timezone.utc).replace(tzinfo=None)
linhas = []
for teste_id, regra, tipo, tabela, sql in TESTES:
    try:
        ruins = int(spark.sql(sql).first()[0])
    except Exception as e:
        print(f"{teste_id}: o SQL do teste quebrou → {type(e).__name__}: {(str(e).splitlines() or [''])[0][:120]}")
        ruins = -1
    linhas.append((f"job_{EXECUCAO}", agora, teste_id, regra, tipo, tabela, ruins, "OK" if ruins == 0 else "FALHOU"))

(spark.createDataFrame(linhas, "execucao_id string, executado_em timestamp, teste string, regra string, "
                               "tipo string, tabela string, linhas_ruins bigint, resultado string")
 .write.mode("append").saveAsTable("qualidade.resultados_testes"))

falhas = [l[2] for l in linhas if l[7] != "OK"]
for l in linhas:
    print(("✅ " if l[7] == "OK" else "❌ ") + f"{l[2]} {l[3]} {l[5]}: {l[6]} linha(s) ruim(ns)")

# O portão do job lê este valor: {{tasks.testes.values.testes_ok}}
dbutils.jobs.taskValues.set(key="testes_ok", value=not falhas)
dbutils.jobs.taskValues.set(key="testes_que_falharam", value=",".join(falhas))
dbutils.notebook.exit("todos os testes passaram" if not falhas else f"falharam: {falhas}")
