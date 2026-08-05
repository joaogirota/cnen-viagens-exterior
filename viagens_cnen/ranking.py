"""Agregações de ranking a partir das viagens já carregadas do banco.

Tudo aqui opera sobre uma lista de dicts em memória (não sobre SQL
diretamente) porque o agrupamento por pessoa precisa primeiro passar pela
reconciliação de grafia de `canon.py` (ver canon.py: o DOU não é
consistente na acentuação do mesmo nome entre despachos diferentes).
"""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict

from . import canon

DESTINO_SEP = "||"

CAMPOS_VIAGEM = (
    "nome", "cargo_lotacao", "data_ida", "data_volta", "dias", "destino",
    "onus", "processo_sei", "motivo", "despacho_identifica",
    "data_publicacao", "fonte_url",
)


def carregar_viagens(conn: sqlite3.Connection) -> list[dict]:
    """Le todas as viagens do banco e devolve com o nome já reconciliado
    (mesma pessoa grafada de formas diferentes em despachos diferentes vira
    uma grafia canônica única)."""
    cur = conn.execute(
        f"SELECT {', '.join(CAMPOS_VIAGEM)} FROM viagens ORDER BY data_ida"
    )
    cols = [c[0] for c in cur.description]
    linhas = [dict(zip(cols, row)) for row in cur.fetchall()]
    return canon.aplica_canonizacao(linhas, campo="nome")


def resumo_geral(viagens: list[dict]) -> dict:
    datas = [v["data_ida"] for v in viagens if v["data_ida"]]
    return {
        "total_viagens": len(viagens),
        "total_pessoas": len({v["nome"] for v in viagens}),
        "total_dias": sum(v["dias"] or 0 for v in viagens),
        "periodo_de": min(datas) if datas else None,
        "periodo_ate": max(datas) if datas else None,
    }


def ranking_geral(viagens: list[dict]) -> list[dict]:
    """Uma linha por pessoa: nº de viagens, dias totais no exterior,
    primeira e última viagem, destinos distintos (separados por '||')."""
    por_pessoa: dict[str, list[dict]] = defaultdict(list)
    for v in viagens:
        por_pessoa[v["nome"]].append(v)

    linhas = []
    for nome, viagens_pessoa in por_pessoa.items():
        datas = [v["data_ida"] for v in viagens_pessoa if v["data_ida"]]
        destinos: list[str] = []
        for v in viagens_pessoa:
            if v["destino"] and v["destino"] not in destinos:
                destinos.append(v["destino"])
        linhas.append({
            "nome": nome,
            "n_viagens": len(viagens_pessoa),
            "dias_total": sum(v["dias"] or 0 for v in viagens_pessoa),
            "primeira_viagem": min(datas) if datas else None,
            "ultima_viagem": max(datas) if datas else None,
            "destinos": DESTINO_SEP.join(destinos),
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
    return [
        {"mes": mes, "n_viagens": contagem[mes]}
        for mes in sorted(contagem)
    ]
