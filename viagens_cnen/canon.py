"""Reconciliação de variações de grafia do mesmo nome (ex.: "Cesar Marques
Salgado" vs "César Marques Salgado" — o DOU não é consistente na acentuação
entre despachos diferentes). Sem isso, a mesma pessoa aparece duas vezes no
ranking, cada vez com menos viagens do que realmente fez."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict


def _sem_acento(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def chave_nome(nome: str) -> str:
    """Chave de agrupamento: minusculo, sem acento, espaços normalizados."""
    return re.sub(r"\s+", " ", _sem_acento(nome).lower()).strip()


def construir_mapa_canonico(nomes) -> dict[str, str]:
    """Recebe uma grafia por viagem (pode repetir) e devolve
    {chave_normalizada: grafia_canonica}, escolhendo a grafia mais frequente
    e, em empate, a que tiver mais caracteres acentuados (mais provável de
    estar correta em português) e, por fim, a mais longa."""
    variantes: dict[str, Counter] = defaultdict(Counter)
    for nome in nomes:
        variantes[chave_nome(nome)][nome] += 1

    mapa = {}
    for chave, contagem in variantes.items():
        melhor = max(
            contagem.items(),
            key=lambda item: (
                item[1],
                sum(1 for c in item[0] if not c.isascii()),
                len(item[0]),
            ),
        )
        mapa[chave] = melhor[0]
    return mapa


def aplica_canonizacao(registros: list[dict], campo: str = "nome") -> list[dict]:
    """Reescreve `registros[i][campo]` para a grafia canônica do grupo,
    em uma nova lista (não modifica os dicts originais)."""
    mapa = construir_mapa_canonico(r[campo] for r in registros)
    saida = []
    for r in registros:
        novo = dict(r)
        novo[campo] = mapa[chave_nome(r[campo])]
        saida.append(novo)
    return saida
