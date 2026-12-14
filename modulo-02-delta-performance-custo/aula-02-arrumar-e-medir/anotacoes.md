# Aula 2 · Anotações

> Minhas notas sobre o notebook da aula, passo a passo. Use junto com o notebook aberto: cada seção aqui tem o mesmo nome do passo lá.

## Em uma frase

**Juntar** resolve arquivos pequenos, **agrupar** resolve dado espalhado e **limpar** resolve o que sobra. Aplique uma por vez e meça depois de cada uma.

```
eventos_pedido_ruim ─► DEEP CLONE ─► OPTIMIZE ─────────────► eventos_pedido_otimizada  (medir: optimize)
                    └► CREATE ... CLUSTER BY (event_timestamp) + OPTIMIZE ─► eventos_pedido (medir: liquid)
```

---

## Passo 1 · `OPTIMIZE`

`DEEP CLONE` copia dados **e** propriedades (as proteções desligadas vêm junto). Depois do `OPTIMIZE`, o histórico mostra:

```
version  operation          arquivos_que_sairam  arquivos_que_entraram
0        CLONE              ...                  ...
1        OPTIMIZE           4000                 46
```

Os 4.000 arquivos **saíram da tabela, mas não da pasta**: continuam guardados até o `VACUUM` (Passo 3).

```
[optimize] eventos_pedido_otimizada: 46 arquivos lidos · 0 pulados · 1610.8 MB · ...
```

## Erro de propósito · Comemorar cedo

As estatísticas dos arquivos novos continuam indo de 01/09 a 28/11. O `OPTIMIZE` juntou os envelopes; cada envelope continua com todas as datas. **Pulados = 0.**

## Passo 2 · Liquid Clustering

```sql
CREATE OR REPLACE TABLE performance.eventos_pedido
CLUSTER BY (event_timestamp)
AS SELECT * FROM performance.eventos_pedido_ruim;

OPTIMIZE performance.eventos_pedido;
```

- A chave é a coluna do **filtro** (`WHERE event_timestamp >= ...`).
- Até 4 chaves; em tabelas pequenas, menos é melhor.
- Trocar depois: `ALTER TABLE ... CLUSTER BY (nova_coluna)`; os próximos `OPTIMIZE` reorganizam.
- Não dá para usar junto com partição nem `ZORDER`: o Liquid substitui os dois.
- `CLUSTER BY AUTO`: a plataforma escolhe as chaves (precisa da Predictive Optimization).

Agora cada arquivo cobre um pedaço do período:

```
[liquid] eventos_pedido: 5 arquivos lidos · 59 pulados · 75.4 MB · ...
```

### E particionar por dia?

Partição cria uma pasta fixa por valor. Com pouco dado por dia, cada pasta fica com arquivos pequenos (o problema da aula 1 de volta). E trocar a coluna de partição exige reescrever a tabela inteira. A Databricks recomenda Liquid Clustering para tabelas novas.

## Passo 3 · `VACUUM`

```sql
VACUUM performance.eventos_pedido_otimizada DRY RUN
```

Lista vazia: os arquivos saíram há minutos e a retenção padrão é **7 dias**. Depois do `VACUUM` de verdade, as versões que dependiam desses arquivos não podem mais ser lidas pela volta no tempo. Retenção = quanto histórico o negócio precisa recuperar.

## Passo 4 · Predictive Optimization

`DESCRIBE SCHEMA EXTENDED performance` mostra `Predictive Optimization: DISABLE` (o setup desligou). Em tabelas gerenciadas, quando ligada, ela roda `OPTIMIZE`, `VACUUM` e `ANALYZE` sozinha, e o custo aparece no billing (aula 3).

Ainda vale rodar na mão: logo depois de uma carga grande, depois de trocar as chaves de clustering, e em tabelas externas.

## Checkpoint · O antes × depois

Números do ensaio de 07/12. O número exato de arquivos muda de uma execução para outra (o Databricks ajusta o tamanho deles); o que não muda é o padrão: `OPTIMIZE` lê bem menos arquivos e pula 0; Liquid pula a maioria e lê uma fração dos MB.

| etapa | arquivos_lidos | arquivos_pulados | mb_lidos |
|---|---|---|---|
| antes | 4000 | 0 | 2230.8 |
| optimize | 46 | 0 | 1610.8 |
| liquid | 5 | 59 | 75.4 |

## Glossário

- **`OPTIMIZE`:** junta arquivos pequenos (e organiza os dados, se a tabela tiver clustering).
- **Liquid Clustering:** agrupa os dados pelas chaves escolhidas, para as estatísticas ficarem estreitas.
- **Chave de clustering:** a coluna usada para agrupar; deve ser a do filtro mais comum.
- **`VACUUM`:** apaga os arquivos que saíram da tabela há mais tempo que a retenção.
- **Retenção:** quanto tempo os arquivos removidos ficam guardados (padrão: 7 dias).
- **Predictive Optimization:** a plataforma faz `OPTIMIZE`, `VACUUM` e `ANALYZE` sozinha, em tabelas gerenciadas.
