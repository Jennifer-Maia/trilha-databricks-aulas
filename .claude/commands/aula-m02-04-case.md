---
description: Módulo 02 · Aula 4 — gera a ficha com números das tabelas e do job e monta o README do case completo
argument-hint: "[perfil-da-cli] [catálogo]"
allowed-tools: Bash(databricks auth profiles:*), Bash(python3 modulo-02-delta-performance-custo/aula-04-pipeline-de-respeito/scripts/gerar_ficha_case.py:*), Read, Write
---

Você está ajudando um aluno a fechar o portfólio na aula 4 do Módulo 02. Responda em português do Brasil, simples e curto.

Argumentos recebidos: `$ARGUMENTS` (primeiro o perfil da Databricks CLI, depois o catálogo; o padrão é `jornada_comercial`).

1. Se o perfil não veio nos argumentos, rode `databricks auth profiles`, mostre a lista e **pergunte** qual usar. Nunca escolha sozinho.
2. Rode `python3 modulo-02-delta-performance-custo/aula-04-pipeline-de-respeito/scripts/gerar_ficha_case.py --perfil-cli <perfil> --catalogo <catálogo>`.
   - Se aparecer o aviso "Sem dados", diga qual aula falta rodar (ou que as system tables ainda não atualizaram) e pergunte se quer seguir mesmo assim.
   - Se a gold não tiver 1.052 pedidos, avise: o perfil na tabela de acesso da aula 5 do Módulo 01 pode estar filtrando (o certo para a ficha é `financeiro`).
3. Leia `modulo-02-delta-performance-custo/aula-04-pipeline-de-respeito/meu-case/ficha.md` e o modelo `modulo-02-delta-performance-custo/aula-04-pipeline-de-respeito/docs/modelo_case.md`. Se existir `modulo-01-analytics-engineering/aula-06-validar-e-publicar/meu-portfolio/README.md`, leia também (é o capítulo 1).
4. Escreva `meu-case/README.md` seguindo o modelo:
   - **Todo número sai da ficha.** Não invente, não arredonde diferente. Onde a ficha diz "não encontrado", deixe `<!-- falta: ... -->`.
   - Use as imagens de `meu-case/img/` e deixe os lugares dos prints marcados se `meu-case/prints/` estiver vazia.
   - Copie o runbook da aula 3 (`modulo-02-delta-performance-custo/aula-03-quanto-custa-e-quando-quebra/docs/runbook.md`) para `meu-case/docs/runbook.md` se ele estiver preenchido (sem `< >`); se não estiver, avise que falta preencher.
   - Escreva que os dados são **fictícios**. Não cite empresa real. Não ponha links do workspace (só abrem com login).
   - Não diga que o projeto está "em produção". Diga o que ele faz e o que ficou de fora.
5. Termine com o checklist: README revisado com as suas palavras, prints no lugar (job, alerta, Query Profile), runbook preenchido, e a ideia de copiar a pasta `meu-case/` para um repositório seu no GitHub.
