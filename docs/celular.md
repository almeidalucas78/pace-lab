# Pace Lab no celular

Desde a fase 9 o Pace Lab mora no servidor (guia em [servidor.md](servidor.md)) e abre de qualquer lugar pelo endereço público `https://<servidor>.<rede>.ts.net`: o PC não precisa estar ligado e o Tailscale no celular é opcional. O login é o da sua conta (senha ou Google).

Há dois jeitos de usar no celular:
- **Navegador (PWA):** só ver e conversar. Instala como app pelo Chrome.
- **App Android (Pace Lab):** o mesmo painel e, além disso, lê os treinos do Samsung Health (com GPS) e envia ao servidor.

## Navegador

1. No PC, abra o painel e vá em **Conectar celular**, depois **Mostrar QR code** (ou digite o endereço no celular).
2. Entre com a sua conta.
3. No Chrome do celular: menu ⋮, **Instalar app** (ou **Adicionar à tela inicial**).

## App Android (fase 7, ADR 0013)

**Instalar (primeira vez, pelo cabo USB):**
1. No celular: ative as opções do desenvolvedor e a **Depuração USB** (não confundir com Ancoragem USB).
2. No Samsung Health: Configurações, Sobre o Samsung Health, toque várias vezes na versão para ligar o **modo desenvolvedor** do Health Data SDK e libere o acesso aos dados.
3. No PC, na pasta `web`: `npm run build`, `npx cap sync android`; em `android/`, `./gradlew.bat assembleDebug` e `adb install -r app/build/outputs/apk/debug/app-debug.apk` (precisa do JDK 21 e do Android SDK; o `.aar` do Samsung Health Data SDK fica em `android/app/libs`, fora do git).
4. Abra o Pace Lab, digite o endereço do servidor e toque em **Entrar**. O login abre no navegador do celular, com senha ou Google; depois de entrar, toque em **Conectar o app** e o Chrome devolve você ao app já dentro da conta.

**Login no app (ADR 0015):** a tela de entrar é a do servidor, para existir uma só. O navegador devolve ao app um código de uso único por `pacelab://entrou`, que só vale junto com um segredo que nunca saiu do app (PKCE) e vence em 10 minutos. Os tokens ficam no cofre do Android, cifrados com uma chave do Android Keystore. Se o cofre não puder ser lido (backup restaurado em outro celular, por exemplo), o app pede para entrar de novo. **Sair** encerra a sessão no servidor e apaga tudo do aparelho.

**Treinos:** o app sincroniza ao abrir, ao voltar para ele e no botão **Sincronizar**. Sem internet, tenta de novo depois, sem perder treinos. Esteira e musculação entram sem mapa, com distância calculada pela velocidade.

**Atualizar sem cabo:** compile no PC e publique o APK no servidor (passo a passo em [servidor.md](servidor.md#publicar-o-app-android)). Ao abrir o Pace Lab (ou voltar para ele) aparece "Versão nova do app" com o botão **Atualizar**: o app baixa o APK do servidor e o Android pede para confirmar. Na primeira vez o Android pede também a permissão "instalar apps desconhecidos". O Play Protect pode avisar que o app não é verificado; é o seu app, compilado no seu PC (pendência no ROADMAP).

O painel vai embutido no APK: mudanças nas telas chegam ao app só com um APK novo. No navegador, chegam no deploy (o aviso "Há uma versão nova" aparece ao abrir).

## Como funciona no dia a dia

- **Com internet:** o app mostra na hora os dados guardados e busca os novos em seguida. Busca de novo ao voltar para o app e no botão **Atualizar**.
- **Sem internet (ou servidor parado):** o app abre e mostra os dados já vistos neste aparelho, com o aviso "Sem conexão com o Pace Lab" e a hora dos dados. Chat e alterações precisam de conexão.
- **Dados no celular:** ficam guardados por até 30 dias. **Sair** apaga tudo do aparelho.

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "Sem conexão com o Pace Lab" | Confira a internet do celular. Se continuar, o servidor pode estar parado ([servidor.md](servidor.md)). |
| Não aparece "Instalar app" | Só aparece em HTTPS (endereço `https://...ts.net`). Use o Chrome. |
| Pede para entrar de novo | A sessão venceu (30 dias sem abrir) ou alguém usou **Sair de todos os aparelhos**: entre com a conta. |
| Abriu o painel antigo ou um erro 502 | Endereço errado: o do servidor tem o nome da máquina do servidor, não o do PC. |

## Tailscale (opcional)

O Tailscale continua útil para administrar o servidor (SSH) e para o painel de desenvolvimento no PC. Para usar o Pace Lab no celular ele não é mais necessário. Instalação: https://tailscale.com/download (no Android, pela Play Store), entrando com a mesma conta nos aparelhos.
