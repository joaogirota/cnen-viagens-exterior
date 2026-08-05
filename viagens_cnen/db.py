"""Armazenamento das viagens em SQLite, com deduplicação por
(id_materia/despacho, nome, processo_sei)."""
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
