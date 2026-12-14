# Aula 1 · Por dentro da tabela: por que ela ficou lenta

> Módulo 02 · Por que minha tabela ficou lenta e cara? · Databricks Free Edition (custo R$ 0)

**Nesta aula você abre uma tabela Delta por dentro, descobre por que a consulta do painel lê a tabela inteira para responder uma semana e grava o diagnóstico do “antes”, com números.**

| | |
|---|---|
| Você vai precisar de | o [setup do módulo](../setup/01_criar_ambiente.py) rodado (cria `performance.eventos_pedido_ruim`) |
| Você sai com | a linha `antes` em `performance.medicoes`: arquivos lidos, pulados e MB lidos da consulta de referência |
| Material | [slides](slides.html) · [anotações passo a passo](anotacoes.md) · [quiz](https://jennifer-maia.github.io/trilha-databricks-aulas/quiz/?aula=m2-01) · [diagramas](diagramas/) |

## O que você vai aprender

- O que existe de fato numa tabela Delta: **arquivos Parquet** + o diário de bordo **`_delta_log`**.
- Por que os arquivos nunca são editados, e o que isso explica (volta no tempo, pasta que só cresce).
- Como a consulta **pula arquivos** usando a menor e a maior data de cada um (**data skipping**).
- Os dois motivos de uma tabela ficar lenta: **arquivos pequenos** e **dado espalhado**.
- Como o Databricks já se protege contra arquivos pequenos, e por que desligamos isso no laboratório.
- Como medir certo: **arquivos e bytes lidos** primeiro, tempo por último, e nunca com o **cache de resultado** ligado.

## Os conceitos, em desenho

### Uma tabela Delta é uma caixa de arquivos + um diário de bordo

![Os arquivos Parquet guardam os dados; o _delta_log registra a cada versão quais arquivos entraram e saíram, com a menor e a maior data de cada um](img/aula-01-tabela-delta.svg)

### Por que nada é pulado

![Com datas espalhadas, todo arquivo vai de setembro a novembro e nenhum pode ser pulado; com datas agrupadas, só os arquivos do fim de novembro são lidos](img/aula-01-dado-espalhado.svg)

## A consulta de referência

Toda medição do módulo usa a mesma pergunta do painel, para a comparação ser justa:

```sql
SELECT regiao, ROUND(SUM(valor_liquido), 2) AS vendas, COUNT(*) AS eventos
FROM performance.eventos_pedido_ruim
WHERE event_timestamp >= TIMESTAMP'2026-11-23'
  AND status = 'entregue'
GROUP BY regiao
ORDER BY regiao
```

## O laboratório

### O que tem nesta pasta

| Arquivo | Para quê |
|---|---|
| [`solucao/aula01_por_dentro_da_tabela.py`](solucao/aula01_por_dentro_da_tabela.py) | o notebook da aula, completo |
| [`exercicio/aula01_exercicios.py`](exercicio/aula01_exercicios.py) | 4 exercícios que montam o diagnóstico com o seu código, com conferência ✅/❌ |
| [`solucao/aula01_exercicios_gabarito.py`](solucao/aula01_exercicios_gabarito.py) | o gabarito dos exercícios |
| [`teste/aula01_conferir_diagnostico.py`](teste/aula01_conferir_diagnostico.py) | prova que o diagnóstico ficou certo |
| [`anotacoes.md`](anotacoes.md) | notas passo a passo, com as saídas esperadas |

### Passo a passo

1. Rode `setup/01_criar_ambiente` (widget `catalogo`; volume `200 milhões`, ou `20 milhões` se a sua conta estiver perto do limite do dia).
2. Abra `solucao/aula01_por_dentro_da_tabela`, use o mesmo `catalogo` e rode célula por célula.
3. Passo 6: abra o **Query Profile** da consulta e encontre os mesmos números da medição.
4. Rode `teste/aula01_conferir_diagnostico`: tudo tem que dar `OK`.

### Agora é com você: os exercícios

| # | Exercício | O que você descobre |
|---|---|---|
| 1 | Tamanho médio dos arquivos | se o problema é de arquivos pequenos |
| 2 | O que o histórico conta | quem criou (e quem juntou) os arquivos pequenos |
| 3 | Quantos arquivos a consulta não consegue pular | se o problema é de dado espalhado |
| 4 | Medir o antes | o número que a aula 2 vai ter que bater |

### Erro de propósito

Rodar a mesma consulta duas vezes sem desligar o cache. A segunda volta em milissegundos, com **0 arquivos lidos**: o resultado veio pronto do **cache de resultado**, nada foi otimizado. No editor SQL, desligue com `SET use_cached_result = false` antes de medir.

## Checkpoint

Com o volume de 200 milhões (teste de 04/12/2026):

| Medida | Valor esperado |
|---|---|
| Arquivos da tabela | 4.000 (~0,65 MB cada) |
| Arquivos lidos | 4.000 |
| Arquivos pulados | 0 |
| Dados lidos | ~2.230 MB |

Com 20 milhões: 2.000 arquivos lidos, 0 pulados, ~250 MB.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| `TABLE_OR_VIEW_NOT_FOUND` | rode o setup com o mesmo `catalogo` |
| A tabela ruim tem poucos arquivos | a manutenção automática chegou antes: rode o setup de novo e faça a aula em seguida |
| `Nenhum SQL warehouse encontrado` | em **SQL Warehouses**, confira se existe um (a Free Edition cria um) |
| A medição mostra `⚠️ veio do CACHE` | rode de novo com `sem_cache=True` (o padrão) |
| A conta da Free Edition parou de rodar | o limite de uso do dia acabou; continue amanhã ou use o volume de 20 milhões |

## Sua tarefa

Escreva, em 3 frases, o diagnóstico para a Marina: o que a consulta precisa, o que ela lê de fato e por quê. Use os números da sua medição.

## Próxima aula

[Aula 2 · Arrumar e medir](../aula-02-arrumar-e-medir/): uma correção para cada causa, provada com números.

## Fontes

[Delta Lake](https://docs.databricks.com/aws/en/delta/) · [Histórico da tabela](https://docs.databricks.com/aws/en/delta/history) · [Data skipping](https://docs.databricks.com/aws/en/delta/data-skipping) · [Tamanho de arquivo](https://docs.databricks.com/aws/en/delta/tune-file-size) · [Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile) · [Query caching](https://docs.databricks.com/aws/en/sql/user/queries/query-caching)
