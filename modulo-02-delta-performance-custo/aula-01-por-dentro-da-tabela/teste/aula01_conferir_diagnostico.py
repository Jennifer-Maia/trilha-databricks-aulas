# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 1 · Teste: o diagnóstico do antes está certo?
# MAGIC
# MAGIC Confere o que a aula 1 deixou pronto. Se algo falhar, o notebook termina em vermelho e diz o quê.
# MAGIC
# MAGIC | Teste | Pergunta | Pega qual erro |
# MAGIC |---|---|---|
# MAGIC | tabela ruim | `performance.eventos_pedido_ruim` existe com milhares de arquivos? | setup não rodou, ou a tabela foi otimizada sozinha |
# MAGIC | proteções desligadas | `autoCompact` e `optimizeWrite` estão `false`? | setup alterado |
# MAGIC | medição do antes | existe uma linha `antes` em `performance.medicoes`, fora do cache? | Passo 5 não rodou |
# MAGIC | leu tudo | a medição leu todos os arquivos e não pulou nenhum? | medição feita em outra tabela |
# MAGIC | cargas pequenas | a tabela com proteção tem `OPTIMIZE` automático e a sem proteção não? | Passo 3 não rodou |

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

def um(sql):
    return spark.sql(sql).first()[0]

def otimizacoes(t):
    return spark.sql(f"DESCRIBE HISTORY performance.{t}").where("operation = 'OPTIMIZE'").count()

def detalhe(t):
    return spark.sql(f"DESCRIBE DETAIL performance.{t}").first()

ANTES = ("SELECT * FROM performance.medicoes WHERE etapa = 'antes' AND NOT do_cache "
         "ORDER BY medido_em DESC LIMIT 1")

testes = [
    ("tabela ruim", lambda: detalhe("eventos_pedido_ruim").numFiles >= 1000),
    ("proteções desligadas", lambda: detalhe("eventos_pedido_ruim").properties.get("delta.autoOptimize.autoCompact") == "false"
        and detalhe("eventos_pedido_ruim").properties.get("delta.autoOptimize.optimizeWrite") == "false"),
    ("medição do antes", lambda: spark.sql(ANTES).count() == 1),
    ("leu tudo", lambda: (lambda r: r.arquivos_pulados == 0 and r.arquivos_lidos == r.arquivos_tabela)(spark.sql(ANTES).first())),
    ("cargas pequenas", lambda: otimizacoes("cargas_com_protecao") > 0 and otimizacoes("cargas_sem_protecao") == 0),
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
print("✅ Aula 1 conferida.")
