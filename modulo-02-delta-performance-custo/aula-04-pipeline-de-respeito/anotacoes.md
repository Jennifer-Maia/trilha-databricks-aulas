# Aula 4 · Anotações

> Minhas notas sobre a aula, passo a passo. Use junto com o job e o notebook abertos.

## Em uma frase

Um pipeline de respeito, no dia ruim, **ou se recupera sozinho, ou para no lugar certo e chama alguém**. E nunca fica verde escondendo problema.

```
ingestao (3 tentativas) → transformacao → testes → portao ─┬─ true  → publicar
                                                          └─ false → barrar (falha → e-mail)
```

---

## Notebook de aula × código de pipeline

| Notebook de aula (Módulo 01) | Tarefa de pipeline (`pipeline/`) |
|---|---|
| mostra o erro, depois o certo | só o certo |
| `display` para olhar | `dbutils.notebook.exit` com um resumo |
| roda inteiro na mão | uma tarefa = uma responsabilidade |
| grava direto na gold | grava na **gold candidata** |

As regras são as mesmas (RN-01 a RN-07). O que muda é o desenho.

## Valores de tarefa (task values)

Uma tarefa conta algo para as próximas:

```python
dbutils.jobs.taskValues.set(key="testes_ok", value=True)   # na tarefa testes
```

```
{{tasks.testes.values.testes_ok}}        ← no portão (If/else)
{{tasks.ingestao.values.linhas}}         ← parâmetro da tarefa publicar
```

Doc: [task values](https://docs.databricks.com/aws/en/jobs/task-values).

## Parâmetros do job

`catalogo`, `fonte` e `simular` valem para **todas** as tarefas (viram widgets). O mesmo job serve para ensaio (`jornada_teste`) e para valer (`jornada_comercial`), e para provocar erro (`simular`).

## Retentativas e timeout

| Configuração | Na tarefa `ingestao` | Resolve | Não resolve |
|---|---|---|---|
| Retentativas | 2 (intervalo 30 s) | API fora do ar por um instante, limite de chamadas | erro de código (falha igual três vezes) |
| Timeout | 30 min | tarefa travada consumindo para sempre | lentidão normal (aí o limite está baixo demais) |

## O portão (If/else)

- Tarefa do tipo **If/else condition**: `{{tasks.testes.values.testes_ok}}` `==` `true`.
- `publicar` depende do portão com resultado **true**; `barrar` com **false**.
- A tarefa que não roda aparece como **Excluded** (pulada). Não é erro.
- **Erro de propósito:** sem `barrar`, o portão fechado deixa o job **verde** com a gold velha. Proteção que não avisa vira problema escondido.

Doc: [If/else](https://docs.databricks.com/aws/en/jobs/if-else).

## Publicar: `INSERT OVERWRITE`

```sql
INSERT OVERWRITE gold.vendas_por_regiao SELECT * FROM gold_candidata.vendas_por_regiao
```

- Troca **só os dados**: comentários, etiquetas, permissões, filtro de linha e máscaras continuam.
- **Idempotente:** rodar duas vezes dá o mesmo resultado. `INSERT INTO` somaria.
- Cada publicação é uma versão nova no histórico da gold.

## As três provocações

| `simular` | Saída esperada no `resumo()` |
|---|---|
| `nenhum` | todas `SUCCESS`; `barrar` `EXCLUDED` |
| `falha_api` | `ingestao SUCCESS · tentativa 2`; job `SUCCESS` |
| `valor_invalido` | `publicar EXCLUDED`, `barrar FAILED`; job `FAILED`; versão da gold igual à de antes; T06, T09 e T10 `FALHOU` |
| `fonte_vazia` | todas `SUCCESS`; diário com `0 · SUCESSO · job` |

`falha_api` deixa uma marca em `/Volumes/<catalogo>/raw/landing/_simulacao_falha_api` na primeira tentativa e apaga na segunda. É assim que a segunda tentativa “sabe” que a API voltou.

## Reparar a execução

Na execução vermelha: **Reparar execução** → a partir de `transformacao` (com as dependentes) → `simular = nenhum`. A ingestão não roda de novo. A execução ganha um histórico de reparo e termina verde.

Doc: [reparar](https://docs.databricks.com/aws/en/jobs/repair-job-failures).

## Agenda e aviso

- Agenda: `0 0 6 * * ?` (todo dia às 6h), fuso `America/Sao_Paulo`.
- E-mail **na falha**. Na Free Edition, a conta é só sua: o e-mail vai para você.
- **Pausar depois do módulo** (job e alerta), para não gastar a cota do dia.

## O case

`/aula-m02-04-case <perfil> <catálogo>` → `meu-case/ficha.md` (números das tabelas e do job) → `meu-case/README.md` (seguindo `docs/modelo_case.md`). Revise com as suas palavras, ponha os prints e suba `meu-case/` num repositório seu.
