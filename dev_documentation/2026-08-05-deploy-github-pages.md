# Deploy do dashboard no GitHub Pages

## O que foi feito

O dashboard estático (`dist/dashboard.html`, gerado por
`viagens_cnen/gerar_dashboard.py`) passou a ser publicado também via
**GitHub Pages**, além do Artifact já publicado no Claude. Uma cópia do
arquivo gerado é commitada em `docs/index.html` — é esse caminho
(`main` branch, pasta `/docs`) que o GitHub Pages serve.

`docs/` **não** é gerado automaticamente pelo `gerar_dashboard.py` nem está
no `.gitignore` (ao contrário de `dist/`, que é build output efêmero) —
é atualizado manualmente com uma cópia do `dist/dashboard.html` a cada
atualização que o usuário quiser publicar.

## Por quê

Pedido do usuário: publicar o dashboard num lugar gratuito e com URL
própria, fora do Claude. GitHub Pages foi escolhido porque:
- É gratuito, sem limite de tempo, sem cartão de crédito.
- O usuário já tinha `gh` (GitHub CLI) autenticado nesta máquina — nenhuma
  conta nova precisou ser criada.
- O dashboard é um único HTML autocontido (CSS, fonte em base64, JS e os
  dados da base embutidos como JSON) — não precisa de build step nem de
  servidor, exatamente o que o Pages serve bem.

O repositório (`jgirota/cnen-viagens-exterior` no GitHub) é **privado**,
por escolha do usuário — o código do raspador fica visível só para ele. O
*site* publicado pelo Pages é público de qualquer forma (assim que o Pages
funciona), mas isso é só o HTML final, não o código-fonte.

## Como atualizar o site publicado

Depois de rodar `atualizar` + `exportar-json` + `gerar_dashboard` (ver
READMEs anteriores), para levar a atualização ao GitHub Pages:

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
cp dist/dashboard.html docs/index.html
git add docs/index.html
git commit -m "chore: atualizar dashboard publicado"
git push origin main
```

O Pages redeploya automaticamente em ~1 minuto após o push em `main`.

## URL

https://jgirota.github.io/cnen-viagens-exterior/

## Rollback

Desativar em Settings → Pages do repositório no GitHub, ou reverter o
commit em `docs/index.html`. Não afeta o Artifact publicado no Claude nem
o banco de dados local.
