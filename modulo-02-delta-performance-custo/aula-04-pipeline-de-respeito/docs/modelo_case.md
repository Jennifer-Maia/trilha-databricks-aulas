# Modelo · README do case completo (Módulo 01 + Módulo 02)

> O comando `/aula-m02-04-case` preenche este modelo em `meu-case/README.md`. Depois, **revise com as suas palavras** e troque o que estiver entre `< >`.
> Regra de ouro: **todo número aqui saiu de uma tabela ou do job**. Use `meu-case/ficha.md` (e `meu-portfolio/ficha.md` do Módulo 01, se existir).
> Apague estas três linhas de instrução antes de publicar.

---

# Vendas por região: do pedido vago ao pipeline que se vigia sozinho

Projeto de engenharia de dados no Databricks (Free Edition), sobre uma loja online **fictícia**. Começou com um pedido vago do comercial e terminou num pipeline agendado, testado, medido e monitorado.

**Resultado em uma linha:** <a consulta do painel passou de X arquivos e Y MB lidos para Z arquivos e W MB; o pipeline roda todo dia às 6h, tenta de novo sozinho quando a API falha, não publica dado que reprova nos testes e avisa quando o dado atrasa.>

![Visão geral](img/visao-geral.svg)

## O problema

Três meses depois de entregue, o produto de dados virou rotina e o volume cresceu. A gerente reclamou de três coisas na mesma semana: o painel estava lento, a fatura subiu sem ninguém saber por quê, e um dia o número ficou parado sem ninguém perceber.

## Capítulo 1 · Construir certo (Módulo 01)

<resumo de 4 linhas: contrato de dados, ingestão da API, bronze → silver → gold, testes, governança, painel e agente. Se existir `meu-portfolio/README.md`, link para ele.>

## Capítulo 2 · Por que ficou lento, e o conserto medido (aulas 1 e 2)

<tabela "Performance" da ficha>

<duas frases: o OPTIMIZE resolveu os arquivos pequenos; só o Liquid Clustering resolveu o dado espalhado (pulados > 0).>

![Uma correção para cada causa](img/aula-02-uma-correcao-por-causa.svg)

## Capítulo 3 · Quanto custa e quem gasta (aula 3)

<tabela "Custo" da ficha e a tabela "Quem lê mais". Uma frase: quem roda mais consultas não é quem lê mais dados.>

## Capítulo 4 · O pipeline que se vigia sozinho (aulas 3 e 4)

![O job](img/aula-04-o-job.svg)

<tabelas "O job: tarefas" e "O job: agenda e aviso" da ficha>

| Se acontecer | Quem pega |
|---|---|
| A API falha na primeira chamada | retentativa da ingestão |
| Entra um dado que reprova nos testes | o portão: a gold não muda, o job fica vermelho e manda e-mail |
| A carga roda verde, mas sem dado | o alerta de frescor (mais de 24 horas sem dado novo) |

<!-- print do job (DAG): prints/job.png -->
<!-- print do alerta disparado: prints/alerta.png -->

Runbook do dado atrasado: [`docs/runbook.md`](docs/runbook.md).

## O que eu faria a seguir

- <carga incremental em vez de recarregar tudo>
- <CI/CD com Declarative Automation Bundles>
- <uma frase sua>

## O que eu aprendi

- <uma frase sua sobre medir antes de otimizar>
- <uma frase sua sobre o job verde que não trouxe dado>

## Como rodar

1. Conta na Databricks Free Edition; este repositório clonado como Git folder.
2. Módulo 01: setup e aulas 2 a 5. Módulo 02: setup, aulas 1 a 3 e o job da aula 4 (`job/criar_job`).
3. Todos com o mesmo catálogo no widget.

## Créditos

Projeto feito na Trilha Databricks da Jornada de Dados. Dados fictícios, gerados para estudo.
