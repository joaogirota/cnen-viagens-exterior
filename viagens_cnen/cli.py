"""CLI do projeto de ranking de viagens da CNEN.

Comandos (fonte DOU — so viagens internacionais, com destino):
    carregar-cache    Le o cache historico do dou-cnen-scraper (2020-2026) e
                      popula o banco local com as viagens encontradas.
    atualizar         Busca ao vivo em in.gov.br desde a ultima data
                      publicada no banco ate hoje, e insere o que encontrar.
    importar          Importa um arquivo local com atos ja raspados.
    ranking           Imprime o ranking geral no terminal.
    exportar-json     Exporta o ranking + resumo para data/ranking.json
                      (usado pelo gerador do dashboard).

Comandos (fonte Portal da Transparencia — nacionais + internacionais, com
destino E valores; ver portal_csv.py):
    portal-atualizar  Baixa e ingere o download em massa (CSV, publico, sem
                      chave de API) de 2020 ate o ano atual (ou so --ano).
    portal-ranking    Imprime o ranking (nacional + internacional) no
                      terminal.

Existe tambem um caminho alternativo via API REST com chave
(portal_transparencia.py + models_portal.py), nao usado pelo CLI: a API
REST NAO expoe destino em nenhum campo (confirmado no schema oficial), so
o CSV tem essa informacao — por isso o CSV e a fonte usada no dashboard.
Ver dev_documentation/ para a comparacao completa.
"""
from __future__ import annotations

import argparse
import glob
import json
from datetime import date, datetime
from pathlib import Path

from . import db, ranking, ranking_portal, portal_csv
from .fetch import buscar_ingov
from .parse_afastamento import extrai_viagens

RAIZ = Path(__file__).resolve().parent.parent
DB_PATH = RAIZ / "data" / "cnen_viagens.db"
PORTAL_CSV_CACHE = RAIZ / "data" / "portal_csv_cache"
CACHE_GLOB = (
    "/home/ubuntu/src/Joao/dou-cnen-scraper/"
    "output_cnen_vault_2020_2026_monthly/_raw_por_mes/*_atos.json"
)


def cmd_carregar_cache(args):
    atos = []
    for fp in sorted(glob.glob(CACHE_GLOB)):
        with open(fp, encoding="utf-8") as f:
            atos.extend(json.load(f))
    print(f"atos carregados do cache: {len(atos)}")

    viagens = extrai_viagens(atos)
    print(f"viagens extraidas: {len(viagens)}")

    conn = db.conectar(DB_PATH)
    resultado = db.inserir_viagens(conn, viagens)
    print(resultado)


def cmd_importar(args):
    """Importa um arquivo local com uma lista de atos (formato de
    dou_cnen/fetch.py) — usado para carregar lotes já raspados ao vivo, ex.
    correções pontuais de lacunas do cache histórico."""
    with open(args.arquivo, encoding="utf-8") as f:
        atos = json.load(f)
    print(f"atos no arquivo: {len(atos)}")

    viagens = extrai_viagens(atos)
    print(f"viagens extraidas: {len(viagens)}")

    conn = db.conectar(DB_PATH)
    resultado = db.inserir_viagens(conn, viagens)
    print(resultado)


def cmd_atualizar(args):
    conn = db.conectar(DB_PATH)
    cur = conn.execute("SELECT MAX(data_publicacao) FROM viagens")
    ultima = cur.fetchone()[0]
    inicio = (
        datetime.strptime(ultima, "%Y-%m-%d").date() if ultima else date(2020, 1, 1)
    )
    fim = date.today()
    print(f"buscando in.gov.br de {inicio} ate {fim}...")

    atos = buscar_ingov(inicio=inicio, fim=fim)
    print(f"atos encontrados: {len(atos)}")

    viagens = extrai_viagens(atos)
    print(f"viagens extraidas: {len(viagens)}")

    resultado = db.inserir_viagens(conn, viagens)
    print(resultado)


def cmd_portal_atualizar(args):
    """Baixa e ingere o(s) ano(s) do download em massa (CSV) do Portal da
    Transparencia. Sem --ano, cobre 2020 ate o ano atual — anos passados
    ja baixados sao reaproveitados do cache local (data/portal_csv_cache/),
    o ano corrente e sempre rebaixado (o arquivo da CGU e atualizado com
    frequencia)."""
    conn = db.conectar(DB_PATH)
    anos = [args.ano] if args.ano else list(range(2020, date.today().year + 1))

    for ano in anos:
        print(f"[portal-csv] processando {ano}...")
        registros = portal_csv.buscar_ano_cnen(ano, PORTAL_CSV_CACHE)
        if not registros:
            print(f"  sem arquivo/dados para {ano}")
            continue
        resultado = db.inserir_viagens_portal_csv(conn, registros, ano)
        print(f"  {ano}: {resultado}")


def cmd_portal_ranking(args):
    conn = db.conectar(DB_PATH)
    viagens = ranking_portal.carregar_viagens(conn)
    resumo = ranking_portal.resumo_geral(viagens)
    print("=== resumo (portal da transparencia) ===")
    print(resumo)
    print()
    print("=== ranking (top", args.top, ") ===")
    for i, r in enumerate(ranking_portal.ranking_geral(viagens)[: args.top], start=1):
        print(
            f"{i:>3}. {r['nome']:<40} {r['n_viagens']:>3} viagens "
            f"({r['n_nacionais']:>2} nac / {r['n_internacionais']:>2} intl)  "
            f"{r['dias_total']:>4} dias  R$ {r['valor_total']:>10,.2f}"
        )


def cmd_ranking(args):
    conn = db.conectar(DB_PATH)
    viagens = ranking.carregar_viagens(conn)
    resumo = ranking.resumo_geral(viagens)
    print("=== resumo ===")
    print(resumo)
    print()
    print("=== ranking (top", args.top, ") ===")
    for i, r in enumerate(ranking.ranking_geral(viagens)[: args.top], start=1):
        print(f"{i:>3}. {r['nome']:<40} {r['n_viagens']:>3} viagens  {r['dias_total']:>4} dias")


def cmd_exportar_json(args):
    conn = db.conectar(DB_PATH)
    viagens = ranking.carregar_viagens(conn)

    saida = {
        "resumo": ranking.resumo_geral(viagens),
        "ranking": ranking.ranking_geral(viagens),
        "top_destinos": ranking.top_destinos(viagens),
        "viagens_por_mes": ranking.viagens_por_mes(viagens),
        "viagens": viagens,
    }
    destino = RAIZ / "data" / "ranking.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"exportado para {destino}")


def cmd_portal_exportar_json(args):
    conn = db.conectar(DB_PATH)
    viagens = ranking_portal.carregar_viagens(conn)

    saida = {
        "resumo": ranking_portal.resumo_geral(viagens),
        "ranking": ranking_portal.ranking_geral(viagens),
        "top_destinos": ranking_portal.top_destinos(viagens),
        "viagens_por_mes": ranking_portal.viagens_por_mes(viagens),
        "viagens": viagens,
    }
    destino = RAIZ / "data" / "ranking_portal.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"exportado para {destino}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    sub.add_parser("carregar-cache").set_defaults(func=cmd_carregar_cache)
    sub.add_parser("atualizar").set_defaults(func=cmd_atualizar)

    p_importar = sub.add_parser("importar")
    p_importar.add_argument("--arquivo", required=True)
    p_importar.set_defaults(func=cmd_importar)

    p_ranking = sub.add_parser("ranking")
    p_ranking.add_argument("--top", type=int, default=20)
    p_ranking.set_defaults(func=cmd_ranking)

    sub.add_parser("exportar-json").set_defaults(func=cmd_exportar_json)

    p_portal_atualizar = sub.add_parser("portal-atualizar")
    p_portal_atualizar.add_argument(
        "--ano", type=int, default=None, help="Só este ano (padrão: 2020 até o ano atual)"
    )
    p_portal_atualizar.set_defaults(func=cmd_portal_atualizar)

    p_portal_ranking = sub.add_parser("portal-ranking")
    p_portal_ranking.add_argument("--top", type=int, default=20)
    p_portal_ranking.set_defaults(func=cmd_portal_ranking)

    sub.add_parser("portal-exportar-json").set_defaults(func=cmd_portal_exportar_json)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
