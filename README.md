# cnen-viagens-exterior

Rankings de servidores da Comissão Nacional de Energia Nuclear (CNEN) em
viagens a serviço, a partir de duas fontes públicas independentes:

- **Diário Oficial da União** — só viagens internacionais, extraídas dos
  despachos de "afastamento do país"; tem destino, motivo e processo SEI.
- **Portal da Transparência** — viagens nacionais **e** internacionais,
  extraídas do download em massa (CSV); tem destino e valores gastos
  (diárias, passagens).

O dashboard mostra as duas fontes em abas separadas (não são misturadas).
Usa a identidade visual institucional da CNEN (azul-marinho `#172842`,
laranja `#ff5f15`, tipografia Poppins e logo oficiais — ver
`dev_documentation/2026-08-05-identidade-visual-cnen.md`).

**Dashboard publicado:** https://joaogirota.github.io/cnen-viagens-exterior/

## Uso rápido

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# fonte DOU (internacional)
python -m viagens_cnen.cli atualizar             # busca despachos novos no DOU
python -m viagens_cnen.cli ranking --top 20      # ranking no terminal
python -m viagens_cnen.cli exportar-json         # gera data/ranking.json

# fonte Portal da Transparência (nacional + internacional)
python -m viagens_cnen.cli portal-atualizar          # baixa/atualiza o download em massa
python -m viagens_cnen.cli portal-ranking --top 20   # ranking no terminal
python -m viagens_cnen.cli portal-exportar-json      # gera data/ranking_portal.json

python -m viagens_cnen.gerar_dashboard           # gera dist/dashboard.html (as duas abas)
```

O dashboard gerado em `dist/dashboard.html` é publicado manualmente como
Artifact e também como GitHub Pages (`docs/index.html`) — não há
atualização automática agendada. Cada aba tem filtros próprios
(nome, intervalo de data, destino, e ônus ou tipo nacional/internacional
conforme a aba) que recalculam ranking, indicadores e gráficos em tempo
real no navegador, sem afetar a outra aba.

## Estrutura

Fonte DOU:
- `viagens_cnen/fetch.py` — busca pública no DOU (in.gov.br).
- `viagens_cnen/parse_afastamento.py` — extrai viagens dos despachos.
- `viagens_cnen/ranking.py` — agregações.

Fonte Portal da Transparência:
- `viagens_cnen/portal_csv.py` — ingestão via download em massa (CSV),
  fonte usada no dashboard (tem destino; a API REST não tem).
- `viagens_cnen/portal_transparencia.py`, `models_portal.py` — ingestão
  alternativa via API REST com chave, não usada pelo dashboard (ver
  dev_documentation para o porquê).
- `viagens_cnen/ranking_portal.py` — agregações.

Compartilhado:
- `viagens_cnen/canon.py` — reconcilia grafias diferentes do mesmo nome.
- `viagens_cnen/db.py` — banco SQLite (duas tabelas, uma por fonte).
- `viagens_cnen/dashboard_template.html`, `gerar_dashboard.py` — dashboard
  com abas.
- `viagens_cnen/cli.py` — todos os comandos.

Detalhes de como os dados são coletados, o formato real dos despachos e os
bugs corrigidos ao longo do desenvolvimento estão documentados em
`dev_documentation/`:
- `2026-08-04-ranking-viagens-exterior-cnen.md` — base DOU.
- `2026-08-05-filtro-intervalo-datas.md`, `2026-08-05-filtros-onus-destino.md` — filtros do dashboard.
- `2026-08-05-deploy-github-pages.md` — publicação no GitHub Pages.
- `2026-08-05-portal-transparencia-nacional-internacional.md` — fonte Portal da Transparência e a aba nova.
- `2026-08-05-identidade-visual-cnen.md` — reformulação visual com a identidade institucional da CNEN.
