# Changelog

O que mudou em cada fase, escrito para o usuário. Formato inspirado no [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Detalhes técnicos ficam no git log.

## [Não lançado]

### Segurança
- Ferramentas de compilação do app Android atualizadas (`tar` e `cross-spawn`, que tinham alertas de segurança); a auditoria do CI voltou a não ter exceções.

## [0.10.3] - 2026-12-08

### Corrigido
- Intervalado: uma desacelerada curta no meio de um tiro (cruzamento, curva, falha do GPS) partia o tiro em dois blocos, e o pedaço curto aparecia como "rápido demais". Agora os dois pedaços viram um tiro só quando, juntos, seguem no ritmo e não passam do tamanho de um tiro.

## [0.10.2] - 2026-12-08

### Mudado
- Intervalado e treino de ritmo agora são avaliados **tiro a tiro**: o Pace Lab acha os tiros no registro de velocidade do treino e confere o ritmo e o tamanho de cada um. Aquecimento, recuperações e desaquecimento não puxam mais a média para "fora do alvo". No detalhe da sessão, "Como foi" mostra cada tiro (distância, ritmo, FC) e o treino inteiro só como informação.
- As sessões do plano ganharam etapas (aquecimento, tiros, desaquecimento), que a IA preenche ao montar ou ajustar o plano. Planos já salvos usam a meta de ritmo da sessão.

## [0.10.1] - 2026-12-08

### Mudado
- Visão geral: abre com o **último treino** (em destaque, de qualquer esporte, mostrando a sessão do plano que ele cumpriu) e o **próximo treino** do plano (quando é, metas, zona de FC e "Como fazer"). Os números (forma, semana e carga) vêm logo abaixo.
- Plano: o calendário ocupa a largura toda e virou uma grade de calendário de fato, com os dias da semana no topo, o número do dia em cada quadrado e o dia de hoje marcado. No celular, vira uma lista por dia. "Como o plano funciona" e os planos anteriores foram para baixo.

## [0.10.0] - 2026-12-08 (fase 10)

### Adicionado
- Visual novo do painel e do app Android (fase 10): paleta "Noite índigo" (escura e clara, seguindo o tema do sistema), fontes Krona One e Sora servidas pelo próprio painel, cartões, botões em pílula e etiquetas com bolinha. Inspirado no conceito Inlane, de Javier Vargas (crédito no README).
- Palavra de estado no topo de cada tela ("Pronto", "Na faixa", "Corridas") com uma frase de resumo.
- Faixa da semana: os km de corrida da semana sobre a média das 4 semanas anteriores (Na faixa de 0,80 a 1,30, No limite até 1,50, Fora da faixa acima; Abaixo e Aprendendo seu ritmo). Aparece na Visão geral, no Plano (com a proporção de cada semana) e para a IA (ferramenta `faixa_da_semana`). O mesmo vale para a carga dos últimos 7 dias.
- Forma do dia com cinco estados: Sobrecarga, Treinando forte, Equilibrado, Descansado e Destreinando.
- Visão geral nova: forma do dia, esta semana no plano, carga dos últimos 7 dias, gráfico de 90 dias com abas, corrida por semana com a faixa, última corrida com zonas e a lista desta semana.
- Plano novo: estado e faixa da semana, linha do tempo até a prova, aderência e a semana com sessões feitas, perdidas e por fazer.
- Proposta no chat: quando a IA sugere mudar o plano, o painel mostra um cartão com cada mudança e a faixa da semana antes e depois. Nada é gravado até **Salvar no plano**; **Agora não** descarta. No `treino chat` e no MCP a confirmação continua por texto.
- Treino: "Perguntar sobre este treino" abre o chat já no assunto; parciais com barra de ritmo e o km mais rápido em destaque.

### Mudado
- Navegação: barra lateral no PC e barra inferior no celular (Visão geral, Treinos, Plano, Chat), com toques de 44 px.
- Lista de treinos com data em destaque, resumo das últimas 4 semanas e, no PC, colunas de tempo, FC e carga.
- Conta, Entrar e Conectar app no estilo novo.
- Contraste conferido no nível AA da WCAG nos dois temas; a etiqueta da zona Z2 passou a ter texto escuro.

## [0.9.1] - 2026-12-08

### Corrigido
- Mapa do percurso: os ladrilhos do OpenStreetMap voltaram a carregar. Desde o reforço de segurança da fase 9 o painel não informava ao OpenStreetMap de qual site vinha o pedido, e a política deles bloqueia esse caso ("Access blocked"). Agora vai só o endereço base do painel, sem caminho nem parâmetros.

## [0.9.0] - 2026-12-07 (fase 9)

### Adicionado
- Contas e login (fase 9, etapa 2): cadastro e login por e-mail e senha (Argon2id, senhas comuns recusadas, limite de tentativas), login com Google, sessões com renovação e detecção de reuso, sair e sair de todos os aparelhos, troca de senha; cadastro fechado pela lista `CADASTRO_EMAILS`; comando `treino criar-usuario` (ADR 0017). O `API_TOKEN` continua valendo até o painel e o app mudarem.
- Dados por usuário (fase 9, etapa 3): cada treino, sensação, conversa, plano, sincronização e dia de carga tem dono; uma conta não vê nem altera nada de outra (API e ferramentas da IA). FC máxima, FC de repouso e fuso passam do `.env` para a conta (comando `treino ajustar-conta`). Migração 0006 leva os dados existentes para a primeira conta (ADR 0018).
- Painel com contas (fase 9, etapa 7): telas de entrar e criar conta, **Entrar com Google** (quando configurado), página **Conta** com FC máxima, FC de repouso, fuso, troca de senha, sair e sair de todos os aparelhos. O navegador não pede mais o `API_TOKEN`: o login fica num cookie seguro e se renova sozinho. Importação do export do Strava pelo painel (envio do `.zip`). O app Android continua com o token até a etapa 8.
- App Android com conta (fase 9, etapa 8): o app entra pela tela de entrar do servidor, aberta no navegador do celular (senha ou Google), e volta sozinho para o app com um código de uso único (PKCE). Os tokens ficam no cofre do Android (chave no Keystore) e se renovam sozinhos; **Sair** e **Sair de todos os aparelhos** também no app. O QR com o `API_TOKEN` saiu do **Conectar celular**. Ao instalar esta versão, o app pede para entrar uma vez.
- Mudança para o servidor (fase 9, etapa 5): comando `treino copiar-banco`, que leva o banco do PC para o Postgres do servidor com conferência linha a linha de todas as tabelas e dos totais (treinos e km por ano, carga, contas); nada é gravado se algo não bater.
- Imagem Docker do servidor (fase 9, etapa 10): `Dockerfile` (painel e API numa imagem, sem root), `infra/servidor/compose.yaml` (API e Postgres ajustado para 1 GB, sem porta aberta para fora) e `infra/servidor/conferir.py`; o CI monta e testa a imagem em cada pull request e publica no GHCR (amd64 e arm64) a cada versão. O deploy automático entra quando o servidor estiver no ar.
- Chat no servidor (fase 9, etapa 9): o chat do painel funciona no servidor com o Gemini; o botão do Claude só aparece no PC (ele usa a assinatura do Claude Code). Conversas antigas com o Claude podem ser lidas no servidor, mas para continuar é preciso começar outra. O chat abre só para o dono; outras contas entram pela lista `CHAT_EMAILS`.
- Deploy automático (fase 9, etapa 10): criar uma versão (tag `vX.Y.Z`) publica a imagem e atualiza o servidor sozinho, com backup antes, conferência depois e volta automática para a versão anterior se a nova não subir. O GitHub entra na rede do Tailscale só durante o deploy, só alcança o SSH do servidor e só consegue rodar o script de deploy. Runbooks de deploy e de rollback (ADR 0020).
- Backup do servidor (fase 9, etapa 6): cópia diária do banco às 03:15, criptografada (age, chave só no PC do dono) e guardada no armazenamento da Oracle, com 7 diários e 4 semanais. O servidor só consegue criar backups, nunca apagar nem trocar. Restauração testada; passo a passo em `docs/runbooks/restaurar-backup.md` (ADR 0019).
- Postgres (fase 9, etapa 4): driver `psycopg`; os testes rodam também em Postgres 18, no CI (job novo) e no PC pelo Docker (`infra/teste/docker-compose.yml`).

### Segurança
- Endereço público (fase 9, #5): o Pace Lab abre de qualquer lugar pelo endereço do servidor (Tailscale Funnel), sem precisar do Tailscale no aparelho, e com **Entrar com Google**. O SSH continua fechado para a internet.
- Reforço antes do endereço público (fase 9, #5): o `API_TOKEN` fixo do `.env` deixou de valer (só o login abre a API); cabeçalhos de segurança em todas as respostas (CSP, HSTS, `X-Frame-Options` e outros); a documentação automática da API (`/api/docs`) saiu do ar; envios grandes demais são recusados (1 MB no geral, 32 MB nos treinos do app, 1 GB no export do Strava); logins, falhas, bloqueios e mudanças de conta ficam no registro do servidor com o IP; comando `treino derrubar-sessoes` para tirar o acesso de todos os aparelhos de uma conta; o chat não mostra imagens nas respostas da IA e o prompt trata textos dos dados como dados, não ordens.

### Mudado
- Plano mais claro: o topo mostra o objetivo, a semana atual ("semana 2 de 5") e **como o plano funciona**; os cartões das sessões ficaram enxutos (tipo, meta principal, ritmo e zona) e, ao tocar, abrem o detalhe com **para que serve**, **como fazer** passo a passo, as metas com a zona de FC em bpm e, se já foi feita, como foi. A semana atual fica em destaque, o dia de hoje marcado e as semanas que passaram, recolhidas. A IA passa a preencher essas explicações ao salvar um plano e ganhou a ferramenta `alterar_plano` (título, objetivo e notas); para um plano já salvo, peça no chat "complete as notas do plano e de cada sessão".
- Chat: códigos de emoji do Gemini (`:check_mark:`, `:bullet_point:`) viram itens de lista em vez de aparecer como texto.
- App Android com o ícone do painel (quadrado azul com o gráfico) no lugar do ícone padrão do Capacitor.
- Mensagem de conexão: "Sem conexão com o Pace Lab" no lugar de "PC fora do ar", com dicas que valem para o servidor. O endereço antigo do painel no PC deixou de ser publicado na tailnet (o PC fica só para desenvolvimento).

### Corrigido
- Sincronização do app: treinos com pontos repetidos no mesmo segundo derrubavam o envio do lote (divisão por zero no cálculo da velocidade).
- Erro inesperado no servidor agora chega ao app como erro (500 com a mensagem), e não como "fora do ar".

## [0.8.0] - 2026-11-12 (fase 8)

### Mudado
- Pastas reorganizadas: backend em `server/` (instalar com `pip install -e "./server[dev]"`, testes com `pytest -q server`), app Android em `android/`, `iniciar-treino.bat` em `scripts/`.
- Regras do projeto em `AGENTS.md`, lidas pelo Claude Code e pelo Gemini CLI; fluxo de trabalho em `docs/processo.md`; `CONTRIBUTING.md` e `SECURITY.md`.
- Repositório público, sem licença aberta (todos os direitos reservados).
- CI no GitHub Actions em todo pull request e na `main`: Python (ruff, mypy, pytest, pip-audit), painel (oxlint, tipos, build, testes, npm audit), regras do projeto e gitleaks em todo o histórico.
- Segurança no GitHub: Dependabot (atualizações semanais ou mensais, com 7 dias de espera), alertas de vulnerabilidade, varredura de segredos com bloqueio no push e relato privado de vulnerabilidade. Documento `docs/seguranca.md` e runbooks (segredo vazado, restaurar backup, tirar acesso dos aparelhos).
- Checagens de qualidade: ruff e mypy no Python, oxlint no painel, `scripts/checagens.py` (travessão, arquivos proibidos, segredos) e pre-commit antes de cada commit.

### Corrigido
- Pequenos ajustes apontados pelas checagens (tipos, data de "hoje" na visão geral calculada uma vez, erros encadeados com a causa).

## [0.7.0] - 2026-11-11 (fase 7)

### Adicionado
- App Android Pace Lab: lê os treinos do Samsung Health com GPS e os envia ao PC ao abrir, ao voltar e no botão Sincronizar.
- Esteira e musculação entram sem mapa; a distância sai da velocidade do relógio. Comando `treino reprocessar-app`.
- Atualização do app sem cabo: `treino publicar-app` no PC e o botão Atualizar no celular.
- Página Conectar celular com QR que abre o app já conectado.

### Corrigido
- Parciais dos treinos vindos do relógio: ritmos impossíveis (1:16/km) e FC faltando por km, porque GPS e sensores chegam com horários desencontrados. Treinos já recebidos corrigidos com `treino reprocessar-app`.

### Removido
- Sincronização por HC Webhook (cliente, agendador, `treino sincronizar`, `HC_URL`, `HC_TOKEN`, `SYNC_*` do `.env`). O celular passa a enviar os treinos.

## [0.6.0] - 2026-11-10 (fase 6)

### Adicionado
- Painel no celular pelo Tailscale, instalável como app (guia em `docs/celular.md`).
- Página **Conectar celular** com QR code: o celular abre já conectado, sem digitar o token.
- No celular: barra de navegação embaixo, chat em tela cheia, treinos em cartões, plano dia a dia, botão Atualizar.
- Dados já vistos ficam guardados no aparelho por até 30 dias; com o PC desligado o app mostra o que tinha, com o aviso "PC fora do ar" e a hora dos dados. Sair apaga tudo.
- Aviso de versão nova do painel.
- `PAINEL_URL_CELULAR` no `.env`; `treino servico` mostra o endereço do celular.

### Alterado
- O painel busca dados novos ao voltar para a janela ou o app.
- Páginas carregam sob demanda: o arquivo inicial caiu de cerca de 1 MB para 300 kB.
- Se algo quebrar ao desenhar uma tela, o painel mostra o erro e um botão para recarregar, em vez de ficar preto.

### Corrigido
- Chat derrubava o painel ao enviar uma mensagem no Chrome.
- Chat ficava vazio por um instante depois da resposta.
- Dados guardados no celular não apareciam com o PC fora do ar.

## [0.5.0] - 2026-11-02 (fase 5)

### Adicionado
- Painel web em http://127.0.0.1:8000 (o `iniciar-treino.bat` abre sozinho): visão geral com fitness, fadiga, forma, gráfico de 90 dias, volume semanal, última corrida e semana do plano; lista de treinos; cada treino com mapa, gráficos de FC, ritmo e altitude, parciais, zonas e sensações; plano por semanas com a situação de cada sessão e histórico.
- Chat com o treinador ao lado de qualquer página, com Claude ou Gemini, histórico de conversas e o contexto da página (a IA sabe qual treino ou plano está aberto).
- Rotas `/api/perfil` e `/api/carga/atual`; o detalhe do treino traz as sensações.
- `treino servico` avisa quem está ocupando a porta, em vez do erro técnico.

### Alterado
- A API passou para `/api/...` (documentação em `/api/docs`); a raiz agora é o painel.

### Corrigido
- Gemini: a chamada agora tem tempo limite (antes podia ficar presa vários minutos) e, quando o modelo principal está sobrecarregado (erro 503/504 do Google), a resposta usa o modelo de reserva (`GEMINI_MODELO_RESERVA`). A troca só acontece se nenhuma ferramenta já rodou, para não gravar nada duas vezes.

## [0.4.0] - 2026-10-28 (fase 4)

### Adicionado
- Planos de treino montados no chat: o treinador mostra, você confirma e ele salva. Ajustes pontuais e planos novos que substituem o anterior.
- Aderência ao plano: sessão feita, feita em dia vizinho, perdida, futura ou cancelada, comparada com distância, duração, ritmo e zona de FC; treinos extras; resumo por semana.
- Comando `treino plano` e rotas `/planos` na API.
- 7 ferramentas novas para a IA (também no MCP): `salvar_plano`, `plano_atual`, `aderencia_plano`, `alterar_sessao`, `adicionar_sessao`, `arquivar_plano`, `listar_planos`.
- Documentação do projeto: `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/dados.md` e decisões em `docs/decisions/`.
- Skills `/planejar-fase` e `/fechar-fase` para o ritual de cada fase.
- Regras do Claude Code por pasta em `.claude/rules/`.

## [0.3.0] - 2026-10-28 (fase 3)

### Adicionado
- Chat com o treinador: `treino chat` e `POST /chat`, com Claude (login do Claude Code do PC) ou Gemini (chave do AI Studio).
- Servidor MCP (`treino mcp`) com as mesmas 9 ferramentas do chat, para Claude Desktop, Claude Code e agy.
- Registro de sensações pelo chat (cansaço, dor, esforço percebido).
- Conversas salvas no banco e retomadas pelo id.

### Alterado
- `.env` e banco são encontrados pela pasta do projeto, de qualquer lugar.

## [0.2.0] - 2026-10-27 (fase 2)

### Adicionado
- Sincronização com o celular pelo HC Webhook: `treino servico`, `treino sincronizar`, `treino status-sync`, `iniciar-treino.bat`.
- Notificação do Windows quando chega treino novo.
- Migrações de banco com Alembic (o banco existente foi migrado sem perder dados).

### Alterado
- Duplicatas passam a considerar a fonte: o Strava prevalece sobre o Health Connect.

## [0.1.0] - 2026-10-27 (fase 1)

### Adicionado
- Importação do export do Strava (pasta ou .zip), com GPX, TCX e FIT.
- Parciais por km, zonas de FC, carga TRIMP, fitness, fadiga e forma.
- CLI `treino` e API com token.
