# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 2 · Teste: as correções funcionaram, e cada uma pelo motivo certo?
# MAGIC
# MAGIC | Teste | Pergunta | Pega qual erro |
# MAGIC |---|---|---|
# MAGIC | otimizada | `eventos_pedido_otimizada` tem bem menos arquivos que a ruim? | `OPTIMIZE` não rodou |
# MAGIC | clustering | `eventos_pedido` tem Liquid Clustering por `event_timestamp`? | chave errada ou sem clustering |
# MAGIC | três medições | existem `antes`, `optimize` e `liquid` fora do cache? | algum passo pulado |
# MAGIC | OPTIMIZE não pula | a medição `optimize` pulou 0 arquivos? | medição feita na tabela errada |
# MAGIC | Liquid pula | a medição `liquid` pulou arquivos e leu menos de 20% dos bytes do antes? | clustering sem `OPTIMIZE` |

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

def detalhe(t):
    return spark.sql(f"DESCRIBE DETAIL performance.{t}").first()

def ultima(etapa):
    return spark.sql(f"SELECT * FROM performance.medicoes WHERE etapa = '{etapa}' AND NOT do_cache "
                     "ORDER BY medido_em DESC LIMIT 1").first()

testes = [
    ("otimizada", lambda: detalhe("eventos_pedido_otimizada").numFiles < detalhe("eventos_pedido_ruim").numFiles * 0.1),
    ("clustering", lambda: "event_timestamp" in detalhe("eventos_pedido").clusteringColumns),
    ("três medições", lambda: all(ultima(e) is not None for e in ["antes", "optimize", "liquid"])),
    ("OPTIMIZE não pula", lambda: ultima("optimize").arquivos_pulados == 0),
    ("Liquid pula", lambda: ultima("liquid").arquivos_pulados > 0 and ultima("liquid").mb_lidos < ultima("antes").mb_lidos * 0.2),
]

resultados, falhas = [], []
for nome, caso in testes:
    try:
        ok, msg = bool(caso()), ""
    except Exception as e:
        ok, msg = False, f"{type(e).__name__}: {str(e).splitlines()[0][:150]}"
    resultados.append((nome, "OK" if ok else "FALHOU", msg))
    if not ok:
        falhas.append(nome)

display(spark.createDataFrame(resultados, "teste string, resultado string, detalhe string"))
assert not falhas, f"Testes que falharam: {falhas}"
print("✅ Aula 2 conferida.")
