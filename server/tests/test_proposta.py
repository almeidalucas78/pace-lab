"""Proposta de mudanças no plano feita pela IA no chat (fase 10, decisão 5): nada grava até o usuário salvar."""

import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from test_faixa import HOJE, SEGUNDA, banco, corrida  # noqa: F401 (banco é fixture)

from treino import services
from treino.api.app import app
from treino.conta import do_dono
from treino.db import session_scope
from treino.db.models import PlannedSession
from treino.ia.chat import conversar
from treino.ia.ferramentas import executar
from treino.ia.provedores import Resposta

from test_basico import criar_conta

H = {"Authorization": "Bearer pla_teste-do-dono"}


def _plano(s, conta, inicio: date, semanas: int = 2) -> dict[str, int]:
    """Plano ativo com rodagem na segunda, intervalado na quarta e longão no sábado de cada semana."""
    sessoes = []
    for w in range(semanas):
        seg = inicio + timedelta(weeks=w)
        sessoes += [
            {"day": seg, "sport": "run", "kind": "rodagem", "target_distance_km": 6},
            {"day": seg + timedelta(days=2), "sport": "run", "kind": "intervalado", "target_distance_km": 7},
            {"day": seg + timedelta(days=5), "sport": "run", "kind": "longao", "target_distance_km": 12},
        ]
    plano = services.create_plan(s, conta, "Teste", inicio, inicio + timedelta(weeks=semanas, days=-1), sessoes)
    return {f"{x['tipo']}{i // 3}": x["id"] for i, x in enumerate(plano["sessoes"])}


def _historico(s, conta, km: float = 20):
    for w in range(1, 5):
        s.add(corrida(conta.user_id, SEGUNDA - timedelta(weeks=w), km, w))
    s.flush()


def test_proposta_nao_grava_e_mostra_a_faixa_antes_e_depois(banco):  # noqa: F811
    with session_scope() as s:
        conta = criar_conta(s)
        _historico(s, conta)
        ids = _plano(s, conta, SEGUNDA)
        p = services.propose_changes(
            s,
            conta,
            None,
            [
                {"sessao_id": ids["longao0"], "mudancas": {"target_distance_km": 9}},
                {"sessao_id": ids["intervalado0"], "cancelar": True},
            ],
            [{"day": SEGUNDA + timedelta(days=6), "sport": "run", "kind": "regenerativo", "target_distance_km": 4}],
            "joelho dolorido",
            today=HOJE,
        )
        sessoes = {x.id: x for x in s.query(PlannedSession)}
        assert sessoes[ids["longao0"]].target_distance_km == 12  # nada mudou no banco
        assert sessoes[ids["intervalado0"]].status == "planejada"
        assert len(sessoes) == 6

    assert [i["acao"] for i in p["itens"]] == ["cancelar", "alterar", "adicionar"]
    assert p["itens"][1]["antes"]["distancia_km"] == 12 and p["itens"][1]["depois"]["distancia_km"] == 9
    (semana,) = p["semanas"]
    # antes: 6 (perdida, segunda passou) não conta; falta 7 + 12 = 19. Depois: 9 + 4 = 13. Média 20.
    assert semana["antes"]["previsto"] == 19 and semana["antes"]["proporcao"] == 0.95
    assert semana["depois"]["previsto"] == 13 and semana["depois"]["estado"] == "abaixo"
    assert semana["depois"]["faixa_km"] == [16.0, 26.0]
    assert p["estado"] == "pendente" and "aplicar" in p


def test_proposta_valida_como_as_ferramentas_que_gravam(banco):  # noqa: F811
    with session_scope() as s:
        conta = criar_conta(s)
        ids = _plano(s, conta, SEGUNDA)
        fora = SEGUNDA + timedelta(weeks=5)
        with pytest.raises(ValueError, match="fora do plano"):
            services.propose_changes(s, conta, None, [{"sessao_id": ids["longao0"], "mudancas": {"day": fora}}], [])
        with pytest.raises(ValueError, match="não é do plano ativo"):
            services.propose_changes(s, conta, None, [{"sessao_id": 999, "mudancas": {}}], [])
        with pytest.raises(ValueError, match="pelo menos uma"):
            services.propose_changes(s, conta, None, [], [])


def test_salvar_aplica_uma_vez_e_outra_conta_nao_decide(banco):  # noqa: F811
    with session_scope() as s:
        dono = criar_conta(s)
        outra = criar_conta(s, "outra@exemplo.com")
        ids = _plano(s, dono, SEGUNDA)
        p = services.propose_changes(
            s,
            dono,
            None,
            [
                {
                    "sessao_id": ids["longao1"],
                    "mudancas": {"target_distance_km": 10, "day": SEGUNDA + timedelta(days=13)},
                }
            ],
            [{"day": SEGUNDA + timedelta(days=10), "sport": "strength", "kind": "musculacao"}],
            "",
            today=HOJE,
        )
        c = services.create_conversation(s, dono, "gemini")
        m = services.add_chat_message(s, c, "assistant", "proposta", {"proposta": p})
        cid, mid = c.id, m.id

    with session_scope() as s, pytest.raises(LookupError):
        services.decide_proposal(s, outra, cid, mid, True)  # conversa de outra conta: não acha

    with session_scope() as s:
        r = services.decide_proposal(s, dono, cid, mid, True)
        assert r["estado"] == "salva" and "aplicar" not in r
    with session_scope() as s:
        longao = s.get(PlannedSession, ids["longao1"])
        assert longao.target_distance_km == 10 and longao.day == SEGUNDA + timedelta(days=13)
        assert s.query(PlannedSession).count() == 7
        with pytest.raises(ValueError, match="já foi salva"):
            services.decide_proposal(s, dono, cid, mid, True)
        assert services.conversation_detail(s, dono, cid)["mensagens"][0]["proposta"]["estado"] == "salva"


def test_descartar_nao_mexe_no_plano(banco):  # noqa: F811
    with session_scope() as s:
        dono = criar_conta(s)
        ids = _plano(s, dono, SEGUNDA)
        p = services.propose_changes(s, dono, None, [{"sessao_id": ids["longao1"], "cancelar": True}], [], today=HOJE)
        c = services.create_conversation(s, dono, "gemini")
        mid = services.add_chat_message(s, c, "assistant", "x", {"proposta": p}).id
        assert services.decide_proposal(s, dono, c.id, mid, False)["estado"] == "descartada"
        assert s.get(PlannedSession, ids["longao1"]).status == "planejada"


class ProvedorQuePropoe:
    """Como Claude e Gemini: roda a ferramenta numa thread (asyncio.to_thread) com a conta da conversa."""

    def __init__(self, conta, args):
        self.conta, self.args, self.mensagens = conta, args, []

    async def responder(self, mensagem, historico, sessao):
        self.mensagens.append(mensagem)
        res = await asyncio.to_thread(executar, "propor_mudancas", self.args, self.conta)
        assert "erro" not in res, res
        return Resposta(texto="Encurtei o longão.", ferramentas=["propor_mudancas"])


def test_chat_do_painel_guarda_a_proposta_e_a_rota_salva(db):
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    with session_scope() as s:
        dono = do_dono(s)
        ids = _plano(s, dono, hoje)
    args = {"resumo": "joelho", "alterar": [{"sessao_id": ids["longao0"], "distancia_km": 8}]}
    falso = {}

    def fabrica(nome, settings, conta):
        falso["p"] = ProvedorQuePropoe(conta, args)
        return falso["p"]

    r = asyncio.run(conversar("alivia o sábado?", provedor="gemini", fabrica=fabrica, painel=True))
    assert falso["p"].mensagens[0].startswith("[Pelo painel: para ajustar o plano ativo, use propor_mudancas")
    assert r["proposta"]["estado"] == "pendente" and r["proposta"]["itens"][0]["depois"]["distancia_km"] == 8
    with session_scope() as s:
        assert s.get(PlannedSession, ids["longao0"]).target_distance_km == 12  # ainda não salvou

    url = f"/api/chat/conversas/{r['conversa_id']}/mensagens/{r['mensagem_id']}/proposta"
    with TestClient(app) as c:
        conversa = c.get(f"/api/chat/conversas/{r['conversa_id']}", headers=H).json()
        assert conversa["mensagens"][1]["proposta"]["estado"] == "pendente"
        assert "aplicar" not in conversa["mensagens"][1]["proposta"]
        assert c.post(url, json={"salvar": True}, headers=H).json()["estado"] == "salva"
        assert c.post(url, json={"salvar": False}, headers=H).status_code == 409
        assert c.post(url.replace(str(r["mensagem_id"]), "9999"), json={"salvar": True}, headers=H).status_code == 404
        assert c.post(url, json={"salvar": True}).status_code == 401
    with session_scope() as s:
        assert s.get(PlannedSession, ids["longao0"]).target_distance_km == 8


def test_fora_do_painel_a_mensagem_nao_ganha_aviso_nem_cartao(db):
    class Simples:
        def __init__(self):
            self.mensagens = []

        async def responder(self, mensagem, historico, sessao):
            self.mensagens.append(mensagem)
            return Resposta(texto="ok")

    p = Simples()
    r = asyncio.run(conversar("oi", provedor="gemini", fabrica=lambda *_: p))
    assert p.mensagens == ["oi"] and r["proposta"] is None
