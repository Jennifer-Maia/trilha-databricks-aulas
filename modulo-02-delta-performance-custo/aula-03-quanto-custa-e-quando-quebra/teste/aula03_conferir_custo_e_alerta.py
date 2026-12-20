# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 3 · Teste: o custo tem resposta e a quebra silenciosa avisa alguém?
# MAGIC
# MAGIC | Teste | Pergunta | Pega qual erro |
# MAGIC |---|---|---|
# MAGIC | custo_diario | a view existe e tem dólar calculado? | `JOIN` com preço errado ou faltando |
# MAGIC | preço contado uma vez | o total da view bate com o consumo × preço vigente? | `JOIN` sem a janela de validade do preço |
# MAGIC | frescor | a view existe e mostra mais de 24 horas sem dado novo? | simulação não rodou |
# MAGIC | carga verde e vazia | o diário tem uma carga `SUCESSO` com 0 linhas? | simulação não rodou |
# MAGIC | alerta | existe um alerta ativo sobre `operacao.frescor` e ele está disparado? | alerta não criado ou condição errada |

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()

def total_view():
    return spark.sql("SELECT ROUND(SUM(usd_lista), 2) FROM operacao.custo_diario").first()[0]

def total_certo():
    return spark.sql("""
        SELECT ROUND(SUM(u.usage_quantity * p.pricing.default), 2)
        FROM system.billing.usage u JOIN system.billing.list_prices p
          ON u.sku_name = p.sku_name AND u.cloud = p.cloud AND u.usage_unit = p.usage_unit
         AND u.usage_end_time >= p.price_start_time
         AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
        WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS""").first()[0]

def alertas_do_frescor():
    return [a for a in w.api_client.do("GET", "/api/2.0/alerts").get("alerts", [])
            if a.get("lifecycle_state") == "ACTIVE"
            and f"{CAT}.operacao.frescor" in a.get("query_text", "")]

testes = [
    ("custo_diario", lambda: spark.table("operacao.custo_diario").where("usd_lista > 0").count() > 0),
    ("preço contado uma vez", lambda: abs(float(total_view()) - float(total_certo())) <= 0.01),
    ("frescor", lambda: spark.table("operacao.frescor").first()["horas_sem_dado_novo"] > 24),
    ("carga verde e vazia", lambda: spark.table("operacao.cargas_pedidos")
                                       .where("resultado = 'SUCESSO' AND linhas_novas = 0").count() > 0),
    ("alerta", lambda: any(a.get("evaluation", {}).get("state") == "TRIGGERED" for a in alertas_do_frescor())),
]

resultados, falhas = [], []
for nome, caso in testes:
    try:
        ok, msg = bool(caso()), ""
    except Exception as e:
        ok, msg = False, f"{type(e).__name__}: {(str(e).splitlines() or [''])[0][:150]}"
    resultados.append((nome, "OK" if ok else "FALHOU", msg))
    if not ok:
        falhas.append(nome)

display(spark.createDataFrame(resultados, "teste string, resultado string, detalhe string"))
assert not falhas, f"Testes que falharam: {falhas}"
print("✅ Aula 3 conferida.")
