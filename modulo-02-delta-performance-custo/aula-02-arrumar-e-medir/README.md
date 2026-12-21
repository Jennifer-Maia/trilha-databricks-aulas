# Aula 2 · Arrumar e medir

> Módulo 02 · Por que minha tabela ficou lenta e cara? · Databricks Free Edition (custo R$ 0)

**Nesta aula você aplica uma correção para cada causa da lentidão, mede a consulta de referência depois de cada uma e monta a tabela de antes × depois.**

| | |
|---|---|
| Você vai precisar de | a [aula 1](../aula-01-por-dentro-da-tabela/) feita (linha `antes` em `performance.medicoes`) |
| Você sai com | `performance.eventos_pedido` com Liquid Clustering por data, e as medições `antes`, `optimize` e `liquid` |
| Material | [slides](slides.html) · [anotações passo a passo](anotacoes.md) · [quiz](https://jennifer-maia.github.io/trilha-databricks-aulas/quiz/?aula=m2-02) · [diagramas](diagramas/) |

## O que você vai aprender

- O que o **`OPTIMIZE`** faz (e o que ele **não** faz).
- Como o **Liquid Clustering** agrupa dados parecidos e faz o data skipping funcionar.
- Como escolher a **chave de clustering**, e por que partição por dia costuma ser má ideia.
- O que o **`VACUUM`** apaga, o que é **retenção** e por que ela é decisão de negócio.
- Quem faz tudo isso no dia a dia: a **Predictive Optimization**.

## Os conceitos, em desenho

### Uma correção para cada causa

![OPTIMIZE junta os arquivos pequenos, mas cada arquivo continua com todas as datas; o Liquid Clustering agrupa por data e a consulta passa a pular arquivos](img/aula-02-uma-correcao-por-causa.svg)

## O antes × depois (teste de 04/12/2026, 200 milhões de linhas)

| Etapa | Arquivos lidos | Pulados | Dados lidos |
|---|---|---|---|
| Antes | 4.000 | 0 | 2,2 GB |
| Depois do `OPTIMIZE` | ~46 | 0 | ~1,6 GB |
| Depois do Liquid Clustering por data | ~5 | ~59 | ~75 MB |

O `OPTIMIZE` resolveu os **arquivos pequenos**. Só o clustering resolveu o **dado espalhado**. O tempo fica de fora da tabela de propósito: ele varia com cache de disco e warehouse frio ou quente; arquivos e bytes, não.

## O laboratório

### O que tem nesta pasta

| Arquivo | Para quê |
|---|---|
| [`solucao/aula02_arrumar_e_medir.py`](solucao/aula02_arrumar_e_medir.py) | o notebook da aula, completo |
| [`exercicio/aula02_exercicios.py`](exercicio/aula02_exercicios.py) | 4 exercícios numa amostra de novembro, com conferência ✅/❌ |
| [`solucao/aula02_exercicios_gabarito.py`](solucao/aula02_exercicios_gabarito.py) | o gabarito dos exercícios |
| [`teste/aula02_conferir_correcoes.py`](teste/aula02_conferir_correcoes.py) | prova que cada correção funcionou pelo motivo certo |
| [`anotacoes.md`](anotacoes.md) | notas passo a passo, com as saídas esperadas |

### Passo a passo

1. Abra `solucao/aula02_arrumar_e_medir` com o mesmo `catalogo` e rode célula por célula.
2. Compare as estatísticas por arquivo depois do `OPTIMIZE` e depois do clustering.
3. Rode `teste/aula02_conferir_correcoes`: tudo tem que dar `OK`.

### Agora é com você: os exercícios

| # | Exercício | Correção |
|---|---|---|
| 1 | Juntar os arquivos | `OPTIMIZE` |
| 2 | Agrupar pela coluna do filtro | Liquid Clustering |
| 3 | A chave errada | clustering por `regiao` (a consulta filtra por data) |
| 4 | O que o `VACUUM` apagaria | `VACUUM ... DRY RUN` |

### Erro de propósito

Comemorar depois do `OPTIMIZE`. Os arquivos caem de 4.000 para dezenas, mas **pulados continua 0**: a consulta ainda lê a maior parte da tabela.

## Checkpoint

`teste/aula02_conferir_correcoes` todo `OK`, e no fim do notebook da aula:

```
✅ Dados lidos: 2231 MB → ~1610 MB (OPTIMIZE) → ~75 MB (Liquid). Os números exatos variam um pouco a cada execução.
```

Os números exatos podem variar um pouco de uma execução para outra; o que precisa acontecer: o `OPTIMIZE` pula 0 arquivos, o Liquid pula arquivos e lê menos de 20% dos dados do antes.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| `Falta a medição 'antes'` | rode a aula 1 |
| O Liquid não pulou nada | faltou o `OPTIMIZE` depois do `CREATE ... CLUSTER BY`, ou a chave não é `event_timestamp` |
| `VACUUM ... DRY RUN` não listou nada | é o esperado: os arquivos saíram há menos de 7 dias (a retenção) |
| A Predictive Optimization aparece como `ENABLE` no schema | rode o setup de novo; ele desliga no schema `performance` |

## Sua tarefa

Preencha a tabela de antes × depois com os **seus** números e escreva uma frase para cada correção: que problema ela resolveu e qual número prova isso.

## Próxima aula

[Aula 3 · Quanto custa e quando quebra](../aula-03-quanto-custa-e-quando-quebra/).

## Fontes

[OPTIMIZE](https://docs.databricks.com/aws/en/delta/optimize) · [Liquid clustering](https://docs.databricks.com/aws/en/tables/clustering) · [VACUUM](https://docs.databricks.com/aws/en/delta/vacuum) · [Predictive optimization](https://docs.databricks.com/aws/en/optimizations/predictive-optimization) · [Tamanho de arquivo](https://docs.databricks.com/aws/en/delta/tune-file-size)
