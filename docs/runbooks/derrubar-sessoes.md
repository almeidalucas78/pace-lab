# Runbook: tirar o acesso de todos os aparelhos

Quando um aparelho conectado foi perdido ou roubado, ou há suspeita de acesso indevido à conta.

## Conseguindo entrar no painel
1. Página **Conta**, **Sair de todos os aparelhos**: apaga as sessões no servidor; todo aparelho (painel e app) perde o acesso na hora.
2. Se a senha pode ter vazado, **Trocar senha** na mesma página (também derruba os outros aparelhos).

## Sem conseguir entrar (ex.: alguém trocou a senha)
No servidor (acesso pelo SSH, guia em [servidor.md](../servidor.md)):

```sh
cd /opt/pacelab
docker compose exec api treino derrubar-sessoes seu@email --nova-senha
```

Derruba todas as sessões da conta e define uma senha nova (pedida no terminal). Sem `--nova-senha`, só derruba as sessões. O comando fica no registro do servidor.

## Depois
- No painel do Tailscale (login.tailscale.com, Machines), remover da rede o aparelho perdido.
- Ver o que aconteceu: `docker compose logs api --since 72h | grep "conta:"` mostra logins, falhas, bloqueios e trocas de senha, com o IP de origem.
- Entrar de novo nos aparelhos que ficam.
