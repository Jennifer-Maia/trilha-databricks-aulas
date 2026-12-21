# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 4 · Teste: o pipeline aguenta o dia ruim?
# MAGIC
# MAGIC | Teste | Pergunta | Pega qual erro |
# MAGIC |---|---|---|
# MAGIC | desenho | o job tem ingestão → transformação → testes → portão → publicar/barrar? | tarefa faltando ou dependência errada |
# MAGIC | retentativa | a ingestão tem pelo menos 1 retentativa? | sem retentativa, a API instável derruba o job |
# MAGIC | agenda e aviso | o job tem agenda e e-mail de falha? | pipeline que ninguém roda ou ninguém vê falhar |
# MAGIC | recuperou sozinho | alguma execução terminou verde com a ingestão na 2ª tentativa? | provocação 1 não rodou |
# MAGIC | portão segurou | alguma rodada de testes falhou e, mesmo assim, a gold continua com 1.052 pedidos e nenhum valor ≤ 0? | gold publicada sem portão |
# MAGIC | carga vazia anotada | o diário tem uma carga do job com `SUCESSO` e 0 linhas? | provocação 3 não rodou |
# MAGIC | gold certa | a gold publicada bate com o contrato (1.052)? | publicação quebrada |

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()
jobs = w.api_client.do("GET", "/api/2.2/jobs/list", query={"name": "jornada_pipeline_diario"}).get("jobs", [])
config = w.api_client.do("GET", "/api/2.2/jobs/get", query={"job_id": jobs[0]["job_id"]})["settings"] if jobs else {}
tarefas = {t["task_key"]: t for t in config.get("tasks", [])}

def deps(chave):
    return {(d["task_key"], d.get("outcome")) for d in tarefas[chave].get("depends_on", [])}

def execucoes():
    runs = w.api_client.do("GET", "/api/2.2/jobs/runs/list",
                           query={"job_id": jobs[0]["job_id"], "expand_tasks": "true", "limit": 25}).get("runs", [])
    return runs

def recuperou_sozinho():
    return any(r["state"].get("result_state") == "SUCCESS"
               and any(t["task_key"] == "ingestao" and t.get("attempt_number", 0) >= 1 for t in r.get("tasks", []))
               for r in execucoes())

testes = [
    ("desenho", lambda: {"ingestao", "transformacao", "testes", "portao", "publicar", "barrar"} <= set(tarefas)
                        and "condition_task" in tarefas["portao"]
                        and ("portao", "true") in deps("publicar") and ("portao", "false") in deps("barrar")),
    ("retentativa", lambda: tarefas["ingestao"].get("max_retries", 0) >= 1),
    ("agenda e aviso", lambda: "schedule" in config and bool(config.get("email_notifications", {}).get("on_failure"))),
    ("recuperou sozinho", recuperou_sozinho),
    ("portão segurou", lambda: spark.sql("SELECT COUNT(*) FROM qualidade.resultados_testes "
                                         "WHERE execucao_id LIKE 'job_%' AND resultado = 'FALHOU'").first()[0] > 0
                               and spark.sql("SELECT COUNT(*) FROM gold.pedidos_concluidos WHERE valor_venda <= 0").first()[0] == 0),
    ("carga vazia anotada", lambda: spark.sql("SELECT COUNT(*) FROM operacao.cargas_pedidos "
                                              "WHERE origem = 'job' AND resultado = 'SUCESSO' AND linhas_novas = 0").first()[0] > 0),
    ("gold certa", lambda: spark.table("gold.pedidos_concluidos").count() == 1052),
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
print("✅ Aula 4 conferida.")
