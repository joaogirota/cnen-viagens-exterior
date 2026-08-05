# Filtro por intervalo de datas no dashboard

## O que foi modificado

`viagens_cnen/dashboard_template.html`: adicionado filtro por intervalo de
datas (data inicial e final) no dashboard, ao lado do filtro por nome já
existente. Nenhuma mudança no back-end (`fetch.py`, `parse_afastamento.py`,
`db.py`, `ranking.py`, `cli.py`) — é uma mudança só no template/JS do
dashboard estático, já que o filtro precisa reagir em tempo real sem round-trip
ao servidor (o dashboard não tem back-end, é HTML/JS estático).

## Por quê

Pedido do usuário: poder restringir o ranking e os indicadores a um período
específico (ex.: "quem mais viajou em 2024"), mantendo o filtro por nome
que já existia.

## Como funciona

- Dois `<input type="date">` ("De" / "até") ao lado da busca por nome, na
  seção "Ranking de servidores". O valor desses inputs é sempre uma string
  `YYYY-MM-DD` (comportamento nativo do `type="date"`, independente do
  formato de exibição do navegador do usuário) — satisfaz o requisito de
  formato sem precisar de nenhuma máscara/validação manual.
- O filtro considera `data_ida` de cada viagem (comparação de string
  `YYYY-MM-DD`, que equivale a comparação cronológica sem precisar de
  `Date()` nem lidar com fuso horário). Viagens sem `data_ida` reconhecida
  (cobertura ~99.7% da base, ver dev_documentation anterior) são excluídas
  quando um filtro de data está ativo, já que não dá pra confirmar se caem
  no intervalo.
- Todo o dashboard antes calculava ranking, indicadores (stat tiles) e os
  dois gráficos ("Destinos mais frequentes", "Viagens por ano") uma única
  vez, a partir dos dados já agregados no `data/ranking.json` (agregação
  feita em Python, em `ranking.py`). Isso não dava pra filtrar em tempo
  real. A mudança principal foi mover a agregação por pessoa
  (`agregarPorPessoa`), o resumo (`calcularResumo`), o top de destinos
  (`calcularTopDestinos`) e viagens-por-ano (`calcularPorAno`) para
  JavaScript, replicando a mesma lógica que já existe em `ranking.py`, e
  recalculando tudo a partir da lista bruta de viagens (`DATA.viagens`,
  já embutida no HTML) sempre que o filtro muda — assim ranking, indicadores
  e gráficos ficam sempre consistentes entre si e com o filtro ativo.
- O filtro por nome continua funcionando como antes, mas agora é aplicado
  **depois** do filtro de data: primeiro filtra as viagens por data,
  agrega por pessoa, e só então filtra as linhas do ranking por nome. Ou
  seja, os indicadores (stat tiles) e os gráficos refletem só o filtro de
  data (o filtro de nome só esconde/mostra linhas da tabela, não muda o
  "total de viagens" mostrado nem os gráficos — comportamento intencional,
  já que filtrar por nome faria pouco sentido nos indicadores agregados).
- O detalhe expansível de cada linha (viagens individuais da pessoa) também
  respeita o filtro de data ativo.
- Botão "Limpar filtros" reseta os três controles (datas + nome) de uma vez.
- Os dois inputs de data ganham `min`/`max` = período coberto pela base
  inteira (`DATA.resumo.periodo_de`/`periodo_ate`), como guia visual.
- O texto "Período: DD/MM/AAAA – DD/MM/AAAA" no cabeçalho (dateline) **não**
  muda com o filtro — é uma informação fixa sobre a cobertura da base como
  um todo. Quem reflete o filtro é o tile "Período exibido" dentro da seção
  filtrável.

## Testes realizados

Sem framework de teste automatizado no projeto (é um dashboard estático).
Validação feita simulando interação real num Chrome headless
(`google-chrome --headless=new --dump-dom`), disparando eventos `input` nos
campos de data/busca via um script injetado depois do dashboard carregado, e
lendo o DOM resultante. Cenários cobertos, todos com o `dist/dashboard.html`
gerado a partir do banco real (1.277 viagens, 316 pessoas):

| Cenário | Resultado esperado | Resultado obtido |
|---|---|---|
| Sem filtro (baseline) | 1.277 viagens / 316 pessoas / 13.011 dias / 2020–2026 | ✅ igual |
| Filtro 2024-01-01 a 2024-12-31 | só viagens com `data_ida` em 2024 | ✅ 327 viagens / 172 pessoas / 3.201 dias / "2024"; ranking reordenado (Alessandro Facure Neves de Salles Soares no topo com 9 viagens/72 dias, condizente com seu total anual) |
| Mesmo filtro de data + busca "Ricardo" | tabela restrita a quem tem "Ricardo" no nome, indicadores continuam refletindo só o filtro de data | ✅ 3 linhas na tabela, indicadores inalterados em relação ao cenário anterior |
| Limpar filtros | volta exatamente ao baseline | ✅ 1.277 / 316 / 13.011 / 2020–2026, idêntico ao primeiro cenário |
| Intervalo sem nenhuma viagem (2030) | tabela vazia, mensagem de "nenhum resultado", indicadores zerados sem erro | ✅ 0 linhas, estado vazio visível, indicadores "0 / 0 / 0 dias / —" (sem `NaN`/`undefined`) |
| Gráfico "Viagens por ano" com filtro 2024 | só a barra de 2024 | ✅ 1 barra ("24") |
| Gráfico "Destinos mais frequentes" com filtro 2024 | recalculado só com viagens de 2024 | ✅ 10 barras, valores recalculados |

Também verificado: `node --check` no JavaScript extraído do template (sem
erro de sintaxe) e inspeção visual via screenshot headless dos controles.

## Impactos

Nenhum impacto em dados/back-end — mudança isolada no dashboard estático.
`gerar_dashboard.py` não precisou de alteração (o filtro é 100%
client-side, os dados brutos por viagem já eram embutidos no HTML).

## Como regenerar

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
source .venv/bin/activate
python -m viagens_cnen.gerar_dashboard
# republicar dist/dashboard.html como Artifact
```

## Rollback

Reverter `viagens_cnen/dashboard_template.html` para a versão anterior a
este commit e regerar — não afeta banco nem dados.
