# Fase 9: Pace Lab na nuvem com contas (Oracle, Postgres e login com Google)

- Status: concluída
- Planejada em: 2026-11-11 · Concluída em: 2026-12-07

## Objetivo
O Pace Lab passa a morar num servidor da Oracle, ligado 24 h, sem custo. O usuário entra com a conta Google (ou e-mail e senha) no painel web e no app Android; o celular envia os treinos direto para o servidor, com o PC desligado; todos os dados atuais aparecem na conta dele. O sistema já nasce com cada pessoa vendo só os próprios dados, pronto para outras pessoas no futuro. O `.bat` deixa de ser necessário.

## Fora do escopo
- Pace Lab Desktop (Electron), tela de provedores de IA, IA local e Claude pela assinatura: **fase 10**.
- Musculação do Hevy: **fase 11** (decisões já tomadas: CSV do Hevy compartilhado pelo app; séries juntadas ao treino do relógio).
- Conector MCP com OAuth, LGPD (termo, exportar e apagar conta), cadastro aberto: **fase 12**.
- Fundação de engenharia (CI, processo, GitHub, qualidade): **fase 8**, feita antes desta.
- Leitura do Samsung Health com o app fechado.

## Decisões tomadas (ADR 0014, 11/11/2026)
Oracle Always Free; Postgres com os dados migrados; contas com login por Google e por e-mail e senha; dados separados por usuário; app Android com login; desktop em Electron na fase 10; custo zero.

## Verificado antes de propor (11/11/2026)
- **Login com Google:** em app web, fluxo de código no servidor; em desktop, navegador do sistema + `127.0.0.1` + PKCE; tela do Google dentro de janela de app é recusada (developers.google.com/identity/protocols/oauth2/native-app). Só com `openid`, `email` e `profile`, o projeto em modo de teste aceita qualquer conta com aviso de "em teste"; páginas do Google divergem sobre isso, então será testado no projeto real (OAuth app state overview; support.google.com/cloud/answer/15549945).
- **Oracle Always Free:** A1 com 2 OCPUs e 12 GB, 200 GB de disco, 10 TB/mês de saída; máquina ociosa por 7 dias pode ser recolhida (docs.oracle.com, Always Free Resources). Cadastro, região e backup no armazenamento de objetos da Oracle: a conferir na etapa 1.
- **Samsung Health:** leitura só no aparelho; API de nuvem só para parceiros (developer.samsung.com). O app Android continua lendo e enviando.
- **Bibliotecas** de login (Google e senha) e de tokens: versões e assinaturas conferidas no PyPI e na documentação na etapa em que entrarem.
- Pesquisas anteriores desta fase (Hevy, IA local, conector, hospedagens): guardadas para as fases 10 a 12 no ROADMAP.

## Decisões (todas respondidas em 11/11/2026)
1. **Endereço público do servidor** (**aceita em 11/11/2026: Funnel agora, domínio na fase 12; ADR 0015**) (o login do Google e o celular fora de casa precisam de HTTPS na internet):
   - (a) **Tailscale Funnel** no servidor: endereço `https://<máquina>.<tailnet>.ts.net`, grátis, sem domínio; limite de banda não informado.
   - (b) **IP público da Oracle + Caddy** com certificado gratuito: exige um domínio (pago, uns R$ 40/ano em `.com.br`) ou um subdomínio grátis.
   - Recomendação: (a) agora, por ser grátis e simples; trocar por domínio quando for para outras pessoas. O Google aceitar o endereço `ts.net` como retorno do login será testado na etapa 2.
2. **Como o painel web guarda o login:** **aceita em 11/11/2026 (ADR 0015).** cookie seguro (`HttpOnly`, `Secure`, `SameSite`) no navegador, que JavaScript nenhum consegue ler; no app Android, token no armazenamento seguro do Android. Hoje o token fica no `localStorage`, que é mais exposto.
3. **Login com Google no app Android:** **aceita em 11/11/2026 (ADR 0015).** o app abre o login do próprio Pace Lab no navegador do celular (Custom Tabs) e volta pelo link `pacelab://`, com um código de uso único. Assim existe uma tela de login só (a do servidor), usada pelo web, pelo Android e depois pelo desktop, e um cadastro de app só no Google.
4. **Testes com Postgres:** **aceita em 11/11/2026: SQLite no dia a dia e Postgres no Docker local antes de fechar etapas e commits (ADR 0015).** Os testes continuam rápidos com SQLite no PC e ganham uma rodada contra Postgres (no servidor ou num Postgres local). Recomendação: as duas.

## Mudanças no banco
- **Troca de SQLite por Postgres** (previsto no ADR 0004), migrações do Alembic ajustadas para rodar nos dois.
- **Tabelas novas:** `users` (id, e-mail, nome, `google_sub`, hash da senha, FC máxima e preferências que hoje estão no `.env`, criado em) e `auth_sessions` (tokens de renovação guardados só como hash, aparelho, validade, revogado).
- **Dono em todo dado:** `user_id` em `activities`, `sensations`, `conversations`, `training_plans`, `sync_state` e `daily_load` (as outras tabelas herdam pelo treino, conversa ou plano). Chaves únicas passam a incluir o usuário (ex.: `(user_id, source, source_id)`; `daily_load` por `(user_id, day)`).
- **Risco:** é a mudança mais cara de desfazer até agora. Mitigação: o SQLite atual fica intacto como backup (e mais uma cópia em `D:\dados\strava\`); a migração é um script que conta linhas por tabela antes e depois e compara totais (km, carga, treinos por ano); só depois de conferido o app passa a enviar para o servidor.

## Etapas
Cada etapa é uma issue da milestone "Fase 9" (número entre parênteses). Ordem: as etapas 2, 3 e 4 (código, testáveis no PC com Postgres no Docker) andam enquanto a conta da Oracle (etapa 1) não fica pronta; a 5 em diante precisa do servidor.

1. [x] **Servidor** (#5): conta Oracle (o usuário cria; eu guio), máquina A1 Ubuntu, só acesso por chave SSH, firewall, atualizações automáticas de segurança, Docker Compose (API + Postgres; Postgres sem porta aberta para fora), Tailscale e endereço público (decisão 1). Guia em `docs/servidor.md`.
   - 29/11/2026: máquina A1 (2 OCPUs, 12 GB, Ubuntu 26.04 ARM) criada na primeira tentativa depois do upgrade para Pay As You Go; cloud-init com troca de 2 GB, atualizações automáticas, Docker e Tailscale; servidor na tailnet e SSH fechado para a internet (firewall da Oracle só com ICMP). Compose no ar com a imagem `v0.9.0-alfa.1` (API + Postgres, banco ainda vazio) e publicado na tailnet com `tailscale serve`. Falta: o endereço público (Funnel).
   - 07/12/2026: reforço antes do Funnel: fim do `API_TOKEN`, cabeçalhos de segurança (CSP, HSTS e outros), sem documentação automática da API, limite de tamanho por rota, registro dos eventos de conta, comando `treino derrubar-sessoes`, chat sem imagens e prompt contra instruções escondidas nos dados. Login com Google configurado (cliente OAuth no Google Cloud). Funnel ligado no mesmo dia, depois de conferir a permissão na política do Tailscale (`nodeAttrs` só para `tag:servidor`): endereço público responde, cabeçalhos presentes, IP real de quem acessa chega à API.
2. [x] **Contas e login** (#6): modelos `users` e `auth_sessions`, cadastro e login por e-mail e senha (hash Argon2, limite de tentativas), login com Google (projeto no Google Cloud, escopos básicos), tokens de acesso curtos e de renovação com rotação, sair e sair de todos os aparelhos; testes.
3. [x] **Dados por usuário** (#7): `user_id` nos modelos e migração; `services.py`, rotas e ferramentas da IA recebem o usuário; FC máxima e preferências por usuário; testes que provam que o usuário A não lê nem altera nada do B (treinos, planos, conversas, carga).
4. [x] **Postgres** (#8): Alembic rodando em Postgres, testes também contra Postgres (Docker local e um job com Postgres no CI da fase 8), ajustes de tipos (datas com fuso, JSON).
5. [x] **Migração dos dados** (#9): script SQLite → Postgres na conta do usuário, com conferência de contagens e totais; backup antes; relatório.
6. [x] **Backup** (#10): `pg_dump` diário guardado fora da máquina (armazenamento da Oracle e/ou cópia para o PC), retenção de 7 diários e 4 semanais, **restauração testada**.
   - 02/12/2026: timer do systemd às 03:15, `pg_dump` criptografado com age (chave privada só no PC) e enviado ao Object Storage da Oracle pela identidade da máquina, que só cria e lista; regras de ciclo de vida guardam 7 diários e 4 semanais. Restauração num banco temporário conferida (ADR 0019).
7. [x] **Painel web** (#11): telas de entrar, criar conta e "Entrar com Google"; menu da conta e sair; fim do pedido de `API_TOKEN`; cookie seguro; importação do export do Strava pelo painel (envio do `.zip`), no lugar do comando no PC.
8. [x] **App Android** (#12): login (navegador do celular + `pacelab://`), token no armazenamento seguro, envio dos treinos para o servidor, atualização do app vinda do servidor (`publicar-app` envia o APK para lá); a versão nova é instalada pela última vez com o fluxo antigo.
   - 28/11/2026: login pelo navegador com `pacelab://entrou` (código de uso único e PKCE), tokens no cofre do Android (plugin próprio com Keystore), renovação, sair, e treinos enviados para o endereço escolhido na tela de entrar. Falta, quando o servidor existir: `publicar-app` enviar o APK para o servidor.
   - 07/12/2026: app entrou no servidor e sincronizou tudo (426 treinos, até o dia); a sincronização revelou a divisão por zero com pontos repetidos (#62). Versão nova do app com o ícone do painel, mensagem "Sem conexão com o Pace Lab" e erro 500 legível pelo app (CORS); APK publicado no servidor.
9. [x] **Chat no servidor** (#13): provedor Gemini com a chave do servidor, só para o dono por enquanto; Claude pela assinatura volta na fase 10 (desktop).
   - 07/12/2026: `IA_PROVEDORES` (no servidor só `gemini`) e `CHAT_EMAILS` (além do dono); `/api/chat/opcoes` diz ao painel o que mostrar; conversas antigas com o Claude ficam só para leitura no servidor (nota na ADR 0008).
10. [x] **Entrega automática (CD)** (#14): imagem Docker montada no GitHub Actions e guardada no GHCR; deploy ao criar uma versão (entra pelo Tailscale, faz backup, atualiza, roda migrações, confere `/health`, volta à versão anterior se falhar); segredos nos Secrets do GitHub; runbooks de deploy e de rollback.
   - 02/12/2026: `infra/servidor/deploy.sh` (backup, troca, conferência, volta automática) testado no CI; job `deploy` no ambiente `producao` com login federado no Tailscale e chave SSH presa ao script (ADR 0020). Em 07/12/2026: regras da tailnet trocadas (membros veem tudo; `tag:ci` só a porta 22 do `tag:servidor`), servidor com etiqueta e chave sem validade, credencial federada; primeiro deploy pela tag `v0.9.0-alfa.3` (alfa.2 para alfa.3, backup antes, conferido). O subject do GitHub é o imutável, com ids.
11. [x] **Docs e limpeza** (#15): ARCHITECTURE (novo diagrama), README, `docs/celular.md`, `docs/servidor.md`, CHANGELOG; `iniciar-treino.bat` e `treino servico` ficam só para desenvolvimento; ADRs 0009, 0011, 0012 e 0013 atualizados.
   - 07/12/2026: README e `docs/celular.md` reescritos para o uso pelo servidor; ARCHITECTURE com o diagrama de onde cada parte roda, login, proteções e a tabela de como escalar; `docs/servidor.md` com a publicação do APK; notas nos ADRs 0009, 0011, 0012 e 0013; `iniciar-treino.bat` e `treino servico` marcados como desenvolvimento; AGENTS.md atualizado.

## Critério de pronto
- [x] `pytest` (SQLite e Postgres), `npm run build` e `npm test` passando; testes novos: cadastro, login por senha, login com Google (com o Google simulado), renovação e revogação de token, isolamento entre dois usuários em todas as rotas e ferramentas, migração com um banco sintético.
- [x] Teste manual: com o **PC desligado**, fazer um treino curto, abrir o Pace Lab no celular (logado com a conta Google) e ver o treino no painel web pelo celular; no PC, entrar com a conta Google pelo navegador e ver o histórico completo, com os mesmos totais de antes da migração.
- [x] Teste manual de segurança: uma segunda conta de teste não vê nada da primeira; sem login, a API recusa tudo; a restauração do backup funciona num banco vazio.
- [x] Checklist da fase 9 em `docs/seguranca.md` (OWASP ASVS 5.0, nível 1) conferido item a item.
- [x] Docs atualizadas.

## Resultado (preenchido no fechamento)

Concluída em 07/12/2026 (versão 0.9.0). O Pace Lab mora no servidor da Oracle (A1, Ubuntu 26.04 ARM, 24 h, custo zero), com Postgres, contas e o endereço público pelo Tailscale Funnel; o PC virou só ambiente de desenvolvimento.

**O que entrou:** contas com senha (Argon2id) e Google, sessões com rotação, cadastro fechado (ADR 0017); dados separados por conta (ADR 0018); Postgres com os testes rodando também nele; cópia do banco do PC conferida linha a linha (`treino copiar-banco`); backup diário criptografado no Object Storage, com restauração testada (ADR 0019); painel e app Android com login (o app entra pelo navegador e volta por `pacelab://`, tokens no Keystore); chat no servidor com o Gemini, só para o dono; deploy automático numa tag, entrando pelo Tailscale, com backup antes e volta automática (ADR 0020); reforço de segurança antes do endereço público (fim do `API_TOKEN`, CSP e HSTS, limites de tamanho, registro de eventos de conta, defesas contra prompt injection no chat); plano de treino mais claro (objetivo, lógica, detalhe de cada sessão).

**Critério de pronto, como foi conferido:**
- Testes: 107 no Python (SQLite no PC; SQLite e Postgres no CI), 61 no painel; cadastro, senha, Google simulado, renovação e reuso de token, isolamento entre contas em rotas e ferramentas, cópia do banco com dados sintéticos.
- Manual: o app no celular entrou no servidor e sincronizou os 426 treinos, inclusive uma musculação do mesmo dia; no PC, login com Google no endereço do servidor mostrou o histórico; no celular, pelo 5G com o Tailscale desligado (sem como alcançar o PC), painel e login funcionaram. Os totais foram conferidos na cópia do banco (contagens, km por ano e esporte, carga).
- Segurança: sem login a API recusa (401, conferido pelo endereço público); o token fixo antigo é recusado; envio grande é recusado (413); a restauração do backup funcionou num banco temporário (02/12/2026). Uma segunda conta não vê nada da primeira: provado pelos testes de isolamento (`test_isolamento.py`, nos dois bancos), sem criar conta de teste no servidor real.
- Checklist ASVS nível 1 em `docs/seguranca.md`: todos os itens marcados, com como cada um é cumprido.

**O que mudou em relação ao plano e por quê:**
- Endereço público ligado só no fim (07/12), depois do reforço de segurança, em vez de junto com o servidor.
- O `API_TOKEN` foi removido do código (o plano previa só deixar de usar): o valor padrão `troque-este-token` valeria se a variável faltasse no `.env`.
- O chat no servidor ficou só com o Gemini (`IA_PROVEDORES`); o Claude pela assinatura segue no PC, sobre o banco local, até a fase 10.
- Bugs achados pelo uso real: divisão por zero com pontos no mesmo segundo vindos do Samsung Health (#62) e erro 500 que o app não conseguia ler por falta de CORS (#63).

**Pendências:**
- Build do app Android no CI (#18, movida para a fase 10); o APK é publicado à mão no servidor (`docs/servidor.md`).
- O chat com o Claude e o MCP do PC leem o banco antigo do PC; ligar o PC ao servidor fica para a fase 10.
- `services.py` com 991 linhas, acima do limite de 800 que a arquitetura marca para virar pacote (ROADMAP).
- [x] 16/12/2026: atualizar `tar` e `cross-spawn` e tirar as exceções de `scripts/auditar_npm.py` (feito em 14/12: `cross-spawn` 7.1.2 e override do `tar` 8.0.4 sob o `@capacitor/cli`).
