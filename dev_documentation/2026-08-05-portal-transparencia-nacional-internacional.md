# Portal da Transparência — viagens nacionais e internacionais

## O que foi feito

Adicionada uma segunda fonte de dados ao projeto, independente do DOU: o
**Portal da Transparência**, que cobre viagens **nacionais e
internacionais** (o DOU só cobre autorizações de viagem internacional). O
dashboard ganhou uma segunda aba, "Portal da Transparência", ao lado da aba
"Diário Oficial" já existente — cada uma com seu próprio ranking,
indicadores, filtros e gráficos, sem misturar os dados das duas fontes.

Números da base nova (2020–2026): **10.687 viagens (9.622 nacionais +
1.065 internacionais), 1.054 servidores distintos, R$ 33,8 milhões em
diárias/passagens/outros gastos**.

Componentes novos:
- `viagens_cnen/portal_csv.py` — ingestão via download em massa (CSV) do
  Portal da Transparência. **Fonte final usada no dashboard.**
- `viagens_cnen/portal_transparencia.py` + `models_portal.py` — ingestão
  alternativa via API REST com chave. Não usada pelo dashboard (ver "Duas
  tentativas" abaixo), mantida no código como caminho documentado.
- `viagens_cnen/ranking_portal.py` — agregações (ranking, resumo, top
  destinos, viagens por mês) a partir de `viagens_portal` no banco.
- `viagens_cnen/db.py` — nova tabela `viagens_portal`.
- `viagens_cnen/cli.py` — comandos `portal-atualizar`, `portal-ranking`,
  `portal-exportar-json`.
- `scripts/configurar_chave_portal_transparencia.sh` — utilitário para
  configurar a chave de API sem ela passar pelo chat (usado só pela
  tentativa via REST, que acabou não sendo a fonte final).

## Por quê

Pedido do usuário: "raspar o portal da transparência e ver viagens
nacionais e as internacionais também" — o DOU só cobre autorizações de
viagem internacional (é a natureza jurídica do "afastamento do país"), não
existe um ato equivalente publicado no DOU para viagens nacionais.

## Duas tentativas: API REST vs. download em massa (CSV)

**Primeira tentativa — API REST (`/api-de-dados/viagens`, com chave):**
funciona, classifica `tipoViagem` (Nacional/Internacional) prontinho, mas
**não expõe destino em nenhum campo** — confirmado lendo o schema oficial
`ViagemDTO` no OpenAPI da própria API
(`https://api.portaldatransparencia.gov.br/v3/api-docs`). Tentei os
endpoints `/viagens/{id}/trechos` e `/viagens/{id}/pagamentos` (existem nos
arquivos de download em massa) e não existem na API REST — devolvem 403
vazio do CloudFront, nem chegam no aplicativo. Também tem uma
particularidade de paginação: `dataIdaDe/Ate` e `dataRetornoDe/Ate` são
dois filtros obrigatórios e independentes, cada um limitado a ~1 mês; se
não parear o mês de ida com o mês de ida **e** o mês seguinte de retorno,
perde ~29% das viagens (as que atravessam a virada do mês) — descoberto
testando ao vivo, documentado em `portal_transparencia.py`.

**Segunda tentativa — download em massa (CSV), sugerida pelo usuário:**
`https://portaldatransparencia.gov.br/download-de-dados/viagens/{ano}` —
sem chave de API, um ZIP por ano (todos os órgãos do governo, não só a
CNEN), redireciona pra um bucket público (`dadosabertos-download.cgu.gov.br`).
Cada ZIP tem 4 CSVs: `Viagem`, `Trecho`, `Pagamento`, `Passagem`. O arquivo
`Viagem` já tem uma coluna "Destinos" pronta, e o arquivo `Trecho` tem
origem/destino separados por país/UF/cidade por trecho de viagem — dá pra
derivar a classificação Nacional/Internacional (qualquer trecho com país
de destino ≠ "Brasil") sem depender do campo pronto da API REST. **Essa é
a fonte usada no dashboard.** Validação cruzada: a contagem de 2024 bateu
quase exatamente entre os dois métodos (2418 via CSV vs. 2417 via API
REST).

Motivo de manter os dois módulos no código: o trabalho da tentativa REST já
estava pronto e funcionando quando a limitação de destino foi descoberta;
em vez de descartar, ficou documentado como caminho alternativo (mais
simples de manter atualizado incrementalmente — 1 request por mês — mas
sem destino).

## Detalhes técnicos do CSV

- Encoding Latin-1 (não UTF-8), delimitador `;`, tudo entre aspas, números
  em formato BR ("857,82"). Confirmado testando ao vivo — corrompe se lido
  como UTF-8.
- Arquivos grandes (~150MB comprimido, ~1.1GB descomprimido por ano, todos
  os órgãos) — extração feita em streaming direto de dentro do ZIP
  (`zipfile` + `TextIOWrapper`), nunca escrevendo o CSV inteiro em disco
  nem carregando tudo em memória. Filtra por
  `"Nome órgão solicitante" == "Comissão Nacional de Energia Nuclear"`
  antes de guardar qualquer coisa.
- Junção `Viagem` + `Trecho` pela coluna "Identificador do processo de
  viagem" (chave estável, virou chave primária da tabela).
- Destino "legível" por viagem: concatena os trechos marcados como
  `missao=Sim` (ou todos, se nenhum tiver essa marca — despachos de volta à
  origem não entram na lista de destino).
- ZIPs baixados ficam em cache local (`data/portal_csv_cache/`, não
  versionado) — anos passados não são rebaixados; o ano corrente é sempre
  rebaixado (o nome do arquivo muda a cada atualização da CGU, então o
  cache não fica desatualizado silenciosamente).

## Testes realizados

- Contagem 2024 validada cruzando os dois métodos (CSV vs. REST): 2418 vs.
  2417, diferença de 1 registro.
- Contagem total 2020-2026 validada da mesma forma: 10.687 (CSV) vs. 10.681
  (REST), diferença de 6 registros em 10 mil+ — aceitável, não investigada
  a fundo (provável diferença de status de alguns registros de borda).
- Dashboard com as duas abas validado em Chrome headless: tabelas populadas
  (316 linhas DOU, 1054 linhas Portal), filtros do painel Portal testados
  isoladamente e combinados (tipo=Internacional sozinho: 1.065/275 pessoas;
  + data 2024: 250/139; + destino="viena": 100/69 — todos batendo com o
  esperado), limpar filtros volta ao baseline exato, e confirmado que
  filtrar um painel **não afeta o outro** (aba DOU permaneceu com 316
  linhas durante todos os testes do painel Portal).
- Visual conferido em desktop (1400px) e mobile (420px) nas duas abas.

## O que fica como limitação aceita

- Valores financeiros refletem o que estava lançado no arquivo da CGU no
  momento da extração — viagens muito recentes podem não ter valor final
  lançado ainda (aparecem como R$ 0 em alguns casos).
- Os módulos de API REST (`portal_transparencia.py`, `models_portal.py`)
  não são exercitados pelo CLI nem pelo dashboard — ficam como código morto
  de fato, só documentado. Se algum dia forem removidos, isso é seguro.
- Destino não é normalizado entre as duas abas (DOU usa texto livre do
  despacho; Portal usa "Cidade, UF" ou "Cidade, País" derivado do Trecho) —
  o mesmo destino real pode aparecer com grafias um pouco diferentes entre
  as duas abas. Não é um problema prático porque as abas nunca comparam
  destino diretamente uma com a outra.

## Como atualizar

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
source .venv/bin/activate
python -m viagens_cnen.cli portal-atualizar   # ~1-2min, baixa o ano corrente de novo + preenche anos faltantes
python -m viagens_cnen.cli portal-exportar-json
python -m viagens_cnen.cli exportar-json      # (dashboard usa as duas fontes)
python -m viagens_cnen.gerar_dashboard
```

## Rollback

Apagar a tabela `viagens_portal` do banco e rodar `portal-atualizar` de
novo reconstrói do zero a partir do cache local de ZIPs (ou baixa de novo
se o cache tiver sido limpo). Não afeta a tabela `viagens` (DOU).
