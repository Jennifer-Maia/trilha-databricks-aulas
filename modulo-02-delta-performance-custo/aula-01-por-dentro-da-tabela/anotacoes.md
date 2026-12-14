# Aula 1 · Anotações

> Minhas notas sobre o notebook da aula, passo a passo. Use junto com o notebook aberto: cada seção aqui tem o mesmo nome do passo lá.

## Em uma frase

Uma consulta é rápida quando consegue **deixar de ler** a maior parte dos dados. A tabela Delta guarda as informações que permitem isso, mas elas só ajudam se os dados estiverem organizados.

```
escrita ─► _delta_log (versão nova: arquivos que entraram e saíram + menor/maior valor de cada arquivo)
       └─► arquivos Parquet novos (os antigos nunca são editados)

consulta ─► lê o diário ─► pula os arquivos que não podem ter o dado ─► abre o resto
```

---

## Passo 0 · Parâmetros e funções de medição

O `%run ../../setup/funcoes_medicao` traz três funções:

| Função | O que faz |
|---|---|
| `medir(tabela, etapa)` | roda a consulta de referência no SQL warehouse, busca as métricas do Query Profile e grava em `performance.medicoes` |
| `estatisticas_por_arquivo(tabela)` | menor e maior data de cada arquivo (a mesma informação que o `_delta_log` guarda) |
| `arquivos_que_nao_da_para_pular(tabela)` | quantos arquivos podem ter dado da última semana |

## Passo 1 · Como a tabela está guardada: `DESCRIBE DETAIL`

Saída esperada (200 milhões):

```
Arquivos: 4.000
Tamanho:  2.60 GB
Média:    0.65 MB por arquivo
Proteções: {'delta.autoOptimize.autoCompact': 'false', 'delta.autoOptimize.optimizeWrite': 'false'}
```

Menos de 1 MB por arquivo, numa tabela de GBs, é arquivo pequeno. Depois do `OPTIMIZE` (aula 2), os arquivos ficam com dezenas de MB.

## Passo 2 · Como ela chegou nesse estado: `DESCRIBE HISTORY`

Uma versão só (`CREATE OR REPLACE TABLE AS SELECT`), com 4.000 arquivos escritos. O setup simulou milhares de cargas pequenas de uma vez. O `operationMetrics` de cada versão diz quantos arquivos aquela escrita criou: é a primeira coisa a olhar quando uma tabela começa a ficar lenta.

## Passo 3 · O Databricks já se protege

As mesmas 40 cargas pequenas em duas tabelas:

| Tabela | Arquivos | `OPTIMIZE` automáticos |
|---|---|---|
| com proteção (padrão) | depende de quando a última compactação rodou | 1 ou mais |
| sem proteção | 40 (um por carga) | 0 |

Ninguém pediu esses `OPTIMIZE`: é a **compactação automática**. Duas coisas para lembrar:

- Em `MERGE`, `UPDATE` e `DELETE`, a compactação automática e a escrita otimizada ficam **sempre** ligadas, e não dá para desligar.
- A proteção resolve arquivos pequenos. Não resolve o dado espalhado (Passo 4).

## Passo 4 · As estatísticas de cada arquivo

```
arquivo                         menor_data           maior_data           linhas
part-02005-...zstd.parquet      2026-09-01 00:00:00  2026-11-28 23:51:11  50000
part-03943-...zstd.parquet      2026-09-01 00:00:00  2026-11-28 23:59:20  50000
...
Arquivos que PODEM ter a última semana: 4.000 de 4.000
```

Todo arquivo vai de 01/09 a 28/11. Para o filtro “a partir de 23/11”, nenhum pode ser pulado.

> `_metadata.file_name` é uma coluna escondida que o Databricks oferece ao ler arquivos: diz de que arquivo veio cada linha.

## Passo 5 · Medir a consulta de referência

```
[antes] eventos_pedido_ruim: 4000 arquivos lidos · 0 pulados · 2230.8 MB · 2062 ms
```

O tempo muda de uma execução para outra. Arquivos e MB lidos, não.

## Erro de propósito · “Ficou rápido sozinho?”

```
[erro: sem desligar o cache] eventos_pedido_ruim: 4000 arquivos lidos · 0 pulados · 2230.8 MB · ...
[erro: sem desligar o cache] eventos_pedido_ruim: 0 arquivos lidos · 0 pulados · 0.0 MB · ...  ⚠️ veio do CACHE
```

A segunda veio do **cache de resultado**. No editor SQL:

```sql
SET use_cached_result = false;
```

Na função `medir`, o padrão `sem_cache=True` acrescenta `AND rand() >= 0` à consulta: uma condição sempre verdadeira, que muda a cada execução e por isso impede o reaproveitamento do resultado, sem atrapalhar o pulo de arquivos pela data.

## Passo 6 · Ver no Query Profile

**Query History** → a consulta `SELECT regiao...` → **See query profile** → no passo de leitura (*Scan*): **files read**, **files pruned**, **bytes read**. São os mesmos números da medição.

## Glossário

- **Parquet:** formato colunar; guarda cada coluna junta.
- **`_delta_log`:** o diário de bordo da tabela; cada escrita é uma versão.
- **Estatísticas por arquivo:** menor e maior valor de cada coluna, guardados no diário.
- **Data skipping:** pular arquivos que, pelas estatísticas, não podem ter o dado.
- **Compactação automática / escrita otimizada:** proteções que juntam arquivos pequenos sozinhas.
- **Cache de resultado:** resultado guardado pronto; volta sem ler nada se a consulta e a tabela não mudaram.
