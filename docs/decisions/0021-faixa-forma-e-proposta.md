# 0021. Faixa da semana, estados da forma e proposta de plano que não grava

- Status: aceita
- Data: 2026-12-08

## Contexto
O redesenho da fase 10 (`docs/fases/fase-10.md`) quer que cada tela diga de relance se o dia e a semana estão bons, e que as mudanças de plano sugeridas no chat apareçam como um cartão. Isso pede três regras que o painel e a IA precisam usar iguais: quando uma semana está "na faixa", como chamar a forma do dia (fitness menos fadiga) e como a IA sugere mudanças sem gravar sozinha.

Sobre a forma, não há documentação oficial do intervals.icu; fontes de terceiros descrevem: acima de +20 transição, +5 a +20 descansado, -10 a +5 zona cinza, -30 a -10 ótimo (treino produtivo), abaixo de -30 risco alto. O design usava outra divisão, que pintava de aviso a faixa boa de treino. Decisões do usuário em 08/12/2026, com as recomendações.

## Decisão
- **Faixa da semana:** proporção = km de corrida da semana ÷ média das 4 semanas anteriores. De 0,80 a 1,30 "Na faixa"; até 1,50 "No limite"; acima "Fora da faixa"; abaixo de 0,80 "Abaixo". Sem 4 semanas de histórico, "Aprendendo seu ritmo". A semana em curso soma o que falta do plano ("em andamento"). O mesmo para a carga (TRIMP dos últimos 7 dias contra a média semanal das 4 semanas anteriores). Só corrida.
- **Estados da forma:** abaixo de -30 Sobrecarga; -30 a -10 Treinando forte; -10 a +5 Equilibrado; +5 a +20 Descansado; acima de +20 Destreinando.
- Limites, rótulos e tons ficam num lugar só, `server/treino/core/faixa.py`; a API (`/api/indicadores`, semanas do plano) e a ferramenta `faixa_da_semana` usam os mesmos.
- **Proposta no chat:** pelo painel, a IA ajusta o plano ativo com `propor_mudancas`, que valida com as regras de `update_session` e `add_session` numa cópia das sessões e não grava. A proposta (mudanças, faixa de cada semana antes e depois, estado `pendente`) fica no `meta` da mensagem. **Salvar no plano** aplica tudo numa transação, uma vez só e só pela dona da conversa; **Agora não** marca como descartada. No `treino chat` e no MCP, a confirmação por texto continua.

## Consequências
- Nenhuma tabela nova: a proposta mora no JSON `meta` que já existia.
- Mudar um limite é mexer em `core/faixa.py` e nos testes de limite (`test_faixa.py`); painel e IA acompanham sozinhos.
- A faixa compara só com o próprio histórico: não diz se o volume é adequado para uma prova, só se a semana subiu ou caiu demais.
- Uma proposta antiga pode ficar pendente depois que o plano mudou; ao salvar, as regras de validação rodam de novo e recusam o que não cabe mais.
- Rever quando entrar musculação (fase 12): a faixa hoje ignora outros esportes.
