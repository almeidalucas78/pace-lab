# 0019. Backup do servidor: pg_dump diário criptografado com age no Object Storage da Oracle

- Status: aceita
- Data: 2026-12-02

## Contexto
Desde a etapa 5 da fase 9 o banco de verdade é o Postgres da máquina da Oracle. Sensações, conversas e planos não têm outra cópia, e a Oracle pode recolher uma máquina Always Free parada (`docs/servidor.md`). A etapa 6 (#10) pede backup diário fora da máquina, 7 diários e 4 semanais, e restauração testada; o checklist de segurança pede backup criptografado. Custo zero.

Verificado na documentação da Oracle (dezembro de 2026): com a conta Pay As You Go, o Object Storage tem 10 GB e 50 mil requisições por mês grátis; regras de ciclo de vida apagam objetos por prefixo e idade, desde que o serviço da região tenha permissão (`Allow service objectstorage-<região> to manage object-family`); a máquina pode se autenticar como ela mesma (instance principal, via grupo dinâmico), sem chave guardada; permissões de objeto podem ser limitadas a `OBJECT_CREATE` e `OBJECT_INSPECT` num bucket só. O backup tem cerca de 10 MB.

## Decisão
- **Onde:** bucket privado `pacelab-backups` no Object Storage da mesma conta, sem versões e sem acesso público. Criado por `infra/oracle/criar-backup.sh`.
- **Como:** `infra/servidor/backup.sh`, disparado por um timer do systemd às 03:15 (antes do reinício das atualizações às 04:00): `pg_dump -Fc` do contêiner do banco, criptografado com age e enviado com `oci os object put --no-overwrite`. Vai para `diario/` todo dia e também para `semanal/` aos domingos. As 3 cópias mais novas ficam na máquina, já criptografadas.
- **Retenção:** regras de ciclo de vida do bucket apagam `diario/` com 8 dias e `semanal/` com 29; o servidor não apaga nada.
- **Criptografia:** age com chave pública no servidor (`/opt/pacelab/backup.pub`). A chave privada fica só no PC do dono (`~/.pacelab/backup-age.key`) e numa cópia no gerenciador de senhas dele; nunca no servidor nem no repositório.
- **Permissões:** grupo dinâmico `pacelab-servidor` com só a máquina; a política dele permite criar objetos novos e listar, nesse bucket e em mais nada. Sem apagar nem sobrescrever: quem invadir o servidor não destrói os backups nem consegue lê-los.
- **Restauração:** baixar no PC, abrir com a chave privada e mandar pelo SSH para o `pg_restore` do servidor (`docs/runbooks/restaurar-backup.md`). A chave privada não sai do PC.

## Consequências
- Perder a chave privada torna todos os backups inúteis: a cópia no gerenciador de senhas é obrigatória.
- Backup e banco estão na mesma conta da Oracle: se a conta for perdida, vão os dois. O PC continua com o SQLite de antes da mudança (`D:\dados\strava\`); copiar backups para o PC de tempos em tempos fica para quando houver motivo.
- Falha do backup só aparece no `journalctl -u pacelab-backup` e no `/opt/pacelab/backups/ultimo-ok`; aviso automático entra com o monitoramento (a decidir).
- Se a máquina for recriada, o grupo dinâmico precisa apontar para a nova: rodar `criar-backup.sh` de novo, que atualiza a regra.
- Restauração testada em 02/12/2026: banco temporário no servidor com contagens e carga iguais às do banco em uso. Repetir o teste depois de mudanças grandes no esquema.
