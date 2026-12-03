#!/usr/bin/env bash
# Backup diário do banco do Pace Lab (fase 9, etapa 6, #10; guia em docs/servidor.md, decisão no ADR 0019).
#
# pg_dump do Postgres do compose, criptografado com age para a chave pública /opt/pacelab/backup.pub (a chave
# privada fica só no PC do dono), enviado ao Object Storage da Oracle pela identidade da própria máquina
# (instance principal: nenhuma chave da Oracle no servidor). Todo dia vai para diario/; aos domingos também para
# semanal/. As regras de ciclo de vida do bucket apagam os antigos (7 diários, 4 semanais). Ficam também as 3
# cópias mais novas na máquina, já criptografadas.
#
# Roda pelo pacelab-backup.timer como root. Lê NAMESPACE e BUCKET de /opt/pacelab/backup.env.
set -euo pipefail

PASTA=/opt/pacelab
LOCAL=$PASTA/backups
MANTER_LOCAL=3

# shellcheck source=/dev/null
source "$PASTA/backup.env"
: "${NAMESPACE:?defina NAMESPACE em backup.env}" "${BUCKET:?defina BUCKET em backup.env}"

umask 077
mkdir -p "$LOCAL"
nome="pacelab-$(date -u +%Y-%m-%dT%H%MZ).dump.age"
parcial="$LOCAL/.$nome.parcial"
trap 'rm -f "$parcial"' EXIT

cd "$PASTA"
# pipefail: se o pg_dump falhar, o script para aqui e nada é enviado.
docker compose exec -T banco pg_dump -U pacelab -d pacelab -Fc | age -R "$PASTA/backup.pub" > "$parcial"

tamanho=$(stat -c %s "$parcial")
if [ "$tamanho" -lt 1024 ] || [ "$(head -c 21 "$parcial")" != "age-encryption.org/v1" ]; then
    echo "backup suspeito ($tamanho bytes); nada enviado" >&2
    exit 1
fi
mv "$parcial" "$LOCAL/$nome"

enviar() {
    oci os object put --auth instance_principal --namespace-name "$NAMESPACE" --bucket-name "$BUCKET" \
        --name "$1/$nome" --file "$LOCAL/$nome" --no-multipart --no-overwrite >/dev/null
    echo "enviado: $1/$nome ($tamanho bytes)"
}
enviar diario
if [ "$(date +%u)" = 7 ]; then
    enviar semanal
fi

# Cópias locais: só as mais novas.
ls -1t "$LOCAL"/pacelab-*.dump.age | tail -n +$((MANTER_LOCAL + 1)) | xargs -r rm -f
date -u +%Y-%m-%dT%H:%M:%SZ > "$LOCAL/ultimo-ok"
