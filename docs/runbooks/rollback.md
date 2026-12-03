# Runbook: voltar para a versão anterior (rollback)

O `deploy.sh` já volta sozinho quando a versão nova não fica saudável (ADR 0020). Este runbook é para quando a versão nova subiu, mas tem um defeito que só apareceu depois, ou quando a volta automática também falhou.

## Só o código (o banco não mudou)

Se a versão nova não trouxe migração, voltar é só fazer o deploy da anterior. No servidor:
```bash
/opt/pacelab/deploy.sh 0.8.9   # a versão anterior; o histórico está em /opt/pacelab/deploys.log
```
Faz backup antes, troca e confere, como qualquer deploy.

Para saber se houve migração: compare a pasta `server/treino/migrations/versions/` entre as duas tags (`git diff --stat v0.8.9 v0.9.0 -- server/treino/migrations/versions/`) ou veja a mensagem do `deploy.sh` (`esquema do banco: 0006 -> 0007`).

## Código e banco (a versão nova migrou o banco)

A versão anterior pode não funcionar com o esquema novo, e a volta automática não desfaz migração.

1. **Decidir o que se perde:** o backup do início do deploy tem tudo até aquele momento. O que entrou depois (treinos sincronizados, conversas, sensações) se perde, a não ser que se refaça à mão. Treinos do celular voltam ao sincronizar; os do Strava, pela importação.
2. **Voltar o código:** acertar `VERSAO=<anterior>` no `/opt/pacelab/.env`, sem subir ainda.
3. **Restaurar o banco** pelo backup feito no começo do deploy (o primeiro de `diario/` com a hora do deploy), seguindo `restaurar-backup.md`: ensaio num banco temporário, `docker compose stop api`, trocar os bancos com `ALTER DATABASE ... RENAME`.
4. **Subir e conferir:** `docker compose up -d api && python3 conferir.py http://127.0.0.1:8000`; olhar o painel.
5. Anotar o que aconteceu no `deploys.log` e abrir uma issue para a migração que deu problema.

## A volta automática também falhou (Pace Lab fora do ar)

O `deploy.sh` sai com código 3 e a mensagem "a X também não subiu".

1. Ver o motivo: `cd /opt/pacelab && docker compose ps && docker compose logs --tail 100 api`.
2. Se o banco não subiu (disco cheio, memória): `df -h`, `free -m`, `docker compose logs banco`.
3. Se a API não sobe com o banco atual por causa do esquema: seguir "Código e banco" acima.
4. Se for a máquina: `docs/servidor.md` (recriar) e `restaurar-backup.md`.
