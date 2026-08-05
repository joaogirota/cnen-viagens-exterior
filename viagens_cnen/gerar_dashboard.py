"""Gera o dashboard HTML estático a partir de data/ranking.json (DOU) e
data/ranking_portal.json (Portal da Transparência) + do template em
dashboard_template.html, embutindo os dados e a fonte como base64 (sem
nenhuma requisição externa em tempo de execução)."""
from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TEMPLATE = RAIZ / "viagens_cnen" / "dashboard_template.html"
DADOS_DOU = RAIZ / "data" / "ranking.json"
DADOS_PORTAL = RAIZ / "data" / "ranking_portal.json"
FONTE_WOFF2 = RAIZ / "assets" / "newsreader-variable.woff2"
SAIDA = RAIZ / "dist" / "dashboard.html"


def _json_seguro_para_script(obj) -> str:
    """json.dumps compacto, com </script> escapado pra nao fechar a tag
    cedo caso apareca dentro de algum campo de texto livre."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def gerar() -> Path:
    template = TEMPLATE.read_text(encoding="utf-8")
    dados_dou = json.loads(DADOS_DOU.read_text(encoding="utf-8"))
    dados_portal = json.loads(DADOS_PORTAL.read_text(encoding="utf-8"))
    font_b64_str = base64.b64encode(FONTE_WOFF2.read_bytes()).decode("ascii")

    gerado_em = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    html = template.replace("__FONT_B64__", font_b64_str)
    html = html.replace("__DATA_JSON__", _json_seguro_para_script(dados_dou))
    html = html.replace("__DATA_PORTAL_JSON__", _json_seguro_para_script(dados_portal))
    html = html.replace("__GERADO_EM__", gerado_em)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(html, encoding="utf-8")
    print(f"dashboard gerado em {SAIDA} ({SAIDA.stat().st_size / 1024:.0f} KB)")
    return SAIDA


if __name__ == "__main__":
    gerar()
