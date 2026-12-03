#!/usr/bin/env bash
# Deploy de uma versão do Pace Lab no servidor (fase 9, etapa 10, #14; ADR 0020; runbook docs/runbooks/deploy.md).
#
# Uso: deploy.sh 0.9.0
# Pelo GitHub Actions a versão chega em SSH_ORIGINAL_COMMAND: a chave do CI só consegue rodar este script
# (authorized_keys com command= e restrict), então o texto recebido é tratado como dado e conferido.
#
# Passos: baixa a imagem, faz backup do banco, troca VERSAO no .env, sobe a API nova (as migrações rodam ao subir),
# espera o contêiner ficar saudável e roda o conferir.py. Se algo falhar, volta para a versão anterior.
# Imprime só versões e estados (o registro do Actions é público): nada de endereço, conta ou log da API.
#
# Variáveis (só para o teste no CI): PASTA (padrão /opt/pacelab), BACKUP (comando de backup, padrão
# $PASTA/backup.sh, roda com sudo) e ESPERA_S (tempo máximo para ficar saudável, padrão 300).
set -euo pipefail

PASTA="${PASTA:-/opt/pacelab}"
BACKUP="${BACKUP:-$PASTA/backup.sh}"
ESPERA_S="${ESPERA_S:-300}"
IMAGEM=ghcr.io/almeidalucas78/pace-lab

nova="${SSH_ORIGINAL_COMMAND:-${1:-}}"
if ! [[ "$nova" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]]; then
    echo "versão inválida (exemplo: 0.9.0)" >&2
    exit 2
fi

cd "$PASTA"
exec 9>"$PASTA/.deploy.lock"
flock -n 9 || { echo "outro deploy em andamento" >&2; exit 1; }

anterior="$(sed -n 's/^VERSAO=//p' .env | tail -1)"
if [ -z "$anterior" ]; then
    echo "VERSAO não está no .env: sem ela não há para onde voltar (veja o runbook)" >&2
    exit 1
fi
if [ "$anterior" = "$nova" ]; then
    echo "a versão $nova já está no ar"
    exit 0
fi
echo "deploy: $anterior -> $nova"

esquema() { docker compose exec -T banco psql -U pacelab -d pacelab -Atc "SELECT version_num FROM alembic_version" </dev/null 2>/dev/null || echo "?"; }
registrar() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $anterior -> $nova: $1" >>"$PASTA/deploys.log"; }

# 1. Imagem (versões publicadas não mudam: se já existe aqui, não baixa de novo). Falhou, nada foi mexido.
docker image inspect "$IMAGEM:$nova" >/dev/null 2>&1 || docker pull -q "$IMAGEM:$nova" >/dev/null
echo "imagem $nova pronta"

# 2. Backup antes de qualquer mudança no banco.
sudo -n "$BACKUP"
esquema_antes="$(esquema)"

trocar() {
    if grep -q '^VERSAO=' .env; then sed -i "s/^VERSAO=.*/VERSAO=$1/" .env; else echo "VERSAO=$1" >>.env; fi
    docker compose up -d api >/dev/null 2>&1
}

no_ar() {  # versão: a API roda essa imagem, ficou saudável e passou no conferir.py
    local fim=$((SECONDS + ESPERA_S)) id estado imagem
    while [ $SECONDS -lt $fim ]; do
        id="$(docker compose ps -q api)"
        imagem="$(docker inspect -f '{{.Config.Image}}' "$id" 2>/dev/null || true)"
        estado="$(docker inspect -f '{{.State.Health.Status}}' "$id" 2>/dev/null || true)"
        if [ "$imagem" = "$IMAGEM:$1" ] && [ "$estado" = healthy ]; then
            python3 "$PASTA/conferir.py" http://127.0.0.1:8000 >/dev/null && return 0
            echo "conferir.py falhou" >&2
            return 1
        fi
        [ "$estado" = unhealthy ] && { echo "contêiner da $1 ficou doente" >&2; return 1; }
        sleep 5
    done
    echo "a $1 não ficou saudável em $ESPERA_S s" >&2
    return 1
}

# 3. Troca e conferência.
trocar "$nova"
if no_ar "$nova"; then
    registrar ok
    echo "versão $nova no ar (esquema do banco: $esquema_antes -> $(esquema))"
    exit 0
fi

# 4. Volta para a anterior.
esquema_depois="$(esquema)"
echo "voltando para $anterior" >&2
docker compose logs --no-color --tail 200 api >"$PASTA/deploy-falhou.log" 2>&1 || true
trocar "$anterior"
if [ "$esquema_depois" != "$esquema_antes" ]; then
    echo "ATENÇÃO: a $nova migrou o banco ($esquema_antes -> $esquema_depois); se a $anterior não funcionar com ele," \
        "restaure o backup feito agora (docs/runbooks/rollback.md)" >&2
fi
if no_ar "$anterior"; then
    registrar "falhou, voltou para $anterior"
    echo "a $nova falhou; a $anterior voltou ao ar (registros da API em deploy-falhou.log no servidor)" >&2
    exit 1
fi
registrar "falhou e a volta também falhou"
echo "ATENÇÃO: a $anterior também não subiu; o Pace Lab está fora do ar (docs/runbooks/rollback.md)" >&2
exit 3
