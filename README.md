# Pace Lab

[![CI](https://github.com/almeidalucas78/pace-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/almeidalucas78/pace-lab/actions/workflows/ci.yml)

Painel pessoal de corrida. Importa o histórico do Strava, recebe os treinos novos do app Android (Samsung Health, com GPS), calcula métricas, mostra tudo num painel web com gráficos e mapa, e conversa com você sobre os treinos e monta planos (Gemini no servidor; Claude no PC, no terminal ou via MCP).

Desde a fase 9 ele mora num servidor da Oracle, ligado 24 h, com Postgres, login (senha ou Google) e endereço público pelo Tailscale Funnel. O PC fica para desenvolvimento.

## Usar

Abra o endereço do servidor (`https://<servidor>.<rede>.ts.net`) em qualquer navegador e entre com a sua conta. No celular, instale como app pelo Chrome ou use o app Android, que também envia os treinos do Samsung Health: [docs/celular.md](docs/celular.md). Servidor (criar, acessar, backup, deploy, publicar o app): [docs/servidor.md](docs/servidor.md).

Cada tela abre com uma palavra de estado grande ("Pronto", "Na faixa") e uma frase de resumo, para dar para saber de relance como estão o dia e a semana.

- **Visão geral:** forma do dia (Sobrecarga, Treinando forte, Equilibrado, Descansado ou Destreinando), esta semana no plano, carga dos últimos 7 dias, gráfico de 90 dias (forma, fitness e fadiga, carga), corrida por semana com a faixa, última corrida e a lista desta semana.
- **Faixa da semana:** os km de corrida da semana divididos pela média das 4 semanas anteriores. De 0,80 a 1,30 está "Na faixa"; até 1,50, "No limite"; acima, "Fora da faixa". Com menos de 4 semanas de histórico, "Aprendendo seu ritmo".
- **Treinos:** lista por esporte com o resumo das últimas 4 semanas e, em cada treino, mapa, gráficos de FC, ritmo e altitude, parciais com barra de ritmo, zonas e sensações. "Perguntar sobre este treino" abre o chat já no assunto.
- **Plano:** estado e faixa da semana, objetivo com a linha do tempo até a prova, aderência, a semana com a situação de cada sessão, a proporção de cada semana do plano e, tocando numa sessão, para que serve, como fazer e as metas com a zona em bpm.
- **Treinador (chat):** abre ao lado de qualquer página. Se você estiver num treino ou no plano, a IA já sabe do que se trata. Quando ela sugere mudar o plano, aparece um cartão com as mudanças e a faixa da semana antes e depois; nada muda até você tocar em **Salvar no plano**.
- **Conta:** FC máxima, FC de repouso, fuso, troca de senha, sair, sair de todos os aparelhos e importação do export do Strava.

O mapa usa as imagens do OpenStreetMap: o navegador baixa as imagens da região exibida, mas o traçado do GPS não sai do Pace Lab.

Contas novas: o cadastro é fechado (só os e-mails de `CADASTRO_EMAILS` no `.env` do servidor) ou pelo comando `treino criar-usuario`. O chat fica liberado só para o dono (a primeira conta) e para os e-mails de `CHAT_EMAILS`.

## Desenvolvimento no PC

Para mexer no código ou rodar uma cópia local (o uso normal é pelo servidor).

### Instalar no Windows

Pré-requisito: Python 3.11 ou mais novo ([python.org](https://www.python.org/downloads/), marque "Add python.exe to PATH").

No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "./server[dev]"
copy .env.example .env
```

Se o PowerShell bloquear o `Activate.ps1`, rode uma vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Depois edite o `.env`, crie a sua conta com `treino criar-usuario seu@email` e, se souber, ajuste a FC máxima e a de repouso com `treino ajustar-conta --fc-max N --fc-repouso N`.

### Painel web (uma vez, e de novo quando o front mudar)

Pré-requisito: Node.js 18 ou mais novo ([nodejs.org](https://nodejs.org/)).

```powershell
cd web
npm install
npm run build
```

### Rodar no PC

`scripts\iniciar-treino.bat` (ou `treino servico`) sobe uma cópia local em http://127.0.0.1:8000, com o banco do PC (`data/treino.db`). É só para desenvolvimento: desde a mudança para o servidor esse banco não recebe mais treinos.

### Mexer no painel

Dois terminais: `.\.venv\Scripts\treino.exe api` e, na pasta `web`, `npm run dev`. Abra http://localhost:5173: o painel recarrega a cada alteração e repassa `/api` para o backend. Testes do front: `npm test`; o `npm run build` também confere os tipos.

## Importar o histórico do Strava

Pelo painel: **Conta > Importar do Strava**, escolha o `.zip` do export e toque em **Enviar** (até 1 GB). Pode enviar de novo quando quiser: atualiza o que já existe, sem duplicar.

Na cópia local do PC também dá pelo comando, apontando para o `.zip` sem descompactar: `treino importar-strava "C:\Users\voce\Downloads\export_12345.zip"`.

## Comandos

Valem no PC (banco local) e no servidor, dentro do contêiner: `cd /opt/pacelab && docker compose exec api treino <comando>`.

| Comando | O que faz |
|---|---|
| `treino resumo` | Visão geral, volume semanal de corrida e fitness/fadiga/forma de hoje |
| `treino atividades --limite 20` | Últimos treinos (`--esporte todos` para incluir musculação etc.) |
| `treino atividade 356` | Detalhe de um treino: parciais por km, zonas de FC, qualidade dos dados |
| `treino fc` | FC máxima usada nos cálculos e se é configurada ou estimada |
| `treino recalcular` | Refaz zonas, carga e duplicatas (rode após mudar o `.env`) |
| `treino servico` | Sobe o painel e a API (no servidor, é o que o contêiner roda; no PC, só para desenvolvimento) |
| `treino api` | Igual ao `servico` |
| `treino criar-usuario seu@email` | Cria uma conta (pede a senha; `--sem-senha` para entrar só com o Google) |
| `treino ajustar-conta --fc-max N` | FC máxima, FC de repouso e fuso da conta do dono |
| `treino derrubar-sessoes seu@email` | Tira o acesso de todos os aparelhos da conta (`--nova-senha` define outra senha) |
| `treino copiar-banco <cópia.db>` | Copia o banco do PC para o banco configurado, conferindo tudo (usado na mudança para o servidor) |
| `treino publicar-app` | Publica o APK compilado; o app no celular oferece a atualização |
| `treino reprocessar-app` | Refaz parciais, mapa e zonas dos treinos do app com o conversor atual |
| `treino status-sync` | Última vez que o app enviou treinos e último erro |
| `treino plano` | Plano ativo com a situação de cada sessão (`treino plano 3`, `--listar` para o histórico) |
| `treino chat` | Conversa com o treinador no terminal (`--provedor gemini`, `--conversa 3` para continuar) |
| `treino mcp` | Servidor MCP por stdio (para Claude Desktop, Claude Code e agy); `--http` serve em http://127.0.0.1:8001/mcp |

## Treinos novos pelo app Android (Samsung Health)

O app **Pace Lab** no celular lê os treinos do Samsung Health (com GPS, FC, velocidade e cadência) e os envia ao servidor: ao abrir o app, ao voltar para ele e no botão **Sincronizar**. Sem internet, tenta de novo na próxima vez, sem perder nada. Instalação, modo desenvolvedor do Samsung Health e atualização do app: `docs/celular.md`.

- O mesmo treino no Strava e no Samsung Health (mesmo esporte, até 10 min de diferença): **vale o do Strava**; o outro fica marcado como duplicata.
- Esteira e musculação não têm GPS: a distância sai da velocidade do relógio e o treino não tem mapa.

## Chat com o treinador (IA)

O chat usa ferramentas que consultam o banco e devolvem fichas resumidas: último treino, detalhe de um treino, lista, resumo por semana, carga atual, perfil (FC máxima e zonas), sensações, status da sincronização e planos de treino (salvar, consultar, ajustar, aderência). A IA interpreta e propõe; os números vêm sempre do Python.

- **No servidor, só o Gemini** (`IA_PROVEDORES=gemini`), com a chave do dono. O Claude usa a assinatura do Claude Code e por isso só roda no PC (`treino chat`, MCP e a cópia local do painel), lendo o **banco do PC**, que não recebe mais treinos desde a mudança para o servidor. Fazer o PC conversar com o servidor não está previsto: a fase 11 (desktop) foi descartada em 14/12/2026.
- Terminal: `treino chat`. Painel: botão "Treinador (chat)". API: `POST /api/chat` com `{"mensagem": "...", "conversa_id": null, "provedor": "claude", "contexto": null}`; conversas em `GET /api/chat/conversas`.
- **Claude** (`IA_PROVEDOR=claude`): usa o Claude Code embutido no pacote `claude-agent-sdk`. Sem `ANTHROPIC_API_KEY` no ambiente, ele usa o login do Claude Code que já existe neste PC e consome os limites da sua assinatura. O modelo fica em `CLAUDE_MODELO`. O Claude do chat não tem acesso a arquivos nem a comandos: só às ferramentas de treino.
- **Gemini** (`IA_PROVEDOR=gemini`): se o modelo principal (`GEMINI_MODELO`) estiver sobrecarregado, a resposta usa `GEMINI_MODELO_RESERVA`. Precisa de `GEMINI_API_KEY` (chave gratuita do [Google AI Studio](https://aistudio.google.com/apikey)). No plano gratuito, o Google pode usar as requisições para melhorar os produtos; os limites aparecem no painel do AI Studio.
- Cada conversa fica com o provedor em que começou. As mensagens ficam no banco (`conversations`, `chat_messages`).
- Quando você conta como se sentiu ("pernas pesadas hoje"), a IA registra em `sensations` e passa a considerar nas próximas respostas.

## Planos de treino

Peça no chat, por exemplo: "Quero correr 10 km em 50 min em dezembro, posso treinar segunda, quarta e sábado". O treinador pergunta o que faltar, mostra o plano dia a dia e **só salva depois que você confirmar**. Cada sessão pode ter metas opcionais (distância, duração, faixa de ritmo, zona de FC, esforço).

- "Como estou indo no plano?": a IA consulta a aderência. Cada sessão aparece como feita, feita em dia vizinho, perdida, futura ou cancelada, comparada com as metas; treinos fora do plano aparecem como extras.
- Ajustes pequenos ("passa o longão para domingo", "troca os tiros de 8 min por 1,6 km") editam a sessão; mudanças grandes criam um plano novo, e o anterior fica no histórico. Antes de gravar, a IA mostra o que vai mudar e espera o seu sim.
- Para um plano sem explicações: "complete as notas do plano e de cada sessão".
- No terminal: `treino plano`. No painel: página Plano. Na API: `GET /api/planos`, `GET /api/planos/ativo`, `GET /api/planos/{id}`, `GET /api/planos/{id}/aderencia`.
- Treinos que chegam depois (celular ou novo export do Strava) entram na aderência sozinhos.

## Ferramentas via MCP (Claude Desktop, Claude Code, agy)

As mesmas ferramentas do chat, para usar fora do painel. Por enquanto o MCP roda no PC e lê o banco do PC (veja o chat acima). Troque o caminho pelo da sua pasta.

**Claude Code:**

```powershell
claude mcp add treino -- "D:\estudos\Programação	reino-app	reino-app\.venv\Scripts	reino.exe" mcp
```

**Claude Desktop** (`claude_desktop_config.json`) e **Antigravity CLI** (`~/.gemini/config/mcp_config.json`; confira no seu agy se o caminho é esse) usam o mesmo formato:

```json
{
  "mcpServers": {
    "treino": {
      "command": "D:\estudos\Programação\treino-app\treino-app\.venv\Scripts\treino.exe",
      "args": ["mcp"]
    }
  }
}
```

O `.env` e o banco são encontrados pela pasta do projeto, então não importa de onde o cliente abre o processo.

## Como os dados são tratados

- **Totais vêm do Strava.** Distância, tempo em movimento e FC média são os do resumo oficial. Os arquivos de cada treino complementam com parciais, zonas e gráficos.
- **Horários:** o export vem em UTC; o sistema guarda em UTC e mostra no fuso da conta.
- **Cadência:** o Strava exporta a de corrida por perna; aqui ela aparece em passos por minuto totais.
- **FC:** leituras fora de 30 a 230 bpm e picos isolados são descartados (o valor original fica guardado). Quando a FC parece "colada" na cadência, o treino é marcado como `suspeita_cadencia`, sem apagar nada.
- **FC máxima:** sem valor na conta (`treino ajustar-conta --fc-max N`), o sistema estima pelo maior valor sustentado por 30 s nos seus treinos. É só uma estimativa: zonas e carga dependem dela.
- **Carga (TRIMP de Edwards):** minutos em cada zona x peso da zona (1 a 5). Treinos sem arquivo usam a FC média. Fitness = média exponencial de 42 dias, fadiga = 7 dias, forma = fitness menos fadiga. Só corrida, caminhada e pedalada entram na carga diária.
- **Duplicatas:** dois treinos do mesmo esporte com menos de 10 min de diferença são marcados; o que fica fora dos totais é o de fonte menos confiável (Health Connect perde para o Strava) ou, na mesma fonte, o segundo.
- **Banco:** o esquema é versionado com Alembic. Os comandos atualizam o banco sozinhos ao iniciar; um banco da fase 1 é reconhecido e migrado sem perder dados.

## Estrutura

```
server/              backend Python (pyproject.toml, alembic.ini)
  treino/
    config.py        configurações (.env na raiz do repositório)
    db/              modelos e conexão (Postgres no servidor, SQLite no PC, pelo DATABASE_URL)
    migrations/      migrações do Alembic (gerar nova: `alembic -c server/alembic.ini revision --autogenerate -m "..."`)
    ingest/          leitura de GPX, TCX, FIT, JSON, do activities.csv e dos treinos enviados pelo app Android
    core/            cálculos puros: parciais, limpeza de FC, zonas, carga
    services.py      regras e consultas usadas pela CLI, pela API, pelo MCP e pelo chat
    ia/              ferramentas da IA (registro único), servidor MCP, provedores Claude e Gemini, chat
    notify.py        notificações do Windows (só log em servidor)
    auth/            contas, senhas (Argon2id), sessões, login com Google, limite de tentativas
    conta.py         a conta (usuário, FC, fuso) que filtra todo dado
    api/             FastAPI com login (rotas em /api, contas em /api/auth), proteções e o painel compilado na raiz
    cli.py           comandos `treino ...`
  tests/             testes com dados sintéticos (`pytest -q server`)
web/                 painel React + TypeScript + Vite (só fala com a API)
  src/api/           cliente (cookie de login e renovação), sessão, tipos das respostas, consultas
  src/paginas/       Visão geral, Treinos, Treino, Plano, Conta, Entrar
  src/componentes/   gráficos, mapa, semanas do plano, chat lateral
android/             app Android (Capacitor) com o plugin do Samsung Health
scripts/             iniciar-treino.bat (cópia local para desenvolvimento) e checagens do projeto
infra/oracle/        criar o servidor na Oracle (cloud-init, criar-servidor.sh, criar-backup.sh)
infra/servidor/      compose.yaml (API + Postgres), deploy.sh, backup.sh, conferir.py
infra/teste/         Postgres para rodar os testes no PC
Dockerfile           imagem do servidor (painel + API)
data/                banco local, APK publicado e sessões do chat (fora do git)
```

## Documentação do projeto

- [AGENTS.md](AGENTS.md): regras do projeto para pessoas e para qualquer IA (Claude, Gemini)
- [CONTRIBUTING.md](CONTRIBUTING.md): montar o ambiente e rodar as checagens
- [docs/processo.md](docs/processo.md): fluxo de trabalho (fases, issues, pull requests)
- [docs/ROADMAP.md](docs/ROADMAP.md): fases, status e pendências
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): onde cada parte roda, camadas, fluxos de dados, tabelas e como escalar
- [docs/servidor.md](docs/servidor.md) e [docs/celular.md](docs/celular.md): servidor e celular
- [docs/seguranca.md](docs/seguranca.md): o que protegemos e como, com os runbooks
- [docs/decisions/](docs/decisions/README.md): decisões e por que foram tomadas
- [CHANGELOG.md](CHANGELOG.md): o que mudou em cada versão
- [SECURITY.md](SECURITY.md): como relatar um problema de segurança

## Créditos

O visual do painel (fase 10) foi desenhado no Claude Design, inspirado no conceito de app de corrida Inlane, de Javier Vargas, publicado no Behance. Fontes Krona One e Sora (licença SIL Open Font License 1.1), servidas pelo próprio painel. Mapas © colaboradores do OpenStreetMap.

O código está visível, mas sem licença aberta: todos os direitos reservados.
