# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 4 · Projeto final: um pipeline de respeito
# MAGIC
# MAGIC **O que esta etapa faz:** roda o job `jornada_pipeline_diario` (que você montou na interface, ou com `job/criar_job`)
# MAGIC e depois **quebra o pipeline de três jeitos**, para ver cada proteção funcionar:
# MAGIC
# MAGIC | Provocação (`simular`) | O que acontece | Quem pega |
# MAGIC |---|---|---|
# MAGIC | `falha_api` | a API recusa a primeira chamada | a **retentativa** da tarefa de ingestão |
# MAGIC | `valor_invalido` | entra um pedido com valor negativo | o **portão**: a gold publicada não muda; o job fica vermelho e avisa |
# MAGIC | `fonte_vazia` | a carga roda verde, mas sem dado | o **alerta de frescor** da aula 3 |
# MAGIC
# MAGIC **Por quê:** um pipeline não é bom porque funciona no dia bom. É bom porque, no dia ruim, ou se recupera sozinho,
# MAGIC ou para no lugar certo e chama alguém.
# MAGIC
# MAGIC ```
# MAGIC ingestao (3 tentativas) → transformacao → testes → portao ─┬─ true  → publicar (gold + diário de cargas)
# MAGIC                                                           └─ false → barrar (falha de propósito → e-mail)
# MAGIC ```
# MAGIC
# MAGIC Antes: o job criado (Passo 1 do README). Cada execução leva alguns minutos (a ingestão pela API é a parte lenta).

# COMMAND ----------

import time
from databricks.sdk import WorkspaceClient

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

w = WorkspaceClient()
NOME_JOB = "jornada_pipeline_diario"
jobs = w.api_client.do("GET", "/api/2.2/jobs/list", query={"name": NOME_JOB}).get("jobs", [])
assert jobs, f"Não achei o job {NOME_JOB}. Crie pela interface (README, Passo 1) ou rode job/criar_job."
JOB_ID = jobs[0]["job_id"]
print(f"Job {NOME_JOB}: id {JOB_ID}")

# COMMAND ----------

def rodar(simular="nenhum", fonte="api"):
    """Dispara o job com os parâmetros e espera terminar."""
    run_id = w.api_client.do("POST", "/api/2.2/jobs/run-now", body={
        "job_id": JOB_ID, "job_parameters": {"catalogo": CAT, "simular": simular, "fonte": fonte}})["run_id"]
    print(f"Execução {run_id} (simular={simular}) disparada. Esperando...")
    return esperar(run_id)

def esperar(run_id):
    while True:
        run = w.api_client.do("GET", "/api/2.2/jobs/runs/get", query={"run_id": run_id})
        if run["state"]["life_cycle_state"] in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR"):
            return run
        time.sleep(15)

def resumo(run):
    """Uma linha por tarefa: resultado e em qual tentativa terminou."""
    print(f"Execução {run['run_id']}: {run['state'].get('result_state')}  ({run.get('run_page_url', '')})")
    for t in sorted(run["tasks"], key=lambda t: t.get("start_time", 0)):
        estado = t["state"].get("result_state", t["state"]["life_cycle_state"])
        tentativa = f" · tentativa {t.get('attempt_number', 0) + 1}" if t.get("attempt_number") else ""
        print(f"   {t['task_key']:<14} {estado}{tentativa}")

def versao_gold():
    return spark.sql("DESCRIBE HISTORY gold.vendas_por_regiao LIMIT 1").first()["version"]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · O dia bom
# MAGIC
# MAGIC Tudo verde: a ingestão baixa, a transformação monta a **gold candidata**, os testes passam, o portão abre e a tarefa
# MAGIC `publicar` troca a gold e anota a carga no diário. A tarefa `barrar` aparece como **pulada** (excluded).

# COMMAND ----------

run = rodar("nenhum")
resumo(run)
display(spark.sql("SELECT * FROM operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 3"))
print("Versão atual da gold.vendas_por_regiao:", versao_gold())

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · Provocação 1: a API recusa a primeira chamada
# MAGIC
# MAGIC A ingestão falha de propósito na primeira tentativa. A tarefa está configurada com **2 retentativas** e 30 segundos
# MAGIC de espera: o job tenta de novo sozinho, e a segunda tentativa passa. Ninguém precisa acordar.
# MAGIC Doc: [retentativas](https://docs.databricks.com/aws/en/jobs/configure-task).

# COMMAND ----------

run = rodar("falha_api")
resumo(run)

# COMMAND ----------

# MAGIC %md
# MAGIC Repare na linha `ingestao`: terminou com sucesso **na tentativa 2**. Na página da execução, a tarefa mostra as duas
# MAGIC tentativas; a primeira com o erro `HTTP 503 (simulado)`.
# MAGIC
# MAGIC **Retentativa não conserta erro de código.** Ela serve para falha **temporária** (rede, API fora do ar, limite de
# MAGIC chamadas). Um erro de lógica falha igual nas três tentativas, só que três vezes mais devagar.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · Provocação 2: um pedido com valor inválido
# MAGIC
# MAGIC Entra na gold candidata um pedido repetido com **valor negativo**. Antes de rodar, guarde a versão da gold publicada.

# COMMAND ----------

antes = versao_gold()
run_ruim = rodar("valor_invalido")
resumo(run_ruim)
print(f"\nVersão da gold antes: {antes} · depois: {versao_gold()}")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT teste, regra, tabela, linhas_ruins, resultado
# MAGIC FROM qualidade.resultados_testes
# MAGIC WHERE execucao_id = (SELECT max_by(execucao_id, executado_em) FROM qualidade.resultados_testes)
# MAGIC   AND resultado <> 'OK'

# COMMAND ----------

# MAGIC %md
# MAGIC - **T06** (valor da gold = valor da silver), **T09** (regressão: 1.052 pedidos) e **T10** (valor maior que zero) pegaram o erro.
# MAGIC - O portão deu `false`: `publicar` foi pulada e `barrar` falhou de propósito. O job ficou **vermelho** e o e-mail de
# MAGIC   falha saiu.
# MAGIC - A versão da gold **não mudou**: o painel da Marina continua com o último dado bom.
# MAGIC
# MAGIC ### Erro de propósito · E se o portão não falhasse?
# MAGIC
# MAGIC Se `barrar` não existisse, o portão só pularia `publicar` e o job terminaria **verde**, com a gold velha. Ninguém seria
# MAGIC avisado: a quebra silenciosa da aula 3, criada pelo próprio portão. Proteção que não avisa vira problema escondido.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 4 · Corrigir e **reparar** a execução
# MAGIC
# MAGIC A fonte foi corrigida (aqui: `simular = nenhum`). Em vez de rodar tudo de novo, **reparamos** a execução que falhou:
# MAGIC roda de novo a partir da `transformacao`, e só o que depende dela. A ingestão, que deu certo, **não** roda de novo.
# MAGIC Doc: [reparar execução](https://docs.databricks.com/aws/en/jobs/repair-job-failures).
# MAGIC
# MAGIC Na interface: abra a execução vermelha → **Reparar execução** → marque a partir de `transformacao` → troque o
# MAGIC parâmetro `simular` para `nenhum`.

# COMMAND ----------

estado = w.api_client.do("GET", "/api/2.2/jobs/runs/get", query={"run_id": run_ruim["run_id"]})["state"]
if estado.get("result_state") == "SUCCESS":
    print("Esta execução já foi reparada (está verde). Mostrando o resultado:")
else:
    w.api_client.do("POST", "/api/2.2/jobs/runs/repair", body={
        "run_id": run_ruim["run_id"],
        "rerun_tasks": ["transformacao"],
        "rerun_dependent_tasks": True,
        "job_parameters": {"catalogo": CAT, "simular": "nenhum", "fonte": "api"},
    })
run_reparado = esperar(run_ruim["run_id"])
resumo(run_reparado)
print(f"\nVersão da gold agora: {versao_gold()} (publicada pelo reparo)")

# COMMAND ----------

# MAGIC %md
# MAGIC A mesma execução agora tem um **histórico de reparo**: a primeira tentativa vermelha continua registrada, e o resultado
# MAGIC final é verde. A ingestão não rodou de novo (olhe os horários das tarefas na página da execução).

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 5 · Provocação 3: a carga verde sem dado
# MAGIC
# MAGIC A fonte não traz nada. A ingestão termina com sucesso e 0 linhas, a transformação refaz tudo com a última carga boa,
# MAGIC os testes passam, a gold é publicada (igual) e o diário anota **0 linhas novas**. Job verde.

# COMMAND ----------

run = rodar("fonte_vazia")
resumo(run)
display(spark.sql("SELECT * FROM operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 3"))
display(spark.sql("SELECT * FROM operacao.frescor"))

# COMMAND ----------

# MAGIC %md
# MAGIC O job não tem como saber que “0 linhas” é problema: para ele, o código rodou. Quem sabe é o diário de cargas.
# MAGIC `ultima_carga` é agora; `ultima_carga_com_dado` continua sendo a do Passo 4. Se amanhã a fonte vier vazia de novo,
# MAGIC passam 24 horas e o **alerta de frescor da aula 3** dispara. As duas proteções se completam:
# MAGIC
# MAGIC | Quebra | Proteção |
# MAGIC |---|---|
# MAGIC | código falhou (job vermelho) | notificação de falha do job |
# MAGIC | dado não chegou (job verde) | alerta de frescor |

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 6 · Quanto custa o pipeline
# MAGIC
# MAGIC O consumo do job aparece em `system.billing.usage` pelo nome (com atraso de horas, como na aula 3).

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT usage_date, COUNT(DISTINCT usage_metadata.job_run_id) AS execucoes, ROUND(SUM(usage_quantity), 3) AS dbus
# MAGIC FROM system.billing.usage
# MAGIC WHERE usage_metadata.job_name = 'jornada_pipeline_diario'
# MAGIC GROUP BY ALL
# MAGIC ORDER BY usage_date DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 7 · E a manutenção (`OPTIMIZE`, `VACUUM`)?
# MAGIC
# MAGIC As tabelas deste pipeline são pequenas e gerenciadas pelo Unity Catalog. Com a **Predictive Optimization** ligada
# MAGIC (o padrão, fora do schema `performance` do lab), a plataforma decide quando compactar e limpar. Não colocamos uma
# MAGIC tarefa de manutenção no job: ela gastaria todo dia, mesmo sem precisar.
# MAGIC
# MAGIC Uma tarefa de manutenção faz sentido quando a Predictive Optimization não está disponível ou quando você precisa
# MAGIC controlar o horário (por exemplo, depois da carga, antes do painel abrir). Esse é o desafio extra 1 do README.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint
# MAGIC
# MAGIC - [ ] O job tem 6 tarefas, retentativa na ingestão, portão `If/else`, agenda diária e e-mail de falha.
# MAGIC - [ ] Uma execução verde que se recuperou sozinha (`falha_api`, ingestão na tentativa 2).
# MAGIC - [ ] Uma execução vermelha (`valor_invalido`) que **não** mudou a gold, reparada até ficar verde.
# MAGIC - [ ] Uma carga verde com 0 linhas no diário (`fonte_vazia`).
# MAGIC
# MAGIC Conferir tudo de uma vez: `teste/aula04_conferir_pipeline`.
# MAGIC
# MAGIC **Depois do módulo:** pause a agenda do job (botão **Pausar** na página do job). Rodando todo dia, ele consome a cota
# MAGIC diária da Free Edition.
