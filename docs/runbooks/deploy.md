# Runbook: publicar uma versão no servidor (deploy)

O deploy é automático ao criar uma tag de versão (ADR 0020). Este runbook diz como disparar, acompanhar e fazer à mão se o GitHub estiver fora.

## Pelo GitHub (normal)

1. Na `main`, com o CI verde e o `CHANGELOG.md` atualizado: `git tag v0.9.0 && git push origin v0.9.0` (versão de teste: `v0.9.0-alfa.3`).
2. Acompanhar em Actions, workflow **Imagem**: `Imagem (montar e testar)`, `Publicar no GHCR` e `Deploy no servidor`. Leva uns 15 minutos (a imagem ARM é montada por emulação).
3. O passo **Rodar o deploy.sh no servidor** termina com `versão X no ar`. Se falhar, o próprio script volta para a anterior e diz isso no registro; ver o `rollback.md`.
4. Conferir no painel que abre e que os dados estão lá.

## À mão (GitHub fora do ar ou segredo com problema)

No servidor, pelo SSH da tailnet com a sua chave:
```bash
/opt/pacelab/deploy.sh 0.9.0
```
É o mesmo script: baixa, faz backup, troca, confere e volta se falhar.

## Onde olhar

- Histórico: `cat /opt/pacelab/deploys.log` (data, de qual para qual versão, resultado).
- Versão no ar: `grep VERSAO /opt/pacelab/.env`.
- Registros da API de um deploy que falhou: `/opt/pacelab/deploy-falhou.log` (no servidor, nunca no GitHub: o registro do Actions é público).

## Problemas comuns

- **"Entrar na tailnet" falha:** o login federado foi recusado. No painel do Tailscale, Settings, Trust credentials, abrir a credencial e ver o erro; conferir o subject `repo:almeidalucas78@45109700/pace-lab@1437798149:environment:producao` (o GitHub usa o formato imutável, com ids; o formato sem ids é recusado com 403) e a etiqueta `tag:ci`.
- **SSH recusado ou "Host key verification failed":** a máquina mudou (recriada) ou a chave do CI saiu do `authorized_keys`. Atualizar os segredos `DEPLOY_KNOWN_HOSTS` e `DEPLOY_HOST` do ambiente `producao` (`docs/servidor.md`).
- **"outro deploy em andamento":** esperar o outro terminar; o GitHub também enfileira (um deploy por vez).
- **"VERSAO não está no .env":** acrescentar `VERSAO=<versão no ar>` ao `/opt/pacelab/.env`.
