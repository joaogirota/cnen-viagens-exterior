# Ranking de viagens internacionais autorizadas — CNEN

## O que foi feito

Criado o projeto `cnen-viagens-exterior`, que raspa o Diário Oficial da União
(DOU) em busca de despachos que autorizam servidores da Comissão Nacional de
Energia Nuclear (CNEN) a se ausentar do país, extrai nome, cargo, destino,
período, ônus e processo SEI de cada viagem, monta um ranking por pessoa
(número de viagens e dias totais no exterior) e publica um dashboard HTML
estático com esse ranking.

Componentes:

- `viagens_cnen/fetch.py` — busca pública em `in.gov.br/consulta/-/buscar/dou`,
  com bisseção automática de intervalo de datas (ver bug 7 abaixo).
- `viagens_cnen/parse_afastamento.py` — extrai viagens do texto dos despachos.
- `viagens_cnen/canon.py` — reconcilia grafias diferentes do mesmo nome.
- `viagens_cnen/db.py` / `ranking.py` — armazenamento SQLite e agregações.
- `viagens_cnen/dashboard_template.html` + `gerar_dashboard.py` — gera o
  HTML estático publicado como Artifact.
- `viagens_cnen/cli.py` — comandos `carregar-cache`, `importar`, `atualizar`,
  `ranking`, `exportar-json`.
- `data/cnen_viagens.db`, `data/_live_*.json` — banco e cache bruto local
  (não versionados; ver `.gitignore`).

Números atuais da base (05/08/2026): **1.277 viagens, 316 servidores
distintos, 13.011 dias no exterior somados, cobrindo 18/01/2020 a
22/08/2026** (a data mais recente é uma viagem já autorizada com início
futuro).

## Por quê

Pedido do usuário: transparência sobre quem mais viaja ao exterior com
autorização da CNEN, a partir de dado público oficial (DOU). Depois de uma
primeira versão publicada, o usuário reportou uma viagem real (de Leonardo
Lima de Brito) ausente do ranking — a investigação dessa lacuna pontual
acabou revelando um bug estrutural na busca (bug 7) que afetava a base
inteira, não só esse caso, o que motivou reprocessar todo o histórico.

## Fonte dos dados e formato real das autorizações

As autorizações **não** saem como "Portaria CNEN". São despachos publicados
sob o título "Afastamento do País autorizado…", em três variantes conforme a
época:

1. **2020–2024:** despacho do Gabinete do Ministro do órgão supervisor,
   listando um ou mais servidores por linha.
2. **2025 em diante:** despacho assinado pelo Presidente da CNEN (delegação
   pela Portaria MCTI nº 8.760/2024), mesmo formato de lista por linha.
3. **Meados de 2026:** despacho assinado diretamente pelo(a) Ministro(a) em
   estilo de prosa corrida, com o nome do servidor embutido no meio da frase
   ("AUTORIZA o afastamento do país do servidor NOME…") em vez de começar
   uma linha própria.

Existe ainda um quarto formato, de "Exposição de Motivos" assinado pelo
Presidente da República, usado para autorizar viagem da própria Ministra —
esse é **excluído deliberadamente** (ver bug 8), pois o objetivo é o ranking
de servidores da CNEN, não da ministra.

O parser (`parse_afastamento.py`) cobre os três primeiros formatos.

## Bugs encontrados e corrigidos durante a validação

1. **Chips de destino quebrados ao meio.** O destino já vem com vírgula
   interna ("Viena, Áustria"); juntar múltiplos destinos com vírgula e
   depois separar por vírgula no front-end quebrava "Viena, Áustria" em
   dois chips. Corrigido usando `||` como separador (`ranking.py`,
   `dashboard_template.html`).
2. **Extração de destino pegando o "em" errado.** Quando o texto tinha mais
   de um "em" antes da data (ex.: "...em que a CNEN coordena as atividades
   no Brasil, em Viena/Áustria, de 17/11/2024..."), o regex pegava o
   primeiro "em" em vez do mais próximo da data. Corrigido ancorando a
   busca de destino na posição do período já encontrado, pegando sempre o
   **último** "em" antes da data.
3. **Mesma pessoa duplicada no ranking por acentuação inconsistente.** O DOU
   não é consistente grafando o mesmo nome (ex.: "Cesar Marques Salgado" vs
   "César Marques Salgado" em despachos diferentes), fragmentando a
   contagem de viagens dessa pessoa em duas linhas do ranking. Corrigido com
   `canon.py`: agrupamento por chave sem acento, escolhendo como grafia
   canônica a mais frequente (desempate por nº de acentos e tamanho).
4. **Nome falso capturado de cabeçalho de despacho.** Em despachos com
   preâmbulo formal ("A MINISTRA DE ESTADO DA CIÊNCIA, ..., resolve: AUTORIZA
   o afastamento do país do servidor NOME,"), o nome do servidor aparece no
   meio da frase, não no início de uma linha — o parser original só
   reconhecia nomes no início de linha, então o preâmbulo inteiro virava um
   "nome" falso ("A Ministra de Estado da Ciência"), absorvendo os dados da
   viagem da pessoa real. Corrigido reconhecendo também nomes precedidos da
   frase "país do/da servidor(a)".
5. **Seção de CANCELAMENTO misturada com autorização de outra pessoa no
   mesmo despacho.** Um despacho pode conter uma autorização nova e, na
   sequência, uma seção "CANCELAMENTO" referente a uma viagem anterior de
   *outra* pessoa. Sem um corte entre as duas seções, o bloco da pessoa
   autorizada "absorvia" o texto do cancelamento — inclusive uma menção a
   CNEN que não era dela —, criando um registro para alguém que nem é
   servidor da CNEN (ex.: despacho de 31/07/2026, que autoriza um servidor
   do MCTI e cancela viagem do Presidente da CNEN no mesmo ato). Corrigido
   truncando o texto do despacho no primeiro "CANCELAMENTO"/"tornar sem
   efeito" antes de extrair os blocos por pessoa.
6. **Formato de data "de DD/MM e DD/MM/AAAA".** Achado ao investigar a
   viagem ausente de Leonardo Lima de Brito: o despacho de 08/04/2026 usa
   "e" em vez de "a" como conector, e a primeira data não tem ano
   ("de 25/04 e 03/05/2026"). O parser só reconhecia "a" como conector.
   Corrigido aceitando "a" ou "e" em todos os formatos de período, e
   adicionando um formato específico para dia/mês sem ano seguido de
   data completa.
7. **Paginação da busca do in.gov.br não funciona (bug estrutural, o mais
   sério).** `page=1`, `2`, `3` devolvem exatamente os mesmos resultados —
   confirmado repetidas vezes, inclusive isolando a requisição HTTP fora do
   projeto. O maior `delta` (tamanho de página) aceito na prática é 50;
   valores maiores caem de volta para 20. Sem paginação utilizável, qualquer
   janela de busca com mais de 50 atos ficava **silenciosamente truncada** —
   foi assim que a viagem de Leonardo Lima de Brito ficou de fora tanto do
   cache histórico reaproveitado quanto de uma primeira tentativa de
   re-busca ao vivo (que também usava só a primeira "página"). Corrigido em
   `fetch.py`: quando uma janela de datas retorna ≥50 itens (sinal de
   truncamento), ela é bissectada recursivamente em duas metades até cada
   sub-janela caber em uma página. **Impacto real medido:** re-raspando
   2020–2026 com a busca corrigida, o total de atos brutos encontrados
   passou de ~1.300 (cache antigo) para **mais de 7.700** — o cache/busca
   antiga estava perdendo a maioria dos resultados em qualquer período com
   atividade normal. O ranking final (1.277 viagens) é baseado inteiramente
   nessa rebusca corrigida, não mais no cache do `dou-cnen-scraper`.
8. **Despacho do Presidente da República virando nome de pessoa falso.** O
   despacho que autoriza a própria Ministra a viajar (formato de "Exposição
   de Motivos", assinado pela Presidência) tem estrutura totalmente
   diferente dos despachos de servidores; o parser capturava um trecho do
   cabeçalho como se fosse nome de pessoa ("Despacho do Presidente da
   República Ministério da Ciência"). Corrigido excluindo esse tipo de
   despacho da busca — está fora do escopo do ranking (é sobre a ministra,
   não um servidor da CNEN).
9. **Data de volta com ano errado no próprio DOU (duração negativa).** Dois
   registros do despacho de 16/11/2023 mostravam -3.643 dias de viagem — o
   DOU publicou a data de volta como "03/12/2013" em vez de "03/12/2023"
   (confirmado: o mesmo erro se repete idêntico nos dois servidores listados
   nesse despacho, então é erro de digitação da própria fonte oficial, não
   do parser). Em vez de adivinhar a correção, o parser agora descarta o
   período quando a data de volta é anterior à de ida — a viagem continua
   contando no total de viagens da pessoa, só não entra na soma de dias.

## O que fica como limitação aceita

- Destino é texto bruto do despacho, sem separar cidade/país em campos
  distintos nem normalizar nomes de país (ex.: aparecem variações como
  "Estados Unidos" e "EUA" como destinos distintos).
- Uma dúzia de destinos (~2,5% dos distintos) tem texto um pouco mais
  verboso por incluir trechos como ", no período" antes do corte — cosmético,
  não afeta a contagem.
- Um erro de digitação pontual no DOU original ("de e DD/MM/AAAA" em vez de
  "de DD/MM/AAAA", despacho de maio/2022) não é reconhecido; é 1 viagem em
  1.277.
- A API de Viagens do Portal da Transparência (`codigoOrgao=20301` para a
  CNEN) foi identificada como fonte estruturada complementar/validação
  cruzada futura, mas exige cadastro de e-mail para chave de API — não foi
  usada nesta versão.

## Impactos

- Ranking muito mais preciso e completo: de ~305 viagens (cache antigo) para
  1.277 viagens reais encontradas — o `dou-cnen-scraper` reaproveitado
  inicialmente **subestimava a base em cerca de 4×** por causa do bug 7.
- `fetch.py` agora é seguro para reuso em qualquer intervalo de datas,
  incluindo janelas com muita atividade, sem perder resultados
  silenciosamente.
- O cache bruto de cada ano re-raspado fica salvo em `data/_live_AAAA.json`
  (não versionado) — permite reconstruir o banco do zero sem raspar de novo.

## Como atualizar (manual, sob demanda)

Para trazer só o que é novo desde a última viagem no banco (uso normal,
rápido — a busca corrigida já não perde resultados em janelas curtas):

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
source .venv/bin/activate
python -m viagens_cnen.cli atualizar        # busca o que falta desde a última viagem no banco
python -m viagens_cnen.cli exportar-json
python -m viagens_cnen.gerar_dashboard
# republicar dist/dashboard.html como Artifact
```

## Rollback / reconstrução do zero

O banco (`data/cnen_viagens.db`) é inteiramente reconstruível a partir dos
JSONs brutos já raspados em `data/_live_AAAA.json` (2020–2026), sem precisar
raspar o DOU de novo:

```bash
rm -f data/cnen_viagens.db
for ano in 2020 2021 2022 2023 2024 2025; do
    python -m viagens_cnen.cli importar --arquivo "data/_live_${ano}.json"
done
python -m viagens_cnen.cli importar --arquivo data/_live_2026_v2.json
python -m viagens_cnen.cli exportar-json && python -m viagens_cnen.gerar_dashboard
```

`viagens_cnen/cli.py carregar-cache` (le o cache do projeto irmão
`dou-cnen-scraper`) ainda existe no código mas **não é mais usado** para
montar a base atual, por causa do bug 7 — fica só como fallback de último
caso caso os JSONs brutos acima sejam perdidos. Nada em
`dou-cnen-scraper/` foi modificado por este projeto.
