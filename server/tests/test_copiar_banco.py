"""Cópia do banco do PC para o servidor (fase 9, etapa 5, #9): tudo igual, nada pela metade, ids continuam."""

import gzip
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from treino import services
from treino.config import get_settings
from treino.db import (
    Activity,
    AuthSession,
    ChatMessage,
    Conversation,
    PlannedSession,
    Sample,
    Sensation,
    TrainingPlan,
    init_db,
)
from treino.db.copiar import ErroCopia, copiar
from treino.db.session import get_engine, session_scope
from treino.ingest.strava_export import import_strava_export

from apoio import url_banco
from test_basico import criar_conta, make_csv, make_gpx

AGORA = datetime(2026, 11, 20, 10, tzinfo=UTC)


@pytest.fixture
def origem(tmp_path, monkeypatch):
    """Banco do PC sintético (sempre SQLite): treinos com GPS, conversa, plano, sensação e uma sessão de login."""
    monkeypatch.setenv("FC_MAX", "190")
    url = f"sqlite:///{tmp_path.as_posix()}/pc.db"
    eng = get_engine.__wrapped__(url)
    init_db(eng)
    zpath = tmp_path / "export.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr(
            "activities.csv",
            make_csv(
                [
                    '10,"20 de out. de 2025, 10:00:00",Corrida,Corrida,700,"2,00",160,activities/10.gpx.gz,700.0,699.0,2000.0,86.0,150.0',
                    '12,"18 de out. de 2026, 10:00:00",Passeio,Caminhada,600,"0,5",120,,600.0,600.0,500.0,110.0,100.0',
                ]
            ),
        )
        z.writestr("activities/10.gpx.gz", gzip.compress(make_gpx(n=700)))
    with session_scope(eng) as s:
        conta = criar_conta(s, email="dona@exemplo.com", fc_max=190)
        import_strava_export(s, conta.user_id, zpath)
        services.recompute(s, conta)
        conv = Conversation(
            user_id=conta.user_id, provider="gemini", title="Plano de 10 km", created_utc=AGORA, updated_utc=AGORA
        )
        s.add(conv)
        s.flush()
        s.add(
            ChatMessage(
                conversation_id=conv.id,
                role="user",
                content="ção e acentos",
                meta={"ferramentas": ["resumo"]},
                created_utc=AGORA,
            )
        )
        planos = [
            TrainingPlan(
                user_id=conta.user_id,
                title=t,
                start_date=date(2026, 11, 2),
                end_date=date(2026, 11, 29),
                status=st,
                created_utc=AGORA,
                updated_utc=AGORA,
            )
            for t, st in (("Base", "substituido"), ("Base 2", "ativo"))
        ]
        s.add_all(planos)
        s.flush()
        planos[0].replaced_by = planos[1].id  # aponta para um id maior: a cópia precisa aguentar
        s.add(
            PlannedSession(
                plan_id=planos[1].id, day=date(2026, 11, 3), sport="run", kind="rodagem", target_distance_km=6.0
            )
        )
        s.add(Sensation(user_id=conta.user_id, day=date(2026, 10, 18), rpe=6, text="pernas leves", created_utc=AGORA))
        s.add(
            AuthSession(
                user_id=conta.user_id,
                family="f",
                access_hash="a" * 64,
                access_expires_utc=AGORA,
                refresh_hash="r" * 64,
                refresh_expires_utc=AGORA + timedelta(days=30),
                device="web",
                created_utc=AGORA,
            )
        )
    yield eng
    eng.dispose()
    get_settings.cache_clear()


@pytest.fixture
def destino(tmp_path):
    """Banco do servidor novo (Postgres no CI, SQLite no dia a dia), já na migração mais nova e vazio."""
    eng = get_engine.__wrapped__(url_banco(tmp_path, "servidor.db"))
    init_db(eng)
    yield eng
    eng.dispose()


def _contar(eng, modelo) -> int:
    with eng.connect() as c:
        return c.execute(select(func.count()).select_from(modelo)).scalar_one()


def test_copia_tudo_igual_menos_as_sessoes_de_login(origem, destino):
    rel = copiar(origem, destino)
    for modelo in (Activity, Sample, Conversation, ChatMessage, TrainingPlan, PlannedSession, Sensation):
        assert _contar(destino, modelo) == _contar(origem, modelo) > 0, modelo.__tablename__
    assert _contar(destino, AuthSession) == 0  # login do PC não vale no servidor: entra-se de novo
    assert rel.contas == ["dona@exemplo.com"]
    assert rel.treinos_por_ano == {"2025 run": 1, "2026 walk": 1}
    assert rel.km_por_ano["2025 run"] == pytest.approx(2.0)
    assert rel.carga_total > 0
    with destino.connect() as c:
        msg = c.execute(select(ChatMessage.content, ChatMessage.meta)).one()
        substituido = c.execute(select(TrainingPlan.replaced_by).where(TrainingPlan.title == "Base")).scalar_one()
        inicio = c.execute(select(Activity.start_utc).order_by(Activity.start_utc)).scalars().first()
    assert tuple(msg) == ("ção e acentos", {"ferramentas": ["resumo"]})
    assert substituido is not None
    assert inicio is not None and inicio.tzinfo is not None
    assert "Linhas por tabela" in rel.texto()


def test_ids_novos_continuam_depois_dos_copiados(origem, destino):
    copiar(origem, destino)
    with session_scope(destino) as s:
        maior = s.scalar(select(func.max(Conversation.id)))
        nova = Conversation(
            user_id=1, provider="gemini", title="Depois da mudança", created_utc=AGORA, updated_utc=AGORA
        )
        s.add(nova)
        s.flush()
        assert nova.id > maior


def test_destino_com_dados_e_recusado_sem_mexer_em_nada(origem, destino):
    copiar(origem, destino)
    with pytest.raises(ErroCopia, match="não está vazio"):
        copiar(origem, destino)
    assert _contar(destino, Activity) == _contar(origem, Activity)


def test_versoes_diferentes_sao_recusadas(origem, destino):
    with destino.begin() as c:
        c.execute(text("UPDATE alembic_version SET version_num = '0005'"))
    with pytest.raises(ErroCopia, match="versões"):
        copiar(origem, destino)
    assert _contar(destino, Activity) == 0
