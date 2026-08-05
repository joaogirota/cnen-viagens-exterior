"""Extrai viagens internacionais autorizadas de servidores da CNEN a partir
do texto de despachos de "afastamento do País" publicados no DOU.

Três variantes de despacho são cobertas (ver dev_documentation/ para
detalhes e .task_context/findings.md para o histórico da investigação):

1. Despacho do Gabinete do Ministro do órgão supervisor (2020-2024), sob o
   título "Afastamento do País autorizado na forma do Decreto nº 1.387/1995",
   listando um ou mais servidores, cada um começando uma nova linha com o
   nome em maiúsculas.
2. Despacho assinado pelo Presidente da CNEN (2025 em diante, delegação pela
   Portaria MCTI nº 8.760/2024), "AUTORIZA o afastamento do país do servidor
   público:", mesmo formato de lista por linha.
3. Despacho assinado diretamente pelo(a) Ministro(a), estilo prosa corrida
   (visto a partir de meados de 2026): "AUTORIZA o afastamento do país do
   servidor NOME EM MAIÚSCULAS, <cargo>..." com o nome embutido no meio da
   frase em vez de começar uma linha — por isso o nome também é reconhecido
   quando precedido de "país do/da servidor(a)".

Cada entrada de pessoa segue o padrão:
    NOME EM MAIÚSCULAS, <cargo/lotação> ... Comissão Nacional de Energia
    Nuclear ..., para participar de/do <evento>, em <cidade>, <país>,
    de <data> a <data>, [trânsito incluído,] com [sem] ônus [...],
    conforme Processo nº <processo SEI>.

Limitações conhecidas (aceitas, ver findings.md):
- Destino é capturado como texto bruto (sem separar cidade/país em campos
  distintos nem normalizar nomes de país).
- Um erro de digitação pontual no DOU original ("de e DD/MM/AAAA" em vez de
  "de DD/MM/AAAA") não é reconhecido pelo período curto/completo.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from .models import Viagem

HEADER_RE = re.compile(r"afastamento.{0,15}do pa[ií]s", re.IGNORECASE)
CANCEL_RE = re.compile(r"tornar sem efeito", re.IGNORECASE)
CNEN_RE = re.compile(r"Comiss[ãa]o Nacional de Energia Nuclear|CNEN", re.IGNORECASE)
DESPACHO_RE = re.compile(r"^\s*despacho", re.IGNORECASE)

NOME_RE = re.compile(
    r"(?:(?:^|\n)[ \t]*|\bpa[ií]s\s+d[ao]\s+servidor[a]?\s+)"
    r"([A-ZÀ-Ÿ][A-ZÀ-Ÿ\s\.\'\-]{5,80}?),\s"
)
NOME_BLOQUEADOS = {
    "DESPACHO", "PORTARIA", "RESOLUÇÃO", "RESOLUCAO", "ANEXO", "CAPÍTULO",
    "CAPITULO", "ATA", "ARTIGO", "DECISÃO", "DECISAO", "EDITAL", "AVISO",
    "EXTRATO", "RETIFICAÇÃO", "RETIFICACAO",
}

MESES = {
    "janeiro": "01", "fevereiro": "02", "março": "03", "marco": "03",
    "abril": "04", "maio": "05", "junho": "06", "julho": "07",
    "agosto": "08", "setembro": "09", "outubro": "10", "novembro": "11",
    "dezembro": "12",
}
MESES_ALT = "|".join(MESES.keys())

DIA = r"1º|\d{1,2}º?"
# O conector entre as duas datas quase sempre e "a" ("de X a Y"), mas ao
# menos um despacho real (08/04/2026, autorizacao de LEONARDO LIMA DE
# BRITO) foi publicado com "de 25/04 e 03/05/2026" — "e" no lugar de "a".
# Aceitar os dois evita perder registros por causa desse tipo de erro de
# digitacao do proprio DOU.
CONECTOR = r"[ae]"
PERIODO_FULL_RE = re.compile(
    rf"de\s+({DIA}/\d{{2}}/\d{{4}})\s+{CONECTOR}\s+({DIA}/\d{{2}}/\d{{4}})",
    re.IGNORECASE,
)
PERIODO_SHORT_RE = re.compile(
    rf"de\s+({DIA})\s+{CONECTOR}\s+({DIA}/\d{{2}}/\d{{4}})", re.IGNORECASE
)
# variante "de DD/MM e DD/MM/AAAA" (primeira data com dia+mes mas sem ano)
PERIODO_DIAMES_RE = re.compile(
    rf"de\s+({DIA}/\d{{2}})\s+{CONECTOR}\s+({DIA}/\d{{2}}/\d{{4}})", re.IGNORECASE
)
PERIODO_EXTENSO_RE = re.compile(
    rf"de\s+({DIA})\s+{CONECTOR}\s+({DIA})\s+de\s+({MESES_ALT})\s+de\s+(\d{{4}})",
    re.IGNORECASE,
)
PROCESSO_RE = re.compile(r"Processo\s+n[ºo°.]?\s*([\d./\-]+)")
ONUS_RE = re.compile(
    r"((?:sem|com)\s+[oô]nus(?:\s+(?:limitado|total|para\s+a?\s*CNEN|"
    r"para\s+o\s+er[áa]rio))?)",
    re.IGNORECASE,
)
MOTIVO_RE = re.compile(r"\bpara\s+(.+?)\s*,?\s*\bem\s+", re.IGNORECASE | re.DOTALL)

CONECTORES = {"de", "da", "do", "das", "dos", "e"}


def normaliza_destino(local_bruto: str) -> str:
    """Uniformiza separador cidade/país: 'Viena/Áustria,' e 'Viena, Áustria'
    viram a mesma string 'Viena, Áustria'."""
    s = local_bruto.strip().strip(",").strip()
    s = s.replace("/", ", ")
    s = re.sub(r"\s*,\s*", ", ", s)
    return s.strip(", ").strip()


def normaliza_nome(nome_maiusculo: str) -> str:
    palavras = nome_maiusculo.strip().split()
    partes = [
        p.lower() if p.lower() in CONECTORES else p.capitalize()
        for p in palavras
    ]
    return " ".join(partes)


def _normaliza_data_str(d: str) -> str:
    return d.replace("º", "").strip()


def _parse_data_br(d: str) -> date | None:
    try:
        return datetime.strptime(d, "%d/%m/%Y").date()
    except ValueError:
        return None


def _periodo_bruto(bloco: str):
    m = PERIODO_FULL_RE.search(bloco)
    if m:
        ini = _parse_data_br(_normaliza_data_str(m.group(1)))
        fim = _parse_data_br(_normaliza_data_str(m.group(2)))
        return ini, fim, m.start()
    m = PERIODO_SHORT_RE.search(bloco)
    if m:
        dia_ini = _normaliza_data_str(m.group(1))
        fim_str = _normaliza_data_str(m.group(2))
        _, mes, ano = fim_str.split("/")
        ini = f"{int(dia_ini):02d}/{mes}/{ano}"
        return _parse_data_br(ini), _parse_data_br(fim_str), m.start()
    m = PERIODO_DIAMES_RE.search(bloco)
    if m:
        dia_mes_ini = _normaliza_data_str(m.group(1))
        fim_str = _normaliza_data_str(m.group(2))
        ano = fim_str.split("/")[-1]
        ini = f"{dia_mes_ini}/{ano}"
        return _parse_data_br(ini), _parse_data_br(fim_str), m.start()
    m = PERIODO_EXTENSO_RE.search(bloco)
    if m:
        dia_ini = int(_normaliza_data_str(m.group(1)))
        dia_fim = int(_normaliza_data_str(m.group(2)))
        mes = MESES[m.group(3).lower()]
        ano = m.group(4)
        ini = f"{dia_ini:02d}/{mes}/{ano}"
        fim = f"{dia_fim:02d}/{mes}/{ano}"
        return _parse_data_br(ini), _parse_data_br(fim), m.start()
    return None, None, None


def _periodo_match(bloco: str):
    """Devolve (data_ida, data_volta, posicao_inicial_do_match) ou
    (None, None, None ou posicao). A posicao inicial ancora a extracao do
    destino, que deve ser o texto '(em <local>,)?' imediatamente anterior a
    essa data — por isso ela e mantida mesmo quando o periodo em si e
    descartado pela checagem de sanidade abaixo.

    Checagem de sanidade: o DOU as vezes publica a propria data de volta
    com o ano errado (ex.: despacho de 16/11/2023 sobre JULIO TAKEHIRO
    MARUMO, publicado com "03/12/2013" em vez de "03/12/2023" — o mesmo
    erro se repete identico para as duas pessoas listadas nesse despacho,
    entao e claramente um erro de digitacao do proprio DOU, nao do parser).
    Nesses casos e melhor nao mostrar uma duracao negativa/impossivel do
    que inventar uma data "corrigida" sem certeza.
    """
    ini, fim, pos = _periodo_bruto(bloco)
    if ini and fim and fim < ini:
        return None, None, pos
    return ini, fim, pos


def extrai_periodo(bloco: str) -> tuple[date | None, date | None]:
    ini, fim, _ = _periodo_match(bloco)
    return ini, fim


EM_RE = re.compile(r"\bem\b", re.IGNORECASE)


def extrai_destino(bloco: str, ate_posicao: int | None) -> str | None:
    """O destino e sempre o ultimo 'em <cidade>[, <pais>]' que aparece
    imediatamente antes da data. Ancorar na posicao da data (em vez de casar
    o primeiro 'em' do bloco) evita capturar trechos como '...em que a CNEN
    coordena as atividades no Brasil, em Viena/Austria, de 17/11/2024...'."""
    janela = bloco[:ate_posicao] if ate_posicao is not None else bloco
    ocorrencias = list(EM_RE.finditer(janela))
    if not ocorrencias:
        return None
    inicio = ocorrencias[-1].end()
    bruto = janela[inicio:].strip().rstrip(",").strip()
    if not bruto or len(bruto) > 60:
        return None
    return normaliza_destino(bruto)


PRESIDENCIA_RE = re.compile(r"presidente da rep[uú]blica", re.IGNORECASE)


def _candidato_afastamento(identifica: str, texto: str) -> bool:
    alvo = f"{identifica}\n{texto}"
    return bool(
        HEADER_RE.search(alvo)
        and DESPACHO_RE.search(identifica)
        and not CANCEL_RE.search(identifica)
        and not CANCEL_RE.search(texto[:200])
        # Despacho do Presidente da República autoriza o afastamento da
        # própria Ministra (não de um servidor da CNEN) e segue um formato
        # de "Exposição de Motivos" totalmente diferente, sem estrutura de
        # nome em linha — o parser não sabe ler esse formato e o pouco que
        # extrai vira um nome de pessoa falso. Fora de escopo mesmo: o
        # objetivo aqui é o ranking de servidores da CNEN, não da ministra.
        and not PRESIDENCIA_RE.search(identifica)
    )


def _extrai_blocos_por_pessoa(texto: str) -> list[tuple[str, str]]:
    matches = list(NOME_RE.finditer(texto))
    blocos = []
    for i, m in enumerate(matches):
        nome = m.group(1).strip()
        if nome.upper() in NOME_BLOQUEADOS or len(nome.split()) < 2:
            continue
        pos = m.start(1)
        fim = matches[i + 1].start(1) if i + 1 < len(matches) else len(texto)
        blocos.append((nome, texto[pos:fim]))
    return blocos


CANCELAMENTO_RE = re.compile(r"\bCANCELAMENTO\b|\btornar sem efeito\b", re.IGNORECASE)


def extrai_viagens_do_ato(ato: dict) -> list[Viagem]:
    """Recebe um `Ato` (dict no formato produzido por dou_cnen/fetch.py:
    identifica, texto, data_publicacao, url, id_materia, ...) e devolve as
    viagens de servidores da CNEN encontradas nele, ou lista vazia."""
    identifica = ato.get("identifica") or ""
    texto = ato.get("texto") or ""
    if not _candidato_afastamento(identifica, texto):
        return []

    # Um mesmo despacho pode misturar autorizações novas com uma seção de
    # CANCELAMENTO de uma viagem anterior de outra pessoa (ex.: despacho de
    # 31/07/2026, que autoriza um servidor do MCTI e no mesmo ato cancela
    # viagem do Presidente da CNEN). Sem cortar aqui, o bloco da pessoa
    # anterior à seção de cancelamento "absorve" esse texto e qualquer
    # menção a CNEN nele, mesmo que a própria pessoa não seja da CNEN.
    corte = CANCELAMENTO_RE.search(texto)
    if corte:
        texto = texto[: corte.start()]

    viagens = []
    for nome_maiusculo, bloco in _extrai_blocos_por_pessoa(texto):
        if not CNEN_RE.search(bloco):
            continue
        ida, volta, pos_periodo = _periodo_match(bloco)
        processo = PROCESSO_RE.search(bloco)
        onus = ONUS_RE.search(bloco)
        destino = extrai_destino(bloco, pos_periodo)
        motivo = MOTIVO_RE.search(bloco)

        cargo = None
        virgula = bloco.find(",")
        if virgula != -1:
            fim_cargo = pos_periodo if pos_periodo is not None else min(len(bloco), virgula + 200)
            cargo = bloco[virgula + 1 : fim_cargo].strip().strip(",")

        viagens.append(
            Viagem(
                nome=normaliza_nome(nome_maiusculo),
                cargo_lotacao=cargo or None,
                data_ida=ida,
                data_volta=volta,
                destino=destino,
                onus=onus.group(1).strip() if onus else None,
                processo_sei=processo.group(1).rstrip(".") if processo else None,
                motivo=motivo.group(1).strip().strip('"') if motivo else None,
                despacho_identifica=identifica.strip(),
                data_publicacao=ato.get("data_publicacao"),
                fonte_url=ato.get("url") or ato.get("pdf_url"),
                id_materia=ato.get("id_materia"),
            )
        )
    return viagens


def extrai_viagens(atos: list[dict]) -> list[Viagem]:
    viagens: list[Viagem] = []
    for ato in atos:
        viagens.extend(extrai_viagens_do_ato(ato))
    return viagens
