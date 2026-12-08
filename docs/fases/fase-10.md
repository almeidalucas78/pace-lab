# Fase 10: painel redesenhado (visual novo, faixa da semana e proposta no chat)

- Status: concluída (08/12/2026)
- Planejada em: 2026-12-08

## Objetivo
O painel e o app Android ganham o visual desenhado no Claude Design (paleta "Noite índigo", fontes Krona One e Sora), inspirado no conceito Inlane, de Javier Vargas (Behance), com crédito no README. Dá para saber de relance se o dia e a semana estão bons: cada tela abre com uma palavra de estado grande ("Pronto", "Na faixa"), a semana aparece numa barra com a faixa ideal e o chat mostra as propostas da IA como um cartão com **Salvar no plano**.

## Fora do escopo
- Previsão da forma pelas sessões futuras do plano (pontos vazados "previsto pelo plano" do design): fica para depois, vira issue.
- Paleta B ("Grafite e brasa") e troca de paleta pelo usuário.
- Pace Lab Desktop, musculação e abertura para outras pessoas: fases 11, 12 e 13 (ver decisão 1).
- Mudar o que o mapa mostra (continua Leaflet com OpenStreetMap).

## Material
- Design: artifact "Pace Lab · redesenho" no Claude Design do usuário (privado). Pranchas: base visual (paleta A escura e clara, paleta B), Visão geral, Plano e Chat, no PC e no celular. Treinos, Treino, Conta, Entrar e Conectar app não foram desenhados: derivo no mesmo estilo (resposta do usuário, 08/12/2026).
- Referência: prints do Inlane em `D:\estudos\site\ref-inlane\` (fora do repositório; não entram no git por serem de terceiros).

## Verificado antes de propor (08/12/2026)
- **Fontes:** `@fontsource/krona-one` 5.3.1 e `@fontsource/sora` 5.3.1 no npm, licença OFL-1.1. Entram pelo build (arquivos do próprio site): a CSP do servidor só libera `font-src 'self'`, então o link para o Google Fonts do design não serve, e assim o painel não consulta o Google a cada abertura.
- **Gráficos:** Recharts 3 (já no projeto) tem `ReferenceArea` e `ReferenceLine` para a faixa ideal atrás das barras e das linhas. As barras de progresso com hachura são CSS (`repeating-linear-gradient`), sem biblioteca.
- **Zonas da forma:** não achei documentação oficial do intervals.icu. Fontes de terceiros que conferiram o comportamento dizem: acima de +20 "transição", +5 a +20 "descansado", -10 a +5 "zona cinza", -30 a -10 "ótimo" (treino produtivo), abaixo de -30 "risco alto". O design usa outra divisão (ver decisão 2).

## Decisões (todas aceitas pelo usuário em 08/12/2026, com as recomendações)
1. **Número da fase.** O redesenho entra antes do Desktop. Recomendação: ele vira a **fase 10**, e Desktop, musculação e abertura passam a 11, 12 e 13. Mudo o ROADMAP, a ARCHITECTURE, o README, o `processo.md` e os títulos das milestones no GitHub. ADRs aceitos e planos fechados ficam como estão: citam a numeração da época, e o ROADMAP ganha uma nota "(até 08/12/2026 era a fase N)". Alternativa: chamar o redesenho de fase 9.1 e não mexer em nada; a versão viraria 0.9.x, o que esconde uma entrega grande.
2. **Nomes e limites da forma do dia.** O design usa abaixo de -30 Sobrecarga (vermelho), -30 a -10 Carregado (âmbar), -10 a +25 Pronto (verde), acima de +25 Destreinando (lavanda). No costume do intervals.icu, -30 a -10 é a faixa **boa** de treino, não um aviso. Recomendação: cinco estados com cores do design: **Sobrecarga** (abaixo de -30, vermelho), **Treinando forte** (-30 a -10, verde), **Equilibrado** (-10 a +5, lavanda), **Descansado** (+5 a +20, verde) e **Destreinando** (acima de +20, âmbar). Os limites ficam num lugar só (`core/`), para a IA usar os mesmos.
3. **Faixa da semana.** Proporção = km da semana ÷ média de km das 4 semanas anteriores; 0,80 a 1,30 "Na faixa", 1,31 a 1,50 "No limite", acima de 1,50 "Fora da faixa", abaixo de 0,80 "Abaixo". O mesmo para a carga (TRIMP dos últimos 7 dias contra a média semanal das 4 semanas anteriores). Com menos de 4 semanas de histórico: "Aprendendo seu ritmo", sem faixa. Recomendação: aceitar como está no design, só corrida.
4. **Tema.** O design trata o escuro como principal e tem a versão clara. Recomendação: continuar seguindo o tema do sistema, como hoje, nos dois temas novos.
5. **Proposta da IA no chat.** Recomendação: ferramenta nova `propor_mudancas` que **não grava nada**; guarda a proposta na mensagem (as mudanças e a faixa antes e depois). O painel mostra o cartão; **Salvar no plano** aplica pela API as mesmas regras de `update_session` e `add_session`; **Agora não** descarta. A confirmação por texto continua valendo no `treino chat` e no MCP. As etiquetas "consultou" vêm das ferramentas que a mensagem já registra em `meta`.

## Mudanças no banco
Nenhuma tabela nova. A proposta fica no JSON `meta` da mensagem do chat, que já existe; o estado (aplicada ou descartada) também. Sem risco para dados que não se recuperam.

## Etapas
Cada etapa é uma issue da milestone "Fase 10" (número entre parênteses) e um pull request. A ordem permite publicar no servidor ao fim de cada uma: as telas ainda não refeitas já ficam com cores e fontes novas desde a etapa 1.

1. [x] **Base visual** (#71): variáveis de cor (paleta A escura e clara), fontes pelo `@fontsource`, escala de texto, cartões, botões em pílula, abas, etiquetas em pílula com bolinha, cores das zonas Z0 a Z5 (do design), círculos de situação da sessão. Reescreve `web/src/estilo.css` mantendo os nomes de classe, para as telas antigas não quebrarem. Componentes novos: `Estado` (linha de contexto + palavra grande), `BarraFaixa` (feito sólido, planejado hachurado, linhas da faixa, marcador).
2. [x] **Navegação** (#72): barra lateral no PC (logo, menu, situação da sincronização, conta) e barra inferior no celular (Visão geral, Treinos, Plano, Chat), toques de 44 px. Chat lateral com "Mandar o que estou vendo".
3. [x] **Indicadores no servidor** (#73): em `core/` (cálculo puro, mypy rigoroso): faixa da semana em km e em carga, e estado da forma (decisões 2 e 3). Expostos na API da visão geral e do plano e numa ferramenta da IA, com o prompt usando os mesmos nomes. Testes com dados sintéticos nos limites (0,80, 1,30, 1,50, menos de 4 semanas).
4. [x] **Visão geral** (#74): estado do dia, cartões Forma do dia, Esta semana no plano e Carga dos últimos 7 dias, gráfico dos últimos 90 dias com abas (Forma, Fitness e fadiga, Carga), corrida por semana com a faixa, última corrida com zonas e a lista desta semana.
5. [x] **Plano** (#75): cabeçalho com estado e faixa da semana, objetivo com a linha do tempo até a prova, números de aderência, lista da semana com riscado e tracejado, "Como o plano funciona", semanas do plano com a proporção de cada uma e planos anteriores.
6. [x] **Chat, visual** (#76): bolhas, etiquetas "consultou", campo de mensagem e aviso de saúde, no PC (lateral) e no celular (tela cheia).
7. [x] **Chat, proposta** (#77): ferramenta `propor_mudancas`, rota para aplicar ou descartar, cartão com a faixa antes e depois (decisão 5). Testes: a proposta não grava nada até **Salvar**; outra conta não aplica.
8. [x] **Treinos e Treino** (#78): lista com abas por esporte; treino com mapa, gráficos ao longo do treino, parciais e zonas no estilo novo.
9. [x] **Conta, Entrar e Conectar app** (#79): telas derivadas do estilo.
10. [x] **Entrega** (#80): APK novo publicado, crédito ao Inlane no README, prints novos nas docs, `/design-sync` refeito com o visual novo (publicar no artifact só com o ok do usuário).

## Critério de pronto
- [x] Testes novos com dados sintéticos: indicadores em `core/` e na API, proposta do chat, páginas (vitest) com os estados novos.
- [x] `npm run lint`, `npm run build`, `npm test`, pytest, mypy e pre-commit verdes; CI verde.
- [x] Contraste WCAG AA conferido nos dois temas (texto, texto apagado e etiquetas).
- [ ] Teste manual no servidor (fica com o usuário, depois do deploy da 0.10.0): Visão geral, Plano, Chat (proposta salva no plano), Treino com o mapa, no PC e no app Android.
- [x] Docs: README (crédito), ARCHITECTURE, ROADMAP, CHANGELOG.

## Resultado (preenchido no fechamento)

Concluída em 08/12/2026 (versão 0.10.0). O painel e o app Android ganharam o visual desenhado no Claude Design: cada tela abre com uma palavra de estado, a semana aparece contra a sua faixa e as mudanças de plano sugeridas no chat viram um cartão que só grava em **Salvar no plano**.

**O que entrou:** base visual com a paleta Noite índigo nos dois temas e as fontes pelo `@fontsource` (#71); barra lateral no PC e barra inferior no celular (#72); faixa da semana e estado da forma em `core/faixa.py`, na API (`/api/indicadores`, semanas do plano) e na ferramenta `faixa_da_semana` (#73); Visão geral (#74), Plano (#75) e Chat (#76) novos; ferramenta `propor_mudancas` com o cartão e a rota para salvar ou descartar (#77); Treinos e Treino (#78); Conta, Entrar e Conectar app derivados do estilo, com o componente `TelaEntrada` (#79); crédito no README, CHANGELOG e contraste (#80).

**Critério de pronto, como foi conferido:**
- Testes: 137 no Python (limites da faixa 0,80, 1,30 e 1,50, menos de 4 semanas, estados da forma, proposta que não grava, salvar uma vez só, outra conta não decide), 73 no painel; CI verde, inclusive com Postgres.
- Contraste: script que calcula a razão WCAG de 28 pares de cor em cada tema (texto, texto apagado, tintas de estado, etiquetas, caixas de aviso, zonas). Só a etiqueta da Z2 falhava (3,99:1); ganhou texto escuro (4,63:1).
- Proposta com o Claude de verdade (no PC, banco de demonstração): ele registrou a sensação, consultou o plano e chamou `propor_mudancas`; o cartão veio pendente (longão de 14 para 11 km, semana de Na faixa 0,81 para Abaixo 0,72) e o plano só mudou depois do `POST` de salvar. Com o Gemini, provado pelo teste automático (mesmo caminho por `asyncio.to_thread`).
- Todas as telas conferidas por captura no banco de demonstração, nos dois temas, no PC (1440 px) e no celular (390 px).
- APK compilado no PC com o painel novo.

**O que mudou em relação ao plano e por quê:**
- Treinos, Treino, Conta, Entrar e Conectar app não tinham prancha no design: foram derivados no mesmo estilo (cabeçalho de estado, cartões com rótulo e frase, pílulas).
- O `/design-sync` com o visual novo ficou de fora a pedido do usuário (gasto de tokens); o design system publicado continua o da fase anterior.
- O crédito ao Inlane ficou sem link: não achei o endereço exato do projeto no Behance.

**Pendente:** teste manual no servidor e no app depois do deploy (usuário); previsão da forma pelo plano (#92); link do Inlane no README, se o usuário tiver.
