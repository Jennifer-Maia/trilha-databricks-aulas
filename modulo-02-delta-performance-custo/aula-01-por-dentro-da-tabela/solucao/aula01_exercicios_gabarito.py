# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 1 · Exercícios: diagnostique a tabela lenta (gabarito)
# MAGIC
# MAGIC Este é o gabarito dos exercícios. Tente primeiro em `exercicio/aula01_exercicios`.
# MAGIC
# MAGIC Você vai montar, com o seu código, o diagnóstico do **antes**: o mesmo que a aula fez.
# MAGIC
# MAGIC | # | Exercício | O que você descobre |
# MAGIC |---|---|---|
# MAGIC | 1 | Tamanho médio dos arquivos | se o problema é de arquivos pequenos |
# MAGIC | 2 | O que o histórico conta | quem criou os arquivos pequenos |
# MAGIC | 3 | Quantos arquivos a consulta não consegue pular | se o problema é de dado espalhado |
# MAGIC | 4 | Medir o antes | o número que a aula 2 vai ter que bater |
# MAGIC
# MAGIC Escreva o código onde está ✏️ e rode a célula **Conferir** logo abaixo: ✅ certo, ❌ errado (com o motivo), ⏳ ainda não fez.
# MAGIC
# MAGIC Antes: rode `setup/01_criar_ambiente` com o mesmo catálogo. O gabarito está em `solucao/aula01_exercicios_gabarito`.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")
TABELA = "performance.eventos_pedido_ruim"

# COMMAND ----------

# MAGIC %run ../../setup/funcoes_medicao

# COMMAND ----------

def conferir(exercicio, casos):
    """casos: lista de (descrição, função que devolve True/False). None na resposta = ainda não fez."""
    tudo_certo = True
    for descricao, teste in casos:
        try:
            ok = bool(teste())
            detalhe = ""
        except Exception as e:
            ok, detalhe = False, f"  →  {type(e).__name__}: {str(e).splitlines()[0][:150]}"
        print(("✅ " if ok else "❌ ") + descricao + detalhe)
        tudo_certo = tudo_certo and ok
    print(f"\n🎉 {exercicio}: tudo certo!" if tudo_certo else f"\n{exercicio}: ainda não. Releia a dica e tente de novo.")

def pendente(*valores):
    return any(v is None for v in valores)

detalhe_real = spark.sql(f"DESCRIBE DETAIL {TABELA}").first()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 1 · Tamanho médio dos arquivos
# MAGIC
# MAGIC Use `DESCRIBE DETAIL` na tabela ruim e calcule o **tamanho médio de cada arquivo, em MB** (`sizeInBytes / numFiles / 1e6`).
# MAGIC Guarde o número de arquivos em `num_arquivos` e a média em `mb_por_arquivo`.
# MAGIC
# MAGIC **Dica:** `spark.sql("DESCRIBE DETAIL ...").first()` devolve uma linha; `linha.numFiles` e `linha.sizeInBytes` são os campos.

# COMMAND ----------

linha = spark.sql(f"DESCRIBE DETAIL {TABELA}").first()
num_arquivos = linha.numFiles
mb_por_arquivo = linha.sizeInBytes / linha.numFiles / 1e6
print(num_arquivos, mb_por_arquivo)

# COMMAND ----------

if pendente(num_arquivos, mb_por_arquivo):
    print("⏳ Exercício 1: preencha num_arquivos e mb_por_arquivo e rode de novo.")
else:
    conferir("Exercício 1", [
        ("num_arquivos é o numFiles da tabela", lambda: num_arquivos == detalhe_real.numFiles),
        ("mb_por_arquivo está em MB (entre 0,05 e 5)", lambda: 0.05 < mb_por_arquivo < 5),
        ("a conta bate com sizeInBytes / numFiles", lambda: abs(mb_por_arquivo - detalhe_real.sizeInBytes / detalhe_real.numFiles / 1e6) < 0.01),
    ])
    print("Pense: um arquivo de menos de 1 MB é pequeno ou grande para uma tabela de GBs?")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 2 · O que o histórico conta
# MAGIC
# MAGIC A aula criou duas tabelas com as mesmas 40 cargas pequenas: `performance.cargas_com_protecao` e `performance.cargas_sem_protecao`.
# MAGIC Usando `DESCRIBE HISTORY`, conte em cada uma **quantas operações `OPTIMIZE`** aparecem. Guarde em `optimize_com` e `optimize_sem`.
# MAGIC
# MAGIC **Dica:** `spark.sql("DESCRIBE HISTORY ...")` devolve um DataFrame; filtre `operation = 'OPTIMIZE'` e conte.
# MAGIC Se as tabelas não existirem, rode antes o Passo 3 do notebook da aula.

# COMMAND ----------

optimize_com = spark.sql("DESCRIBE HISTORY performance.cargas_com_protecao").where("operation = 'OPTIMIZE'").count()
optimize_sem = spark.sql("DESCRIBE HISTORY performance.cargas_sem_protecao").where("operation = 'OPTIMIZE'").count()
print(optimize_com, optimize_sem)

# COMMAND ----------

if pendente(optimize_com, optimize_sem):
    print("⏳ Exercício 2: preencha optimize_com e optimize_sem e rode de novo.")
else:
    conferir("Exercício 2", [
        ("com proteção, o Databricks rodou OPTIMIZE sozinho (mais que 0)", lambda: optimize_com > 0),
        ("sem proteção, nenhum OPTIMIZE", lambda: optimize_sem == 0),
    ])
    print("Ninguém pediu esses OPTIMIZE: é a compactação automática juntando os arquivos pequenos.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 3 · Quantos arquivos a consulta não consegue pular
# MAGIC
# MAGIC A consulta de referência filtra `event_timestamp >= '2026-11-23'`. Um arquivo só pode ser pulado se a **maior data**
# MAGIC dele for anterior a 23/11. Escreva um `SELECT` que conte quantos arquivos da tabela ruim têm a maior data **a partir de**
# MAGIC 23/11 (esses não podem ser pulados) e guarde o número em `nao_pula`.
# MAGIC
# MAGIC **Dica:** `_metadata.file_name` diz de que arquivo veio cada linha. Agrupe por ele, calcule `MAX(event_timestamp)`
# MAGIC e conte os grupos que passam do filtro. Não use a função `arquivos_que_nao_da_para_pular`: escreva o SQL.

# COMMAND ----------

nao_pula = spark.sql(f"""
    SELECT COUNT(*) FROM (
        SELECT _metadata.file_name, MAX(event_timestamp) AS maior_data
        FROM {TABELA}
        GROUP BY _metadata.file_name)
    WHERE maior_data >= TIMESTAMP'2026-11-23'""").first()[0]
print(nao_pula)

# COMMAND ----------

if pendente(nao_pula):
    print("⏳ Exercício 3: preencha nao_pula e rode de novo.")
else:
    conferir("Exercício 3", [
        ("bate com a contagem da aula", lambda: nao_pula == arquivos_que_nao_da_para_pular("eventos_pedido_ruim")),
        ("nenhum arquivo pode ser pulado (todos têm a última semana)", lambda: nao_pula == detalhe_real.numFiles),
    ])
    print("Se todo arquivo vai de setembro a novembro, a etiqueta não ajuda: é o dado espalhado.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 4 · Medir o antes
# MAGIC
# MAGIC Use a função `medir(tabela, etapa)` para medir a consulta de referência na tabela ruim, com a etapa `"antes (exercício)"`.
# MAGIC Guarde o resultado em `medicao_antes`.
# MAGIC
# MAGIC **Dica:** `medir` recebe o nome da tabela **sem** o schema (`"eventos_pedido_ruim"`). Deixe `sem_cache` no padrão:
# MAGIC lembre do erro de propósito da aula.

# COMMAND ----------

medicao_antes = medir("eventos_pedido_ruim", "antes (exercício)")

# COMMAND ----------

if pendente(medicao_antes):
    print("⏳ Exercício 4: preencha medicao_antes e rode de novo.")
else:
    conferir("Exercício 4", [
        ("não veio do cache", lambda: not medicao_antes["do_cache"]),
        ("leu todos os arquivos da tabela", lambda: medicao_antes["arquivos_lidos"] == detalhe_real.numFiles),
        ("não pulou nenhum", lambda: medicao_antes["arquivos_pulados"] == 0),
        ("ficou gravada em performance.medicoes", lambda: spark.sql(
            "SELECT COUNT(*) FROM performance.medicoes WHERE etapa = 'antes (exercício)' AND NOT do_cache").first()[0] > 0),
    ])
    print(f"Diagnóstico: {medicao_antes['arquivos_lidos']} arquivos, {medicao_antes['mb_lidos']} MB para responder uma semana.")
