"""Intervalado avaliado tiro a tiro (issue #96, ADR 0022). Séries sintéticas de distância a cada segundo."""

import math
from datetime import UTC, datetime, timedelta

import pytest
from test_faixa import HOJE, banco  # noqa: F401 (banco é fixture)

from treino import services
from treino.core.aderencia import Sessao, Treino, aderencia
from treino.core.intervalos import Amostra, TiroPedido, analisar, pedidos_das_etapas
from treino.db import session_scope
from treino.db.models import Activity, Sample
from treino.ia.ferramentas import _etapas_para_servico

from test_basico import criar_conta


def serie(trechos: list[tuple[float, float]]) -> list[Amostra]:
    """(segundos, ritmo em s/km) por trecho; uma amostra por segundo, com oscilação de GPS de +-3%."""
    out, t, d = [], 0.0, 0.0
    for dur, ritmo in trechos:
        for _ in range(int(dur)):
            vel = 1000 / ritmo * (1 + 0.03 * math.sin(t / 7))
            t, d = t + 1, d + vel
            out.append(Amostra(t, d, 150 + 30 * (ritmo < 320)))
    return out


AQUECIMENTO = (711, 355)  # 2 km a 5:55
TIRO = (451, 282)  # 1,6 km a 4:42
TROTE = (60, 660)  # 1 min andando
DESAQUECIMENTO = (193, 375)


def intervalado(tiro=TIRO, ultimo=TIRO):
    return serie([AQUECIMENTO, tiro, TROTE, tiro, TROTE, ultimo, DESAQUECIMENTO])


ETAPAS = [
    {"tipo": "aquecimento", "duracao_min": 15},
    {"tipo": "tiros", "repeticoes": 3, "distancia_km": 1.6, "ritmo_min_s_km": 280, "ritmo_max_s_km": 290},
    {"tipo": "desaquecimento", "duracao_min": 10},
]


def test_acha_os_tres_tiros_mesmo_com_media_lenta():
    r = analisar(intervalado(), pedidos_das_etapas(ETAPAS))
    assert r["pedidos"] == 3 and r["feitos"] == 3 and r["no_alvo"] == 3 and r["ok"]
    assert all(1450 < x["distancia_m"] < 1650 for x in r["tiros"])
    assert {x["ritmo"] for x in r["tiros"]} <= {"4:41/km", "4:42/km", "4:43/km"}
    assert r["alvo"] == "4:40/km a 4:50/km"


def test_tiro_lento_e_tiro_que_falta():
    r = analisar(intervalado(ultimo=(451, 310)), pedidos_das_etapas(ETAPAS))
    assert r["feitos"] == 3 and r["no_alvo"] == 2 and not r["ok"]
    assert r["tiros"][2]["situacao"] == "mais_lento"
    so_dois = serie([AQUECIMENTO, TIRO, TROTE, TIRO, DESAQUECIMENTO])
    r = analisar(so_dois, pedidos_das_etapas(ETAPAS))
    assert r["feitos"] == 2 and not r["ok"]


def test_queda_curta_no_meio_do_tiro_nao_parte_o_tiro():
    """Uma desacelerada de 15 s no meio do terceiro tiro (cruzamento, curva) não vira dois blocos."""
    partido = serie([AQUECIMENTO, TIRO, TROTE, TIRO, TROTE, (120, 272), (15, 600), (330, 286), DESAQUECIMENTO])
    for r in (analisar(partido, [], 280, 290), analisar(partido, pedidos_das_etapas(ETAPAS))):
        assert r["feitos"] == 3 and r["ok"]
        assert 1500 < r["tiros"][2]["distancia_m"] < 1700
    # recuperação de 1 min continua separando os tiros, mesmo curtos e com recuperação curta
    quatrocentos = serie([AQUECIMENTO] + [(113, 282), TROTE] * 5 + [DESAQUECIMENTO])
    assert analisar(quatrocentos, [], 280, 290)["feitos"] == 5


def test_corrida_continua_no_ritmo_nao_passa_por_intervalado():
    continua = serie([(8 * 285, 285)])
    r = analisar(continua, pedidos_das_etapas(ETAPAS))
    assert r["feitos"] == 1 and r["tiros"][0]["tamanho"] == "longo" and not r["ok"]
    assert analisar(continua, []) is None  # sem meta e sem contraste: nada a dizer


def test_sessao_sem_etapas_usa_a_meta_de_ritmo():
    r = analisar(intervalado(), [], 280, 290)
    assert r["pedidos"] == 0 and r["feitos"] == 3 and r["ok"]
    assert analisar([], [], 280, 290) is None


def test_etapas_expandem_em_um_pedido_por_tiro_com_o_ritmo_da_sessao():
    p = pedidos_das_etapas([{"tipo": "tiros", "repeticoes": 2, "duracao_min": 3}], 250, 260)
    assert p == [TiroPedido(None, 180, 250, 260)] * 2


def test_aderencia_usa_os_tiros_e_nao_a_media():
    hoje = datetime(2026, 12, 8).date()
    s = Sessao(
        1,
        hoje,
        "run",
        "intervalado",
        target_distance_km=8.5,
        target_pace_min_s_km=280,
        target_pace_max_s_km=290,
        steps=ETAPAS,
    )
    amostras = intervalado()
    km = amostras[-1].dist_m / 1000
    t = Treino(
        10,
        hoje,
        "run",
        distance_km=km,
        duration_min=amostras[-1].t_s / 60,
        pace_s_km=amostras[-1].t_s / km,
        amostras=amostras,
    )
    (linha,) = aderencia([s], [t], hoje, hoje, hoje)["sessoes"]
    comp = linha["comparacao"]
    assert comp["ritmo"]["situacao"] == "mais_lento" and comp["ritmo"]["informativo"]  # média de 5:2x/km
    assert comp["distancia"]["informativo"] and comp["tiros"]["ok"]
    assert linha["no_alvo"] is True
    # rodagem não é avaliada por tiros, mesmo com amostras
    rodagem = Sessao(2, hoje, "run", "rodagem", target_pace_min_s_km=280, target_pace_max_s_km=290)
    (linha,) = aderencia([rodagem], [t], hoje, hoje, hoje)["sessoes"]
    assert "tiros" not in linha["comparacao"] and linha["no_alvo"] is False


def test_etapas_pela_ferramenta_e_validacao():
    e = _etapas_para_servico(
        [{"tipo": "tiros", "repeticoes": 6, "distancia_km": 0.8, "ritmo_min": "4:15", "ritmo_max": "4:25"}]
    )
    assert e == [
        {"tipo": "tiros", "repeticoes": 6, "distancia_km": 0.8, "ritmo_min_s_km": 255.0, "ritmo_max_s_km": 265.0}
    ]
    with pytest.raises(ValueError, match="distância ou duração"):
        services._check_steps([{"tipo": "tiros", "repeticoes": 3}])
    with pytest.raises(ValueError, match="etapa inválida"):
        services._check_steps([{"tipo": "corrida"}])


def test_plano_com_etapas_e_aderencia_com_amostras_do_banco(banco):  # noqa: F811
    dia = HOJE - timedelta(days=1)
    with session_scope() as s:
        conta = criar_conta(s)
        plano = services.create_plan(
            s,
            conta,
            "Tiros",
            dia,
            dia + timedelta(days=6),
            [
                {
                    "day": dia,
                    "sport": "run",
                    "kind": "intervalado",
                    "target_distance_km": 8.5,
                    "target_pace_min_s_km": 280,
                    "target_pace_max_s_km": 290,
                    "steps": ETAPAS,
                },
            ],
        )
        amostras = intervalado()
        a = Activity(
            user_id=conta.user_id,
            source="teste",
            source_id="1",
            sport="run",
            start_utc=datetime(dia.year, dia.month, dia.day, 10, 0, tzinfo=UTC),
            distance_m=amostras[-1].dist_m,
            moving_s=amostras[-1].t_s,
        )
        s.add(a)
        s.flush()
        s.add_all(Sample(activity_id=a.id, t_s=x.t_s, dist_m=x.dist_m, hr=x.fc) for x in amostras)
        s.flush()
        rep = services.plan_adherence(s, conta, today=HOJE)
    assert plano["sessoes"][0]["etapas"][1] == {
        "tipo": "tiros",
        "repeticoes": 3,
        "distancia_km": 1.6,
        "ritmo": "4:40/km a 4:50/km",
    }
    linha = rep["sessoes"][0]
    assert linha["comparacao"]["tiros"]["feitos"] == 3 and linha["no_alvo"] is True
