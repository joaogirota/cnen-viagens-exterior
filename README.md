# cnen-viagens-exterior

Ranking de servidores da Comissão Nacional de Energia Nuclear (CNEN) com
viagens internacionais autorizadas, extraído de despachos publicados no
Diário Oficial da União (DOU).

**Dashboard publicado:** https://joaogirota.github.io/cnen-viagens-exterior/

## Uso rápido

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m viagens_cnen.cli atualizar        # busca despachos novos no DOU
python -m viagens_cnen.cli ranking --top 20 # ranking no terminal
python -m viagens_cnen.cli exportar-json    # gera data/ranking.json
python -m viagens_cnen.gerar_dashboard      # gera dist/dashboard.html
```

O dashboard gerado em `dist/dashboard.html` é publicado manualmente como
Artifact e também como GitHub Pages (`docs/index.html`) — não há
atualização automática agendada. O dashboard tem filtros
combináveis de nome, intervalo de data (data de ida), destino (busca
parcial, sem diferenciar maiúsculas/acentos) e ônus (todos/com/sem), que
recalculam ranking, indicadores e gráficos em tempo real no navegador.

## Estrutura

- `viagens_cnen/fetch.py` — busca pública no DOU (in.gov.br).
- `viagens_cnen/parse_afastamento.py` — extrai viagens dos despachos.
- `viagens_cnen/canon.py` — reconcilia grafias diferentes do mesmo nome.
- `viagens_cnen/db.py`, `ranking.py` — banco SQLite e agregações.
- `viagens_cnen/dashboard_template.html`, `gerar_dashboard.py` — dashboard.
- `viagens_cnen/cli.py` — comandos (`atualizar`, `importar`, `ranking`,
  `exportar-json`).

Detalhes de como os dados são coletados, o formato real dos despachos e os
bugs corrigidos ao longo do desenvolvimento estão documentados em
`dev_documentation/2026-08-04-ranking-viagens-exterior-cnen.md`; os filtros
do dashboard (data, destino, ônus) estão documentados em
`dev_documentation/2026-08-05-filtro-intervalo-datas.md` e
`dev_documentation/2026-08-05-filtros-onus-destino.md`.
