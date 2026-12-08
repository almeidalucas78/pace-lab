# Servidor na Oracle

Como o servidor do Pace Lab é criado e mantido (fase 9, etapa 1; decisões nos ADRs 0014 e 0015). Tudo pelo terminal com a OCI CLI, exceto o login.

## O que é
- Máquina `pacelab` na Oracle Always Free, região São Paulo (`sa-saopaulo-1`): `VM.Standard.A1.Flex` (ARM) com 2 OCPUs e 12 GB de memória (ou 1 OCPU e 6 GB, se só esse tamanho estiver disponível) e disco de 50 GB (dos 200 GB grátis; dá para aumentar depois, nunca diminuir). Enquanto não há A1 livre, começa numa `VM.Standard.E2.1.Micro` (AMD, 1/8 de OCPU e 1 GB de memória, também Always Free), com 2 GB de memória de troca no disco. A conta passou para Pay As You Go em 28/11/2026 (decisão do usuário, para ter mais chance de achar máquina livre); os recursos Always Free continuam grátis e só o que passar do limite é cobrado. Proteções: um orçamento de US$ 1 por mês com alertas por e-mail de gasto real e previsto (Billing > Budgets) e o script só pede tamanhos dentro do grátis. Uma vez por mês, conferir em Billing > Cost Analysis que o gasto é zero.
- Ubuntu 26.04 LTS. O primeiro boot (`infra/oracle/cloud-init.yaml`) liga as atualizações de segurança automáticas (com reinício às 4h quando preciso), instala o Docker e o Tailscale, e proíbe login por senha e como root.
- Rede `pacelab-vcn` com uma sub-rede pública e o firewall `pacelab-firewall`: nenhuma porta aberta para a internet, a não ser o SSH a partir do IP de casa durante a instalação (depois fechado).
- Acesso administrativo só pelo Tailscale (SSH fechado para a internet). O Pace Lab (painel e API) fica público pelo Tailscale Funnel desde 07/12/2026.

## Pré-requisitos (no PC)
1. **OCI CLI** num ambiente separado do projeto:
   ```powershell
   py -3.13 -m venv $HOME\.oci-cli
   & "$HOME\.oci-cli\Scripts\python.exe" -m pip install oci-cli
   ```
2. **Login da CLI** (abre o navegador; vale 1 hora, renovável até 24 h com `oci session refresh --profile pacelab`):
   ```powershell
   & "$HOME\.oci-cli\Scripts\oci.exe" session authenticate --region sa-saopaulo-1 --tenancy-name <conta> --profile-name pacelab
   ```
3. **Chave SSH** (a privada nunca sai do PC; guarde uma cópia e a passphrase no gerenciador de senhas):
   ```powershell
   ssh-keygen -t ed25519 -f $HOME\.ssh\pacelab-oracle -C "pacelab-oracle"
   ```

## Criar
No Git Bash, na raiz do repositório:
```bash
infra/oracle/criar-servidor.sh "$(curl -s https://api.ipify.org)"
```
O script cria a rede, o firewall, a sub-rede e a máquina, e imprime o comando de SSH. Pode rodar de novo: reaproveita o que já existe.

Quando a Oracle está sem máquina livre ("Out of host capacity", comum em São Paulo), deixe tentando enquanto o PC estiver ligado, alternando A1 (2 OCPUs/12 GB e 1 OCPU/6 GB) e a máquina pequena E2.1.Micro, uma tentativa a cada 15 minutos (a sessão da CLI renova sozinha até 24 h depois do login):
```bash
TIPO=ambos TENTATIVAS=60 INTERVALO=900 infra/oracle/criar-servidor.sh "$(curl -s https://api.ipify.org)"
```
Só a A1 é o padrão (`TIPO=a1`); só a pequena, `TIPO=micro`.
Ele recusa rodar se já houver uma máquina `pacelab` ligada. O IP impresso não vai para o repositório: ponha em `data/checagens-locais.txt`.

## Primeiro acesso e Tailscale
1. Espere uns minutos (o cloud-init termina depois de a máquina ligar) e entre:
   ```bash
   ssh -i ~/.ssh/pacelab-oracle ubuntu@<ip-público>
   cloud-init status --wait   # deve terminar em "status: done"
   ```
2. Ligue o Tailscale na mesma tailnet do PC e do celular (mostra um link para aprovar no navegador):
   ```bash
   sudo tailscale up
   ```
   Se o nome `pacelab` já existir na tailnet (o PC usa esse nome para o painel), o servidor aparece como `pacelab-1`.
3. Do PC, confira que entra pelo Tailscale: `ssh -i ~/.ssh/pacelab-oracle ubuntu@<nome-ou-ip-100.x-no-tailscale>`.

## Fechar o SSH para a internet
Com o acesso pelo Tailscale funcionando, o firewall fica sem nenhuma entrada (só a mensagem de ICMP que a rede precisa):
```bash
OCI=~/.oci-cli/Scripts/oci.exe; A="--profile pacelab --auth security_token"
T=$(grep -A10 '^\[pacelab\]' ~/.oci/config | grep -m1 '^tenancy=' | cut -d= -f2)
SL=$($OCI network security-list list $A -c "$T" --display-name pacelab-firewall --query 'data[0].id' --raw-output)
$OCI network security-list update $A --security-list-id "$SL" --force \
  --ingress-security-rules '[{"source":"0.0.0.0/0","protocol":"1","isStateless":false,"icmpOptions":{"type":3,"code":4}}]'
```
Para abrir de novo numa emergência (Tailscale fora do ar), rode o mesmo comando com a regra de SSH do seu IP, como no `criar-servidor.sh`.

## Subir o Pace Lab
Feito em 29/11/2026 com a imagem `v0.9.0-alfa.1` (o deploy automático da etapa 10 repete estes passos).
1. Pasta `/opt/pacelab` (dono `ubuntu`) com `compose.yaml` e `conferir.py` de `infra/servidor/`.
2. `.env` com permissão 600, gerado no próprio servidor, sem passar segredos pelo PC: `POSTGRES_PASSWORD` com `openssl rand -hex`, `CADASTRO_EMAILS`, `TIMEZONE`, `NOTIFICACOES=false`, `IA_PROVEDOR=gemini`, `IA_PROVEDORES=gemini`, `GEMINI_API_KEY` (a mesma do PC, copiada direto de um `.env` para o outro, sem aparecer no terminal), `URL_PUBLICA` e `PAINEL_URL_CELULAR` com o endereço `https://<nome>.<tailnet>.ts.net` do servidor.
3. Subir e conferir:
   ```bash
   cd /opt/pacelab && docker compose pull && docker compose up -d
   python3 conferir.py http://127.0.0.1:8000
   ```
4. Publicar na tailnet (HTTPS com certificado do Tailscale): `sudo tailscale serve --bg 8000`. Do PC: `python infra/servidor/conferir.py https://<nome>.<tailnet>.ts.net`.

O pacote da imagem no GHCR é público (o `docker compose pull` funciona sem login).

## Endereço público (Tailscale Funnel, ADR 0015)
Ligado em 07/12/2026, depois do reforço de segurança (#64; checklist em [seguranca.md](seguranca.md)). O mesmo endereço `https://<nome>.<tailnet>.ts.net` passa a abrir na internet, sem Tailscale no aparelho; o tráfego chega pelos servidores do Tailscale, o HTTPS termina no próprio servidor e o IP dele fica escondido. Só a porta 443 (painel e API) é publicada; o SSH continua só na tailnet.

- Permissão na política do Tailscale (Access controls), só para o servidor:
  ```json
  "nodeAttrs": [{ "target": ["tag:servidor"], "attr": ["funnel"] }]
  ```
- Ligar (substitui o `tailscale serve` da mesma porta): `sudo tailscale funnel --bg --https=443 http://127.0.0.1:8000`
- Ver: `sudo tailscale funnel status` (mostra "Funnel on").
- **Desligar** (volta a ser só da tailnet): `sudo tailscale funnel --https=443 off` e depois `sudo tailscale serve --bg 8000`.
- O IP de quem acessa chega no `X-Forwarded-For`, escrito pelo Tailscale (o limite de tentativas de login usa esse IP).
- Login com Google: `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` no `.env` (cliente OAuth "Web application" no Google Cloud, público External em Testing, só os escopos `openid email profile`), com o endereço de retorno `https://<nome>.<tailnet>.ts.net/api/auth/google/retorno` cadastrado igual, letra por letra.

## Trazer os dados do PC (fase 9, etapa 5)
O comando `treino copiar-banco <cópia-do-treino.db>` copia o banco do PC para o banco configurado, com os mesmos ids e numa transação só. Antes de gravar, compara cada tabela linha a linha (impressão digital SHA-256) e os totais (treinos e km por ano e esporte, carga, contas); se algo não bater, nada é gravado. Recusa destino com dados ou em outra versão do banco. Sessões de login do PC não vêm: entra-se de novo no servidor, com o mesmo e-mail e a mesma senha.
1. No PC: cópia consistente do banco (API de backup do SQLite) para `D:\dados\strava\treino-<data>-antes-do-servidor.db` e uma cópia de trabalho.
2. Ensaio no PC, para um SQLite vazio: `DATABASE_URL=sqlite:///.../ensaio.db treino copiar-banco <cópia>`.
3. No servidor: `scp` da cópia para `/opt/pacelab/`, depois
   ```bash
   cd /opt/pacelab
   chmod 644 origem.db   # o contêiner roda sem root e precisa ler o arquivo
   docker compose cp origem.db api:/app/data/origem.db
   docker compose exec api treino copiar-banco /app/data/origem.db
   docker compose exec -u 0 api sh -c "rm -f /app/data/origem.db*" && rm origem.db
   ```
4. Conferir que o relatório do servidor é igual ao do ensaio.

Feito em 29/11/2026 com a `v0.9.0-alfa.2`: relatório do servidor igual ao do ensaio (13 tabelas conferidas linha a linha). O banco do PC continua intacto, com backup em `D:\dados\strava\`.

## Backup (fase 9, etapa 6)
`pg_dump` diário às 03:15, criptografado com age e guardado no Object Storage da Oracle; 7 diários e 4 semanais. Por que assim e o que fica de fora: ADR 0019. Restaurar: `docs/runbooks/restaurar-backup.md`.
1. **Chave do age, no PC:** `age-keygen -o ~/.pacelab/backup-age.key` (permissão só do seu usuário) e `age-keygen -y` para a pública. Guarde o conteúdo da chave privada no gerenciador de senhas: sem ela nenhum backup abre.
2. **Na Oracle, do PC** (depois do login da CLI): `infra/oracle/criar-backup.sh`. Cria o bucket privado, as regras de ciclo de vida, o grupo dinâmico com só a máquina e a política que deixa a máquina só criar e listar objetos nesse bucket. Pode rodar de novo; no fim imprime o NAMESPACE.
3. **No servidor:** `sudo apt install age python3-venv` e a OCI CLI numa venv (`sudo python3 -m venv /opt/oci-cli && sudo /opt/oci-cli/bin/pip install oci-cli==<versão>` e `sudo ln -s /opt/oci-cli/bin/oci /usr/local/bin/oci`). Depois:
   - `/opt/pacelab/backup.pub` (644) com a chave pública;
   - `/opt/pacelab/backup.env` (600) com `NAMESPACE=` e `BUCKET=pacelab-backups`;
   - `/opt/pacelab/backup.sh` (700) de `infra/servidor/`;
   - `pacelab-backup.service` e `pacelab-backup.timer` em `/etc/systemd/system/`, e `sudo systemctl daemon-reload && sudo systemctl enable --now pacelab-backup.timer`.
4. **Conferir:** `sudo systemctl start pacelab-backup.service && journalctl -u pacelab-backup -n 5` (deve dizer "enviado: diario/..."), e fazer o ensaio de restauração do runbook.

Ver se está rodando: `systemctl list-timers pacelab-backup.timer` e `sudo cat /opt/pacelab/backups/ultimo-ok` (hora UTC do último backup que deu certo).

Feito em 02/12/2026: OCI CLI 3.96.3, age 1.2.1 no servidor e 1.3.2 no PC. Primeiro backup com 10 MB; restauração num banco temporário com contagens e carga iguais às do banco em uso. Conferido também que a máquina não consegue apagar nem sobrescrever um backup (a Oracle responde "BucketNotFound").

## Deploy automático (fase 9, etapa 10)
Criar uma tag `vX.Y.Z` monta a imagem, publica e faz o deploy pelo `infra/servidor/deploy.sh` (ADR 0020; uso no dia a dia em `docs/runbooks/deploy.md`, volta em `docs/runbooks/rollback.md`). Montagem, uma vez:
1. **Tailscale, regras da tailnet** (painel, Access controls): etiquetas e regras explícitas no lugar do "tudo liberado":
   ```json
   "tagOwners": {
     "tag:servidor": ["autogroup:admin"],
     "tag:ci":       ["autogroup:admin"],
   },
   "grants": [
     // seus aparelhos continuam se vendo, inclusive o servidor
     {"src": ["autogroup:member"], "dst": ["*"], "ip": ["*"]},
     // a máquina do GitHub só alcança o SSH do servidor
     {"src": ["tag:ci"], "dst": ["tag:servidor"], "ip": ["tcp:22"]},
   ],
   ```
2. **Tailscale, servidor:** em Machines, no menu da máquina, **Edit ACL tags** com `tag:servidor` e **Disable key expiry** (máquina com etiqueta não pertence mais a um usuário; sem isso ela sai da tailnet quando a chave vence).
3. **Tailscale, login do GitHub:** Settings, Trust credentials, **Credential**, OpenID Connect; Issuer GitHub (`https://token.actions.githubusercontent.com`); Subject `repo:almeidalucas78@45109700/pace-lab@1437798149:environment:producao` (formato imutável do GitHub, com os ids do dono e do repositório: `gh api repos/almeidalucas78/pace-lab/actions/oidc/customization/sub`); escopo **Auth Keys: Write** com a etiqueta `tag:ci`. Guardar o **Client ID** e a **Audience** nos segredos `TS_OAUTH_CLIENT_ID` e `TS_AUDIENCE` do ambiente `producao` (`gh secret set NOME --env producao`).
4. **GitHub:** ambiente `producao` com regra de implantação só para tags `v*.*.*`, e os segredos `DEPLOY_HOST` (endereço do servidor na tailnet), `DEPLOY_KNOWN_HOSTS` (linha do `~/.ssh/known_hosts` do servidor) e `DEPLOY_SSH_KEY` (chave privada do CI).
5. **Servidor:**
   - `deploy.sh` (root, 755) e `conferir.py` em `/opt/pacelab`; `VERSAO=<versão no ar>` no `.env`.
   - Chave do CI gerada no PC (`ssh-keygen -t ed25519 -N "" -f ~/.pacelab/deploy-ci`) e posta no `~/.ssh/authorized_keys` do `ubuntu` presa ao script:
     ```
     restrict,from="100.64.0.0/10,fd7a:115c:a1e0::/48",command="/opt/pacelab/deploy.sh" ssh-ed25519 AAAA... pacelab-deploy-ci
     ```
   - Conferir do PC: `ssh -i ~/.pacelab/deploy-ci ubuntu@<servidor> <versão no ar>` responde "já está no ar"; qualquer outro comando, "versão inválida".

## Publicar o app Android
O APK é compilado no PC (o SDK da Samsung fica só lá) e publicado no servidor; o app oferece a atualização ao abrir.
1. No PC: `cd web; npm run build; npx cap sync android`; em `android/`, `./gradlew.bat assembleDebug` (com `ANDROID_HOME` apontando para o Android SDK). Depois do `cap sync`, desfaça só a troca de fim de linha em `android/app/capacitor.build.gradle` e `android/capacitor.settings.gradle` (`git checkout` dos dois).
2. Mandar para o servidor o APK e o `output-metadata.json` (pasta `android/app/build/outputs/apk/debug/`): `scp` para `/opt/pacelab/build/` e `chmod 644` nos dois.
3. No servidor:
   ```sh
   cd /opt/pacelab
   docker compose cp build api:/app/data/build
   docker compose exec -T api treino publicar-app /app/data/build
   docker compose exec -T -u 0 api rm -rf /app/data/build; rm -rf build
   ```
   O comando recusa versão menor que a publicada e APK de outro app. O APK publicado fica no volume `dados` (`/app/data/app`), entre deploys.

## Manutenção
- Atualizações de segurança: automáticas, todo dia; reinício às 4h quando o pacote pedir.
- Ver o que foi atualizado: `less /var/log/unattended-upgrades/unattended-upgrades.log`.
- Atualizações maiores (versão do Docker, do Ubuntu): à mão, com backup antes.

## Riscos conhecidos
- **A Oracle pode recolher a máquina parada:** CPU, rede e memória abaixo de 20% por 7 dias. Decisão de 16/11/2026: ficar no Always Free e aceitar o risco; a defesa é o backup diário fora da máquina (seção Backup) e a máquina recriável por este guia. Se a Oracle avisar, reavaliar (a conta já é Pay As You Go desde 28/11/2026).
- **Falta de máquina A1 na região** ("Out of host capacity"): São Paulo tem um só domínio de disponibilidade. Em 16/11/2026, 9 tentativas em 1h30 falharam; em 18/11, 11 tentativas (alternando os tamanhos) falharam e a Oracle passou a responder "TooManyRequests" (429), que o script agora trata esperando o dobro. Tentar com o rodízio acima; sem login por chave de API (decisão do usuário), cada dia de tentativas começa com o login da CLI. Em 29/11/2026, já com a conta Pay As You Go, a A1 de 2 OCPUs e 12 GB saiu na primeira tentativa.

## Nunca vai para o repositório
IP público da máquina, OCIDs, nome da conta da Oracle, nome da máquina no Tailscale e o arquivo `~/.oci/config`. O `data/checagens-locais.txt` bloqueia os que forem anotados lá.
