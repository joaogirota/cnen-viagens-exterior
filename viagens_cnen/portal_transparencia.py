"""Busca de viagens (nacionais e internacionais) da CNEN na API de Dados do
Portal da Transparência — fonte complementar ao DOU.

Diferenças em relação ao `fetch.py` (DOU):
- Cobre viagens NACIONAIS também, não só internacionais.
- Vem com classificação oficial pronta (`tipoViagem`: "Nacional"/
  "Internacional") em vez de depender de regex sobre texto livre.
- Traz valores financeiros (diárias, passagem, total) que o DOU não expõe.
- NÃO traz destino/cidade (confirmado no schema oficial `ViagemDTO` do
  OpenAPI da API — não existe campo de destino nem endpoint de "trechos"
  disponível publicamente, só nos arquivos de download em massa em CSV,
  que são um mecanismo totalmente separado e não usado aqui).

Particularidade da API que exige cuidado (descoberta testando ao vivo, ver
.task_context/findings.md): os parâmetros `dataIdaDe/Ate` e
`dataRetornoDe/Ate` são dois filtros OBRIGATÓRIOS E INDEPENDENTES (a viagem
precisa casar com os dois), cada um limitado a no máximo ~1 mês de
intervalo. Se eu simplesmente parear o mês de ida com o mesmo mês de
retorno, perco toda viagem que atravessa a virada do mês (testado: ~29% das
viagens de um mês de exemplo só voltam no mês seguinte). Por isso, para
cada mês de ida, este módulo busca com o retorno no MESMO mês e também no
mês SEGUINTE — testado que viagens que voltam 2+ meses depois do início são
inexistentes (ou extremamente raras) para a CNEN nesse órgão.
"""
from __future__ import annotations

import time
from calendar import monthrange
from datetime import date

import requests

BASE_URL = "https://api.portaldatransparencia.gov.br/api-de-dados/viagens"
HEADERS_BASE = {"User-Agent": "Mozilla/5.0 (pesquisa de transparência pública)"}

CODIGO_ORGAO_CNEN = "20301"


def carregar_chave(env_path: str = ".env") -> str:
    """Le PORTAL_TRANSPARENCIA_API_KEY do ambiente ou de um arquivo .env
    local (nunca comitado — ver .gitignore). Não imprime nem loga a chave."""
    import os

    if os.environ.get("PORTAL_TRANSPARENCIA_API_KEY"):
        return os.environ["PORTAL_TRANSPARENCIA_API_KEY"]

    try:
        with open(env_path, encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                if chave.strip() == "PORTAL_TRANSPARENCIA_API_KEY":
                    return valor.strip()
    except FileNotFoundError:
        pass

    raise RuntimeError(
        "PORTAL_TRANSPARENCIA_API_KEY não encontrada (nem em variável de "
        "ambiente, nem em .env). Rode "
        "scripts/configurar_chave_portal_transparencia.sh primeiro."
    )


def _fmt(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _limites_mes(ano: int, mes: int) -> tuple[date, date]:
    ultimo_dia = monthrange(ano, mes)[1]
    return date(ano, mes, 1), date(ano, mes, ultimo_dia)


def _mes_seguinte(ano: int, mes: int) -> tuple[int, int]:
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def _buscar_paginas(
    sess: requests.Session, chave: str, params_base: dict, pausa: float
) -> list[dict]:
    todos: list[dict] = []
    pagina = 1
    while True:
        params = dict(params_base, pagina=str(pagina))
        for tentativa in range(1, 4):
            try:
                r = sess.get(
                    BASE_URL,
                    headers={**HEADERS_BASE, "chave-api-dados": chave},
                    params=params,
                    timeout=30,
                )
                break
            except requests.RequestException as e:
                if tentativa == 3:
                    print(f"  ! falha na página {pagina} ({params_base}): {e}")
                    return todos
                time.sleep(pausa * tentativa)
        if r.status_code == 429:
            print("  ! rate limit (429) — pausando 30s")
            time.sleep(30)
            continue
        if r.status_code != 200:
            print(f"  ! status {r.status_code} ({params_base}): {r.text[:200]}")
            break
        dados = r.json()
        if not isinstance(dados, list) or not dados:
            break
        todos.extend(dados)
        pagina += 1
        time.sleep(pausa)
    return todos


def buscar_viagens_mes(
    ano: int,
    mes: int,
    chave: str,
    codigo_orgao: str = CODIGO_ORGAO_CNEN,
    sess: requests.Session | None = None,
    pausa: float = 0.3,
) -> list[dict]:
    """Busca todas as viagens com DATA DE IDA no mês informado, cobrindo
    tanto quem voltou no mesmo mês quanto quem voltou no mês seguinte (ver
    docstring do módulo)."""
    sess = sess or requests.Session()
    ini_ida, fim_ida = _limites_mes(ano, mes)
    ano_prox, mes_prox = _mes_seguinte(ano, mes)
    ini_prox, fim_prox = _limites_mes(ano_prox, mes_prox)

    vistos: dict[int, dict] = {}
    for ini_ret, fim_ret in [(ini_ida, fim_ida), (ini_prox, fim_prox)]:
        params = {
            "codigoOrgao": codigo_orgao,
            "dataIdaDe": _fmt(ini_ida),
            "dataIdaAte": _fmt(fim_ida),
            "dataRetornoDe": _fmt(ini_ret),
            "dataRetornoAte": _fmt(fim_ret),
        }
        for item in _buscar_paginas(sess, chave, params, pausa):
            vistos[item["id"]] = item

    return list(vistos.values())


def buscar_periodo(
    inicio: date,
    fim: date,
    chave: str,
    codigo_orgao: str = CODIGO_ORGAO_CNEN,
    pausa: float = 0.3,
) -> list[dict]:
    """Busca todas as viagens com ida entre `inicio` e `fim` (por mês)."""
    sess = requests.Session()
    todas: dict[int, dict] = {}
    ano, mes = inicio.year, inicio.month
    while (ano, mes) <= (fim.year, fim.month):
        itens = buscar_viagens_mes(ano, mes, chave, codigo_orgao, sess, pausa)
        for item in itens:
            todas[item["id"]] = item
        print(f"[portal-transparencia] {ano}-{mes:02d}: +{len(itens)} viagens (total {len(todas)})")
        ano, mes = _mes_seguinte(ano, mes)
    return list(todas.values())
