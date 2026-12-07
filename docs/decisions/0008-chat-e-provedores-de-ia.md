# 0008. Ferramentas compartilhadas e provedores de IA intercambiáveis

- Status: aceita
- Data: 2026-10-27 (detalhes de implementação em 2026-10-28)

## Contexto
O chat do painel e os clientes MCP (Claude Desktop/Code, agy) precisam das mesmas capacidades. O usuário assina Claude e Gemini Pro; a assinatura Gemini Pro não dá cota de API.

## Decisão
- Um registro único de ferramentas (`treino/ia/ferramentas.py`) serve o MCP, o Claude e o Gemini. As ferramentas devolvem fichas resumidas, nunca dados brutos.
- Provedores por configuração (`IA_PROVEDOR`):
  - Claude via Claude Agent SDK com o login do Claude Code do PC (consome a assinatura). Ao hospedar, trocar para chave de API.
  - Gemini via chave gratuita do Google AI Studio (os limites aparecem no painel do AI Studio; requisições do plano gratuito podem ser usadas pelo Google para melhorar produtos).
- O Claude do chat não tem acesso a arquivos nem comandos (`tools=[]`, `setting_sources=[]`).
- Planos nascem da conversa; o Python calcula, a IA interpreta.

## Consequências
- A documentação oficial do Agent SDK (conferida em 28/10/2026) só descreve chave de API e diz que, salvo aprovação, desenvolvedores não podem oferecer login do claude.ai ou limites de assinatura em produtos. O uso aqui é do próprio assinante no próprio PC, caso que a documentação não trata explicitamente. Nunca expor o chat com login de assinatura para outras pessoas.
- Cada conversa fica presa ao provedor em que começou.
- A assinatura Google AI Pro não dá cota de API (conferido em 28/10/2026); ela inclui US$ 10/mês em créditos do Google Cloud, mas a página oficial não confirma o uso deles na API do Gemini. Usamos a chave gratuita.
- Gemini com tempo limite e modelo de reserva para erros 503/504 do Google (28/10/2026).
- Nota de 07/12/2026 (fase 9, #13): no servidor o chat é só com o Gemini (`IA_PROVEDORES=gemini`), porque o Claude depende da assinatura no PC; conversas antigas com o Claude podem ser lidas lá, mas não continuadas. O chat abre só para o dono (primeira conta) e para quem estiver em `CHAT_EMAILS`, já que a cota da chave é do dono. O Claude volta pelo app de desktop na fase 10.
