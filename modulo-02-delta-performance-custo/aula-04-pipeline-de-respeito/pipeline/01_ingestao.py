# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline · 1 · Ingestão
# MAGIC
# MAGIC **O que esta tarefa faz:** baixa as 4 tabelas da loja (API do Hugging Face ou plano B) para uma pasta **nova** da landing,
# MAGIC com `_manifesto.json` no fim, como na aula 2 do Módulo 01. Devolve para o job quantos eventos vieram.
# MAGIC
# MAGIC **Por quê:** é a mesma ingestão do Módulo 01, sem as células de demonstração. Código de pipeline faz uma coisa só,
# MAGIC para quando dá errado e diz por quê. Quem tenta de novo é o **job** (retentativas da tarefa), não o notebook inteiro.
# MAGIC
# MAGIC | Parâmetro do job | Valores |
# MAGIC |---|---|
# MAGIC | `catalogo` | o catálogo do lab (padrão `jornada_comercial`) |
# MAGIC | `fonte` | `api` (padrão) ou `plano_b` (arquivos do Módulo 01, sem internet) |
# MAGIC | `simular` | `nenhum`, `falha_api`, `valor_invalido` ou `fonte_vazia` (as provocações da aula 4) |

# COMMAND ----------

import json, os, re, time
from datetime import datetime, timezone
import requests

dbutils.widgets.text("catalogo", "jornada_comercial")
dbutils.widgets.text("dataset_hf", "trilhajornadadatabricks/loja-ficticia-jornada")
dbutils.widgets.dropdown("fonte", "api", ["api", "plano_b"])
dbutils.widgets.dropdown("simular", "nenhum", ["nenhum", "falha_api", "valor_invalido", "fonte_vazia"])
CAT, DATASET = dbutils.widgets.get("catalogo"), dbutils.widgets.get("dataset_hf")
FONTE, SIMULAR = dbutils.widgets.get("fonte"), dbutils.widgets.get("simular")

API = "https://datasets-server.huggingface.co/rows"
LANDING = f"/Volumes/{CAT}/raw/landing"
TAMANHO_PAGINA = 100
CABECALHOS = {"User-Agent": "jornada-dados-lab/1.0"}
COLUNAS_ESPERADAS = {
    "clientes": ["customer_id", "nome", "email", "telefone", "cidade", "uf", "cadastrado_em"],
    "produtos": ["product_id", "nome", "categoria", "preco"],
    "pedidos": ["order_id", "customer_id", "criado_em", "itens", "valor_bruto", "valor_liquido"],
    "eventos_pedido": ["event_id", "order_id", "status", "event_ts", "canal"],
}

# Quem fez o Módulo 01 já tem tudo isto; quem não fez, ganha agora.
spark.sql(f"CREATE CATALOG IF NOT EXISTS {CAT}")
for schema in ["raw", "bronze", "silver", "gold", "gold_candidata", "qualidade", "operacao"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CAT}.{schema}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CAT}.raw.landing")
print(f"Catálogo {CAT} · fonte {FONTE} · simular {SIMULAR}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Provocações (só quando o parâmetro `simular` pede)
# MAGIC
# MAGIC - `falha_api`: a **primeira** tentativa falha com um HTTP 503 de mentira. A tarefa tem retentativas no job: a segunda
# MAGIC   tentativa encontra a marca deixada pela primeira e segue normal. Sem retentativa configurada, o job fica vermelho.
# MAGIC - `fonte_vazia`: a fonte “não trouxe nada hoje”. A tarefa termina **verde**, com 0 linhas, e o resto do pipeline
# MAGIC   republica o último dado bom. É a quebra silenciosa da aula 3.

# COMMAND ----------

MARCA_FALHA = f"{LANDING}/_simulacao_falha_api"

def marca_recente():
    """A marca vale só para a execução atual: se sobrou de uma execução cancelada (mais de 10 min), é ignorada."""
    if not os.path.exists(MARCA_FALHA):
        return False
    criada = datetime.fromisoformat(open(MARCA_FALHA).read().strip())
    return (datetime.now(timezone.utc) - criada).total_seconds() < 600

if SIMULAR == "falha_api":
    if not marca_recente():
        open(MARCA_FALHA, "w").write(datetime.now(timezone.utc).isoformat())
        raise RuntimeError("HTTP 503 Service Unavailable (simulado): a API recusou a chamada. "
                           "Se a tarefa tiver retentativa, a próxima tentativa passa.")
    os.remove(MARCA_FALHA)
    print("Segunda tentativa: a API “voltou”. Seguindo com a carga normal.")

if SIMULAR == "fonte_vazia":
    dbutils.jobs.taskValues.set(key="linhas", value=0)
    dbutils.jobs.taskValues.set(key="carga_id", value="")
    dbutils.notebook.exit("Fonte vazia (simulado): nenhuma linha nova. A tarefa termina com sucesso, sem dado.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## A carga (mesma lógica do Módulo 01, aula 2)

# COMMAND ----------

def get_com_retry(params, tentativas=6, espera=2):
    """Falha temporária (429/5xx, timeout): espera e tenta de novo. Erro definitivo: para com mensagem clara."""
    for tentativa in range(1, tentativas + 1):
        aguardar = min(espera, 60)
        try:
            r = requests.get(API, params=params, headers=CABECALHOS, timeout=30)
            if r.status_code == 200:
                return r
            if r.status_code not in {429, 500, 502, 503, 504}:
                raise RuntimeError(f"Erro definitivo HTTP {r.status_code} em {params}: {r.text[:200]}")
            motivo = f"HTTP {r.status_code}"
            if r.status_code == 429:
                m = re.search(r"t=(\d+)", r.headers.get("RateLimit", ""))
                aguardar = int(m.group(1)) + 1 if m else 60
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            motivo = type(e).__name__
        if tentativa == tentativas:
            raise RuntimeError(f"Desisti após {tentativas} tentativas ({motivo}) em {params}")
        print(f"   {motivo} na tentativa {tentativa}/{tentativas}; nova tentativa em {aguardar}s")
        time.sleep(aguardar)
        espera *= 2


def gravar_paginas(tabela, carga_id, paginas_json, fonte, dataset):
    """Grava as páginas (como a API devolve) numa pasta nova e fecha com o manifesto."""
    pasta = f"{LANDING}/{tabela}/carga_{carga_id}"
    os.makedirs(pasta, exist_ok=True)
    inicio, linhas, total = datetime.now(timezone.utc), 0, None
    for i, corpo in enumerate(paginas_json):
        if total is None:
            total = corpo["num_rows_total"]
            faltando = [c for c in COLUNAS_ESPERADAS[tabela] if c not in [f["name"] for f in corpo["features"]]]
            if faltando:
                raise ValueError(f"{tabela}: a fonte mudou! Faltando: {faltando}")
        with open(f"{pasta}/pagina_{i:04d}.json", "w") as f:
            json.dump(corpo, f, ensure_ascii=False)
        linhas += len(corpo["rows"])
    if linhas != total:
        raise RuntimeError(f"{tabela}: vieram {linhas} linhas, a fonte diz {total}. Carga incompleta, sem manifesto.")
    with open(f"{pasta}/_manifesto.json", "w") as f:
        json.dump({"tabela": tabela, "carga_id": carga_id, "fonte": fonte, "dataset": dataset,
                   "paginas": i + 1, "linhas": linhas, "num_rows_total": total,
                   "inicio_utc": inicio.isoformat(), "fim_utc": datetime.now(timezone.utc).isoformat(),
                   "status": "completa"}, f, ensure_ascii=False, indent=2)
    return linhas


def paginas_da_api(tabela):
    offset, total = 0, None
    while total is None or offset < total:
        corpo = get_com_retry({"dataset": DATASET, "config": tabela, "split": "train",
                               "offset": offset, "length": TAMANHO_PAGINA}).json()
        total = corpo["num_rows_total"]
        yield corpo
        offset += TAMANHO_PAGINA
        time.sleep(1)  # respeitar o limite da API gratuita


def paginas_do_plano_b(tabela):
    # A pasta do Módulo 01 no mesmo repositório: <repo>/modulo-01-analytics-engineering/setup/plano_b
    origem = os.path.normpath(os.path.join(os.getcwd(), "../../../modulo-01-analytics-engineering/setup/plano_b"))
    features = json.load(open(f"{origem}/features.json"))[tabela]
    linhas = [json.loads(l) for l in open(f"{origem}/{tabela}.jsonl")]
    for offset in range(0, len(linhas), TAMANHO_PAGINA):
        yield {"features": features, "num_rows_total": len(linhas), "partial": False,
               "rows": [{"row_idx": offset + i, "row": r, "truncated_cells": []}
                        for i, r in enumerate(linhas[offset:offset + TAMANHO_PAGINA])]}


CARGA_ID = ("planob_" if FONTE == "plano_b" else "") + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
contagem = {}
for tabela in COLUNAS_ESPERADAS:
    paginas = paginas_do_plano_b(tabela) if FONTE == "plano_b" else paginas_da_api(tabela)
    contagem[tabela] = gravar_paginas(tabela, CARGA_ID, paginas, FONTE if FONTE == "plano_b" else API, DATASET)
    print(f"{tabela}: {contagem[tabela]} linhas")

# O job lê estes valores nas próximas tarefas: {{tasks.ingestao.values.linhas}}
dbutils.jobs.taskValues.set(key="linhas", value=contagem["eventos_pedido"])
dbutils.jobs.taskValues.set(key="carga_id", value=CARGA_ID)
dbutils.notebook.exit(f"Carga {CARGA_ID}: {contagem}")
