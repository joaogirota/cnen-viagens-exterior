#!/usr/bin/env bash
# Salva a chave de API do Portal da Transparencia em .env, localmente,
# sem passar pelo chat/historico do Claude. Rode isto direto no terminal,
# colando a chave como argumento (numa linha so):
#
#   bash /home/ubuntu/src/Joao/cnen-viagens-exterior/scripts/configurar_chave_portal_transparencia.sh 'SUA_CHAVE_AQUI'
#
# Dica: se comecar o comando com um espaco em branco antes de "bash", a
# maioria dos shells (bash com HISTCONTROL=ignorespace/ignoreboth, que e o
# padrao em varias distros) nao grava esse comando no historico.
set -euo pipefail

PROJETO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJETO_DIR/.env"

CHAVE="${1:-}"
if [ -z "$CHAVE" ]; then
  echo "Uso: bash $0 'SUA_CHAVE_AQUI'" >&2
  exit 1
fi

touch "$ENV_FILE"
grep -v '^PORTAL_TRANSPARENCIA_API_KEY=' "$ENV_FILE" > "$ENV_FILE.tmp" 2>/dev/null || true
mv "$ENV_FILE.tmp" "$ENV_FILE"
echo "PORTAL_TRANSPARENCIA_API_KEY=$CHAVE" >> "$ENV_FILE"
chmod 600 "$ENV_FILE"

echo "Chave salva em $ENV_FILE (permissao restrita ao seu usuario, arquivo fora do git)."
