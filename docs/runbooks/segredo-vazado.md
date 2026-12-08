# Runbook: segredo vazado

Quando um token ou chave (chave do Gemini, token do GitHub, senha do banco, token de sessão) apareceu onde não devia: commit, issue, print, log.

1. **Trocar o segredo primeiro**, antes de limpar qualquer coisa. Apagar o commit não adianta: quem copiou já tem.
   - Token de sessão (o `pla_...` ou `plr_...` de um aparelho, ou o cookie do painel): derrubar as sessões da conta ([derrubar-sessoes.md](derrubar-sessoes.md)).
   - Chave do Gemini: apagar a chave no Google AI Studio e criar outra; atualizar `GEMINI_API_KEY` no `.env`.
   - Token do GitHub: revogar em github.com/settings/tokens, ou `gh auth logout` seguido de `gh auth login`.
2. **Ver se foi usado:** uso e cota no Google AI Studio; registros do serviço.
3. **Limpar onde apareceu:** editar ou apagar a issue ou o comentário. Se entrou num commit da `main`, reescrever o histórico só se o segredo não puder ser trocado (com backup `git bundle` antes; foi o que se fez na fase 8, etapa 1). O GitHub pode manter cópias em cache dos commits antigos; para apagá-las, pedir ao suporte do GitHub.
4. **Evitar de novo:** se o `scripts/checagens.py` ou o gitleaks não pegaram, acrescentar o padrão (em `data/checagens-locais.txt` se for privado).
5. Anotar o que aconteceu e o que mudou no CHANGELOG, numa seção "Segurança".
