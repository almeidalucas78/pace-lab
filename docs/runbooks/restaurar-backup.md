# Runbook: restaurar o banco a partir de um backup

Desde a fase 9 o banco de verdade é o Postgres do servidor na Oracle. O backup diário fica no Object Storage, criptografado com age (ADR 0019); só o PC do dono (e a cópia no gerenciador de senhas) tem a chave que abre. O SQLite do PC ficou como cópia de antes da mudança; a parte dele está no fim.

## Servidor (Postgres)

Comandos no Git Bash do PC, com o login da OCI CLI feito (`oci session authenticate --region sa-saopaulo-1 --profile-name pacelab`) e o SSH do servidor pelo Tailscale. `NS` é o NAMESPACE do `/opt/pacelab/backup.env`.

1. **Escolher o backup:**
   ```bash
   oci os object list -ns "$NS" -bn pacelab-backups --profile pacelab --auth security_token --query 'data[].name'
   ```
   Se o servidor ainda existe, as 3 cópias mais novas também estão em `/opt/pacelab/backups/`.
2. **Baixar:** `oci os object get -ns "$NS" -bn pacelab-backups --name diario/<nome> --file backup.age --profile pacelab --auth security_token`.
3. **Ensaiar num banco temporário** (sempre antes de mexer no banco em uso). A chave privada não sai do PC:
   ```bash
   age -d -i ~/.pacelab/backup-age.key backup.age | ssh ubuntu@<servidor> 'cd /opt/pacelab
     docker compose exec -T banco createdb -U pacelab restauro_teste </dev/null
     docker compose exec -T banco pg_restore -U pacelab -d restauro_teste --no-owner --exit-on-error -Fc'
   ```
   Os outros `docker compose exec -T` do mesmo SSH precisam de `</dev/null`, senão engolem o backup antes do `pg_restore`. Conferir no `restauro_teste` a versão (`alembic_version`), as contagens de `activities`, `samples`, `conversations`, `chat_messages`, `training_plans` e a soma de `daily_load.trimp`.
4. **Trocar o banco em uso** (só se o ensaio bateu):
   1. Parar a API: `docker compose stop api`.
   2. Guardar o banco estragado: `docker compose exec -T banco psql -U pacelab -d postgres -c 'ALTER DATABASE pacelab RENAME TO pacelab_estragado'`.
   3. Pôr o restaurado no lugar: `... -c 'ALTER DATABASE restauro_teste RENAME TO pacelab'`.
   4. Subir e conferir: `docker compose start api && python3 conferir.py http://127.0.0.1:8000`; depois olhar o painel.
   5. Quando tudo estiver certo por alguns dias: `dropdb -U pacelab pacelab_estragado`.
5. **Servidor perdido:** recriar a máquina (`docs/servidor.md`), subir o Pace Lab com o banco vazio e seguir os passos 1 a 4. Depois rodar `infra/oracle/criar-backup.sh` de novo (o grupo dinâmico passa a apontar para a máquina nova) e instalar o backup.
6. **Recuperar o que faltou:** treinos do celular posteriores ao backup voltam ao sincronizar no app; os do Strava, com a importação do export. Sensações, conversas e planos criados depois do backup não têm outra cópia.

## PC (SQLite, cópia de antes da mudança)

Os backups do SQLite ficam em `D:\dados\strava\` com a data no nome.

1. **Parar o serviço** (fechar a janela do `scripts\iniciar-treino.bat`). Com o serviço aberto, o SQLite pode estar no meio de uma gravação.
2. **Guardar o banco atual**, mesmo estragado: copiar `data\treino.db` (e `treino.db-wal` e `treino.db-shm`, se existirem) para `D:\dados\strava\treino-antes-de-restaurar-AAAA-MM-DD.db`.
3. **Copiar o backup** escolhido para `data\treino.db` e apagar os `treino.db-wal` e `treino.db-shm` que sobraram.
4. **Conferir:** `.\.venv\Scripts\treino.exe resumo` (contagens por esporte) e `.\.venv\Scripts\alembic.exe -c server\alembic.ini current` (versão do esquema). Se a versão for antiga, o próximo comando `treino` migra sozinho.
5. Abrir o serviço de novo e olhar o painel.
