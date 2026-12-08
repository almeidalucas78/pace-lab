# 0022. Intervalado avaliado tiro a tiro

- Status: aceita
- Data: 2026-12-08

## Contexto
A aderência ao plano (ADR 0010) comparava o ritmo médio e a distância total do treino com as metas da sessão. Num intervalado, a média mistura aquecimento, recuperações e desaquecimento: no primeiro treino de ritmo do plano (3 x 1,6 km a 4:40-4:50/km), os três tiros saíram a 4:40-4:43/km, mas a média deu 5:22/km e a sessão apareceu "fora do alvo" (issue #96).

O usuário corre no modo intervalado do Samsung Health, que separa aquecimento, exercício e recuperação. O Samsung Health Data SDK (1.1.0, o que o app usa e o mais novo publicado) não entrega essas etapas para outros apps: `ExerciseSession` traz totais, `log` (FC e velocidade ao longo do tempo) e `route`; intervalos só existem para natação (`SwimmingLog`). Conferido na classe do próprio SDK e na documentação da Samsung em 08/12/2026.

## Decisão
- **Etapas na sessão planejada:** coluna opcional `planned_sessions.steps` (JSON), uma lista de etapas `aquecimento`, `tiros` e `desaquecimento`. Os tiros têm repetições, distância ou duração de cada tiro, faixa de ritmo (s/km) e recuperação. Um bloco contínuo de ritmo é `tiros` com uma repetição. A IA preenche as etapas em intervalado e ritmo (`salvar_plano`, `alterar_sessao`, `adicionar_sessao`, `propor_mudancas`). Escolha do usuário entre etapas estruturadas, ler o texto da descrição e só detectar.
- **Tiros achados no registro (`core/intervalos.py`):** velocidade pela distância acumulada numa janela de 20 s, trechos acima da régua, juntando falhas de até 12 s e descartando trechos com menos de 30 s ou 100 m. Uma queda curta no meio do tiro (até 50 s depois da suavização, o que cobre uma parada de uns 30 s; uma recuperação de 1 min aparece como 72 s) junta os dois pedaços quando o conjunto segue acima da régua e não passa do tiro pedido ou, sem etapas, do maior trecho achado, com a tolerância de tamanho (correção de 08/12/2026: o terceiro tiro do primeiro treino de ritmo saiu partido em 0,41 km e 1,10 km). A régua é a meta de ritmo: até 12% mais lento que o ritmo mais lento aceito. Se o treino tem contraste claro entre grupo lento e rápido (15% ou mais), a régua nunca fica abaixo do meio entre os dois, para o aquecimento não virar tiro. Com etapas, fica um bloco por tiro pedido, os mais parecidos em tamanho.
- **Veredito:** um tiro está no alvo com ritmo na faixa (com 5 s/km de folga) e tamanho a até 25% do pedido. A sessão está no alvo com todos os tiros pedidos feitos e todos no alvo. Distância total, duração, ritmo médio e zona de FC do treino inteiro continuam na resposta, marcados como `informativo`, e não decidem.
- **Sessões sem etapas** (planos já salvos): intervalado e ritmo com meta de ritmo usam essa meta como molde e aceitam quantos blocos houver. Sem nenhum bloco, vale a comparação antiga, pela média.
- Sem meta de ritmo nem etapas, só se aceita um contraste forte (grupo rápido 1,4 vez mais veloz e menos da metade do treino), porque corridas contínuas com variação de ritmo enganam a detecção.

## Consequências
- Uma migração (0007) que só acrescenta a coluna; nenhuma linha muda.
- A aderência passa a ler amostras, mas só dos treinos que podem cumprir sessões com tiros (mesmo esporte, até um dia de distância).
- Os limites foram conferidos em 11 treinos de tiro reais e em corridas contínuas do banco do PC: corrida contínua no ritmo do tiro não passa por intervalado (o bloco sai "longo").
- A borda de cada tiro depende da suavização: a distância detectada costuma sair até cerca de 10% menor que a real em tiros curtos (400 m). A tolerância de tamanho cobre isso; se incomodar, dá para estender a borda do bloco.
- Se um dia o SDK da Samsung expuser as etapas do modo intervalado, elas podem substituir a detecção, mantendo o mesmo veredito.
