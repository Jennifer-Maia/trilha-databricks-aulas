# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 1 · Por dentro da tabela: por que ela ficou lenta
# MAGIC
# MAGIC **O que esta etapa faz:** abre a tabela `performance.eventos_pedido_ruim` por dentro (arquivos, histórico,
# MAGIC estatísticas de cada arquivo), mede a **consulta de referência** e grava o diagnóstico do **antes** em
# MAGIC `performance.medicoes`.
# MAGIC
# MAGIC **Por quê:** a gerente pediu “uma resposta com números, não ‘agora está melhor’”. Antes de corrigir qualquer
# MAGIC coisa, a gente precisa saber **por que** a consulta é lenta e ter um número para comparar depois.
# MAGIC
# MAGIC | Pergunta da aula | Onde a resposta aparece |
# MAGIC |---|---|
# MAGIC | Como a tabela está guardada? | `DESCRIBE DETAIL` (Passo 1) |
# MAGIC | Como ela chegou nesse estado? | `DESCRIBE HISTORY` e o teste das cargas pequenas (Passos 2 e 3) |
# MAGIC | Por que a consulta não pula nada? | estatísticas de cada arquivo (Passo 4) |
# MAGIC | Quanto a consulta lê hoje? | medição + Query Profile (Passos 5 e 6) |
# MAGIC
# MAGIC Antes: rode `setup/01_criar_ambiente` com o mesmo catálogo.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 0 · Parâmetros e funções de medição

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")
print(f"Catálogo: {CAT}")

# COMMAND ----------

# MAGIC %run ../../setup/funcoes_medicao

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 1 · Como a tabela está guardada: `DESCRIBE DETAIL`
# MAGIC
# MAGIC Uma tabela Delta é uma pasta com **arquivos Parquet** (os dados) e uma subpasta **`_delta_log`** (o diário de bordo).
# MAGIC O `DESCRIBE DETAIL` resume o estado atual: quantos arquivos, quanto ocupam, quais propriedades.

# COMMAND ----------

# MAGIC %sql
# MAGIC DESCRIBE DETAIL performance.eventos_pedido_ruim

# COMMAND ----------

d = spark.sql("DESCRIBE DETAIL performance.eventos_pedido_ruim").first()
print(f"Arquivos: {d.numFiles:,}".replace(",", "."))
print(f"Tamanho:  {d.sizeInBytes / 1e9:.2f} GB")
print(f"Média:    {d.sizeInBytes / d.numFiles / 1e6:.2f} MB por arquivo")
print("Proteções:", {k: v for k, v in d.properties.items() if "autoOptimize" in k})

# COMMAND ----------

# MAGIC %md
# MAGIC Esperado (200 milhões): **4.000 arquivos**, ~2,6 GB, **~0,65 MB por arquivo**, e as duas proteções `false`.
# MAGIC Para comparar: depois de otimizada (aula 2), a mesma tabela fica com dezenas de arquivos de ~64 MB.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 2 · Como ela chegou nesse estado: `DESCRIBE HISTORY`
# MAGIC
# MAGIC Cada escrita vira uma **versão** no `_delta_log`. Você já usou isso no Módulo 01 para voltar no tempo;
# MAGIC aqui o interesse é outro: o `operationMetrics` mostra **quantos arquivos** cada escrita criou.

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT version, timestamp, operation,
# MAGIC        operationMetrics.numFiles       AS arquivos_escritos,
# MAGIC        operationMetrics.numOutputRows  AS linhas
# MAGIC FROM (DESCRIBE HISTORY performance.eventos_pedido_ruim)
# MAGIC ORDER BY version

# COMMAND ----------

# MAGIC %md
# MAGIC Uma escrita só, com 4.000 arquivos: no setup, simulamos **milhares de cargas pequenas** de uma vez.
# MAGIC Na vida real, isso nasce de cargas frequentes com pouco dado cada uma. É o que o Passo 3 mostra.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 3 · O Databricks já se protege (e por que desligamos)
# MAGIC
# MAGIC Duas tabelas recebem **as mesmas 40 cargas pequenas**. Numa, as proteções contra arquivos pequenos estão ligadas
# MAGIC (o padrão); na outra, desligadas. Doc: [tamanho de arquivo](https://docs.databricks.com/aws/en/delta/tune-file-size).

# COMMAND ----------

CARGAS = 40
# Uma amostra pequena para as cargas: ler a tabela grande 40 vezes seria lento (ela é justamente a tabela ruim).
spark.sql("CREATE OR REPLACE TABLE performance.amostra_cargas AS SELECT * FROM performance.eventos_pedido_ruim WHERE event_id < 200000")
ORIGEM = "performance.amostra_cargas"

spark.sql(f"CREATE OR REPLACE TABLE performance.cargas_com_protecao AS SELECT * FROM {ORIGEM} LIMIT 0")
spark.sql(f"""CREATE OR REPLACE TABLE performance.cargas_sem_protecao
              TBLPROPERTIES ('delta.autoOptimize.autoCompact'='false', 'delta.autoOptimize.optimizeWrite'='false')
              AS SELECT * FROM {ORIGEM} LIMIT 0""")

for i in range(1, CARGAS + 1):
    for t in ["performance.cargas_com_protecao", "performance.cargas_sem_protecao"]:
        spark.sql(f"INSERT INTO {t} SELECT * FROM {ORIGEM} WHERE event_id % {CARGAS} = {i - 1}")
print(f"{CARGAS} cargas pequenas em cada tabela.")

# COMMAND ----------

def resumo_cargas(tabela):
    arquivos = spark.sql(f"DESCRIBE DETAIL {tabela}").first().numFiles
    automaticos = spark.sql(f"DESCRIBE HISTORY {tabela}").where("operation = 'OPTIMIZE'").count()
    return arquivos, automaticos

display(spark.createDataFrame(
    [(nome, *resumo_cargas(f"performance.cargas_{sufixo}")) for nome, sufixo in
     [("com proteção", "com_protecao"), ("sem proteção", "sem_protecao")]],
    "tabela string, arquivos long, optimize_automaticos long"))

# COMMAND ----------

# MAGIC %md
# MAGIC Com proteção: o histórico mostra `OPTIMIZE` que **ninguém pediu**: é a compactação automática juntando os arquivos pequenos
# MAGIC depois das cargas. Sem proteção: nenhum `OPTIMIZE`, um arquivo novo a cada carga, e nada junta.
# MAGIC O número de arquivos no fim depende de quando a última compactação rodou; o que prova a proteção é a coluna `optimize_automaticos`.
# MAGIC
# MAGIC **Por que desligamos no lab:** para ver o problema. No dia a dia, deixe ligado. Mesmo assim, vale entender:
# MAGIC a proteção resolve os **arquivos pequenos**, mas não resolve o problema do Passo 4.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 4 · Por que a consulta não pula nada: as estatísticas de cada arquivo
# MAGIC
# MAGIC Para cada arquivo, o `_delta_log` guarda estatísticas, como a **menor e a maior data**. Quando a consulta filtra
# MAGIC `event_timestamp >= '2026-11-23'`, o Databricks olha essas estatísticas e **pula** os arquivos que com certeza
# MAGIC não têm a última semana. Isso é **data skipping**. Doc: [data skipping](https://docs.databricks.com/aws/en/delta/data-skipping).
# MAGIC
# MAGIC A função `estatisticas_por_arquivo` calcula, a partir dos dados, a mesma menor e maior data de cada arquivo:

# COMMAND ----------

display(estatisticas_por_arquivo("eventos_pedido_ruim").limit(10))

# COMMAND ----------

nao_pula = arquivos_que_nao_da_para_pular("eventos_pedido_ruim")
print(f"Arquivos que PODEM ter a última semana: {nao_pula:,} de {d.numFiles:,}".replace(",", "."))

# COMMAND ----------

# MAGIC %md
# MAGIC Todo arquivo vai de 01/09 a 28/11. A etiqueta é verdadeira e inútil: **qualquer** arquivo pode ter a última semana,
# MAGIC então nenhum pode ser pulado. São dois problemas diferentes:
# MAGIC
# MAGIC | Problema | Efeito | Correção (aula 2) |
# MAGIC |---|---|---|
# MAGIC | arquivos pequenos | abre 4.000 arquivos, cada um com custo fixo | juntar (`OPTIMIZE`) |
# MAGIC | dado espalhado | as estatísticas não ajudam, nada é pulado | agrupar (Liquid Clustering) |

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 5 · Medir a consulta de referência (o “antes”)
# MAGIC
# MAGIC A pergunta do painel: **vendas por região na última semana, só eventos entregues**. A função `medir` roda a consulta
# MAGIC no SQL warehouse (onde o painel roda), pega as métricas do Query Profile e grava em `performance.medicoes`.

# COMMAND ----------

print(CONSULTA_REFERENCIA.format(tabela="performance.eventos_pedido_ruim", extra=""))

# COMMAND ----------

antes = medir("eventos_pedido_ruim", "antes")

# COMMAND ----------

# MAGIC %md
# MAGIC Esperado (200 milhões): **4.000 arquivos lidos, 0 pulados, ~2.230 MB**. A consulta precisa de uma semana e lê os três meses.
# MAGIC O tempo é o número menos confiável (muda com cache de disco e com o warehouse frio ou quente): olhe por último.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Erro de propósito · “Ficou rápido sozinho?”
# MAGIC
# MAGIC Rode a mesma consulta duas vezes **sem** o truque contra o cache:

# COMMAND ----------

medir("eventos_pedido_ruim", "erro: sem desligar o cache", sem_cache=False, guardar=False)
medir("eventos_pedido_ruim", "erro: sem desligar o cache", sem_cache=False, guardar=False)

# COMMAND ----------

# MAGIC %md
# MAGIC A segunda volta com **0 arquivos lidos** e em poucos milissegundos. Nada foi otimizado: o resultado veio pronto do
# MAGIC **cache de resultado**, porque a consulta e a tabela não mudaram. Quem medir assim vai comemorar uma melhora que não existe.
# MAGIC
# MAGIC - No editor SQL: `SET use_cached_result = false` antes de medir ([Query caching](https://docs.databricks.com/aws/en/sql/user/queries/query-caching)).
# MAGIC - Na função `medir`: o padrão `sem_cache=True` resolve. A coluna `do_cache` de `performance.medicoes` avisa se escapou alguma.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Passo 6 · Ver no Query Profile
# MAGIC
# MAGIC Os números da medição são os mesmos do **Query Profile**. Para abrir:
# MAGIC
# MAGIC 1. Menu lateral **Query History** (Histórico de consultas).
# MAGIC 2. Procure a consulta que começa com `SELECT regiao` (o `query_id` está abaixo).
# MAGIC 3. Clique nela e em **See query profile** (Ver perfil da consulta).
# MAGIC 4. No passo que lê a tabela (*Scan*), procure **files read**, **files pruned** e **bytes read**.
# MAGIC
# MAGIC Doc: [Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile).

# COMMAND ----------

print("query_id da medição 'antes':", antes["query_id"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Checkpoint

# COMMAND ----------

display(spark.sql("SELECT etapa, tabela, arquivos_tabela, arquivos_lidos, arquivos_pulados, mb_lidos, tempo_ms, do_cache "
                  "FROM performance.medicoes ORDER BY medido_em"))
assert antes["arquivos_pulados"] == 0 and antes["arquivos_lidos"] == d.numFiles and not antes["do_cache"]
print("✅ Diagnóstico do antes gravado: a consulta lê todos os arquivos e não pula nenhum.")
print("Causa: arquivos pequenos + dado de todos os dias em todos os arquivos. Próximo passo: aula 2.")
