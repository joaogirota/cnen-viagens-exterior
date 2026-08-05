"""Modelo de dados de uma viagem internacional autorizada de servidor da CNEN."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date


@dataclass
class Viagem:
    nome: str
    cargo_lotacao: str | None
    data_ida: date | None
    data_volta: date | None
    destino: str | None
    onus: str | None
    processo_sei: str | None
    motivo: str | None
    despacho_identifica: str
    data_publicacao: str | None
    fonte_url: str | None
    id_materia: str | None

    @property
    def dias(self) -> int | None:
        if self.data_ida and self.data_volta:
            return (self.data_volta - self.data_ida).days + 1
        return None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["data_ida"] = self.data_ida.isoformat() if self.data_ida else None
        d["data_volta"] = self.data_volta.isoformat() if self.data_volta else None
        d["dias"] = self.dias
        return d
