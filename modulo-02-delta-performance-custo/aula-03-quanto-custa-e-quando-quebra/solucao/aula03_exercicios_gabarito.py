# Databricks notebook source
# MAGIC %md
# MAGIC # Aula 3 · Exercícios: quanto custa e quando quebra (gabarito)
# MAGIC
# MAGIC Este é o gabarito dos exercícios. Tente primeiro em `exercicio/aula03_exercicios`.
# MAGIC
# MAGIC Você vai montar, com as suas consultas, as respostas que a Marina e o financeiro pediram.
# MAGIC
# MAGIC | # | Exercício | Tabela |
# MAGIC |---|---|---|
# MAGIC | 1 | Em que a conta gastou nos últimos 30 dias | `system.billing.usage` |
# MAGIC | 2 | Quanto isso custaria em dólar | `system.billing.list_prices` |
# MAGIC | 3 | Qual time lê mais dados | `system.query.history` |
# MAGIC | 4 | Um alerta que não fica cego | `operacao.cargas_pedidos` |
# MAGIC
# MAGIC Escreva o código onde está ✏️ e rode a célula **Conferir**: ✅ certo, ❌ errado (com o motivo), ⏳ ainda não fez.
# MAGIC
# MAGIC Antes: rode o setup, as aulas 1 e 2, o `setup/02_outros_times` (1 hora antes) e a aula 3.
# MAGIC O gabarito está em `solucao/aula03_exercicios_gabarito`.

# COMMAND ----------

dbutils.widgets.text("catalogo", "jornada_comercial")
CAT = dbutils.widgets.get("catalogo")
spark.sql(f"USE CATALOG {CAT}")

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

def existe(nome):
    return spark.catalog.tableExists(f"{CAT}.operacao.{nome}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 1 · Em que a conta gastou
# MAGIC
# MAGIC Crie a view `operacao.ex03_consumo` com **uma linha por produto** (`billing_origin_product`) e a soma de
# MAGIC `usage_quantity` dos **últimos 30 dias**. Colunas: `produto` e `quantidade`.
# MAGIC
# MAGIC **Dica:** `CREATE OR REPLACE VIEW ... AS SELECT ... FROM system.billing.usage WHERE usage_date >= ... GROUP BY ...`

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE VIEW operacao.ex03_consumo AS
SELECT billing_origin_product AS produto, SUM(usage_quantity) AS quantidade
FROM system.billing.usage
WHERE usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY billing_origin_product""")

# COMMAND ----------

if not existe("ex03_consumo"):
    print("⏳ Exercício 1: crie a view operacao.ex03_consumo e rode de novo.")
else:
    certo = spark.sql("""SELECT billing_origin_product AS produto, SUM(usage_quantity) AS quantidade
                         FROM system.billing.usage WHERE usage_date >= current_date() - INTERVAL 30 DAYS
                         GROUP BY 1""").toPandas().set_index("produto")["quantidade"]
    seu = spark.table("operacao.ex03_consumo").toPandas()
    conferir("Exercício 1", [
        ("tem as colunas produto e quantidade", lambda: {"produto", "quantidade"} <= set(seu.columns)),
        ("uma linha por produto", lambda: seu["produto"].is_unique and len(seu) == len(certo)),
        ("as somas batem (últimos 30 dias)",
         lambda: all(abs(float(r.quantidade) - float(certo[r.produto])) < 0.01 for r in seu.itertuples())),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 2 · Quanto isso custaria em dólar
# MAGIC
# MAGIC Crie a view `operacao.ex03_custo` com `produto` e `usd_lista` (quantidade × preço de lista), últimos 30 dias.
# MAGIC
# MAGIC **Dica:** `JOIN` com `system.billing.list_prices` por `sku_name`, `cloud` e `usage_unit`. O preço muda com o tempo:
# MAGIC o consumo tem que cair **dentro da janela** `price_start_time` / `price_end_time` (que é `NULL` no preço atual).
# MAGIC Sem a janela, o mesmo consumo é multiplicado por vários preços e conta mais de uma vez.

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE VIEW operacao.ex03_custo AS
SELECT u.billing_origin_product AS produto,
       SUM(u.usage_quantity * p.pricing.default) AS usd_lista
FROM system.billing.usage u
JOIN system.billing.list_prices p
  ON  u.sku_name = p.sku_name AND u.cloud = p.cloud AND u.usage_unit = p.usage_unit
  AND u.usage_end_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS
GROUP BY u.billing_origin_product""")

# COMMAND ----------

if not existe("ex03_custo"):
    print("⏳ Exercício 2: crie a view operacao.ex03_custo e rode de novo.")
else:
    certo = spark.sql("""
        SELECT ROUND(SUM(u.usage_quantity * p.pricing.default), 2) AS usd
        FROM system.billing.usage u JOIN system.billing.list_prices p
          ON u.sku_name = p.sku_name AND u.cloud = p.cloud AND u.usage_unit = p.usage_unit
         AND u.usage_end_time >= p.price_start_time
         AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
        WHERE u.usage_date >= current_date() - INTERVAL 30 DAYS""").first().usd
    seu = spark.sql("SELECT ROUND(SUM(usd_lista), 2) AS usd FROM operacao.ex03_custo").first().usd
    print(f"Seu total: US$ {seu} · total esperado: US$ {certo}")
    conferir("Exercício 2", [
        ("tem a coluna usd_lista", lambda: "usd_lista" in spark.table("operacao.ex03_custo").columns),
        ("o total não contou preço duas vezes (bate com o esperado)",
         lambda: seu is not None and abs(float(seu) - float(certo)) <= 0.01),
    ])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 3 · Qual time lê mais dados
# MAGIC
# MAGIC Usando `system.query.history` e a etiqueta `query_tags['time']` (só as consultas com
# MAGIC `query_tags['origem'] = 'm02_uso_dos_times'` e `statement_type = 'SELECT'`), descubra **qual time leu mais bytes** (`read_bytes`) e guarde o nome
# MAGIC em `time_que_mais_le`. Guarde também **qual time rodou mais consultas** em `time_que_mais_roda`.
# MAGIC
# MAGIC **Dica:** duas consultas com `GROUP BY query_tags['time']`, uma ordenada por `SUM(read_bytes)` e outra por `COUNT(*)`.
# MAGIC Pegue o primeiro com `.first()[0]`.

# COMMAND ----------

base = """FROM system.query.history
          WHERE query_tags['origem'] = 'm02_uso_dos_times' AND statement_type = 'SELECT'
          GROUP BY query_tags['time']"""
time_que_mais_le   = spark.sql(f"SELECT query_tags['time'] {base} ORDER BY SUM(read_bytes) DESC").first()[0]
time_que_mais_roda = spark.sql(f"SELECT query_tags['time'] {base} ORDER BY COUNT(*) DESC").first()[0]
print("lê mais:", time_que_mais_le, "· roda mais:", time_que_mais_roda)

# COMMAND ----------

historico = spark.sql("SELECT COUNT(*) FROM system.query.history "
                      "WHERE query_tags['origem'] = 'm02_uso_dos_times'").first()[0]
if historico == 0:
    print("⏳ O histórico ainda não tem as consultas do setup/02_outros_times. Espere e rode de novo (até ~1 hora).")
elif time_que_mais_le is None:
    print("⏳ Exercício 3: preencha time_que_mais_le e time_que_mais_roda.")
else:
    conferir("Exercício 3", [
        ("o time que mais lê é o comercial (a tabela de eventos)", lambda: time_que_mais_le == "comercial"),
        ("o time que mais roda consultas NÃO é o que mais lê", lambda: time_que_mais_roda not in (None, time_que_mais_le)),
    ])
    print("Quem roda mais não é quem gasta mais. Olhe bytes lidos, não número de consultas.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Exercício 4 · Um alerta que não fica cego
# MAGIC
# MAGIC A view `operacao.frescor` da aula tem um ponto cego: se **nenhuma** carga com dado existir (tabela nova, ou só cargas
# MAGIC vazias), `horas_sem_dado_novo` vira `NULL`, e `NULL > 24` não é verdadeiro. O alerta **não dispara** justo no pior caso.
# MAGIC
# MAGIC Escreva a função `consulta_alerta(tabela)`, que devolve o **texto** de uma consulta SQL com uma coluna `atrasado`
# MAGIC (verdadeiro/falso), lendo da tabela de cargas recebida. `atrasado` tem que ser **verdadeiro** quando:
# MAGIC
# MAGIC - a última carga com dado (`linhas_novas > 0` e `resultado = 'SUCESSO'`) foi há mais de 24 horas, **ou**
# MAGIC - não existe nenhuma carga com dado.
# MAGIC
# MAGIC Depois crie a view `operacao.ex03_frescor` com `consulta_alerta("operacao.cargas_pedidos")`.
# MAGIC
# MAGIC **Dica:** `COALESCE(<horas>, 9999) > 24`. A conferência roda a sua consulta em três cenários de teste.

# COMMAND ----------

def consulta_alerta(tabela):
    return f"""
    SELECT COALESCE(
             (unix_timestamp(current_timestamp())
              - unix_timestamp(MAX(carregado_em) FILTER (WHERE linhas_novas > 0 AND resultado = 'SUCESSO'))) / 3600,
             9999) > 24 AS atrasado
    FROM {tabela}"""

spark.sql(f"CREATE OR REPLACE VIEW operacao.ex03_frescor AS {consulta_alerta('operacao.cargas_pedidos')}")

# COMMAND ----------

def atrasado_com(horas_atras, linhas):
    """Roda a sua consulta num cenário de teste com uma carga só."""
    spark.sql(f"""SELECT current_timestamp() - make_interval(0, 0, 0, 0, {horas_atras}, 0, 0) AS carregado_em,
                         CAST({linhas} AS BIGINT) AS linhas_novas, 'SUCESSO' AS resultado, 'teste' AS origem""") \
         .createOrReplaceTempView("cenario_cargas")
    return spark.sql(consulta_alerta("cenario_cargas")).first()["atrasado"]

if consulta_alerta is None:
    print("⏳ Exercício 4: escreva consulta_alerta e crie a view operacao.ex03_frescor.")
else:
    conferir("Exercício 4", [
        ("a view operacao.ex03_frescor existe", lambda: existe("ex03_frescor")),
        ("carga com dado há 1 hora → NÃO atrasado", lambda: atrasado_com(1, 200) is False),
        ("carga com dado há 30 horas → atrasado", lambda: atrasado_com(30, 200) is True),
        ("só carga vazia (o ponto cego) → atrasado", lambda: atrasado_com(0, 0) is True),
    ])
    print("Um alerta que não dispara quando não há dado nenhum é um alerta cego. Pense sempre no NULL.")
