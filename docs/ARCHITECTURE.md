# Arquitetura

Visão de como o sistema é montado hoje e como ele cresce. As decisões por trás de cada escolha estão em [decisions/](decisions/README.md).

## Onde roda (desde a fase 9)

```
 celular (app Android ou navegador)      PC (desenvolvimento, Claude, MCP)
 navegador de qualquer lugar                       │
            │ HTTPS                                │ Tailscale (SSH, admin)
            ▼                                      │
  servidores do Tailscale (Funnel)                 │       GitHub Actions
  repassam sem abrir o HTTPS                       │   (deploy numa tag vX.Y.Z,
            │                                      │    entra na tailnet só
            ▼                                      ▼    para o SSH)
 ┌─────────────── servidor Oracle (A1, Ubuntu) ─────────────────┐
 │ tailscaled :443  (HTTPS termina aqui; IP real no             │
 │   X-Forwarded-For)                                           │
 │      │                                                       │
 │      ▼ 127.0.0.1:8000                                        │
 │ contêiner api: FastAPI + painel compilado (web/dist)         │
 │      │ rede interna do Docker                                │
 │      ▼                                                       │
 │ contêiner banco: Postgres 18 (sem porta aberta)              │
 │                                                              │
 │ deploy.sh (chamado pelo SSH do CI)  backup.sh (03:15, age) ──┼──► Object Storage da Oracle
 └──────────────────────────────────────────────────────────────┘    (o servidor só cria e lista)
```

- **Entrada:** o Funnel publica só a porta 443; o SSH só responde na tailnet. A API não abre porta para fora do servidor.
- **Imagem:** montada e testada no GitHub Actions e guardada no GHCR (`ghcr.io/almeidalucas78/pace-lab`); o `deploy.sh` troca a versão, confere e volta para a anterior se falhar (ADR 0020).
- **Backup:** `pg_dump` diário criptografado com a chave pública do age; a privada fica só no PC do dono (ADR 0019).
- **IA:** no servidor, só o Gemini (chave do dono). O Claude (assinatura do Claude Code) e o MCP rodam no PC, ainda sobre o banco local; ligar o PC ao servidor fica para a fase 11.
- **PC:** `treino servico` e o `iniciar-treino.bat` sobem uma cópia local com SQLite, só para desenvolvimento.

## Camadas

```
            interfaces (só chamam services)
  ┌──────────┬──────────┬──────────┬────────────┐
  │ CLI      │ API      │ MCP      │ chat (IA)  │
  │ cli.py   │ api/     │ ia/mcp_  │ ia/chat.py │
  │          │          │ server.py│ provedores │
  └────┬─────┴────┬─────┴────┬─────┴─────┬──────┘
       └──────────┴─────┬────┴───────────┘
                             ▼
                 services.py  (regras e consultas)
                 ▲           │            ▲
     ingest/ ────┘           ▼            └──── core/
  (adaptadores de fonte)   db/ (SQLAlchemy)   (cálculo puro)
```

| Pacote | Papel | Pode depender de |
|---|---|---|
| `core/` | Parciais, limpeza de FC, zonas, TRIMP, fitness/fadiga/forma, aderência ao plano, tiros de intervalado (`intervalos.py`), faixa da semana e estado da forma (`faixa.py`) | nada do projeto além de `ingest.files.Point` |
| `ingest/` | Ler fontes e gravar treinos: export do Strava, treinos enviados pelo app Android | `core`, `db` |
| `db/` | Modelos, sessão, `init_db()` com Alembic | `config` |
| `services.py` | Única camada de regras e consultas | `core`, `db`, `ingest` |
| `auth/` | Contas, senhas (Argon2id), sessões com tokens opacos, login com Google, limite de tentativas | `db`, `config` |
| `ia/` | Ferramentas da IA, servidor MCP, provedores, chat | `services` |
| `api/`, `cli.py` | Interfaces; `api/protecao.py` põe cabeçalhos de segurança e limite de tamanho em toda requisição | `services`, `ia`, `auth` |

O painel web (`web/`, ADR 0011) é um app React separado que fala só com a API, por HTTP:

| Pasta | Papel |
|---|---|
| `web/src/api/` | `cliente.ts` (prefixo `/api`; no navegador, login em cookie HttpOnly com uma renovação automática quando o acesso vence e volta para a tela de entrar se ela falhar; no app, token de acesso no cabeçalho e renovação pelo token guardado no cofre do Android), `cofre.ts` (plugin `Cofre`: tokens cifrados com chave do Android Keystore), `loginApp.ts` (login do app pelo navegador do celular, volta por `pacelab://entrou` com código de uso único e PKCE), `sessao.ts` (entrar e sair; apaga os dados guardados quando outra conta entra), `tipos.ts` (tipos das respostas, escritos à mão), `consultas.ts` (TanStack Query) |
| `web/src/paginas/` | Visão geral, Treinos, Treino, Plano, Conta, Conectar celular, Entrar (navegador), EntrarApp (app Android), ConectarApp (navegador devolvendo o login ao app) |
| `web/src/componentes/` | cabeçalho de estado (`CabecalhoEstado`), faixa da semana (`BarraFaixa`, `GraficoSemanasFaixa`), medidor da forma, gráficos (Recharts), mapa (Leaflet + OpenStreetMap), semanas do plano, chat lateral com o cartão de proposta, `TelaEntrada` (telas de fora da conta) |
| `web/src/contexto.tsx` | o que está aberto na tela; o chat manda como `contexto` para a IA |

A API serve o build (`web/dist`) na raiz e as rotas em `/api`, no mesmo processo (no servidor, dentro do contêiner; no PC, pelo `treino servico`). No desenvolvimento, `npm run dev` (porta 5173) repassa `/api` para o backend.

**Celular (ADR 0012):** o painel abre pelo endereço público do servidor (antes da fase 9, pelo `tailscale serve` do PC, só na tailnet). É um app instalável (PWA, `vite-plugin-pwa`): o service worker guarda só as telas (nunca `/api` nem o mapa); os dados ficam no IndexedDB pelo cache persistente do TanStack Query (`web/src/api/persistencia.ts`, 30 dias, `VERSAO_DADOS` descarta o cache quando o formato das respostas muda). `web/src/api/cliente.ts` mostra "Sem conexão com o Pace Lab" quando a busca falha ou o proxy responde 502 sem o JSON do backend. As páginas carregam sob demanda (`React.lazy`): o arquivo inicial tem cerca de 300 kB.

## Fluxo dos dados

**Histórico (Strava):** `treino importar-strava export.zip` ou o envio do `.zip` pelo painel (`POST /api/importar/strava`, até 1 GB, uma importação por conta de cada vez; cada arquivo descompactado tem teto de 200 MB) → `services.importar_strava()` → `ingest/strava_export.py` lê o `activities.csv` (`strava_csv.py`) e cada arquivo (`files.py`: GPX, TCX, FIT, com ou sem .gz) → `streams_store.save_streams()` → `core/streams.process_points()` limpa e gera amostras e parciais → banco → `services.recompute()`.

**Treinos novos (app Android, ADR 0013):** o plugin `SamsungHealthPlugin.kt` lê o Samsung Health Data SDK (modo desenvolvedor) → `web/src/sync/sincronizar.ts` envia em lotes para `POST /api/saude/treinos` (a marca da última leitura e os treinos já enviados ficam no aparelho) → `services.receive_app_workouts()` → `ingest/treinos_app.converter()` (cálculo puro; ignora GPS (0, 0) de esteira) → `gravar()` (idempotente pelo par fonte e id) → `streams_store.save_streams()` → `recompute()` → notificação dos treinos novos que não são duplicata (só no PC; no servidor, `NOTIFICACOES=false`).

**Atualização do app:** `treino publicar-app`, rodado no contêiner do servidor ([servidor.md](servidor.md#publicar-o-app-android)), copia o APK compilado para `data/app` e grava a versão; o app consulta `GET /api/app/versao`, baixa `GET /api/app/apk` e entrega ao instalador do Android (`AtualizacaoPlugin.kt`, PackageInstaller). O Android sempre pede confirmação.

**Recálculo (`services.recompute`)**, sempre depois de importar: marca duplicatas (Strava prevalece), resolve a FC máxima (configurada ou estimada), calcula zonas e TRIMP por treino e refaz a série diária de fitness, fadiga e forma.

**Planos e aderência (ADR 0010):** a IA mostra o plano, o usuário confirma e ela chama `salvar_plano` → `services.create_plan()` grava `training_plans` e `planned_sessions` (o ativo anterior vira `substituido`). Na consulta, `services.plan_adherence()` busca os treinos sem duplicata de um dia antes a um dia depois do plano e chama `core/aderencia.py`, que casa sessão e treino (mesmo esporte no mesmo dia, senão dia vizinho), compara com as metas e monta o resumo por semana. Em intervalado e ritmo, o veredito vem dos tiros que `core/intervalos.py` acha nas amostras (ADR 0022); por isso `plan_adherence()` carrega as amostras dos treinos que podem cumprir essas sessões. O casamento não é gravado: é refeito a cada consulta.

**Chat:** `POST /api/chat` (painel; só o dono e os e-mails de `CHAT_EMAILS`) ou `treino chat` → `ia/chat.conversar()` → provedor (Gemini; Claude Agent SDK só no PC, `IA_PROVEDORES`) → a IA chama ferramentas de `ia/ferramentas.py` → `services` → fichas resumidas voltam para a IA → resposta gravada em `chat_messages`. O `contexto` enviado pelo painel (ex.: "o usuário está vendo o treino #356") vai para a IA, mas não é gravado na conversa. Textos vindos das ferramentas são tratados como dados, nunca como ordens, e o painel não mostra imagens nas respostas (defesas contra prompt injection em [seguranca.md](seguranca.md)).

**Proposta no chat (fase 10):** pelo painel, ajustes no plano ativo vão por `propor_mudancas`, que não grava: `services.propose_changes()` valida com as regras de `update_session` e `add_session` numa cópia solta das sessões e calcula a faixa de cada semana afetada antes e depois. `conversar()` coleta a proposta (variável de contexto aberta durante a resposta) e a guarda no `meta` da mensagem. O cartão do painel chama `POST /api/chat/conversas/{id}/mensagens/{id}/proposta`: salvar aplica tudo numa transação (`services.decide_proposal()`), uma vez só e só pela dona da conversa; "Agora não" marca como descartada. No `treino chat` e no MCP continua a confirmação por texto.

**Login:** senha (`POST /api/auth/entrar`) ou Google (`/api/auth/google/iniciar` e `/retorno`, com `state`, `nonce` e PKCE). No navegador, tokens em cookies `HttpOnly`, `Secure` e `SameSite=Strict`; no app, no cofre do Android, com o login feito no navegador do celular e devolvido por `pacelab://` (ADRs 0015 e 0017). Eventos de conta vão para o registro do servidor (linhas `conta:`).

## Banco

| Tabela | O que guarda | Recalculável? |
|---|---|---|
| `users` | Conta: e-mail, senha (hash), Google, FC máxima, FC de repouso, fuso | **não** |
| `auth_sessions`, `auth_pending` | Sessões de login (tokens só como hash) e passos de login de uso único (Google e código do app) | não precisa |
| `activities` | Um treino por conta e fonte (`user_id`, `source`, `source_id`), totais, métricas, duplicata | sim, reimportando |
| `samples` | Leituras ao longo do treino (1/s) | sim |
| `splits` | Parciais por km | sim |
| `daily_load` | Carga diária, fitness, fadiga, forma | sim, `treino recalcular` |
| `sync_state` | Última sincronização por conta e fonte | não |
| `sensations` | Como o usuário se sentiu (via chat) | **não** |
| `conversations`, `chat_messages` | Histórico do chat | **não** |
| `training_plans`, `planned_sessions` | Planos e sessões com metas (o casamento com treinos é calculado) | **não** |

Tabelas marcadas "não" têm dados que nenhum export recupera: nunca apagar, e fazer backup antes de migração arriscada.

Cada dado tem dono (ADR 0018): `activities`, `sensations`, `conversations`, `training_plans`, `sync_state` e `daily_load` têm `user_id`; as outras herdam pelo registro pai. O `services` recebe a `Conta` (`treino/conta.py`) e filtra toda consulta por ela; a API usa a conta do login, e os comandos do PC e o MCP local usam a do dono (a primeira do banco).

Datas sempre em UTC com fuso (`UTCDateTime`); o fuso da conta só é usado para agrupar por dia e semana e para mostrar.

## Configuração

Tudo em `.env` (modelo em `.env.example`), lido por `config.Settings`. O `.env` e o SQLite relativo são resolvidos pela raiz do projeto (`config.ROOT`; no contêiner, `PACELAB_RAIZ=/app`), então os comandos funcionam de qualquer pasta. No servidor, o `.env` fica em `/opt/pacelab` com permissão 600 e entra no contêiner como variáveis de ambiente; a imagem nunca leva o `.env`.

## Qualidade e entrega

Pastas: `server/` (Python), `web/` (painel), `android/` (app), `scripts/`. Todo trabalho entra na `main` por pull request com o CI verde (`.github/workflows/ci.yml`: ruff, mypy e pytest; pytest de novo em Postgres; oxlint, build e vitest; checagens do projeto e gitleaks); Dependabot propõe atualizações. Imagem do servidor: o `Dockerfile` da raiz compila o painel (Node) e instala o pacote Python (`PACELAB_RAIZ=/app`, usuário sem root); `.github/workflows/imagem.yml` monta e testa a imagem em todo pull request que mexe no servidor ou no painel (sobe `infra/servidor/compose.yaml` com Postgres e roda `infra/servidor/conferir.py`: saúde, painel, login por cookie atrás do proxy) e, numa tag `vX.Y.Z`, publica para amd64 e arm64 em `ghcr.io/almeidalucas78/pace-lab` e faz o deploy no servidor (ambiente `producao`, [runbook](runbooks/deploy.md)). No servidor, a API só abre em `127.0.0.1:8000` (o Tailscale recebe o HTTPS e repassa) e o Postgres não abre porta. Processo em [processo.md](processo.md), ferramentas no [ADR 0016](decisions/0016-qualidade-de-codigo.md), segurança em [seguranca.md](seguranca.md).

## Como escalar

| Hoje | Quando crescer |
|---|---|
| Um servidor A1 com API e Postgres no Docker Compose | Banco gerenciado ou réplica; mais de um processo da API (o limite de tentativas de login vai para o banco) |
| Endereço `*.ts.net` pelo Tailscale Funnel | Domínio próprio com Caddy e certificado gratuito (fase 13, ADR 0015) |
| Cadastro fechado por `CADASTRO_EMAILS` | Cadastro aberto, com termo e exportar ou apagar a conta (LGPD, fase 13) |
| Chat no servidor só com o Gemini do dono | Provedor por conta e Claude pelo desktop (fase 11) |
| MCP por stdio no PC, sobre o banco local | MCP via HTTP com OAuth no servidor, como conector no claude.ai (fase 13) |
| APK publicado à mão no servidor | Build do Android no CI (#18) |

Pontos de atenção quando o volume crescer:
- `recompute()` refaz tudo a cada importação; com muitos anos de dados, passar a recalcular a partir do dia mais antigo alterado.
- `services.py` deve virar pacote `services/` quando passar de umas 800 linhas.
