"""Modelo de dados de uma viagem (nacional ou internacional) vinda da API
de Dados do Portal da Transparência — ver `portal_transparencia.py`."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date, datetime

from .parse_afastamento import normaliza_nome


@dataclass
class ViagemPortal:
    id: int
    nome: str
    cpf_mascarado: str | None
    cargo: str | None
    funcao: str | None
    tipo_viagem: str | None  # "Nacional" | "Internacional" (direto da API)
    situacao: str | None
    unidade_gestora: str | None
    data_ida: date | None
    data_volta: date | None
    motivo: str | None
    pcdp: str | None
    num_pcdp: str | None
    valor_diarias: float | None
    valor_passagem: float | None
    valor_total: float | None
    valor_restituicao: float | None
    valor_devolucao: float | None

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


def _parse_data(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_viagem_portal(item: dict) -> ViagemPortal:
    """Converte um item bruto da API (`ViagemDTO`) em `ViagemPortal`."""
    viagem = item.get("viagem") or {}
    beneficiario = item.get("beneficiario") or {}
    cargo = item.get("cargo") or {}
    funcao = item.get("funcao") or {}
    ug = item.get("unidadeGestoraResponsavel") or {}

    nome_bruto = (beneficiario.get("nome") or "").strip()
    return ViagemPortal(
        id=item["id"],
        nome=normaliza_nome(nome_bruto) if nome_bruto else nome_bruto,
        cpf_mascarado=beneficiario.get("cpfFormatado"),
        cargo=cargo.get("descricao"),
        funcao=funcao.get("descricao"),
        tipo_viagem=item.get("tipoViagem"),
        situacao=item.get("situacao"),
        unidade_gestora=ug.get("nome"),
        data_ida=_parse_data(item.get("dataInicioAfastamento")),
        data_volta=_parse_data(item.get("dataFimAfastamento")),
        motivo=viagem.get("motivo"),
        pcdp=viagem.get("pcdp"),
        num_pcdp=viagem.get("numPcdp"),
        valor_diarias=item.get("valorTotalDiarias"),
        valor_passagem=item.get("valorTotalPassagem"),
        valor_total=item.get("valorTotalViagem"),
        valor_restituicao=item.get("valorTotalRestituicao"),
        valor_devolucao=item.get("valorTotalDevolucao"),
    )


def parse_viagens_portal(itens: list[dict]) -> list[ViagemPortal]:
    return [parse_viagem_portal(i) for i in itens]
