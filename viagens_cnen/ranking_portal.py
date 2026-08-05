"""Agregações de ranking a partir das viagens do Portal da Transparência
(nacionais + internacionais, via download em massa CSV — ver
portal_csv.py), separado de `ranking.py` (DOU, só internacionais) porque os
campos disponíveis são diferentes."""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict

from . import canon

CAMPOS_VIAGEM_PORTAL = (
    "identificador", "pcdp", "situacao", "nome", "cargo", "tipo_viagem",
    "data_ida", "data_volta", "dias", "destino", "motivo", "valor_diarias",
    "valor_passagens", "valor_devolucao", "valor_outros", "valor_total",
)


def carregar_viagens(conn: sqlite3.Connection) -> list[dict]:
    cur = conn.execute(
        f"SELECT {', '.join(CAMPOS_VIAGEM_PORTAL)} FROM viagens_portal ORDER BY data_ida"
    )
    cols = [c[0] for c in cur.description]
    linhas = [dict(zip(cols, row)) for row in cur.fetchall()]
    return canon.aplica_canonizacao(linhas, campo="nome")


def resumo_geral(viagens: list[dict]) -> dict:
    datas = [v["data_ida"] for v in viagens if v["data_ida"]]
    nacionais = [v for v in viagens if v["tipo_viagem"] == "Nacional"]
    internacionais = [v for v in viagens if v["tipo_viagem"] == "Internacional"]
    return {
        "total_viagens": len(viagens),
        "total_nacionais": len(nacionais),
        "total_internacionais": len(internacionais),
        "total_pessoas": len({v["nome"] for v in viagens}),
        "total_dias": sum(v["dias"] or 0 for v in viagens),
        "total_valor": round(sum(v["valor_total"] or 0 for v in viagens), 2),
        "periodo_de": min(datas) if datas else None,
        "periodo_ate": max(datas) if datas else None,
    }


def ranking_geral(viagens: list[dict]) -> list[dict]:
    """Uma linha por pessoa: total de viagens, quebrado em nacionais e
    internacionais, dias, valor total gasto e destinos únicos."""
    por_pessoa: dict[str, list[dict]] = defaultdict(list)
    for v in viagens:
        por_pessoa[v["nome"]].append(v)

    linhas = []
    for nome, vs in por_pessoa.items():
        nacionais = sum(1 for v in vs if v["tipo_viagem"] == "Nacional")
        internacionais = sum(1 for v in vs if v["tipo_viagem"] == "Internacional")
        datas = [v["data_ida"] for v in vs if v["data_ida"]]
        destinos: list[str] = []
        for v in vs:
            if v["destino"] and v["destino"] not in destinos:
                destinos.append(v["destino"])
        linhas.append({
            "nome": nome,
            "n_viagens": len(vs),
            "n_nacionais": nacionais,
            "n_internacionais": internacionais,
            "dias_total": sum(v["dias"] or 0 for v in vs),
            "valor_total": round(sum(v["valor_total"] or 0 for v in vs), 2),
            "primeira_viagem": min(datas) if datas else None,
            "ultima_viagem": max(datas) if datas else None,
            "destinos": "||".join(destinos),
        })
    linhas.sort(key=lambda r: (-r["n_viagens"], -r["dias_total"]))
    return linhas


def top_destinos(viagens: list[dict], limit: int = 15) -> list[dict]:
    contagem = Counter(v["destino"] for v in viagens if v["destino"])
    return [
        {"destino": destino, "n_viagens": n}
        for destino, n in contagem.most_common(limit)
    ]


def viagens_por_mes(viagens: list[dict]) -> list[dict]:
    contagem = Counter(v["data_ida"][:7] for v in viagens if v["data_ida"])
    return [{"mes": mes, "n_viagens": contagem[mes]} for mes in sorted(contagem)]
