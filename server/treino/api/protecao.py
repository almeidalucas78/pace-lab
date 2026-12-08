"""Proteções de toda resposta e requisição, antes do endereço público (fase 9, issue #5; docs/seguranca.md).

São middlewares ASGI puros (sem BaseHTTPMiddleware) para não segurar o corpo da resposta na memória: o APK e o
export do Strava passam por aqui.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

Escopo = MutableMapping[str, Any]
Mensagem = MutableMapping[str, Any]
Receber = Callable[[], Awaitable[Mensagem]]
Enviar = Callable[[Mensagem], Awaitable[None]]
App = Callable[[Escopo, Receber, Enviar], Awaitable[None]]

# Painel React compilado: só scripts do próprio site (o build não tem script inline). Estilos inline ficam
# liberados porque o mapa (Leaflet) e os gráficos posicionam elementos pelo atributo style. Imagens: o próprio
# site e os ladrilhos do OpenStreetMap; nenhuma outra origem, o que também impede que uma resposta da IA com
# imagem externa vaze dados pelo endereço da imagem.
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: https://tile.openstreetmap.org",
        "connect-src 'self'",
        "font-src 'self'",
        "worker-src 'self'",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

CABECALHOS = [
    (b"content-security-policy", CSP.encode()),
    # HTTPS por um ano; o navegador recusa voltar para http mesmo se alguém tentar desviar.
    (b"strict-transport-security", b"max-age=31536000"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    # Para outros sites, só a origem (sem caminho nem parâmetros). Não pode ser mais restrito: a política dos
    # ladrilhos do OpenStreetMap exige o Referer e bloqueia (403) quem não envia.
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
    (b"cross-origin-opener-policy", b"same-origin"),
]


class CabecalhosSeguranca:
    """Acrescenta os cabeçalhos de segurança a toda resposta HTTP (painel e API)."""

    def __init__(self, app: App) -> None:
        self.app = app

    async def __call__(self, scope: Escopo, receive: Receber, send: Enviar) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def enviar(msg: Mensagem) -> None:
            if msg["type"] == "http.response.start":
                existentes = {k.lower() for k, _ in msg.get("headers", [])}
                msg["headers"] = list(msg.get("headers", [])) + [c for c in CABECALHOS if c[0] not in existentes]
            await send(msg)

        await self.app(scope, receive, enviar)


MB = 1024 * 1024
# Rotas que recebem arquivos ou lotes grandes; o resto (login, chat, ajustes) cabe com folga em 1 MB.
LIMITES = {
    "/api/importar/strava": 1024 * MB,  # a própria rota também confere (export de anos tem dezenas de MB)
    "/api/saude/treinos": 32 * MB,  # o app manda 3 treinos por vez; um treino longo tem poucos MB
}
LIMITE_PADRAO = 1 * MB


def limite_de(caminho: str) -> int:
    return LIMITES.get(caminho.rstrip("/"), LIMITE_PADRAO)


async def _recusar(send: Enviar, limite: int) -> None:
    corpo = json.dumps({"detail": f"envio grande demais (máximo {limite // MB} MB)"}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(corpo)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": corpo})


class LimiteCorpo:
    """Recusa com 413 o corpo acima do limite da rota: pelo Content-Length, antes de ler, e contando os bytes
    quando o envio vem em partes sem tamanho declarado. Sem isso, um envio gigante enche a memória do servidor."""

    def __init__(self, app: App) -> None:
        self.app = app

    async def __call__(self, scope: Escopo, receive: Receber, send: Enviar) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limite = limite_de(scope.get("path", ""))
        for nome, valor in scope.get("headers", []):
            if nome == b"content-length" and (not valor.isdigit() or int(valor) > limite):
                await _recusar(send, limite)
                return
        lidos = 0
        recusou = False  # já respondemos 413: o que a rota tentar mandar depois é descartado

        async def enviar(msg: Mensagem) -> None:
            if not recusou:
                await send(msg)

        async def receber() -> Mensagem:
            nonlocal lidos, recusou
            if recusou:
                return {"type": "http.disconnect"}
            msg = await receive()
            if msg["type"] == "http.request":
                lidos += len(msg.get("body", b""))
                if lidos > limite:
                    # Responde já e diz à rota que o cliente saiu: o FastAPI trata qualquer erro na leitura do
                    # corpo como 400, então uma exceção daqui não chegaria até este middleware.
                    await _recusar(send, limite)
                    recusou = True
                    return {"type": "http.disconnect"}
            return msg

        await self.app(scope, receber, enviar)
