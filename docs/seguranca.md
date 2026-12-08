# Segurança

O que o Pace Lab protege, de quem e como. Para relatar um problema, veja o [SECURITY.md](../SECURITY.md).

## O que protegemos

| Dado | Por que importa | Onde fica hoje |
|---|---|---|
| GPS dos treinos | Mostra onde a pessoa mora e a rotina dela | Banco local (`data/`) |
| Saúde (FC, VO2max, sensações) | Dado sensível pela LGPD | Banco local |
| Conversas com a IA | Podem ter qualquer coisa que a pessoa contou | Banco local |
| Segredos (chave do Gemini, senha do banco, cliente do Google) | Dão acesso aos dados e à cota da pessoa | `.env` com permissão 600 no servidor (fora do git e da imagem) |
| Código e histórico | Repositório público: qualquer vazamento fica exposto | GitHub |

## De quem

- **Quem lê o repositório público:** não pode achar dado pessoal nem segredo (checagens, gitleaks e pre-commit).
- **Qualquer um na internet:** desde 07/12/2026 o painel e a API ficam públicos pelo Tailscale Funnel (só a porta 443; o SSH continua só na tailnet). Proteções no checklist abaixo; para desligar, veja [servidor.md](servidor.md#endereço-público-tailscale-funnel-adr-0015).
- **Dependência comprometida:** Dependabot com espera de 7 dias, `pip-audit` e `npm audit` no CI, versões travadas no `package-lock.json`.
- **A partir da fase 9 (API pública com contas):** quem tenta entrar na conta de outro, ler dados de outro usuário ou derrubar o servidor.

## Como (hoje)

- Nada pessoal no git: `.gitignore`, `scripts/checagens.py` (com padrões privados em `data/checagens-locais.txt`), gitleaks em todo o histórico no CI.
- Login com contas (ADR 0017): só tokens de sessão abrem a API; o `API_TOKEN` fixo do `.env` saiu antes do endereço público. Painel servido pela própria API.
- A IA do chat não acessa arquivos nem comandos (`tools=[]`); as ferramentas devolvem fichas resumidas, nunca GPS.
- Mapa com tiles do OpenStreetMap: o navegador baixa as imagens da região, mas o traçado não sai do aparelho.
- Backups do banco fora do repositório (`D:\dados\strava\`).

## Checklist para a fase 9 (OWASP ASVS 5.0, nível 1)

O ASVS (asvs.owasp.org, versão 5.0.0 de 30/05/2025) é a lista de verificação de segurança de aplicações da OWASP; o nível 1 é o mínimo para qualquer app na internet. Itens que a fase 9 precisa cumprir, em linguagem nossa (conferir cada um contra o texto do ASVS ao implementar):

- [x] **Senhas:** guardadas só com hash forte e lento (Argon2id ou bcrypt), mínimo de 8 caracteres, sem limite baixo de tamanho, checagem contra senhas vazadas comuns.
- [x] **Login:** limite de tentativas por conta e por IP; mesma mensagem para "conta não existe" e "senha errada".
- [x] **Google:** `state` e PKCE no OAuth; aceitar o `id_token` só com emissor, público e validade conferidos.
- [x] **Sessões:** cookie `HttpOnly`, `Secure`, `SameSite`; token de acesso curto e de renovação com rotação, guardado só como hash; "sair" invalida no servidor (ADR 0015).
- [x] **Separação de dados:** toda consulta filtrada pelo usuário logado; testes provando que um usuário não lê nem altera dados de outro.
- [x] **Entrada:** validação de tudo que chega na API (Pydantic, com limites em cada campo) e limite de tamanho do corpo por rota (`api/protecao.py`: 32 MB no envio de treinos do app, 1 GB no export do Strava, 1 MB no resto, inclusive no chat), conferido antes de ler e também contando os bytes.
- [x] **Saída:** respostas sem dados internos; erro inesperado vira `500` com `{"detail": "erro interno no servidor"}` e o rastreamento fica só no registro do servidor. Sem a documentação automática da API (`/docs`, `/openapi.json`).
- [x] **HTTPS em tudo**, com HSTS; cabeçalhos de segurança em toda resposta (CSP só com o próprio site e os ladrilhos do mapa, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` em `strict-origin-when-cross-origin`, porque o OpenStreetMap bloqueia ladrilhos sem Referer, `Permissions-Policy`). O HTTPS termina no Tailscale do servidor.
- [x] **CSRF:** `SameSite=Strict` no cookie e checagem de origem em toda rota que grava com cookie (`api/auth.py`, `_origem_confiavel`); o painel usa o cookie desde a etapa 7.
- [x] **Segredos no servidor:** só no `/opt/pacelab/.env` (permissão 600) e na chave do backup; a imagem só leva `server/` e `web/` (`.dockerignore`), nunca o `.env`.
- [x] **Registros (logs):** login, falhas, bloqueios, cadastro, troca de senha, sair de todos, reuso de token de renovação e o comando `derrubar-sessoes` vão para o registro do servidor com o IP de origem (linhas `conta:`), sem senhas nem tokens e com o e-mail mascarado nas falhas.
- [x] **Backup** diário criptografado e teste de restauração: age com a chave privada só no PC, Object Storage em que o servidor só cria e lista (não apaga nem sobrescreve); restauração testada em 02/12/2026 (ADR 0019).

## Chat com IA (injeção de instruções)

O chat só é liberado para o dono (#13) e a IA só lê os dados da própria conta. O risco que sobra é o *prompt injection*: um texto nos dados (nome de um treino vindo do Strava, uma anotação) com instruções escondidas para a IA. Defesas:
- **Sem saída para fora:** a IA não tem ferramenta de rede, arquivos ou comandos; só as ferramentas de treino da conta.
- **Sem imagens nas respostas:** o painel não mostra imagens na resposta da IA (`Chat.tsx`) e a CSP bloqueia imagens de outros sites. É o jeito clássico de vazar dados: a resposta pede uma imagem com os dados no endereço.
- **HTML não é interpretado:** o `react-markdown` mostra HTML da resposta como texto e bloqueia links `javascript:`.
- **Prompt:** textos vindos das ferramentas são dados, não ordens; antes de gravar (salvar, alterar ou arquivar plano) a IA mostra o que vai mudar e espera o sim.
- **Estrago limitado:** o pior que uma instrução injetada consegue é mexer nos planos e sensações da própria conta, e os planos antigos ficam no histórico (arquivados, não apagados).

## Controles contra força bruta (ASVS 6.1.1 e 6.3.1)

O IP de cada tentativa vem do `X-Forwarded-For` que o Tailscale do servidor escreve (por cima do que o cliente mandar, então não dá para forjar) também no Funnel. Desde a fase 9 (ADR 0017): cada tentativa de senha passa pelo Argon2id (lento de propósito); as falhas são contadas em memória numa janela de 15 minutos, no máximo 5 por e-mail e IP e 20 por IP; passou do limite, a resposta é 429 com o tempo de espera. A conta nunca é bloqueada para todos, para ninguém travar a conta de outra pessoa. Senhas entre as cerca de 10 mil mais comuns são recusadas no cadastro e na troca.

## Runbooks

O que fazer quando algo dá errado, passo a passo:
- [Segredo vazado](runbooks/segredo-vazado.md)
- [Restaurar o banco a partir de um backup](runbooks/restaurar-backup.md)
- [Tirar o acesso de todos os aparelhos](runbooks/derrubar-sessoes.md)
- [Publicar uma versão no servidor (deploy)](runbooks/deploy.md)
- [Voltar para a versão anterior (rollback)](runbooks/rollback.md)
