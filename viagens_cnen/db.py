"""Armazenamento das viagens em SQLite.

Duas tabelas independentes, fontes diferentes:
- `viagens`: DOU (só internacionais, com destino), dedup por
  (id_materia/despacho, nome, processo_sei).
- `viagens_portal`: Portal da Transparência (nacional+internacional, com
  destino e valores — ver portal_csv.py), dedup pelo `identificador` do
  processo de viagem, que já é único na fonte.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import Viagem

SCHEMA = """
CREATE TABLE IF NOT EXISTS viagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    cargo_lotacao TEXT,
    data_ida TEXT,
    data_volta TEXT,
    dias INTEGER,
    destino TEXT,
    onus TEXT,
    processo_sei TEXT,
    motivo TEXT,
    despacho_identifica TEXT NOT NULL,
    data_publicacao TEXT,
    fonte_url TEXT,
    id_materia TEXT,
    dedup_key TEXT UNIQUE NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_viagens_nome ON viagens(nome);
CREATE INDEX IF NOT EXISTS idx_viagens_data_ida ON viagens(data_ida);

-- Viagens nacionais + internacionais da CNEN, do download em massa (CSV)
-- do Portal da Transparencia (ver portal_csv.py). Substituiu uma primeira
-- tentativa via API REST (portal_transparencia.py): a API REST nao expoe
-- destino em nenhum campo (confirmado no schema oficial), so o CSV tem.
CREATE TABLE IF NOT EXISTS viagens_portal (
    identificador TEXT PRIMARY KEY,
    pcdp TEXT,
    situacao TEXT,
    nome TEXT NOT NULL,
    cargo TEXT,
    tipo_viagem TEXT,
    data_ida TEXT,
    data_volta TEXT,
    dias INTEGER,
    destino TEXT,
    motivo TEXT,
    valor_diarias REAL,
    valor_passagens REAL,
    valor_devolucao REAL,
    valor_outros REAL,
    valor_total REAL,
    ano_arquivo INTEGER
);
CREATE INDEX IF NOT EXISTS idx_viagens_portal_nome ON viagens_portal(nome);
CREATE INDEX IF NOT EXISTS idx_viagens_portal_data_ida ON viagens_portal(data_ida);
CREATE INDEX IF NOT EXISTS idx_viagens_portal_tipo ON viagens_portal(tipo_viagem);
"""


def _dedup_key(v: Viagem) -> str:
    base = v.id_materia or f"{v.despacho_identifica}|{v.data_publicacao}"
    return f"{base}|{v.nome}|{v.processo_sei or ''}"


def conectar(caminho_db: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(caminho_db)
    conn.executescript(SCHEMA)
    return conn


def inserir_viagens(conn: sqlite3.Connection, viagens: list[Viagem]) -> dict:
    inseridas = 0
    duplicadas = 0
    for v in viagens:
        d = v.to_dict()
        d["dedup_key"] = _dedup_key(v)
        try:
            conn.execute(
                """
                INSERT INTO viagens (
                    nome, cargo_lotacao, data_ida, data_volta, dias, destino,
                    onus, processo_sei, motivo, despacho_identifica,
                    data_publicacao, fonte_url, id_materia, dedup_key
                ) VALUES (
                    :nome, :cargo_lotacao, :data_ida, :data_volta, :dias,
                    :destino, :onus, :processo_sei, :motivo,
                    :despacho_identifica, :data_publicacao, :fonte_url,
                    :id_materia, :dedup_key
                )
                """,
                d,
            )
            inseridas += 1
        except sqlite3.IntegrityError:
            duplicadas += 1
    conn.commit()
    return {"inseridas": inseridas, "duplicadas": duplicadas, "total": len(viagens)}


def inserir_viagens_portal_csv(conn: sqlite3.Connection, registros: list[dict], ano: int) -> dict:
    """Insere registros no formato produzido por `portal_csv.monta_registros`.
    Dedup por `identificador` (o "Identificador do processo de viagem" do
    CSV, único e estável — INSERT OR IGNORE)."""
    inseridas = 0
    duplicadas = 0
    for r in registros:
        data_ida = r["data_ida"]
        data_volta = r["data_volta"]
        dias = (data_volta - data_ida).days + 1 if data_ida and data_volta else None
        valor_total = sum(
            v or 0
            for v in (r.get("valor_diarias"), r.get("valor_passagens"), r.get("valor_outros"))
        )
        d = {
            "identificador": r["id"],
            "pcdp": r.get("pcdp"),
            "situacao": r.get("situacao"),
            "nome": r["nome"],
            "cargo": r.get("cargo"),
            "tipo_viagem": r.get("tipo_viagem"),
            "data_ida": data_ida.isoformat() if data_ida else None,
            "data_volta": data_volta.isoformat() if data_volta else None,
            "dias": dias,
            "destino": r.get("destino"),
            "motivo": r.get("motivo"),
            "valor_diarias": r.get("valor_diarias"),
            "valor_passagens": r.get("valor_passagens"),
            "valor_devolucao": r.get("valor_devolucao"),
            "valor_outros": r.get("valor_outros"),
            "valor_total": valor_total,
            "ano_arquivo": ano,
        }
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO viagens_portal (
                identificador, pcdp, situacao, nome, cargo, tipo_viagem,
                data_ida, data_volta, dias, destino, motivo, valor_diarias,
                valor_passagens, valor_devolucao, valor_outros, valor_total,
                ano_arquivo
            ) VALUES (
                :identificador, :pcdp, :situacao, :nome, :cargo, :tipo_viagem,
                :data_ida, :data_volta, :dias, :destino, :motivo, :valor_diarias,
                :valor_passagens, :valor_devolucao, :valor_outros, :valor_total,
                :ano_arquivo
            )
            """,
            d,
        )
        if cur.rowcount:
            inseridas += 1
        else:
            duplicadas += 1
    conn.commit()
    return {"inseridas": inseridas, "duplicadas": duplicadas, "total": len(registros)}
