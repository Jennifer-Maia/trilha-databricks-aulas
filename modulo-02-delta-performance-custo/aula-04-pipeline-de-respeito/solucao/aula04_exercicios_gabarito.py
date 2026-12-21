# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 4 · Exercícios: um pipeline de respeito (gabarito)
# MAGIC
# MAGIC Este é o gabarito dos exercícios. Tente primeiro em `exercicio/aula04_exercicios`.
# MAGIC
# MAGIC | # | Exercício | Proteção |
# MAGIC |---|---|---|
# MAGIC | 1 | O teste que faltava (valor > 0) | portão de qualidade |
# MAGIC | 2 | Publicar duas vezes dá o mesmo resultado | idempotência |
# MAGIC | 3 | O histórico de execuções do job numa tabela | operação |
# MAGIC | 4 | Por que a última execução vermelha falhou | runbook |
# MAGIC
# MAGIC Escreva o código onde está ✏️ e rode a célula **Conferir**: ✅ certo, ❌ errado (com o motivo), ⏳ ainda não fez.
# MAGIC
# MAGIC Antes: o job criado e a aula 4 feita (pelo menos uma execução verde e uma vermelha).
# MAGIC O gabarito está em `solucao/aula04_exercicios_gabarito`.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

from databricks.sdk import WorkspaceClient
w = WorkspaceClient()
jobs = w.api_client.do("GET", "/api/2.2/jobs/list", query={"name": "jornada_pipeline_diario"}).get("jobs", [])
JOB_ID = jobs[0]["job_id"] if jobs else None
print("Job:", JOB_ID or "não encontrado (crie antes)")

def conferir(exercicio, casos):
    tudo_certo = True
    for descricao, teste in casos:
        try:
            ok, detalhe = bool(teste()), ""
        except Exception as e:
            ok, detalhe = False, f"  →  {type(e).__name__}: {(str(e).splitlines() or [''])[0][:150]}"
        print(("✅ " if ok else "❌ ") + descricao + detalhe)
        tudo_certo = tudo_certo and ok
    print(f"\n🎉 {exercicio}: tudo certo!" if tudo_certo else f"\n{exercicio}: ainda não. Releia a dica e tente de novo.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 1 · O teste que faltava
# MAGIC
# MAGIC Os testes do Módulo 01 não pegavam um valor de venda negativo se a contagem de pedidos continuasse certa.
# MAGIC Escreva `teste_valor_positivo(tabela)`, que devolve o **texto SQL** que conta as linhas ruins: `valor_venda` nulo ou
# MAGIC menor ou igual a zero. Zero linhas ruins = passou.
# MAGIC
# MAGIC **Dica:** `SELECT COUNT(*) FROM {tabela} WHERE ...`. Lembre do `NULL`: `NULL <= 0` não é verdadeiro.

# COMMAND ----------

def teste_valor_positivo(tabela):
    return f"SELECT COUNT(*) FROM {tabela} WHERE valor_venda IS NULL OR valor_venda <= 0"

# COMMAND ----------

def ruins_em(valores):
    linhas = ", ".join(f"({'NULL' if v is None else v})" for v in valores)
    spark.sql(f"SELECT CAST(col1 AS DECIMAL(10,2)) AS valor_venda FROM VALUES {linhas}").createOrReplaceTempView("cenario")
    return spark.sql(teste_valor_positivo("cenario")).first()[0]

if teste_valor_positivo is None:
    print("⏳ Exercício 1: escreva teste_valor_positivo.")
else:
    conferir("Exercício 1", [
        ("valores positivos → 0 linhas ruins", lambda: ruins_em([10.5, 99.9]) == 0),
        ("um valor negativo → 1 linha ruim", lambda: ruins_em([10.5, -10.5]) == 1),
        ("zero também é ruim", lambda: ruins_em([0, 5]) == 1),
        ("valor nulo também é ruim", lambda: ruins_em([None, 5]) == 1),
        ("a gold publicada passa no teste", lambda: spark.sql(teste_valor_positivo("gold.pedidos_concluidos")).first()[0] == 0),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 2 · Publicar duas vezes dá o mesmo resultado
# MAGIC
# MAGIC Um job pode rodar duas vezes no mesmo dia (alguém clicou em **Executar agora**, ou um reparo). A publicação precisa
# MAGIC ser **idempotente**: rodar de novo não pode somar em cima.
# MAGIC
# MAGIC 1. Crie a tabela de treino `gold.ex04_vendas` vazia, com o mesmo formato de `gold_candidata.vendas_por_regiao`
# MAGIC    (`CREATE OR REPLACE TABLE ... AS SELECT * FROM ... WHERE 1 = 0`).
# MAGIC 2. Escreva `publicar_ex04()`, que troca o conteúdo de `gold.ex04_vendas` pelo da candidata.
# MAGIC 3. Chame `publicar_ex04()` **duas vezes**.
# MAGIC
# MAGIC **Dica:** qual comando troca os dados sem recriar a tabela? Um `INSERT INTO` comum somaria as linhas.

# COMMAND ----------

spark.sql("CREATE OR REPLACE TABLE gold.ex04_vendas AS SELECT * FROM gold_candidata.vendas_por_regiao WHERE 1 = 0")

def publicar_ex04():
    spark.sql("INSERT OVERWRITE gold.ex04_vendas SELECT * FROM gold_candidata.vendas_por_regiao")

publicar_ex04()
publicar_ex04()

# COMMAND ----------

if publicar_ex04 is None or not spark.catalog.tableExists(f"{CAT}.gold.ex04_vendas"):
    print("⏳ Exercício 2: crie gold.ex04_vendas, escreva publicar_ex04 e chame duas vezes.")
else:
    candidata = spark.table("gold_candidata.vendas_por_regiao").count()
    conferir("Exercício 2", [
        ("depois de duas publicações, as linhas batem com a candidata (nada somado)",
         lambda: spark.table("gold.ex04_vendas").count() == candidata),
        ("o histórico mostra as duas publicações como escritas que substituem",
         lambda: spark.sql("DESCRIBE HISTORY gold.ex04_vendas")
                     .where("operation = 'WRITE' AND operationParameters.mode = 'Overwrite'").count() >= 2),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 3 · O histórico de execuções numa tabela
# MAGIC
# MAGIC Monte `operacao.ex04_execucoes` com uma linha por execução do job (as últimas 25), com as colunas `run_id`,
# MAGIC `resultado` (`SUCCESS`, `FAILED`...) e `tentativas_ingestao` (1 = passou de primeira).
# MAGIC
# MAGIC **Dica:** `w.api_client.do("GET", "/api/2.2/jobs/runs/list", query={"job_id": JOB_ID, "expand_tasks": "true", "limit": 25})`
# MAGIC devolve `runs`. Em cada `run`: `run["state"].get("result_state")` e, na tarefa `ingestao` de `run["tasks"]`,
# MAGIC `attempt_number` (começa em 0). Cuidado: quando a tarefa tenta de novo, **cada tentativa aparece como uma entrada**
# MAGIC em `run["tasks"]`; vale a maior. O `system.lakeflow.job_run_timeline` tem o mesmo, com atraso.

# COMMAND ----------

runs = w.api_client.do("GET", "/api/2.2/jobs/runs/list",
                       query={"job_id": JOB_ID, "expand_tasks": "true", "limit": 25}).get("runs", [])
linhas = []
for r in runs:
    # cada tentativa aparece como uma entrada em run["tasks"]: vale a maior
    tentativas = [t.get("attempt_number", 0) + 1 for t in r.get("tasks", []) if t["task_key"] == "ingestao"]
    linhas.append((r["run_id"], r["state"].get("result_state", r["state"]["life_cycle_state"]),
                   max(tentativas, default=0)))
(spark.createDataFrame(linhas, "run_id bigint, resultado string, tentativas_ingestao int")
 .write.mode("overwrite").saveAsTable("operacao.ex04_execucoes"))

# COMMAND ----------

if not spark.catalog.tableExists(f"{CAT}.operacao.ex04_execucoes"):
    print("⏳ Exercício 3: crie operacao.ex04_execucoes.")
else:
    t = spark.table("operacao.ex04_execucoes")
    conferir("Exercício 3", [
        ("tem as colunas run_id, resultado e tentativas_ingestao",
         lambda: {"run_id", "resultado", "tentativas_ingestao"} <= set(t.columns)),
        ("uma linha por execução", lambda: t.count() == t.select("run_id").distinct().count() > 0),
        ("aparece a execução que se recuperou sozinha (ingestão na 2ª tentativa)",
         lambda: t.where("resultado = 'SUCCESS' AND tentativas_ingestao >= 2").count() > 0),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 4 · Por que a última execução vermelha falhou?
# MAGIC
# MAGIC É a primeira pergunta do runbook. Ache, pela API, a execução mais recente com resultado `FAILED` **em alguma tarefa**
# MAGIC (o reparo pode ter deixado a execução verde no fim), e guarde:
# MAGIC
# MAGIC - `tarefa_que_falhou`: o `task_key` da tarefa que falhou;
# MAGIC - `motivo`: a mensagem dela (`state_message` da tarefa, ou `error` de `/api/2.2/jobs/runs/get-output?run_id=<run_id da tarefa>`).
# MAGIC
# MAGIC **Dica:** percorra `runs` do exercício 3 (ou chame de novo). Cada tarefa em `run["tasks"]` tem `state.result_state`
# MAGIC e o próprio `run_id`.

# COMMAND ----------

tarefa_que_falhou, motivo = None, None
runs = w.api_client.do("GET", "/api/2.2/jobs/runs/list",
                       query={"job_id": JOB_ID, "expand_tasks": "true", "limit": 25}).get("runs", [])
for r in runs:  # a API devolve da mais recente para a mais antiga
    # include_history traz as tentativas anteriores ao reparo (testado na Free Edition em 15/12)
    completa = w.api_client.do("GET", "/api/2.2/jobs/runs/get", query={"run_id": r["run_id"], "include_history": "true"})
    falhas = [t for t in completa.get("tasks", []) if t["state"].get("result_state") == "FAILED" and t["task_key"] != "ingestao"]
    if falhas:
        tarefa_que_falhou = falhas[0]["task_key"]
        saida = w.api_client.do("GET", "/api/2.2/jobs/runs/get-output", query={"run_id": falhas[0]["run_id"]})
        motivo = saida.get("error") or falhas[0]["state"].get("state_message", "")
        break
print(tarefa_que_falhou, "→", motivo)

# COMMAND ----------

if tarefa_que_falhou is None:
    print("⏳ Exercício 4: ache a tarefa que falhou e o motivo (rode a provocação valor_invalido antes).")
else:
    conferir("Exercício 4", [
        ("a tarefa que falhou é a barrar (o portão fechou)", lambda: tarefa_que_falhou == "barrar"),
        ("o motivo cita o portão e os testes", lambda: "Portão fechado" in (motivo or "") and "T10" in (motivo or "")),
    ])
    print("Com a tarefa e o motivo, o runbook já sabe o caminho: olhar qualidade.resultados_testes, corrigir e reparar.")
