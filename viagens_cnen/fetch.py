"""Busca pública de atos no DOU (in.gov.br), adaptada de
`dou-cnen-scraper/dou_cnen/fetch.py`. Usada apenas para preencher a lacuna
entre o fim do cache histórico reaproveitado e a data atual — o grosso do
histórico (2020-01 a 2026-07) já vem pronto desse cache.

Achado importante (ver .task_context/findings.md): www.in.gov.br recusa a
conexão (socket hang up / HTTP 000) para clientes sem um User-Agent de
navegador. Por isso HEADERS abaixo usa um UA de navegador real.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date, timedelta
from typing import Optional

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}
BUSCA_URL = "https://www.in.gov.br/consulta/-/buscar/dou"


def _normaliza_url_artigo(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("/"):
        return "https://www.in.gov.br" + url
    if url.startswith(("web/", "en/web/")):
        return "https://www.in.gov.br/" + url
    return "https://www.in.gov.br/web/dou/-/" + url.lstrip("/")


def _br_para_iso(data_br: str | None) -> str | None:
    if not data_br:
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            from datetime import datetime

            return datetime.strptime(data_br.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _html_para_texto(html: str | None) -> str:
    if not html:
        return ""
    html = re.sub(r"(?i)</p>|<br\s*/?>", "\n", html)
    txt = re.sub(r"(?s)<[^>]+>", " ", html)
    txt = re.sub(r"&nbsp;", " ", txt)
    txt = re.sub(r"&amp;", "&", txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n\s*\n\s*\n+", "\n\n", txt)
    return txt.strip()


def _extrai_json_embutido(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    for script in soup.find_all("script"):
        txt = script.string or ""
        if '"jsonArray"' in txt or ('"content"' in txt and "urlTitle" in txt):
            m = re.search(r"\[\s*{.*}\s*\]", txt, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
    itens = []
    for a in soup.select("a[href*='/web/dou/-/'], a[href*='/en/web/dou/-/']"):
        href = a.get("href", "")
        titulo = a.get_text(strip=True)
        if href and titulo:
            itens.append({"urlTitle": _normaliza_url_artigo(href), "title": titulo})
    return itens


def _parse_pagina_artigo(
    url: str, sess: requests.Session, metadados_busca: dict | None = None
) -> Optional[dict]:
    metadados_busca = metadados_busca or {}
    r = sess.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")

    dados = {}
    for script in soup.find_all("script"):
        txt = script.string or ""
        if "artType" in txt and "Identifica" in txt:
            m = re.search(r"\{.*\"artType\".*\}", txt, re.DOTALL)
            if m:
                try:
                    dados = json.loads(m.group(0))
                    break
                except json.JSONDecodeError:
                    continue

    if not dados:
        corpo = soup.select_one("div.texto-dou") or soup.select_one("article") or soup.body
        texto = _html_para_texto(str(corpo)) if corpo else ""
        titulo = (
            metadados_busca.get("title")
            or metadados_busca.get("identifica")
            or (soup.title.get_text() if soup.title else "")
        )
        return {
            "identifica": str(titulo or "(sem identificação)"),
            "data_publicacao": _br_para_iso(str(metadados_busca.get("pubDate") or "")),
            "secao": str(metadados_busca.get("pubName") or ""),
            "texto": texto,
            "url": url,
            "id_materia": str(metadados_busca.get("id") or metadados_busca.get("idMateria") or ""),
        }

    texto = _html_para_texto(dados.get("texto") or dados.get("conteudo") or "")
    identifica = dados.get("Identifica") or dados.get("identifica") or dados.get("title", "")
    return {
        "identifica": identifica or "(sem identificação)",
        "data_publicacao": _br_para_iso(dados.get("pubDate")),
        "secao": dados.get("pubName", ""),
        "texto": texto,
        "url": url,
        "pdf_url": dados.get("pdfPage", ""),
        "id_materia": str(dados.get("idMateria", "")),
    }


def buscar_ingov(
    termo: str = '"Comissão Nacional de Energia Nuclear"',
    inicio: date = date(2026, 7, 1),
    fim: date = date(2026, 12, 31),
    secao: str = "todos",
    pausa: float = 1.0,
) -> list[dict]:
    """Busca pública em in.gov.br para o intervalo [inicio, fim]. Devolve
    lista de dicts no formato esperado por
    `viagens_cnen.parse_afastamento.extrai_viagens`.

    IMPORTANTE (ver .task_context/findings.md): o parâmetro `page` da busca
    do in.gov.br não funciona — page=1, 2, 3... sempre devolvem os mesmos
    resultados. O maior `delta` (tamanho de página) aceito na prática é 50;
    valores maiores caem de volta para o padrão de 20. Sem paginação
    utilizável, a única forma confiável de não perder resultados quando uma
    janela de datas tem mais de 50 atos é bissectar o intervalo
    recursivamente até cada sub-janela caber em uma página — é o que
    `_coletar_urls` faz abaixo.
    """
    sess = requests.Session()
    urls_e_metadados = _coletar_urls(termo, inicio, fim, secao, sess, pausa)

    atos: list[dict] = []
    for url, metadados in urls_e_metadados:
        try:
            ato = _parse_pagina_artigo(url, sess, metadados_busca=metadados)
            if ato:
                atos.append(ato)
        except requests.RequestException as e:
            print(f"  ! falha ao abrir {url}: {e}")
        time.sleep(pausa)

    print(f"[in.gov.br] {inicio} a {fim}: {len(atos)} atos coletados")
    return atos


MAX_DELTA_CONFIAVEL = 50


def _buscar_pagina_unica(
    termo: str, inicio: date, fim: date, secao: str, sess: requests.Session, pausa: float
) -> list[dict]:
    params = {
        "q": termo,
        "s": secao,
        "exactDate": "personalizado",
        "publishFrom": inicio.strftime("%d-%m-%Y"),
        "publishTo": fim.strftime("%d-%m-%Y"),
        "sortType": "0",
        "delta": str(MAX_DELTA_CONFIAVEL),
        "page": "1",
    }
    for tentativa in range(1, 4):
        try:
            r = sess.get(BUSCA_URL, params=params, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return _extrai_json_embutido(r.text)
        except requests.RequestException as e:
            if tentativa == 3:
                print(f"  ! falha na busca {inicio}..{fim}: {e}")
                return []
            time.sleep(pausa * tentativa)
    return []


def _coletar_urls(
    termo: str,
    inicio: date,
    fim: date,
    secao: str,
    sess: requests.Session,
    pausa: float,
    _profundidade: int = 0,
) -> list[tuple[str, dict]]:
    """Devolve [(url_absoluta, metadados_busca), ...] deduplicado, cobrindo
    todo o intervalo [inicio, fim] mesmo quando ele tem mais atos do que
    cabe em uma única página (ver docstring de `buscar_ingov`)."""
    itens = _buscar_pagina_unica(termo, inicio, fim, secao, sess, pausa)
    time.sleep(pausa)

    provavelmente_truncado = len(itens) >= MAX_DELTA_CONFIAVEL
    pode_bissectar = inicio < fim and _profundidade < 25

    if provavelmente_truncado and pode_bissectar:
        meio = inicio + (fim - inicio) // 2
        esquerda = _coletar_urls(termo, inicio, meio, secao, sess, pausa, _profundidade + 1)
        direita = _coletar_urls(
            termo, meio + timedelta(days=1), fim, secao, sess, pausa, _profundidade + 1
        )
        vistos = {u for u, _ in esquerda}
        combinado = list(esquerda)
        for u, m in direita:
            if u not in vistos:
                combinado.append((u, m))
                vistos.add(u)
        return combinado

    if provavelmente_truncado:
        print(
            f"  ! aviso: {inicio}..{fim} pode estar truncado em {len(itens)} "
            "itens (limite de profundidade de bisseção atingido)"
        )

    saida = []
    vistos: set[str] = set()
    for it in itens:
        url = _normaliza_url_artigo(it.get("urlTitle") or it.get("url") or "")
        if url and url not in vistos:
            vistos.add(url)
            saida.append((url, it))
    return saida
