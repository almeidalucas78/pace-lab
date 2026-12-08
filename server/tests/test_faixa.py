"""Faixa da semana e estado da forma (fase 10): cálculo puro em core/faixa.py e o serviço sobre o banco."""

from datetime import UTC, date, datetime, timedelta

import pytest

from treino import services
from treino.config import get_settings
from treino.core.faixa import estado_da_forma, estado_da_proporcao, faixa
from treino.db import init_db, session_scope
from treino.db.models import Activity, DailyLoad
from treino.db.session import get_engine

from apoio import url_banco
from test_basico import criar_conta

# ---------- cálculo puro ----------


@pytest.mark.parametrize(
    ("proporcao", "estado"),
    [
        (0.79, "abaixo"),
        (0.80, "na_faixa"),
        (1.18, "na_faixa"),
        (1.30, "na_faixa"),
        (1.304, "na_faixa"),  # arredonda para 1,30
        (1.31, "no_limite"),
        (1.50, "no_limite"),
        (1.51, "fora_da_faixa"),
    ],
)
def test_limites_da_faixa(proporcao, estado):
    assert estado_da_proporcao(proporcao) == estado


def test_faixa_com_plano_usa_o_previsto():
    f = faixa([25.0, 27.0, 26.0, 27.0], feito=14.0, falta_planejado=17.0, em_andamento=True)
    assert f.media == pytest.approx(26.25)
    assert f.minimo == pytest.approx(21.0) and f.maximo == pytest.approx(34.125)
    assert f.previsto == 31.0 and f.proporcao == 1.18 and f.proporcao_feito == 0.53
    assert f.estado == "na_faixa" and f.rotulo == "Na faixa" and f.tom == "bom"


def test_semana_em_andamento_sem_plano_nao_e_abaixo():
    f = faixa([20.0, 20.0, 20.0, 20.0], feito=6.0, em_andamento=True)
    assert f.estado == "em_andamento"
    # semana fechada com pouco volume é "abaixo"
    assert faixa([20.0, 20.0, 20.0, 20.0], feito=6.0).estado == "abaixo"


def test_salto_de_volume_fica_fora_da_faixa():
    f = faixa([22.0, 21.0, 22.0, 23.0], feito=38.0)
    assert f.proporcao == 1.73 and f.estado == "fora_da_faixa" and f.tom == "ruim"


def test_sem_historico_nao_tem_faixa():
    assert faixa([10.0, 12.0], feito=8.0).estado == "aprendendo"  # menos de 4 semanas
    assert faixa([10.0] * 4, feito=8.0, historico_suficiente=False).estado == "aprendendo"
    f = faixa([0.0] * 4, feito=5.0)
    assert f.estado == "aprendendo" and f.proporcao is None and f.minimo is None


@pytest.mark.parametrize(
    ("forma", "estado"),
    [
        (-31, "sobrecarga"),
        (-30, "treinando_forte"),
        (-10.1, "treinando_forte"),
        (-10, "equilibrado"),
        (4.9, "equilibrado"),
        (5, "descansado"),
        (20, "descansado"),
        (20.1, "destreinando"),
    ],
)
def test_estado_da_forma(forma, estado):
    assert estado_da_forma(forma) == estado


# ---------- serviço ----------

HOJE = date(2026, 12, 9)  # quarta-feira
SEGUNDA = HOJE - timedelta(days=HOJE.weekday())


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", url_banco(tmp_path, "faixa.db"))
    get_settings.cache_clear()
    get_engine.cache_clear()
    init_db()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()


def corrida(user_id: int, dia: date, km: float, n: int, sport: str = "run") -> Activity:
    return Activity(
        user_id=user_id,
        source="teste",
        source_id=str(n),
        sport=sport,
        start_utc=datetime(dia.year, dia.month, dia.day, 10, 0, tzinfo=UTC),
        distance_m=km * 1000,
        moving_s=km * 330,
        trimp=km * 10,
    )


def test_indicadores_com_plano_e_carga(banco):
    with session_scope() as s:
        conta = criar_conta(s)
        n = 0
        # 4 semanas anteriores com 20 km cada (2 corridas de 10)
        for semana in range(1, 5):
            for dia in (1, 4):
                n += 1
                s.add(corrida(conta.user_id, SEGUNDA - timedelta(weeks=semana) + timedelta(days=dia), 10, n))
        s.add(corrida(conta.user_id, SEGUNDA, 8, 99))  # segunda desta semana
        s.add(corrida(conta.user_id, SEGUNDA, 8, 100, sport="walk"))  # caminhada não conta nos km
        # carga: 35 dias com 50 por dia, e forma de -12 hoje
        for i in range(35):
            d = HOJE - timedelta(days=i)
            s.add(DailyLoad(user_id=conta.user_id, day=d, trimp=50.0, fitness=40.0, fatigue=52.0, form=-12.0))
        s.flush()
        services.create_plan(
            s,
            conta,
            "Teste",
            SEGUNDA,
            SEGUNDA + timedelta(days=6),
            [
                {"day": SEGUNDA, "sport": "run", "kind": "rodagem", "target_distance_km": 8},  # feita
                {"day": SEGUNDA + timedelta(days=1), "sport": "run", "kind": "rodagem", "target_distance_km": 6},
                {"day": HOJE, "sport": "run", "kind": "intervalado", "target_distance_km": 7},  # hoje, falta
                {"day": SEGUNDA + timedelta(days=5), "sport": "run", "kind": "longao", "target_distance_km": 9},
                {"day": SEGUNDA + timedelta(days=4), "sport": "strength", "kind": "musculacao"},
            ],
        )
        r = services.indicadores(s, conta, today=HOJE)

    km = r["semana_km"]
    # terça ficou para trás sem treino (perdida): não entra; falta hoje (7) e sábado (9)
    assert km["planejado_restante"] == 16.0
    assert km["feito"] == 8.0 and km["previsto"] == 24.0
    assert km["media_4_semanas"] == 20.0 and km["minimo"] == 16.0 and km["maximo"] == 26.0
    assert km["proporcao"] == 1.2 and km["estado"] == "na_faixa" and km["rotulo"] == "Na faixa"
    carga = r["carga_7_dias"]
    assert carga["feito"] == 350.0 and carga["media_4_semanas"] == 350.0 and carga["proporcao"] == 1.0
    assert r["forma"]["valor"] == -12.0 and r["forma"]["estado"] == "treinando_forte"
    assert r["forma"]["rotulo"] == "Treinando forte" and r["forma"]["tom"] == "bom"


def test_indicadores_sem_historico(banco):
    with session_scope() as s:
        conta = criar_conta(s)
        s.add(corrida(conta.user_id, SEGUNDA - timedelta(weeks=1), 5, 1))
        s.flush()
        r = services.indicadores(s, conta, today=HOJE)
    assert r["semana_km"]["estado"] == "aprendendo" and r["semana_km"]["rotulo"] == "Aprendendo seu ritmo"
    assert r["carga_7_dias"]["estado"] == "aprendendo"
    assert r["forma"] is None


def test_resumo_semanas_traz_a_faixa_de_cada_semana(banco):
    hoje = datetime.now(UTC).date()
    seg = hoje - timedelta(days=hoje.weekday())
    with session_scope() as s:
        conta = criar_conta(s)
        for semana, km in enumerate([20, 20, 20, 20, 38], start=0):
            s.add(corrida(conta.user_id, seg - timedelta(weeks=5 - semana), km, semana))
        s.flush()
        semanas = services.weekly_summary(s, conta, weeks=2)
    passada, atual = semanas
    assert passada["km"] == 38 and passada["media_4_semanas_km"] == 20 and passada["proporcao"] == 1.9
    assert passada["faixa"] == "fora_da_faixa"
    assert atual["faixa"] == "em_andamento"  # semana corrente, nada feito ainda


def test_aderencia_traz_a_faixa_de_cada_semana_do_plano(banco):
    with session_scope() as s:
        conta = criar_conta(s)
        for semana in range(1, 5):  # 4 semanas de 20 km antes do plano
            s.add(corrida(conta.user_id, SEGUNDA - timedelta(weeks=semana), 20, semana))
        s.add(corrida(conta.user_id, SEGUNDA, 8, 10))
        s.add(corrida(conta.user_id, SEGUNDA, 5, 11, sport="walk"))  # caminhada não entra nos km de corrida
        s.flush()
        prox = SEGUNDA + timedelta(weeks=1)
        services.create_plan(
            s,
            conta,
            "Teste",
            SEGUNDA,
            prox + timedelta(days=6),
            [
                {"day": SEGUNDA, "sport": "run", "kind": "rodagem", "target_distance_km": 8},
                {"day": HOJE, "sport": "run", "kind": "intervalado", "target_distance_km": 7},
                {"day": prox + timedelta(days=1), "sport": "run", "kind": "rodagem", "target_distance_km": 10},
                {"day": prox + timedelta(days=5), "sport": "run", "kind": "longao", "target_distance_km": 12},
            ],
        )
        r = services.plan_adherence(s, conta, today=HOJE)
    atual, seguinte = r["semanas"]
    assert atual["km_corrida_feitos"] == 8.0 and atual["km_corrida_previstos"] == 15.0
    assert atual["proporcao"] == 0.75 and atual["faixa"] == "abaixo"
    # a semana seguinte compara o planejado (22) com 20, 20, 20 e os 15 previstos desta: média 18,75
    assert seguinte["km_corrida_feitos"] == 0.0 and seguinte["km_corrida_previstos"] == 22.0
    assert seguinte["proporcao"] == 1.17 and seguinte["faixa"] == "na_faixa"
