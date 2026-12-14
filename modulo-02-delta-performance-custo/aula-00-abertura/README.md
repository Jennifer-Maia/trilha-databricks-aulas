# Abertura · O painel ficou lento e caro

> Módulo 02 · Por que minha tabela ficou lenta e cara? · Databricks Free Edition (custo R$ 0)

**Uma conversa curta, sem código, para montar o problema: como a loja cresceu, o que a gerente reclamou e como a gente vai medir a melhora.**

| | |
|---|---|
| Duração | ~8 min |
| Você sai com | o setup rodado e a consulta de referência anotada |
| Material | [slides](slides.html) (baixe e abra no navegador) |

## A história em 30 segundos

No Módulo 01 você entregou um produto de dados pequeno: 1.500 pedidos, uma carga por dia. Ele deu certo e cresceu:

| O que mudou | Efeito na tabela de eventos de pedido |
|---|---|
| A loja lançou o **app** e entrou num **marketplace** | o pedido chega por três canais |
| Na Black Friday, a carga passou a ser **de hora em hora** | milhares de cargas pequenas |
| O marketplace manda **lotes atrasados** | datas de dias diferentes misturadas |
| **Mais gente** consulta (vendas, financeiro, agente) | a mesma tabela lida o dia inteiro |

Em três meses, a tabela foi de ~5 mil para **200 milhões** de eventos. Nenhuma decisão foi errada sozinha: o problema apareceu na soma. Aí chega o chamado da gerente:

> “O painel de vendas está lento, e cada dia parece pior.”
> “A fatura do Databricks subiu. Quem está gastando?”
> “Ontem o número não mudou o dia inteiro e ninguém percebeu.”

Cada reclamação vira uma pergunta técnica, respondida com números:

| Reclamação | Pergunta | Aula |
|---|---|---|
| está lento | por que a consulta lê tanto, e como ler menos? | 1 e 2 |
| a fatura subiu | quanto custa e quem gasta? | 3 |
| ninguém percebeu | como eu fico sabendo antes da gerente? | 3 |
| nunca mais | um pipeline que roda e se defende sozinho | 4 |

## Tarefa: rode o setup antes da aula 1

1. Atualize o repositório no seu workspace (o mesmo do Módulo 01).
2. Abra [`setup/01_criar_ambiente`](../setup/01_criar_ambiente.py).
3. Widget `catalogo`: o mesmo do Módulo 01 (padrão `jornada_comercial`). Não fez o Módulo 01? Pode deixar o padrão: o setup cria tudo do zero.
4. Widget `volume`: **200 milhões** (recomendado, ~3 min) ou **20 milhões** (mais rápido; os números das aulas ficam menores, a história é a mesma).
5. **Run all** e confira o checkpoint no fim:

```
Linhas:   200.000.000
Arquivos: 4.000
Tamanho:  2.60 GB  (média de 0.65 MB por arquivo)

✅ Setup pronto. Próximo passo: aula 1.
```

A tabela `performance.eventos_pedido_ruim` fica **ruim de propósito**: desligamos as proteções que o Databricks usa para evitar arquivos pequenos, para você ver o problema acontecer e entender o que elas fazem.

## A consulta de referência

É a régua do módulo: a mesma pergunta, medida no começo e no fim.

```sql
SELECT regiao,
       ROUND(SUM(valor_liquido), 2) AS vendas,
       COUNT(*) AS eventos
FROM performance.eventos_pedido_ruim
WHERE event_timestamp >= TIMESTAMP'2026-11-23'
  AND status = 'entregue'
GROUP BY regiao
ORDER BY regiao
```

“Vendas por região na semana da Black Friday, só dos entregues.” O que vamos medir: **arquivos lidos**, **arquivos pulados** e **MB lidos**. O tempo fica por último, porque ele muda de uma execução para outra.

## Próxima aula

[Aula 1 · Por dentro da tabela](../aula-01-por-dentro-da-tabela/): o que existe de fato quando você diz “tabela Delta”, e por que o mesmo dado pode ficar rápido ou lento.
