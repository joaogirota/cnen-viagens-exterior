# Identidade visual institucional CNEN

## O que foi feito

Reformulação visual completa do dashboard (as duas abas, DOU e Portal da
Transparência) para usar a identidade visual oficial da CNEN, no lugar da
paleta âmbar/marrom genérica e da tipografia serifada (Newsreader) usadas
até então. Nenhum dado, filtro, gráfico ou funcionalidade foi alterado —
só CSS, o `<head>`/masthead do HTML e o script de geração do dashboard
(embedding de fontes/logo).

## Fontes consultadas

1. **Site oficial da CNEN** (`gov.br/cnen`) — página de identidade visual
   (`.../institucional/identidade-visual-1/logomarcas`), de onde foram
   baixados os ZIPs oficiais de logomarca (`cnen-assinat.zip`,
   `cnen-reduzidas.zip`) contendo os PNGs em alta resolução (cor, positivo,
   negativo, horizontal/vertical) e o **Manual da Marca CNEN** em PDF
   (versão 1.0, 10/10/2025).
2. **Manual da Marca CNEN (PDF oficial)** — fonte primária das cores e da
   tipografia, extraído via `pdftotext -layout`. Trechos relevantes:
   - Cor (seção "Identidade cromática"): `Pantone 2767 C` / `CMYK 100-70-0-75`
     / `RGB 23,40,66` / `HEX #172842`; e `Pantone 165 C` / `CMYK 0-70-90-0`
     / `RGB 255,95,21` / `HEX #ff5f15`.
   - Tipografia (seção "Tipografia", p.15): *"A nova tipografia da
     assinatura foi escolhida para representar com clareza e harmonia a
     identidade visual da CNEN. A Poppins Medium, com seus traços
     arredondados e proporções equilibradas, combina precisão geométrica
     com suavidade..."*
   - Uso do logo: *"A versão horizontal [é] a preferencial."*
   - Significado das cores: laranja = "dinamismo, criatividade e
     vitalidade"; azul-escuro = "credibilidade, segurança e solidez".
3. **Pixel-sampling do PNG oficial** (`CNEN_cor_horiz.png`, 3544×1542,
   baixado do próprio ZIP oficial) — usado para confirmar
   independentemente os hex acima direto dos pixels do logo, sem depender
   só do texto extraído do PDF. Bateu exatamente com o manual.
4. **`/home/ubuntu/src/Joao/dashboaed-rmb`** (dashboard RMB, projeto de
   referência local) — usado só como referência de **layout/linguagem
   visual**: tratamento de masthead com logo + regra fina abaixo
   (`rmb-dashboard-visao-principal.png`), cards de estatística, tabela com
   linha de detalhe expansível, gráfico de barras horizontal/vertical.
   **Nenhum dado nem conteúdo desse projeto foi copiado** — só o padrão
   estrutural, adaptado com as cores e tipografia oficiais da CNEN (o
   projeto de referência usa azul genérico gov.br `#1351b4` e fonte Arial,
   nenhum dos dois reaproveitado aqui).
5. **`/home/ubuntu/src/Joao/SEI_dashboard`** (SEI+DashCNEN, projeto de
   referência local) — CSS revisado (`seipp-chrome/dashboard/style.css`)
   como segunda referência de padrões de componente (KPI cards, tabelas
   ordenáveis, badges com borda colorida). Usa uma paleta azul genérica
   (`#2563eb`) e fonte `system-ui`, também não reaproveitadas — serviu só
   de comparação para confirmar que os padrões de card/tabela adotados no
   dashboard CNEN são convencionais e legíveis, não para copiar cor ou
   fonte.

## Decisões de design

**Cor.** Os tokens CSS (`--ink`, `--accent`, `--accent-bar`, `--navy-accent`
etc.) foram recalculados a partir de `#172842` (azul-marinho, Pantone
2767C) e `#ff5f15` (laranja, Pantone 165C):

- `--ink` / `--card` (modo claro) usam o azul-marinho puro como cor de
  texto principal e o laranja puro só em elementos decorativos/gráficos
  (barras de gráfico, regra sob o cabeçalho) — o laranja puro sobre fundo
  claro tem contraste ~2.7:1, insuficiente para texto (WCAG AA exige
  4.5:1), mas é adequado para elementos gráficos (WCAG exige só 3:1 para
  "non-text contrast" / elementos gráficos grandes).
- `--accent` (texto/links/tag "Internacional") usa uma variante mais
  escura do laranja, `#af3f0b`, calculada para ficar em ~5.1:1 de
  contraste sobre o fundo com tingimento laranja (`--accent-soft`) — acima
  do mínimo AA.
- `--navy-accent` (tag "Nacional") usa `#24447a`, uma variante do
  azul-marinho ligeiramente mais clara que `--ink` para diferenciar o tag
  do texto comum, calculada para ~8.3:1 de contraste sobre
  `--navy-soft`.
- Modo escuro reaproveita o próprio azul-marinho da marca como cor de
  fundo dos cards (`--card: #172842`), com `--paper` um azul ainda mais
  escuro (`#0c1420`) por trás; o texto e os acentos usam variantes mais
  claras (`--accent: #ff7a3d`, `--navy-accent: #a9c4ea`) recalculadas para
  manter contraste ≥4.5:1 nesse fundo escuro.
- Todos os contrastes foram calculados em Python com a fórmula de
  luminância relativa do WCAG (mesmo método usado nas fases anteriores do
  projeto), não estimados visualmente.

**Tipografia.** Poppins (pesos 400/500/600/700, arquivos estáticos —
Poppins não existe como fonte variável no Google Fonts, diferente da
Newsreader usada antes) substitui a Newsreader em todo o dashboard. A
classe `.serif` foi renomeada para `.brand` (references atualizadas em
todos os `<h1>`/`<h2>` e no template JS de stat tile), já que a fonte
deixou de ser serifada.

**Logo.** Adicionado ao masthead, versão horizontal reduzida (mark +
wordmark, sem tagline — `CNEN_cor_horiz_reduz.png` / `CNEN_cor_neg_horiz_reduz.png`
do ZIP oficial "reduzidas"), redimensionada para 900px de largura antes do
embed em base64 para controlar o tamanho do arquivo. Duas variantes
(`cnen-logo-claro.png` colorida para fundo claro, `cnen-logo-escuro.png`
laranja+branco para fundo escuro), trocadas via CSS (`prefers-color-scheme`
+ `data-theme`), no mesmo padrão já usado para as cores.

**Regra sob o cabeçalho.** `header.masthead` trocou a borda dupla cinza
por uma regra sólida de 3px na cor `--accent-bar` (laranja da marca),
inspirada no padrão de "logo + regra fina" visto no
`rmb-dashboard-visao-principal.png`.

**Badges nacional/internacional (aba Portal).** Antes usavam verde
genérico (`--good`/`--good-soft`, removido). Agora usam as duas cores da
marca: laranja para "Internacional" (o manual associa laranja a
"dinamismo... marca que atua na fronteira da ciência e da inovação") e
azul-marinho para "Nacional" (o manual associa azul-escuro a
"credibilidade, segurança e solidez") — uma escolha de cor com significado
extraído do próprio manual, não arbitrária.

## O que NÃO foi copiado dos projetos de referência

Por instrução explícita, só a linguagem visual (logo, cor, tipografia,
hierarquia, espaçamento) foi observada nos dois projetos locais — nenhum
dado, texto, nome de variável de dados ou conteúdo de negócio foi copiado
de `dashboaed-rmb` ou `SEI_dashboard`. As cores usadas nesses dois projetos
(`#1351b4` azul genérico gov.br e `#2563eb` azul genérico) foram
explicitamente descartadas em favor das cores oficiais confirmadas no
manual da marca CNEN.

## Testes realizados (Chrome headless via Puppeteer, script descartável)

- Fonte Poppins aplicada (`font-family` computado do `<h1>` confirmado).
- Logo claro visível e carregado (`naturalWidth > 0`) no tema claro; logo
  escuro com `display: none` no tema claro e vice-versa no `data-theme=dark`.
- Tokens `--accent-bar` (`#ff5f15`) e `--ink` (`#172842`) confirmados via
  `getComputedStyle`.
- Aba DOU: 4 stat tiles, 316 linhas; filtro por nome ("silva" → 29);
  filtro de ônus ("sem" → 4); limpar filtros restaura 316; expandir/colapsar
  detalhe da 1ª linha funcionando (`aria-expanded` alterna).
- Troca para aba Portal: 5 stat tiles, 1.054 linhas; aba DOU confirmada
  **não afetada** (continua com 316 linhas) — sem contaminação entre
  painéis.
- Cores computadas das tags de detalhe: `.tipo-tag.nacional` →
  `rgb(36,68,122)` (= `#24447a`); `.tipo-tag.internacional` →
  `rgb(175,63,11)` (= `#af3f0b`) — batendo exatamente com os tokens
  calculados.
- Filtro tipo=Internacional (→275), filtro destino="brasilia" (→283),
  limpar filtros — todos consistentes.
- Zero erros de console/página em todo o percurso de teste.
- Capturas de tela: desktop claro, desktop escuro, mobile (390px) claro,
  detalhe de viagem expandido, seção de gráficos — todas conferidas
  visualmente (logo, cores, tipografia e layout coerentes nas duas abas,
  nos dois temas e nos dois tamanhos de tela).
- Script de teste (`disposable/validar_dashboard.js`, Puppeteer via Chrome
  do sistema) descartado após a validação, conforme convenção do projeto.

## Como reproduzir

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
source .venv/bin/activate
python -m viagens_cnen.gerar_dashboard
```

Os assets de marca (fontes Poppins e logos) ficam versionados em
`assets/poppins-*.woff2` e `assets/cnen_oficial/*.png`; não precisam ser
baixados de novo a menos que o manual da marca mude.

## Rollback

`git revert` do commit desta mudança restaura o template anterior
(Newsreader + paleta âmbar). Como nenhum dado ou schema foi alterado, o
rollback é seguro e não afeta `data/`, o banco SQLite nem os módulos de
ingestão.
