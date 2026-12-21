# Databricks notebook source
# MAGIC %md
# MAGIC # Criar (ou recriar) o job `jornada_pipeline_diario` pelo código
# MAGIC
# MAGIC **O que esta etapa faz:** lê a definição do job em `jornada_pipeline_diario.json` (nesta pasta), troca o catálogo, o seu
# MAGIC e-mail e o caminho dos notebooks, e cria o job pela API. Se já existir um job com esse nome, ele é **atualizado**
# MAGIC (não cria outro).
# MAGIC
# MAGIC **Quando usar:** na aula, montamos o job pela interface, que é o que a prova cobra. Este notebook serve para quem se
# MAGIC perdeu na interface, quer refazer rápido, ou quer ver o job inteiro escrito num lugar só (o JSON é exatamente o que a
# MAGIC interface mostra em **Ver como código**). Doc: [Jobs API](https://docs.databricks.com/api/workspace/jobs).
# MAGIC
# MAGIC Bundles (Declarative Automation Bundles) fazem isso de forma versionada; ficam para a trilha de 2027.

# COMMAND ----------

import json, os
from databricks.sdk import WorkspaceClient

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")

w = WorkspaceClient()
email = w.current_user.me().user_name
aqui = os.getcwd()                                   # /Workspace/.../aula-04-pipeline-de-respeito/job
pasta_pipeline = os.path.normpath(os.path.join(aqui, "../pipeline")).removeprefix("/Workspace")

texto = open(os.path.join(aqui, "jornada_pipeline_diario.json")).read()
texto = texto.replace("__CATALOGO__", CAT).replace("__EMAIL__", email).replace("__PASTA__", pasta_pipeline)
definicao = json.loads(texto)
print(f"Notebooks em: {pasta_pipeline}\nE-mail de falha: {email}\nCatálogo: {CAT}")

# COMMAND ----------

existentes = [j for j in w.api_client.do("GET", "/api/2.2/jobs/list", query={"name": definicao["name"]}).get("jobs", [])]
if existentes:
    job_id = existentes[0]["job_id"]
    w.api_client.do("POST", "/api/2.2/jobs/reset", body={"job_id": job_id, "new_settings": definicao})
    print(f"Job atualizado: {definicao['name']} (id {job_id})")
else:
    job_id = w.api_client.do("POST", "/api/2.2/jobs/create", body=definicao)["job_id"]
    print(f"Job criado: {definicao['name']} (id {job_id})")

host = w.config.host.rstrip("/")
displayHTML(f'<a href="{host}/jobs/{job_id}" target="_blank">Abrir o job {definicao["name"]}</a>')
