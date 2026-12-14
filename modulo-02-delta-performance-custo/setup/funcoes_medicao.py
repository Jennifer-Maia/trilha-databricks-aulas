# Databricks notebook source
# MAGIC %md
# MAGIC # Funções de medição (usadas pelas aulas com `%run`)
# MAGIC
# MAGIC Não precisa abrir este notebook: as aulas chamam com `%run ../setup/funcoes_medicao`.
# MAGIC
# MAGIC **O que ele faz:** roda a **consulta de referência** no SQL warehouse e busca, no histórico de consultas,
# MAGIC os mesmos números que aparecem no **Query Profile**: arquivos lidos, arquivos pulados e bytes lidos.
# MAGIC Depois guarda tudo em `performance.medicoes`.
# MAGIC
# MAGIC **Por que no warehouse:** é onde o painel roda, e é onde o Databricks registra essas métricas por consulta
# MAGIC ([Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile)).
# MAGIC
# MAGIC **E o cache?** Se a mesma consulta roda de novo e a tabela não mudou, o resultado pode vir pronto do
# MAGIC **cache de resultado**, com 0 arquivos lidos. No editor SQL, desliga-se com `SET use_cached_result = false`
# MAGIC ([Query caching](https://docs.databricks.com/aws/en/sql/user/queries/query-caching)). Aqui, a consulta vai
# MAGIC pela API, sem sessão para guardar esse `SET`; por isso a função acrescenta `AND rand() >= 0`, uma condição sempre
# MAGIC verdadeira, mas que muda a cada execução, e o Databricks não reaproveita resultado que depende dela
# MAGIC (testado em 07/12/2026). O filtro por data continua sendo usado para pular arquivos.

# COMMAND ----------

import time
from datetime import datetime, timezone
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import QueryFilter, StatementState

_w = WorkspaceClient()

# A pergunta de negócio do painel: vendas por região na última semana, só eventos 'entregue'.
CONSULTA_REFERENCIA = """SELECT regiao,
       ROUND(SUM(valor_liquido), 2) AS vendas,
       COUNT(*)                     AS eventos
FROM {tabela}
WHERE event_timestamp >= TIMESTAMP'2026-11-23'
  AND status = 'entregue'{extra}
GROUP BY regiao
ORDER BY regiao"""


def _warehouse_id():
    whs = list(_w.warehouses.list())
    if not whs:
        raise RuntimeError("Nenhum SQL warehouse encontrado. Na Free Edition existe um: confira em SQL > SQL Warehouses.")
    return whs[0].id


def _metricas(statement_id, tentativas=30):
    """Busca as métricas da consulta no histórico. Elas podem levar alguns segundos para aparecer."""
    for _ in range(tentativas):
        resp = _w.query_history.list(filter_by=QueryFilter(statement_ids=[statement_id]), include_metrics=True)
        for q in (resp.res or []):
            m = q.metrics
            if m is not None and (m.read_files_count is not None or m.result_from_cache):
                return q, m
        time.sleep(2)
    raise RuntimeError("As métricas da consulta não apareceram no histórico. Rode a célula de novo.")


def medir(tabela, etapa, sem_cache=True, guardar=True):
    """Roda a consulta de referência em <catálogo>.performance.<tabela> e devolve (e guarda) as métricas."""
    nome = f"{CAT}.performance.{tabela}"
    sql = CONSULTA_REFERENCIA.format(tabela=nome, extra="\n  AND rand() >= 0" if sem_cache else "")
    r = _w.statement_execution.execute_statement(warehouse_id=_warehouse_id(), statement=sql, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        r = _w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"A consulta falhou: {r.status.error.message if r.status.error else r.status.state}")

    q, m = _metricas(r.statement_id)
    det = spark.sql(f"DESCRIBE DETAIL {nome}").first()
    versao = spark.sql(f"DESCRIBE HISTORY {nome} LIMIT 1").first()["version"]
    linha = {
        "medido_em": datetime.now(timezone.utc),
        "etapa": etapa,
        "tabela": tabela,
        "versao_tabela": int(versao),
        "arquivos_tabela": int(det.numFiles),
        "arquivos_lidos": int(m.read_files_count or 0),
        "arquivos_pulados": int(m.pruned_files_count or 0),
        "mb_lidos": round((m.read_bytes or 0) / 1e6, 1),
        "tempo_ms": int(q.duration or m.total_time_ms or 0),
        "do_cache": bool(m.result_from_cache),
        "query_id": r.statement_id,
    }
    if guardar:
        spark.createDataFrame([linha], spark.table(f"{CAT}.performance.medicoes").schema) \
             .write.mode("append").saveAsTable(f"{CAT}.performance.medicoes")
    aviso = "  ⚠️ veio do CACHE: não vale como medição" if linha["do_cache"] else ""
    print(f"[{etapa}] {tabela}: {linha['arquivos_lidos']} arquivos lidos · {linha['arquivos_pulados']} pulados · "
          f"{linha['mb_lidos']} MB · {linha['tempo_ms']} ms{aviso}")
    return linha


def estatisticas_por_arquivo(tabela):
    """Menor e maior data de cada arquivo: a mesma informação que o _delta_log guarda e que o data skipping usa."""
    return spark.sql(f"""
        SELECT _metadata.file_name AS arquivo,
               MIN(event_timestamp) AS menor_data,
               MAX(event_timestamp) AS maior_data,
               COUNT(*)             AS linhas
        FROM {CAT}.performance.{tabela}
        GROUP BY _metadata.file_name
        ORDER BY menor_data""")


def arquivos_que_nao_da_para_pular(tabela, desde="2026-11-23"):
    """Quantos arquivos PODEM ter dado da última semana, pela maior data de cada um."""
    return estatisticas_por_arquivo(tabela).where(f"maior_data >= TIMESTAMP'{desde}'").count()

print("Funções prontas: medir(tabela, etapa), estatisticas_por_arquivo(tabela), arquivos_que_nao_da_para_pular(tabela)")
