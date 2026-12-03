#!/usr/bin/env bash
# Prepara o destino do backup do banco na Oracle pela OCI CLI (fase 9, etapa 6, #10; guia em docs/servidor.md,
# decisão no ADR 0019).
#
# Uso (Git Bash, depois de `oci session authenticate --profile-name pacelab`):
#   infra/oracle/criar-backup.sh
#
# Cria, se ainda não existirem:
# - o bucket privado BUCKET (padrão pacelab-backups), sem versões e sem acesso público;
# - as regras de ciclo de vida: diario/ apagado com 8 dias, semanal/ com 29 (sobram 7 diários e 4 semanais);
# - a política que deixa o próprio Object Storage da região aplicar essas regras;
# - o grupo dinâmico com só a máquina "pacelab" e a política dele: criar objetos novos e listar, nesse bucket e
#   em mais nada. Sem apagar nem sobrescrever: quem invadir o servidor não consegue destruir os backups.
# No fim imprime o NAMESPACE para o /opt/pacelab/backup.env do servidor. Nada é gravado no repositório.
set -euo pipefail

PERFIL="${OCI_PERFIL:-pacelab}"
OCI="${OCI_EXE:-$HOME/.oci-cli/Scripts/oci.exe}"
REGIAO="${REGIAO:-sa-saopaulo-1}"
BUCKET="${BUCKET:-pacelab-backups}"
GRUPO=pacelab-servidor
DIAS_DIARIO=8
DIAS_SEMANAL=29

oci_() { "$OCI" --profile "$PERFIL" --auth security_token --region "$REGIAO" "$@"; }
caminho() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else echo "$1"; fi; }

TENANCY="$(grep -A10 "^\[$PERFIL\]" "$HOME/.oci/config" | grep -m1 '^tenancy=' | cut -d= -f2)"
[[ -n "$TENANCY" ]] || { echo "Perfil $PERFIL sem tenancy em ~/.oci/config" >&2; exit 1; }
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

NAMESPACE="$(oci_ os ns get --query data --raw-output)"

# Bucket
if oci_ os bucket get -ns "$NAMESPACE" --bucket-name "$BUCKET" >/dev/null 2>&1; then
  echo "bucket $BUCKET: já existe"
else
  oci_ os bucket create -ns "$NAMESPACE" -c "$TENANCY" --name "$BUCKET" \
    --public-access-type NoPublicAccess --versioning Disabled >/dev/null
  echo "bucket $BUCKET: criado"
fi

# Política do serviço (sem ela as regras de ciclo de vida não rodam)
existe_politica() { [[ -n "$(oci_ iam policy list -c "$TENANCY" --name "$1" --query 'data[0].id' --raw-output 2>/dev/null || true)" ]]; }
criar_politica() {  # nome, descrição, declarações (JSON)
  if existe_politica "$1"; then
    echo "política $1: já existe"
  else
    echo "$3" >"$TMP/declaracoes.json"
    oci_ iam policy create -c "$TENANCY" --name "$1" --description "$2" \
      --statements "file://$(caminho "$TMP/declaracoes.json")" >/dev/null
    echo "política $1: criada"
  fi
}
criar_politica pacelab-objectstorage-ciclo "Object Storage aplica as regras de ciclo de vida dos buckets" \
  "[\"Allow service objectstorage-$REGIAO to manage object-family in tenancy\"]"

# Ciclo de vida (o put troca a política inteira: as duas regras vão juntas)
cat >"$TMP/ciclo.json" <<EOF
[
  {"name": "apagar-diarios", "action": "DELETE", "isEnabled": true, "timeAmount": $DIAS_DIARIO, "timeUnit": "DAYS",
   "target": "objects", "objectNameFilter": {"inclusionPrefixes": ["diario/"]}},
  {"name": "apagar-semanais", "action": "DELETE", "isEnabled": true, "timeAmount": $DIAS_SEMANAL, "timeUnit": "DAYS",
   "target": "objects", "objectNameFilter": {"inclusionPrefixes": ["semanal/"]}}
]
EOF
# Política nova leva alguns minutos para valer ("InsufficientServicePermissions"): tenta por até 10 minutos.
for tentativa in $(seq 1 20); do
  if oci_ os object-lifecycle-policy put -ns "$NAMESPACE" --bucket-name "$BUCKET" --force \
    --items "file://$(caminho "$TMP/ciclo.json")" >/dev/null 2>"$TMP/erro"; then
    break
  fi
  grep -q InsufficientServicePermissions "$TMP/erro" && [[ $tentativa -lt 20 ]] || { cat "$TMP/erro" >&2; exit 1; }
  echo "ciclo de vida: esperando a política valer ($tentativa/20)"
  sleep 30
done
echo "ciclo de vida: diario/ $DIAS_DIARIO dias, semanal/ $DIAS_SEMANAL dias"

# Grupo dinâmico com só a máquina do Pace Lab
INSTANCIA="$(oci_ compute instance list -c "$TENANCY" --display-name pacelab --lifecycle-state RUNNING \
  --query 'data[0].id' --raw-output 2>/dev/null || true)"
[[ "$INSTANCIA" == ocid1.* ]] || { echo "Máquina 'pacelab' ligada não encontrada" >&2; exit 1; }
REGRA="ANY {instance.id = '$INSTANCIA'}"
GRUPO_ID="$(oci_ iam dynamic-group list -c "$TENANCY" --name "$GRUPO" --query 'data[0].id' --raw-output 2>/dev/null || true)"
if [[ "$GRUPO_ID" == ocid1.* ]]; then
  oci_ iam dynamic-group update --dynamic-group-id "$GRUPO_ID" --matching-rule "$REGRA" --force >/dev/null
  echo "grupo dinâmico $GRUPO: já existe (regra conferida com a máquina atual)"
else
  oci_ iam dynamic-group create -c "$TENANCY" --name "$GRUPO" \
    --description "Máquina do Pace Lab (envia o backup do banco)" --matching-rule "$REGRA" >/dev/null
  echo "grupo dinâmico $GRUPO: criado"
fi

criar_politica pacelab-backup-envio "Máquina do Pace Lab só cria e lista objetos no bucket de backup" \
  "[\"Allow dynamic-group 'Default'/'$GRUPO' to manage objects in tenancy where all {target.bucket.name='$BUCKET', any {request.permission='OBJECT_CREATE', request.permission='OBJECT_INSPECT'}}\"]"

echo
echo "Pronto. No servidor, /opt/pacelab/backup.env (permissão 600):"
echo "  NAMESPACE=$NAMESPACE"
echo "  BUCKET=$BUCKET"
