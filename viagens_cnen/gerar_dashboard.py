"""Gera o dashboard HTML estático a partir de data/ranking.json e do
template em dashboard_template.html, embutindo os dados e a fonte como
base64 (sem nenhuma requisição externa em tempo de execução)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TEMPLATE = RAIZ / "viagens_cnen" / "dashboard_template.html"
DADOS = RAIZ / "data" / "ranking.json"
FONTE_WOFF2 = RAIZ / "assets" / "newsreader-variable.woff2"
SAIDA = RAIZ / "dist" / "dashboard.html"


def gerar() -> Path:
    template = TEMPLATE.read_text(encoding="utf-8")
    dados = json.loads(DADOS.read_text(encoding="utf-8"))
    font_b64 = FONTE_WOFF2.read_bytes()

    import base64

    font_b64_str = base64.b64encode(font_b64).decode("ascii")

    data_json = json.dumps(dados, ensure_ascii=False)
    data_json = data_json.replace("</", "<\\/")  # evita fechar </script> cedo

    gerado_em = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    html = template.replace("__FONT_B64__", font_b64_str)
    html = html.replace("__DATA_JSON__", data_json)
    html = html.replace("__GERADO_EM__", gerado_em)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(html, encoding="utf-8")
    print(f"dashboard gerado em {SAIDA} ({SAIDA.stat().st_size / 1024:.0f} KB)")
    return SAIDA


if __name__ == "__main__":
    gerar()
