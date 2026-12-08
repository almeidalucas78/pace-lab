# Decisões (ADRs)

Um arquivo por decisão importante, no formato curto abaixo. Decisões não são apagadas: quando mudam, o arquivo antigo recebe `Status: substituída por NNNN` e a nova decisão ganha arquivo próprio.

Regra do projeto: decisão com status **aceita** não é reaberta sem perguntar ao usuário.

| Nº | Decisão | Status |
|---|---|---|
| [0001](0001-sem-api-do-strava.md) | Strava só pelo export completo, nunca pela API | aceita (reavaliação pedida) |
| [0002](0002-health-connect-por-pull.md) | Treinos novos do Health Connect, com o PC puxando do celular | substituída por 0013 |
| [0003](0003-deduplicacao-strava-prevalece.md) | Deduplicação por horário e esporte; Strava prevalece | aceita |
| [0004](0004-stack.md) | Python + FastAPI + SQLAlchemy; React + TypeScript + Vite | aceita |
| [0005](0005-arquitetura-em-camadas.md) | Camadas core, ingest, services e interfaces | aceita |
| [0006](0006-agendador-no-servico.md) | Agendador dentro do serviço, iniciado à mão | substituída por 0013 |
| [0007](0007-migracoes-alembic.md) | Migrações com Alembic | aceita |
| [0008](0008-chat-e-provedores-de-ia.md) | Ferramentas compartilhadas e provedores de IA intercambiáveis | aceita |
| [0009](0009-mcp-e-hospedagem.md) | MCP local agora, remoto ao hospedar; Tailscale antes disso | aceita (hospedagem detalhada em 0014) |
| [0010](0010-planos-e-aderencia.md) | Planos de treino e aderência | aceita |
| [0011](0011-painel-web.md) | Painel web: estrutura, autenticação, chat, gráficos e mapa | aceita (autenticação substituída por 0014) |
| [0012](0012-celular-e-pwa.md) | Painel no celular: Tailscale, PWA, QR code e dados guardados | aceita (app pelo navegador substituído por 0013) |
| [0013](0013-app-android-samsung-health.md) | Pace Lab como app Android lendo o Samsung Health (com GPS) | aceita (envio ao servidor com login em 0014) |
| [0014](0014-nuvem-com-contas-e-desktop.md) | Nuvem com contas (Oracle, Postgres, login com Google) e desktop em Electron | aceita |
| [0015](0015-acesso-publico-sessoes-e-testes.md) | Endereço público (Funnel), sessões com cookie seguro e testes em SQLite e Postgres | aceita |
| [0016](0016-qualidade-de-codigo.md) | Qualidade de código: ruff, mypy gradual, oxlint, checagens do projeto e pre-commit | aceita |
| [0017](0017-contas-e-login.md) | Contas e login: tokens opacos, Argon2id, cadastro fechado por lista e Google sem biblioteca de OAuth | aceita |
| [0018](0018-dados-por-usuario.md) | Dados por usuário: user_id em cada registro, conta passada ao services e dono no PC | aceita |
| [0019](0019-backup-do-servidor.md) | Backup do servidor: pg_dump diário criptografado com age no Object Storage da Oracle | aceita |
| [0020](0020-deploy-automatico.md) | Deploy automático: GitHub Actions entra pela tailnet e roda só o deploy.sh | aceita |
| [0021](0021-faixa-forma-e-proposta.md) | Faixa da semana, estados da forma e proposta de plano que não grava | aceita |
| [0022](0022-intervalado-tiro-a-tiro.md) | Intervalado avaliado tiro a tiro | aceita |

## Modelo

```markdown
# NNNN. Título curto

- Status: proposta | aceita | substituída por NNNN | abandonada
- Data: AAAA-MM-DD

## Contexto
O problema e as restrições, com o que foi verificado (e onde).

## Decisão
O que foi decidido, em frases diretas.

## Consequências
O que fica mais fácil, o que fica mais difícil, o que precisa ser revisto e quando.
```
