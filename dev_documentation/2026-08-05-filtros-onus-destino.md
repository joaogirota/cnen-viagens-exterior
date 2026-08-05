# Filtros de ônus e de destino no dashboard

## O que foi modificado

`viagens_cnen/dashboard_template.html`: adicionados dois filtros novos, ao
lado dos filtros de nome e de intervalo de datas já existentes:

1. **Ônus** — `<select>` com "Ônus: todos" (padrão), "Com ônus", "Sem ônus".
2. **Destino** — campo de busca textual parcial, aplicada ao campo
   `destino` de cada viagem.

Só mudança no template/JS do dashboard estático — nenhuma mudança em
`fetch.py`, `parse_afastamento.py`, `db.py`, `ranking.py` ou `cli.py`.

## Por quê

Pedido do usuário: filtrar viagens por ônus (quem viajou com/sem custo para
a CNEN) e por destino (ex.: "quantas viagens foram pra Viena"), combinável
com os filtros já existentes.

## Regra de classificação do ônus

A base tem só 6 valores distintos no campo `onus` (checado direto no banco,
1.277 registros):

| Valor bruto | Ocorrências |
|---|---|
| `com ônus limitado` | 846 |
| `com ônus para a CNEN` | 277 |
| `com ônus` | 129 |
| `com ônus para CNEN` | 18 |
| `sem ônus` | 4 |
| *(nulo — não identificado no despacho)* | 3 |

Em vez de listar essas frases exatas (frágil a qualquer variante nova, ex.
um despacho futuro que diga "com ônus para o Ministério X"), a classificação
olha só a **primeira palavra** do texto, em minúsculas:

```js
function classificaOnus(onusBruto) {
  if (!onusBruto) return null;
  var primeiraPalavra = onusBruto.trim().toLowerCase().split(/\s+/)[0];
  if (primeiraPalavra === "sem") return "sem";
  if (primeiraPalavra === "com") return "com";
  return null;
}
```

Isso cobre as 6 variantes atuais e qualquer variante futura que siga o
mesmo padrão gramatical do parser (`ONUS_RE` em `parse_afastamento.py`
sempre captura a partir de "com" ou "sem"). Os 3 registros sem ônus
identificado (`null`) não entram em nenhuma das duas categorias — só
aparecem quando o filtro está em "Ônus: todos" (comportamento esperado,
já que o pedido especificou exatamente 3 opções: Todos / Com ônus / Sem
ônus, sem uma quarta categoria para "não informado").

## Filtro de destino

Busca textual parcial (substring), reaproveitando a mesma função `norm()`
já usada no filtro de nome — minúsculas + remoção de acentos via
`String.normalize("NFD")` + regex de marcas diacríticas. "ÁUSTRIA",
"áustria" e "austria" dão o mesmo resultado; busca por "viena" ou "Viena"
também.

## Como os filtros se combinam

Os quatro filtros (data, destino, ônus, nome) foram unificados numa única
função `filtrarViagens(viagens, {inicio, fim, destino, onus})` que filtra
no nível de **viagem individual** (data, destino e ônus são atributos da
viagem). O resultado é agregado por pessoa (`agregarPorPessoa`) e só
**depois** o filtro de **nome** (atributo da pessoa) é aplicado sobre as
linhas já agregadas — por isso o filtro de nome só esconde/mostra linhas da
tabela, enquanto data/destino/ônus mudam os indicadores e os gráficos
também (que refletem o conjunto de viagens filtrado, antes do filtro de
nome). O detalhe expansível de cada pessoa também respeita todos os
filtros ativos.

## Testes realizados

Mesma abordagem da mudança anterior (sem framework de teste automatizado —
dashboard estático): interação simulada em Chrome headless
(`google-chrome --headless=new --dump-dom`), disparando eventos `input`
(campos de texto) e `change` (select) via script injetado após o dashboard
carregar. Números de referência conferidos direto no banco (`sqlite3`)
antes de comparar com o resultado do dashboard:

| Cenário | Esperado (SQL) | Obtido no dashboard |
|---|---|---|
| Baseline (sem filtro) | 1.277 viagens / 316 pessoas | ✅ igual |
| Ônus = Sem | 4 viagens (`onus LIKE 'sem%'`) | ✅ 4 viagens / 4 pessoas / 28 dias / período 2025–2026 |
| Ônus = Com | 1.270 viagens (`onus LIKE 'com%'`) | ✅ 1.270 viagens / 316 pessoas |
| Destino = "viena" (minúsculo, sem acento) | 515 (`destino LIKE '%iena%'`) | ✅ 515 viagens / 174 pessoas |
| Destino = "ÁUSTRIA" (maiúsculo, com acento) | 536 (`destino LIKE '%ustria%' OR '%ústria%'`) | ✅ 536 viagens / 182 pessoas |
| Destino = "austria" (minúsculo, sem acento) | mesmo valor acima | ✅ idêntico a "ÁUSTRIA" (536/182) — confirma case/acento-insensível |
| Combinado: destino="austria" + ônus="com" + nome="Ricardo" | — | ✅ 3 linhas; 1º = Ricardo Fraga Gutterres, 18 viagens/149 dias; detalhe expandido mostra 18 viagens, todas para "Viena, Áustria" (consistente com o filtro) |
| Gráfico "Destinos" com ônus=Sem | só os destinos das 4 viagens sem ônus | ✅ 2 barras: Porto de Espanha (Trindade e Tobago), Montevidéu (Uruguai) |
| Gráfico "Viagens por ano" com ônus=Sem | só os anos das 4 viagens | ✅ 2 barras: 2025, 2026 |
| Limpar filtros | volta ao baseline, todos os 5 controles resetados | ✅ 1.277/316, `<select>` e busca de destino voltam vazios |

Também verificado: `node --check` no JS extraído do template (sintaxe OK) e
inspeção visual via screenshot headless em desktop (1400px) e mobile
(420px) — os 5 controles quebram linha graciosamente em telas estreitas.

## Impactos

Nenhum impacto em dados/back-end — mudança isolada no dashboard estático,
mesmo padrão da mudança anterior (filtro de datas).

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
