"""Ingestão das viagens da CNEN a partir do download em massa (CSV) do
Portal da Transparência — alternativa à API REST (`portal_transparencia.py`)
que resolve a lacuna de destino: a API REST não expõe cidade/país de
destino em nenhum campo (confirmado no schema oficial `ViagemDTO`), mas o
download em massa tem essa informação em dois lugares:

- `{ano}_Viagem.csv`: uma coluna "Destinos" já pronta (texto livre, ex.:
  "Rio Branco/AC").
- `{ano}_Trecho.csv`: um registro por trecho de viagem (pode ter mais de
  um — ida, volta, escalas), com país/UF/cidade de origem E destino
  separados. É daqui que vem a classificação Nacional/Internacional
  (qualquer trecho com "Destino - País" != "Brasil" torna a viagem toda
  Internacional) e a lista de destinos únicos usada no dashboard.

Fonte pública, um ZIP por ano, sem necessidade de chave de API:
    https://portaldatransparencia.gov.br/download-de-dados/viagens/{ano}
(redireciona para um bucket S3/CloudFront com o nome exato do arquivo).

Cada ZIP cobre TODOS os órgãos do governo federal (não só a CNEN) e é
grande (~150MB comprimido, ~1.1GB descomprimido em 2024) — por isso a
extração aqui é feita em streaming, sem nunca escrever o CSV inteiro em
disco nem carregar tudo em memória: lemos direto de dentro do ZIP, decode
linha a linha, e descartamos tudo que não é da CNEN.

Encoding: os CSVs são Latin-1 (cp1252), não UTF-8 — confirmado testando ao
vivo (caracteres acentuados corrompem se lidos como UTF-8). Delimitador
`;`, todos os campos entre aspas, números em formato BR ("857,82").
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, datetime
from pathlib import Path

import requests

from .parse_afastamento import normaliza_nome

URL_BASE = "https://portaldatransparencia.gov.br/download-de-dados/viagens/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

NOME_ORGAO_CNEN = "Comissão Nacional de Energia Nuclear"
CODIGO_ORGAO_CNEN = "20301"

# indices das colunas de cada CSV (0-based), fixados apos inspecionar o
# cabecalho real dos arquivos de 2024 ao vivo — nao adivinhados
COL_VIAGEM = {
    "id": 0, "pcdp": 1, "situacao": 2, "urgente": 3, "justificativa": 4,
    "cod_orgao_superior": 5, "nome_orgao_superior": 6,
    "cod_orgao_solicitante": 7, "nome_orgao_solicitante": 8,
    "cpf": 9, "nome": 10, "cargo": 11, "funcao": 12, "descricao_funcao": 13,
    "data_ida": 14, "data_volta": 15, "destinos": 16, "motivo": 17,
    "valor_diarias": 18, "valor_passagens": 19, "valor_devolucao": 20,
    "valor_outros": 21,
}
COL_TRECHO = {
    "id": 0, "pcdp": 1, "sequencia": 2,
    "origem_data": 3, "origem_pais": 4, "origem_uf": 5, "origem_cidade": 6,
    "destino_data": 7, "destino_pais": 8, "destino_uf": 9, "destino_cidade": 10,
    "transporte": 11, "num_diarias": 12, "missao": 13,
}


def _parse_valor(s: str) -> float | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return float(s.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _parse_data(s: str) -> date | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return datetime.strptime(s, "%d/%m/%Y").date()
    except ValueError:
        return None


def url_ano(ano: int) -> str:
    return URL_BASE + str(ano)


def baixar_ano(ano: int, destino_dir: str | Path) -> Path | None:
    """Baixa o ZIP do ano se ainda nao existir localmente. Devolve None se
    o ano nao tiver arquivo publicado (ex.: ano futuro sem dados ainda)."""
    destino_dir = Path(destino_dir)
    destino_dir.mkdir(parents=True, exist_ok=True)

    r = requests.get(url_ano(ano), headers=HEADERS, timeout=30, allow_redirects=False)
    if r.status_code != 302:
        return None
    url_real = r.headers["location"]
    nome_arquivo = url_real.rsplit("/", 1)[-1]
    caminho = destino_dir / nome_arquivo

    if caminho.exists() and caminho.stat().st_size > 0:
        return caminho

    with requests.get(url_real, headers=HEADERS, timeout=300, stream=True) as resp:
        resp.raise_for_status()
        tmp = caminho.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
        tmp.rename(caminho)
    return caminho


def _linhas_csv_do_zip(caminho_zip: Path, nome_interno: str):
    """Gerador que le um CSV latin-1 de dentro do zip, linha a linha, sem
    carregar o arquivo inteiro em memoria."""
    with zipfile.ZipFile(caminho_zip) as zf:
        with zf.open(nome_interno) as bruto:
            texto = io.TextIOWrapper(bruto, encoding="latin-1", newline="")
            leitor = csv.reader(texto, delimiter=";", quotechar='"')
            next(leitor)  # cabecalho
            yield from leitor


def extrai_viagens_cnen(caminho_zip: Path, ano: int) -> dict[str, dict]:
    """Le {ano}_Viagem.csv de dentro do zip e devolve
    {identificador: {campos...}} só das linhas da CNEN."""
    nome_interno = f"{ano}_Viagem.csv"
    viagens: dict[str, dict] = {}
    for linha in _linhas_csv_do_zip(caminho_zip, nome_interno):
        if len(linha) <= COL_VIAGEM["nome_orgao_solicitante"]:
            continue
        if linha[COL_VIAGEM["nome_orgao_solicitante"]].strip() != NOME_ORGAO_CNEN:
            continue
        vid = linha[COL_VIAGEM["id"]].strip()
        nome_bruto = linha[COL_VIAGEM["nome"]].strip()
        viagens[vid] = {
            "id": vid,
            "pcdp": linha[COL_VIAGEM["pcdp"]].strip(),
            "situacao": linha[COL_VIAGEM["situacao"]].strip(),
            "nome": normaliza_nome(nome_bruto) if nome_bruto else nome_bruto,
            "cargo": linha[COL_VIAGEM["cargo"]].strip() or None,
            "data_ida": _parse_data(linha[COL_VIAGEM["data_ida"]]),
            "data_volta": _parse_data(linha[COL_VIAGEM["data_volta"]]),
            "destinos_bruto": linha[COL_VIAGEM["destinos"]].strip() or None,
            "motivo": linha[COL_VIAGEM["motivo"]].strip() or None,
            "valor_diarias": _parse_valor(linha[COL_VIAGEM["valor_diarias"]]),
            "valor_passagens": _parse_valor(linha[COL_VIAGEM["valor_passagens"]]),
            "valor_devolucao": _parse_valor(linha[COL_VIAGEM["valor_devolucao"]]),
            "valor_outros": _parse_valor(linha[COL_VIAGEM["valor_outros"]]),
        }
    return viagens


def extrai_trechos(caminho_zip: Path, ano: int, ids: set[str]) -> dict[str, list[dict]]:
    """Le {ano}_Trecho.csv de dentro do zip e devolve
    {identificador: [trechos...]} só dos ids pedidos."""
    nome_interno = f"{ano}_Trecho.csv"
    trechos: dict[str, list[dict]] = {}
    for linha in _linhas_csv_do_zip(caminho_zip, nome_interno):
        if len(linha) <= COL_TRECHO["destino_cidade"]:
            continue
        vid = linha[COL_TRECHO["id"]].strip()
        if vid not in ids:
            continue
        trechos.setdefault(vid, []).append({
            "sequencia": linha[COL_TRECHO["sequencia"]].strip(),
            "origem_pais": linha[COL_TRECHO["origem_pais"]].strip(),
            "origem_uf": linha[COL_TRECHO["origem_uf"]].strip(),
            "origem_cidade": linha[COL_TRECHO["origem_cidade"]].strip(),
            "destino_pais": linha[COL_TRECHO["destino_pais"]].strip(),
            "destino_uf": linha[COL_TRECHO["destino_uf"]].strip(),
            "destino_cidade": linha[COL_TRECHO["destino_cidade"]].strip(),
            "missao": linha[COL_TRECHO["missao"]].strip(),
        })
    return trechos


def _destino_legivel(t: dict) -> str:
    if t["destino_pais"] and t["destino_pais"] != "Brasil":
        partes = [p for p in (t["destino_cidade"], t["destino_pais"]) if p]
    else:
        partes = [p for p in (t["destino_cidade"], t["destino_uf"]) if p]
    return ", ".join(partes)


def monta_registros(
    viagens: dict[str, dict], trechos_por_id: dict[str, list[dict]]
) -> list[dict]:
    """Junta Viagem + Trecho num registro final por viagem: tipo (Nacional/
    Internacional, derivado dos trechos) e destinos únicos e legíveis."""
    registros = []
    for vid, v in viagens.items():
        trechos = trechos_por_id.get(vid, [])
        internacional = any(t["destino_pais"] and t["destino_pais"] != "Brasil" for t in trechos)

        # o(s) trecho(s) de volta a origem tambem aparecem no CSV; so
        # listamos como "destino" os trechos marcados como missao=Sim, ou,
        # se nenhum tiver essa marca, todos (fallback defensivo).
        algum_marcado_missao = any(t["missao"].lower() == "sim" for t in trechos)
        destinos_unicos: list[str] = []
        for t in trechos:
            if algum_marcado_missao and t["missao"].lower() != "sim":
                continue
            d = _destino_legivel(t)
            if d and d not in destinos_unicos:
                destinos_unicos.append(d)
        if not destinos_unicos and v.get("destinos_bruto"):
            destinos_unicos = [v["destinos_bruto"]]

        registros.append({
            **v,
            "tipo_viagem": "Internacional" if internacional else "Nacional",
            "destino": " | ".join(destinos_unicos) if destinos_unicos else None,
        })
    return registros


def buscar_ano_cnen(ano: int, destino_dir: str | Path) -> list[dict]:
    """Pipeline completo para um ano: baixa (se preciso), extrai, junta."""
    caminho = baixar_ano(ano, destino_dir)
    if caminho is None:
        return []
    viagens = extrai_viagens_cnen(caminho, ano)
    if not viagens:
        return []
    trechos = extrai_trechos(caminho, ano, set(viagens.keys()))
    return monta_registros(viagens, trechos)
