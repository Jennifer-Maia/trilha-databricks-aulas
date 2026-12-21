"""Aula 4 · Gera a ficha do case (meu-case/ficha.md) com números tirados das tabelas e do job.

Uso: python3 gerar_ficha_case.py --perfil-cli <perfil> [--catalogo jornada_comercial]

Só lê. Não apaga nem muda nenhuma tabela. Tudo passa pela Databricks CLI, com o perfil que você escolher.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys

AULA = pathlib.Path(__file__).resolve().parent.parent
MODULO = AULA.parent
CASE = AULA / "meu-case"

arg = argparse.ArgumentParser()
arg.add_argument("--perfil-cli", required=True)
arg.add_argument("--catalogo", default="jornada_comercial")
a = arg.parse_args()


def cli(args):
    r = subprocess.run(["databricks", *args, "--profile", a.perfil_cli, "-o", "json"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"❌ Falhou: databricks {' '.join(args[:2])}\n   {(r.stderr.strip().splitlines() or [''])[-1]}")
    return json.loads(r.stdout) if r.stdout.strip() else {}


warehouses = cli(["warehouses", "list"])
if not warehouses:
    sys.exit("❌ Nenhum SQL warehouse encontrado nesse perfil.")
WAREHOUSE = warehouses[0]["id"]


def sql(consulta):
    corpo = {"statement": consulta, "warehouse_id": WAREHOUSE, "catalog": a.catalogo,
             "wait_timeout": "50s", "on_wait_timeout": "CANCEL"}
    r = cli(["api", "post", "/api/2.0/sql/statements", "--json", json.dumps(corpo)])
    if r.get("status", {}).get("state") != "SUCCEEDED":
        return None  # a parte que falhar vira "não encontrado" na ficha, sem parar o resto
    colunas = [c["name"] for c in r["manifest"]["schema"]["columns"]]
    return [dict(zip(colunas, l)) for l in r.get("result", {}).get("data_array", []) or []]


def tabela_md(linhas):
    if not linhas:
        return "_(não encontrado: rode a aula correspondente)_\n"
    cab = list(linhas[0])
    return ("| " + " | ".join(cab) + " |\n|" + "---|" * len(cab) + "\n" +
            "".join("| " + " | ".join(str(l[c]) for c in cab) + " |\n" for l in linhas))


partes = {}
partes["Performance: consulta de referência (aulas 1 e 2)"] = sql("""
    SELECT etapa, tabela, arquivos_tabela, arquivos_lidos, arquivos_pulados, mb_lidos
    FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY etapa ORDER BY medido_em DESC) AS n
          FROM performance.medicoes WHERE etapa IN ('antes', 'optimize', 'liquid') AND NOT do_cache)
    WHERE n = 1 ORDER BY CASE etapa WHEN 'antes' THEN 1 WHEN 'optimize' THEN 2 ELSE 3 END""")
partes["Custo: últimos 30 dias por produto (aula 3, preço de lista em USD)"] = sql("""
    SELECT produto, unidade, ROUND(SUM(quantidade), 2) AS quantidade, ROUND(SUM(usd_lista), 2) AS usd_lista
    FROM operacao.custo_diario GROUP BY ALL HAVING SUM(quantidade) > 0 ORDER BY usd_lista DESC NULLS LAST""")
partes["Quem lê mais dados (aula 3, system.query.history)"] = sql("""
    SELECT query_tags['time'] AS time, COUNT(*) AS consultas, ROUND(SUM(read_bytes) / 1e9, 2) AS gb_lidos
    FROM system.query.history WHERE query_tags['origem'] = 'm02_uso_dos_times' AND statement_type = 'SELECT'
    GROUP BY ALL ORDER BY gb_lidos DESC""")
partes["Diário de cargas (aulas 3 e 4)"] = sql("""
    SELECT date_format(carregado_em, 'yyyy-MM-dd HH:mm') AS carregado_em, linhas_novas, resultado, origem
    FROM operacao.cargas_pedidos ORDER BY carregado_em DESC LIMIT 6""")
partes["Testes da última execução do job (aula 4)"] = sql("""
    SELECT teste, regra, tipo, linhas_ruins, resultado FROM qualidade.resultados_testes
    WHERE execucao_id = (SELECT max_by(execucao_id, executado_em) FROM qualidade.resultados_testes
                         WHERE execucao_id LIKE 'job_%') ORDER BY teste""")
partes["Gold publicada (contrato: 1.052 pedidos)"] = sql(
    "SELECT COUNT(*) AS pedidos_concluidos, ROUND(SUM(valor_venda), 2) AS valor_vendas FROM gold.pedidos_concluidos")

# O job: configuração e últimas execuções
jobs = cli(["jobs", "list", "--name", "jornada_pipeline_diario"])
execucoes = []
if jobs:
    job_id = jobs[0]["job_id"]
    cfg = cli(["jobs", "get", str(job_id)])["settings"]
    tarefas = [{"tarefa": t["task_key"],
                "depende_de": ", ".join(d["task_key"] + (f" ({d['outcome']})" if d.get("outcome") else "")
                                        for d in t.get("depends_on", [])) or "—",
                "retentativas": t.get("max_retries", 0), "timeout_s": t.get("timeout_seconds", "—")}
               for t in cfg["tasks"]]
    partes["O job: tarefas (aula 4)"] = tarefas
    partes["O job: agenda e aviso"] = [{"agenda": cfg.get("schedule", {}).get("quartz_cron_expression", "sem agenda"),
                                        "fuso": cfg.get("schedule", {}).get("timezone_id", ""),
                                        "email_na_falha": "sim" if cfg.get("email_notifications", {}).get("on_failure") else "não"}]
    for r in cli(["jobs", "list-runs", "--job-id", str(job_id), "--limit", "10"]):
        execucoes.append({"run_id": r["run_id"], "resultado": r["state"].get("result_state", r["state"]["life_cycle_state"]),
                          "reparada": "sim" if r.get("repair_history") else "não"})
    partes["O job: últimas execuções"] = execucoes
else:  # job ainda não criado (ou com outro nome): as seções aparecem como "não encontrado" e entram no aviso
    for titulo in ["O job: tarefas (aula 4)", "O job: agenda e aviso", "O job: últimas execuções"]:
        partes[titulo] = []

CASE.mkdir(exist_ok=True)
(CASE / "img").mkdir(exist_ok=True)
(CASE / "prints").mkdir(exist_ok=True)
for svg in [MODULO / "img/visao-geral.svg", AULA / "img/aula-04-o-job.svg",
            MODULO / "aula-02-arrumar-e-medir/img/aula-02-uma-correcao-por-causa.svg",
            MODULO / "aula-03-quanto-custa-e-quando-quebra/img/aula-03-dois-jeitos-de-quebrar.svg"]:
    if svg.exists():
        shutil.copy(svg, CASE / "img" / svg.name)

texto = f"# Ficha do case (gerada de {a.catalogo})\n\nNúmeros tirados das tabelas e do job. Use só estes no README.\n\n"
texto += "".join(f"## {titulo}\n\n{tabela_md(linhas)}\n" for titulo, linhas in partes.items())
(CASE / "ficha.md").write_text(texto)
faltando = [t for t, l in partes.items() if not l]
print(f"✅ Ficha em {CASE / 'ficha.md'}")
if faltando:
    print("⚠️ Sem dados (rode a aula correspondente ou espere as system tables):", "; ".join(faltando))
