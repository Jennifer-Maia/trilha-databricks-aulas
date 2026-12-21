# Runbook · Dado de pedidos atrasado

> Modelo para preencher na aula 3. Uma página, para quem estiver de plantão resolver sem precisar de você.
> Troque o que está entre `< >`. O que já vem preenchido é o exemplo da aula.

| | |
|---|---|
| Produto de dados | Vendas por região (painel da Marina) |
| Dono | `<seu nome>` |
| Última revisão | `<data>` |

## 1. Sintoma

O alerta **“dado de pedidos atrasado”** disparou: mais de **24 horas** sem carga de pedidos com dado novo.
Ou: alguém do negócio diz que “o número não mudou hoje”.

## 2. Como confirmar (5 minutos)

```sql
-- Há quantas horas não chega pedido novo?
SELECT * FROM <catalogo>.operacao.frescor;

-- As últimas cargas rodaram? Trouxeram linhas?
SELECT * FROM <catalogo>.operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 5;

-- O job ficou verde ou vermelho?
SELECT period_start_time, result_state
FROM system.lakeflow.job_run_timeline
WHERE job_id = '<id do job do pipeline>'
ORDER BY period_start_time DESC LIMIT 5;
```

## 3. Causa provável

| O que você viu | Causa provável |
|---|---|
| Job vermelho e nenhuma linha nova no diário | erro no código ou na API: abrir a execução do job e ler a última linha do erro |
| Job vermelho e carga com `FALHA` no diário | um teste reprovou e o portão da aula 4 não deixou publicar: ver qual em `qualidade.resultados_testes`. O painel segue com o último dado bom |
| Carga com `SUCESSO` e `linhas_novas = 0` | a fonte veio vazia (API sem dado novo, filtro de data errado) |
| Nenhuma carga recente | o job não rodou: agendamento pausado ou cota da conta estourada |
| `<outra causa que você encontrar>` | `<...>` |

## 4. O que fazer

1. `<passo 1, por exemplo: conferir a API no navegador>`
2. `<passo 2, por exemplo: rodar de novo só a tarefa de ingestão (reparar a execução)>`
3. `<passo 3: conferir de novo o frescor>`

**Não fazer:** `<por exemplo: apagar a gold, rodar comandos destrutivos sem falar com o dono>`

## 5. Quem avisar

| Quando | Quem | Como |
|---|---|---|
| Atraso confirmado | Marina (comercial) | `<canal>`: “o número de vendas está parado desde `<hora>`; previsão `<hora>`” |
| Resolvido | Marina (comercial) | `<canal>` |
| Mais de `<N>` horas sem solução | `<quem>` | `<canal>` |
