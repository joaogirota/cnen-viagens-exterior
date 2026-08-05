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
- O usuário já tinha `gh` (GitHub CLI) autenticado nesta máquina.
- O dashboard é um único HTML autocontido (CSS, fonte em base64, JS e os
  dados da base embutidos como JSON) — não precisa de build step nem de
  servidor, exatamente o que o Pages serve bem.

## Conta e repositório

O repositório é **público**, em **`joaogirota/cnen-viagens-exterior`**.

Histórico da decisão (relevante se precisar mexer de novo):
- Primeiro o repositório foi criado como **privado** na conta `jgirota`
  (a que já estava autenticada por padrão na máquina).
- GitHub Pages grátis **não funciona em repositório privado** — só em
  planos pagos (Pro/Team/Enterprise). Isso só foi descoberto na hora de
  ativar o Pages (`gh api .../pages` devolveu 422 "Your current plan does
  not support GitHub Pages for this repository").
- O usuário preferia usar a conta `joaogirota`, não `jgirota` — autenticou
  a segunda conta via `gh auth login` e trocou a ativa com `gh auth switch`.
- Repositório antigo em `jgirota/cnen-viagens-exterior` foi deletado
  (precisou de `gh auth refresh -h github.com -s delete_repo`, escopo que
  não vem por padrão) e recriado como **público** em `joaogirota`.
- **Importante:** `gh auth switch` só troca a conta usada pelos comandos
  `gh` (ex.: `gh repo create`); as operações `git push`/`pull` via HTTPS
  usam um credential helper separado que não atualiza sozinho — foi
  preciso rodar `gh auth setup-git` depois de trocar de conta, senão o
  `git push` continuava autenticando como a conta antiga e falhava com 403
  "Permission denied".

Se precisar trocar de conta de novo: `gh auth switch -h github.com -u <conta>`
seguido de `gh auth setup-git` antes de qualquer `git push`/`pull`.

## Como atualizar o site publicado

Depois de rodar `atualizar` + `exportar-json` + `gerar_dashboard` (ver
dev_documentation anteriores), para levar a atualização ao GitHub Pages:

```bash
cd /home/ubuntu/src/Joao/cnen-viagens-exterior
cp dist/dashboard.html docs/index.html
git add docs/index.html
git commit -m "chore: atualizar dashboard publicado"
git push origin main
```

O Pages redeploya automaticamente em cerca de 1 minuto após o push em
`main`.

## URL

https://joaogirota.github.io/cnen-viagens-exterior/

## Rollback

Desativar em Settings → Pages do repositório no GitHub, ou reverter o
commit em `docs/index.html`. Não afeta o Artifact publicado no Claude nem
o banco de dados local.
