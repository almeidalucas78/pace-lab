# 0020. Deploy automático: GitHub Actions entra pela tailnet e roda só o deploy.sh

- Status: aceita
- Data: 2026-12-02

## Contexto
A etapa 10 da fase 9 (#14) pede deploy ao criar uma versão: backup, atualizar, migrar, conferir e voltar à versão anterior se falhar. O servidor não tem porta aberta para a internet; o SSH só existe dentro da tailnet (`docs/servidor.md`). O repositório é público, então os registros do Actions também são.

Alternativa considerada: o servidor procurar sozinho uma versão nova no GHCR (timer). Mais simples e sem acesso do GitHub à tailnet, mas o resultado não aparece no GitHub e falhas passariam sem aviso. Escolha do usuário em 02/12/2026: o GitHub faz o deploy.

Verificado na documentação (dezembro de 2026): a `tailscale/github-action@v4` aceita login federado (OIDC do GitHub, entradas `oauth-client-id` e `audience`, permissão `id-token: write`), sem segredo do Tailscale guardado no GitHub; o nó criado é efêmero e precisa de etiqueta. O "subject" do token do GitHub num job com ambiente é `repo:<dono>/<repo>:environment:<ambiente>`; repositórios com subject imutável (o caso deste) mandam `repo:<dono>@<id>/<repo>@<id>:environment:<ambiente>`. Regras da tailnet por `grants` com portas (`"ip": ["tcp:22"]`).

## Decisão
- **Gatilho:** tag `vX.Y.Z` (ou `vX.Y.Z-alfa.N`). O job `deploy` do `imagem.yml` roda depois de publicar a imagem, no ambiente `producao`, que só aceita tags `v*.*.*` e guarda os segredos (endereço do servidor na tailnet, chave SSH, `known_hosts`, id do cliente do Tailscale e audiência).
- **Entrada na tailnet:** login federado com a etiqueta `tag:ci`, aceito só para o subject do ambiente `producao` deste repositório. A política da tailnet troca o "tudo liberado" por regras explícitas: os aparelhos do dono continuam se vendo; `tag:ci` só alcança `tcp:22` do `tag:servidor`.
- **No servidor:** chave SSH própria do CI no `authorized_keys` com `restrict`, `from=` da faixa da tailnet e `command="/opt/pacelab/deploy.sh"`. O texto recebido é só a versão, conferida por expressão regular; qualquer outra coisa é recusada. Sem terminal nem túnel.
- **`infra/servidor/deploy.sh`:** baixa a imagem da versão; faz backup (`backup.sh` da ADR 0019); troca `VERSAO` no `.env`; sobe a API (as migrações rodam ao subir); espera o contêiner ficar saudável com a imagem nova e roda o `conferir.py`. Se falhar, volta para a versão anterior e avisa se o esquema do banco mudou. Um deploy por vez (`flock`), histórico em `/opt/pacelab/deploys.log`.
- **Registros públicos:** o script só imprime versões e estados; os registros da API de um deploy que falhou ficam no servidor (`deploy-falhou.log`).
- **Teste:** o CI de pull request roda o `deploy.sh` contra o compose de teste: um deploy bom, um com contêiner doente (precisa voltar sozinho) e um texto que não é versão.

## Consequências
- Criar uma versão passa a mudar o servidor sozinho; versão de teste também (`v0.9.0-alfa.N`).
- A volta automática não desfaz migração do banco. Se a versão nova migrou e a anterior não funciona com o esquema novo, restaura-se o backup feito no começo do deploy (`docs/runbooks/rollback.md`). Migrações que removem ou renomeiam colunas pedem cuidado extra.
- Se o GitHub for comprometido, o atacante consegue fazer deploy de uma imagem publicada por ele mesmo no GHCR (risco que existe em qualquer CD); não consegue terminal no servidor nem alcançar outros aparelhos da tailnet.
- A chave do CI fica no PC (`~/.pacelab/deploy-ci`) e no GitHub. Para trocar: nova chave, `authorized_keys` e segredo `DEPLOY_SSH_KEY`.
- Se o servidor for recriado: etiqueta `tag:servidor` na máquina nova, `known_hosts` e endereço novos nos segredos, `deploy.sh` e chave do CI no `authorized_keys` (`docs/servidor.md`).
