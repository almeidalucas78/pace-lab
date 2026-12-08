"""Uma troca de mensagens no chat: carrega a conversa, chama o provedor e grava pergunta e resposta."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from .. import services
from ..config import Settings, get_settings
from ..conta import Conta, do_dono
from ..db import Conversation, session_scope
from .ferramentas import coletando_propostas
from .provedores import ErroIA, Provedor, ProvedorIndisponivel, criar_provedor


async def conversar(
    mensagem: str,
    conversa_id: int | None = None,
    provedor: str | None = None,
    settings: Settings | None = None,
    fabrica: Callable[[str, Settings, Conta], Provedor] | None = None,
    contexto: str | None = None,
    conta: Conta | None = None,
    painel: bool = False,
) -> dict:
    """Uma troca de mensagens na conversa da `conta` (sem ela, a do dono, como no `treino chat`).
    `contexto` (ex.: "o usuário está vendo o treino #356") vai para a IA, mas não fica gravado na conversa.
    `painel`: a mensagem veio do painel, onde ajustes no plano viram um cartão com "Salvar no plano"."""
    settings = settings or get_settings()
    fabrica = fabrica or criar_provedor
    mensagem = mensagem.strip()
    if not mensagem:
        raise ErroIA("mensagem vazia")
    with session_scope() as s:
        conta = conta or do_dono(s, settings)
        if conversa_id is not None:
            c = services.get_conversation(s, conta, conversa_id)
            if c is None:
                raise ErroIA(f"conversa {conversa_id} não existe")
            if provedor and provedor != c.provider:
                raise ErroIA(f"a conversa {conversa_id} é com {c.provider}; para usar {provedor}, comece outra")
            if c.provider not in settings.provedores_ia:
                raise ProvedorIndisponivel(
                    f"esta conversa é com {c.provider}, que não está disponível aqui; comece uma nova "
                    f"(com {settings.provedor_padrao})"
                )
            nome, sessao = c.provider, c.provider_session_id
            historico = services.chat_history(s, c.id)
        else:
            nome, sessao, historico = provedor or settings.provedor_padrao, None, []
            if nome not in settings.provedores_ia:
                raise ProvedorIndisponivel(
                    f"{nome} não está disponível aqui; use {' ou '.join(settings.provedores_ia)}"
                )
            conversa_id = services.create_conversation(s, conta, nome, title=mensagem[:80]).id

    inicio = datetime.now(UTC)
    avisos = []
    if painel:
        avisos.append("[Pelo painel: para ajustar o plano ativo, use propor_mudancas; o usuário salva pelo cartão]")
    if contexto and contexto.strip():
        avisos.append(f"[Contexto do painel: {contexto.strip()}]")
    para_ia = "\n".join(avisos) + f"\n\n{mensagem}" if avisos else mensagem
    with coletando_propostas() as propostas:
        resposta = await fabrica(nome, settings, conta).responder(para_ia, historico, sessao)
    # só a última proposta da resposta vira cartão: as anteriores foram rascunhos que a IA refez
    proposta = propostas[-1] if propostas else None

    with session_scope() as s:
        c = s.get(Conversation, conversa_id)
        services.add_chat_message(s, c, "user", mensagem)
        meta = {"ferramentas": resposta.ferramentas, **resposta.meta}
        if proposta:
            meta["proposta"] = proposta
        msg = services.add_chat_message(s, c, "assistant", resposta.texto, meta)
        mensagem_id = msg.id
        if resposta.sessao:
            c.provider_session_id = resposta.sessao
        services.link_plans_to_conversation(s, conta, conversa_id, inicio)
    return {
        "conversa_id": conversa_id,
        "provedor": nome,
        "resposta": resposta.texto,
        "ferramentas": resposta.ferramentas,
        "mensagem_id": mensagem_id,
        "proposta": services.proposal_public(proposta) if proposta else None,
    }
