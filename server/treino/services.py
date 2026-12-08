"""Regras de negócio e consultas. CLI, API, agendador, MCP e chat chamam só daqui."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session, selectinload

from .config import Settings
from .conta import Conta, da_conta
from .core.aderencia import Sessao, Treino, aderencia
from .core.faixa import (
    ROTULO_FAIXA,
    ROTULO_FORMA,
    SEMANAS_BASE,
    TOM_FAIXA,
    TOM_FORMA,
    Faixa,
    estado_da_forma,
    faixa,
)
from .core.formato import pace_str
from .core.intervalos import Amostra
from .core.load import (
    ENDURANCE_SPORTS,
    ZONES,
    daily_series,
    estimate_fc_max,
    trimp_from_average,
    trimp_from_zones,
    zones_from_samples,
)
from .db.models import (
    Activity,
    ChatMessage,
    Conversation,
    DailyLoad,
    PlannedSession,
    Sample,
    Sensation,
    SyncState,
    TrainingPlan,
    User,
)
from .ingest.strava_export import import_strava_export
from .ingest.treinos_app import converter as converter_treino_app
from .ingest.treinos_app import gravar as gravar_treinos_app

DUPLICATE_WINDOW = timedelta(minutes=10)
# menor vence quando o mesmo treino vem de mais de uma fonte (ADR 0003): o Strava continua prevalecendo
SOURCE_PRIORITY = {"strava": 0, "samsung_health": 1, "health_connect": 2}


# ---------- recálculo ----------


def _meus(conta: Conta):
    """Filtro dos treinos da conta."""
    return Activity.user_id == conta.user_id


def _treino(session: Session, conta: Conta, activity_id: int) -> Activity | None:
    """Treino pelo id, só se for da conta (de outra pessoa é como se não existisse)."""
    a = session.get(Activity, activity_id)
    return a if a is not None and a.user_id == conta.user_id else None


def mark_duplicates(session: Session, conta: Conta) -> int:
    """Agrupa treinos do mesmo esporte que começam até 10 min depois do primeiro do grupo.
    Fica valendo o de fonte mais confiável (Strava antes do Health Connect); empate, o mais cedo."""
    acts = session.scalars(select(Activity).where(_meus(conta)).order_by(Activity.start_utc, Activity.id)).all()
    groups: list[list[Activity]] = []
    open_group: dict[str, list[Activity]] = {}
    for a in acts:
        a.possible_duplicate_of = None
        g = open_group.get(a.sport)
        if g and a.start_utc - g[0].start_utc <= DUPLICATE_WINDOW:
            g.append(a)
        else:
            open_group[a.sport] = [a]
            groups.append(open_group[a.sport])
    count = 0
    for g in groups:
        keeper = min(g, key=lambda a: SOURCE_PRIORITY.get(a.source, 99))  # min é estável: empate fica o mais cedo
        for a in g:
            if a is not keeper:
                a.possible_duplicate_of = keeper.id
                count += 1
    return count


def resolve_fc_max(session: Session, conta: Conta) -> tuple[float | None, str]:
    if conta.fc_max:
        return float(conta.fc_max), "configurada"
    vals = []
    for a in session.scalars(select(Activity).where(_meus(conta), Activity.hr_quality == "ok")):
        v = (a.extra or {}).get("fc_30s_max")
        if v:
            vals.append(v)
    est = estimate_fc_max(vals)
    return (float(est), "estimada") if est else (None, "indisponivel")


def recompute(session: Session, conta: Conta) -> dict:
    dups = mark_duplicates(session, conta)
    fc_max, fc_src = resolve_fc_max(session, conta)
    tz = conta.tz
    trimp_by_day: dict[date, float] = defaultdict(float)
    methods: defaultdict[str, int] = defaultdict(int)

    acts = session.scalars(select(Activity).where(_meus(conta)).options(selectinload(Activity.samples))).all()
    for a in acts:
        a.hr_zones_s = a.trimp = a.trimp_method = None
        if fc_max:
            if a.samples and a.hr_quality in ("ok", "suspeita", "suspeita_cadencia"):
                a.hr_zones_s = zones_from_samples(a.samples, fc_max)
                a.trimp, a.trimp_method = trimp_from_zones(a.hr_zones_s), "streams"
            elif a.avg_hr and a.moving_s:
                a.trimp, a.trimp_method = trimp_from_average(a.avg_hr, a.moving_s, fc_max), "media"
        methods[a.trimp_method or "sem_carga"] += 1
        if a.trimp and a.sport in ENDURANCE_SPORTS and a.possible_duplicate_of is None:
            trimp_by_day[a.start_utc.astimezone(tz).date()] += a.trimp

    session.execute(delete(DailyLoad).where(DailyLoad.user_id == conta.user_id))
    today = datetime.now(tz).date()
    series = daily_series(dict(trimp_by_day), end=today)
    if series:
        session.execute(insert(DailyLoad), [{"user_id": conta.user_id, **d.__dict__} for d in series])
    return {
        "duplicatas": dups,
        "fc_max": fc_max,
        "fc_max_origem": fc_src,
        "carga_por_metodo": dict(methods),
        "dias": len(series),
    }


# ---------- consultas ----------


def _local(dt: datetime, conta: Conta | Settings) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(conta.tz).isoformat(timespec="minutes")


def activity_summary(a: Activity, conta: Conta) -> dict:
    pace = (a.moving_s / (a.distance_m / 1000)) if a.moving_s and a.distance_m else None
    return {
        "id": a.id,
        "data": _local(a.start_utc, conta),
        "esporte": a.sport,
        "tipo_original": a.sport_raw,
        "nome": a.name,
        "distancia_km": round(a.distance_m / 1000, 2) if a.distance_m else None,
        "tempo_movimento_min": round(a.moving_s / 60, 1) if a.moving_s else None,
        "ritmo": pace_str(pace) if a.sport in ("run", "walk") else None,
        "fc_media": a.avg_hr,
        "fc_max": a.max_hr,
        "cadencia_ppm": a.avg_cadence_spm,
        "ganho_elevacao_m": a.elev_gain_m,
        "temperatura_c": a.temp_c,
        "umidade_pct": round(a.humidity * 100) if a.humidity is not None else None,
        "tenis": a.gear,
        "carga": a.trimp,
        "qualidade_fc": a.hr_quality,
        "possivel_duplicata_de": a.possible_duplicate_of,
        "arquivo": a.file_status,
    }


def list_activities(
    session: Session,
    conta: Conta,
    sport: str | None = None,
    limit: int = 20,
    offset: int = 0,
    since: date | None = None,
    include_duplicates: bool = True,
) -> list[dict]:
    q = select(Activity).where(_meus(conta)).order_by(Activity.start_utc.desc()).limit(limit).offset(offset)
    if sport:
        q = q.where(Activity.sport == sport)
    if since:
        q = q.where(Activity.start_utc >= datetime.combine(since, datetime.min.time(), tzinfo=conta.tz))
    if not include_duplicates:
        q = q.where(Activity.possible_duplicate_of.is_(None))
    return [activity_summary(a, conta) for a in session.scalars(q)]


def activity_detail(session: Session, conta: Conta, activity_id: int) -> dict | None:
    a = _treino(session, conta, activity_id)
    if a is None:
        return None
    out = activity_summary(a, conta)
    out["descricao"] = a.description
    out["percepcao_esforco"] = a.rpe
    out["zonas_fc_min"] = {k: round(v / 60, 1) for k, v in (a.hr_zones_s or {}).items()} or None
    out["parciais"] = [
        {
            "km": s.km,
            "distancia_m": round(s.distance_m),
            "ritmo": pace_str(s.pace_s_km),
            "fc_media": round(s.avg_hr) if s.avg_hr else None,
            "elevacao_m": round(s.elev_delta_m, 1) if s.elev_delta_m is not None else None,
        }
        for s in a.splits
    ]
    extra = a.extra or {}
    out["observacoes_dados"] = {k: v for k, v in extra.items() if k != "detalhe_bruto"}
    return out


def activity_samples(session: Session, conta: Conta, activity_id: int, every_s: float = 5) -> list[dict] | None:
    if _treino(session, conta, activity_id) is None:
        return None
    rows = session.scalars(select(Sample).where(Sample.activity_id == activity_id).order_by(Sample.t_s)).all()
    out, last = [], None
    for s in rows:
        if last is None or s.t_s - last >= every_s:
            out.append(
                {
                    "t": s.t_s,
                    "lat": s.lat,
                    "lon": s.lon,
                    "ele": s.ele_m,
                    "fc": s.hr,
                    "cad": s.cadence_spm,
                    "vel": s.speed_ms,
                    "dist": s.dist_m,
                }
            )
            last = s.t_s
    return out


def _primeira_corrida(session: Session, conta: Conta, sport: str = "run") -> date | None:
    primeira = session.scalar(
        select(func.min(Activity.start_utc)).where(
            _meus(conta), Activity.sport == sport, Activity.possible_duplicate_of.is_(None)
        )
    )
    return primeira.astimezone(conta.tz).date() if primeira else None


def _tem_historico(primeiro: date | None, inicio_periodo: date) -> bool:
    """Há faixa quando já havia treino na primeira das 4 semanas anteriores ao período."""
    return primeiro is not None and primeiro < inicio_periodo - timedelta(weeks=SEMANAS_BASE - 1)


def weekly_summary(session: Session, conta: Conta, weeks: int = 12, sport: str = "run") -> list[dict]:
    """Semanas (segunda a domingo) com km, tempo, carga e a faixa de km de cada uma: a proporção contra a
    média das 4 semanas anteriores (core/faixa.py). A semana atual vem como "em andamento"."""
    tz = conta.tz
    today = datetime.now(tz).date()
    start_week = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    first_week = start_week - timedelta(weeks=SEMANAS_BASE)  # as 4 de antes servem só para a faixa
    since = datetime.combine(first_week, datetime.min.time(), tzinfo=tz)
    acts = session.scalars(
        select(Activity).where(
            _meus(conta), Activity.sport == sport, Activity.start_utc >= since, Activity.possible_duplicate_of.is_(None)
        )
    ).all()
    buckets = {
        first_week + timedelta(weeks=i): {"treinos": 0, "km": 0.0, "min": 0.0, "carga": 0.0, "longao_km": 0.0}
        for i in range(weeks + SEMANAS_BASE)
    }
    for a in acts:
        d = a.start_utc.astimezone(tz).date()
        wk = d - timedelta(days=d.weekday())
        b = buckets.get(wk)
        if b is None:
            continue
        km = (a.distance_m or 0) / 1000
        b["treinos"] += 1
        b["km"] += km
        b["min"] += (a.moving_s or 0) / 60
        b["carga"] += a.trimp or 0
        b["longao_km"] = max(b["longao_km"], km)
    primeira = _primeira_corrida(session, conta, sport)
    semanas = list(buckets.items())
    out = []
    for i, (wk, b) in enumerate(semanas):
        if wk < start_week:
            continue
        pace = (b["min"] * 60 / b["km"]) if b["km"] else None
        anteriores = [x["km"] for _, x in semanas[i - SEMANAS_BASE : i]]
        f = faixa(
            anteriores,
            b["km"],
            historico_suficiente=_tem_historico(primeira, wk),
            em_andamento=wk + timedelta(days=6) >= today,
        )
        out.append(
            {
                "semana": wk.isoformat(),
                "treinos": b["treinos"],
                "km": round(b["km"], 1),
                "tempo_min": round(b["min"]),
                "ritmo_medio": pace_str(pace),
                "maior_treino_km": round(b["longao_km"], 1),
                "carga": round(b["carga"]),
                "media_4_semanas_km": round(f.media, 1) if f.media is not None else None,
                "proporcao": f.proporcao,
                "faixa": f.estado,
            }
        )
    return out


def load_series(session: Session, conta: Conta, days: int = 90) -> list[dict]:
    rows = session.scalars(
        select(DailyLoad).where(DailyLoad.user_id == conta.user_id).order_by(DailyLoad.day.desc()).limit(days)
    ).all()
    return [
        {"dia": r.day.isoformat(), "carga": r.trimp, "fitness": r.fitness, "fadiga": r.fatigue, "forma": r.form}
        for r in reversed(rows)
    ]


def overview(session: Session, conta: Conta) -> dict:
    meus = _meus(conta)
    by_sport = dict(session.execute(select(Activity.sport, func.count()).where(meus).group_by(Activity.sport)).all())
    first, last = session.execute(select(func.min(Activity.start_utc), func.max(Activity.start_utc)).where(meus)).one()
    files = dict(
        session.execute(select(Activity.file_status, func.count()).where(meus).group_by(Activity.file_status)).all()
    )
    return {
        "por_esporte": by_sport,
        "primeira": first.isoformat() if first else None,
        "ultima": last.isoformat() if last else None,
        "arquivos": files,
    }


# ---------- situação da sincronização do app ----------


def sync_status(session: Session, conta: Conta) -> dict:
    """Última sincronização de cada fonte do app Android (o celular envia; o PC só registra)."""
    fontes = []
    for fonte in ("samsung_health", "health_connect"):
        st = session.get(SyncState, (conta.user_id, fonte))
        if st is None:
            continue
        fontes.append(
            {
                "fonte": fonte,
                "ultimo_sucesso": _local(st.last_success_utc, conta) if st.last_success_utc else None,
                "ultima_tentativa": _local(st.last_attempt_utc, conta) if st.last_attempt_utc else None,
                "ultimo_erro": st.last_error,
                "ultimo_resultado": st.last_result,
            }
        )
    return {"fontes": fontes, "aviso": None if fontes else "o app ainda não enviou treinos"}


# ---------- fichas para a IA (resumidas, sem dados brutos) ----------


def last_activity_id(session: Session, conta: Conta, sport: str | None = "run") -> int | None:
    q = (
        select(Activity.id)
        .where(_meus(conta), Activity.possible_duplicate_of.is_(None))
        .order_by(Activity.start_utc.desc())
        .limit(1)
    )
    if sport:
        q = q.where(Activity.sport == sport)
    return session.scalar(q)


def activity_card(session: Session, conta: Conta, activity_id: int) -> dict | None:
    """Detalhe do treino sem as notas técnicas de importação, com as sensações registradas."""
    d = activity_detail(session, conta, activity_id)
    if d is None:
        return None
    obs = d.pop("observacoes_dados", {}) or {}
    d["fc_colada_cadencia_pct"] = obs.get("fc_colada_cadencia_pct")
    atividade = _treino(session, conta, activity_id)
    d["fonte"] = atividade.source if atividade else None
    for k in [k for k, v in d.items() if v is None]:
        del d[k]
    d["sensacoes"] = list_sensations(session, conta, activity_id=activity_id)
    return d


def current_load(session: Session, conta: Conta) -> dict:
    """Fitness, fadiga e forma de hoje, comparados com 7 e 28 dias atrás, e a carga dos últimos 14 dias."""
    rows = load_series(session, conta, days=29)
    if not rows:
        return {"aviso": "sem dados de carga"}
    today = rows[-1]
    fc_max, origem = resolve_fc_max(session, conta)

    def at(n):
        return rows[-1 - n] if len(rows) > n else None

    return {
        "hoje": today,
        "ha_7_dias": at(7),
        "ha_28_dias": at(28),
        "carga_ultimos_14_dias": [{"dia": r["dia"], "carga": r["carga"]} for r in rows[-14:] if r["carga"]],
        "carga_7_dias": round(sum(r["carga"] for r in rows[-7:]), 1),
        "fc_max_usada": fc_max,
        "fc_max_origem": origem,
        "como_ler": "carga = TRIMP de Edwards (minutos em cada zona x peso 1 a 5); fitness = média exponencial "
        "de 42 dias; fadiga = 7 dias; forma = fitness menos fadiga ao acordar. Só corrida, caminhada "
        "e pedalada entram.",
    }


def _faixa_dict(f: Faixa) -> dict:
    def r(v: float | None) -> float | None:
        return round(v, 1) if v is not None else None

    return {
        "estado": f.estado,
        "rotulo": f.rotulo,
        "tom": f.tom,
        "feito": r(f.feito),
        "previsto": r(f.previsto),
        "media_4_semanas": r(f.media),
        "minimo": r(f.minimo),
        "maximo": r(f.maximo),
        "proporcao": f.proporcao,
        "proporcao_feito": f.proporcao_feito,
    }


def _km_planejados_restantes(session: Session, conta: Conta, inicio: date, fim: date, today: date) -> float:
    """Km de corrida do plano ativo ainda por fazer entre `inicio` e `fim` (sessões futuras e a de hoje)."""
    plan = active_plan(session, conta)
    if plan is None:
        return 0.0
    alvo = {s.id: s.target_distance_km or 0.0 for s in plan.sessions}
    rep = plan_adherence(session, conta, plan.id, today)
    total = 0.0
    for linha in rep["sessoes"]:
        dia = date.fromisoformat(linha["dia"])
        if linha["esporte"] == "run" and linha["status"] in ("futura", "pendente_hoje") and inicio <= dia <= fim:
            total += alvo.get(linha["sessao_id"], 0.0)
    return total


def indicadores(session: Session, conta: Conta, today: date | None = None) -> dict:
    """Estado da forma do dia, faixa da semana em km (com o que falta do plano) e faixa da carga dos últimos
    7 dias, todos comparados com as 4 semanas anteriores (core/faixa.py)."""
    tz = conta.tz
    today = today or datetime.now(tz).date()
    semana = today - timedelta(days=today.weekday())
    since = datetime.combine(semana - timedelta(weeks=SEMANAS_BASE), datetime.min.time(), tzinfo=tz)
    acts = session.scalars(
        select(Activity).where(
            _meus(conta), Activity.sport == "run", Activity.start_utc >= since, Activity.possible_duplicate_of.is_(None)
        )
    ).all()
    km: dict[date, float] = defaultdict(float)
    for a in acts:
        d = a.start_utc.astimezone(tz).date()
        if d <= today:
            km[d - timedelta(days=d.weekday())] += (a.distance_m or 0) / 1000
    primeira = _primeira_corrida(session, conta)
    falta = _km_planejados_restantes(session, conta, semana, semana + timedelta(days=6), today)
    f_km = faixa(
        [km[semana - timedelta(weeks=i)] for i in range(SEMANAS_BASE, 0, -1)],
        km[semana],
        falta,
        historico_suficiente=_tem_historico(primeira, semana),
        em_andamento=True,
    )

    carga = {
        r.day: r.trimp or 0.0
        for r in session.scalars(
            select(DailyLoad).where(DailyLoad.user_id == conta.user_id, DailyLoad.day > today - timedelta(days=35))
        )
    }
    primeiro_dia = session.scalar(select(func.min(DailyLoad.day)).where(DailyLoad.user_id == conta.user_id))

    def soma(fim: date) -> float:
        return sum(carga.get(fim - timedelta(days=i), 0.0) for i in range(7))

    f_carga = faixa(
        [soma(today - timedelta(days=7 * i)) for i in range(SEMANAS_BASE, 0, -1)],
        soma(today),
        historico_suficiente=_tem_historico(primeiro_dia, today - timedelta(days=6)),
    )

    linha = session.scalar(
        select(DailyLoad)
        .where(DailyLoad.user_id == conta.user_id, DailyLoad.day <= today)
        .order_by(DailyLoad.day.desc())
        .limit(1)
    )
    forma = None
    if linha is not None:
        e = estado_da_forma(linha.form)
        forma = {
            "dia": linha.day.isoformat(),
            "valor": round(linha.form, 1),
            "fitness": round(linha.fitness, 1),
            "fadiga": round(linha.fatigue, 1),
            "estado": e,
            "rotulo": ROTULO_FORMA[e],
            "tom": TOM_FORMA[e],
        }
    return {
        "dia": today.isoformat(),
        "forma": forma,
        "semana_km": {"semana": semana.isoformat(), "planejado_restante": round(falta, 1), **_faixa_dict(f_km)},
        "carga_7_dias": _faixa_dict(f_carga),
        "como_ler": "Faixa = 0,80 a 1,30 vezes a média das 4 semanas anteriores (só corrida para km; carga em "
        "TRIMP de todos os treinos de resistência). Acima de 1,50: fora da faixa, risco de lesão. Semana em km "
        "conta o que já foi feito mais o que falta do plano. Forma = fitness menos fadiga: abaixo de -30 "
        "sobrecarga; -30 a -10 treinando forte (produtivo); -10 a +5 equilibrado; +5 a +20 descansado; acima "
        "de +20 destreinando.",
    }


def athlete_profile(session: Session, conta: Conta) -> dict:
    fc_max, origem = resolve_fc_max(session, conta)
    zones = None
    if fc_max:
        bounds: list[float | None] = [lo for _, lo in ZONES] + [None]
        zones = {
            z: f"{round(lo * fc_max)} a {round(b * fc_max) - 1 if (b := bounds[i + 1]) else round(fc_max)} bpm"
            for i, (z, lo) in enumerate(ZONES)
        }
    return {
        "fc_max": fc_max,
        "fc_max_origem": origem,
        "fc_max_observacao": (
            "ESTIMATIVA: maior média de 30 s nos treinos com FC confiável; não é medida em teste"
            if origem == "estimada"
            else None
        ),
        "fc_repouso": conta.fc_repouso,
        "zonas_fc": zones,
        "historico": overview(session, conta),
        "fuso": conta.timezone,
    }


FC_MAX_FAIXA = (120, 240)
FC_REPOUSO_FAIXA = (30, 120)


def ajustar_conta(
    session: Session, conta: Conta, fc_max: int | None = None, fc_repouso: int | None = None, fuso: str | None = None
) -> dict:
    """Muda FC máxima, FC de repouso e fuso da conta (None = não mexe; 0 = apagar, e a FC máxima volta a ser
    estimada pelos treinos) e recalcula zonas e carga. Devolve o perfil novo. Valor fora da faixa: ValueError."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    u = session.get(User, conta.user_id)
    if u is None:
        raise ValueError("conta não existe")
    if fc_max is not None:
        if fc_max and not FC_MAX_FAIXA[0] <= fc_max <= FC_MAX_FAIXA[1]:
            raise ValueError(f"FC máxima fora do razoável ({FC_MAX_FAIXA[0]} a {FC_MAX_FAIXA[1]} bpm)")
        u.fc_max = fc_max or None
    if fc_repouso is not None:
        if fc_repouso and not FC_REPOUSO_FAIXA[0] <= fc_repouso <= FC_REPOUSO_FAIXA[1]:
            raise ValueError(f"FC de repouso fora do razoável ({FC_REPOUSO_FAIXA[0]} a {FC_REPOUSO_FAIXA[1]} bpm)")
        u.fc_repouso = fc_repouso or None
    if fuso is not None:
        try:
            ZoneInfo(fuso)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError(f"fuso desconhecido: {fuso}") from e
        u.timezone = fuso
    session.flush()
    nova = da_conta(u, conta.settings)
    recompute(session, nova)
    return athlete_profile(session, nova)


def importar_strava(
    session: Session, conta: Conta, caminho: str | Path, with_streams: bool = True, progress=None
) -> dict:
    """Importa (ou atualiza) o export do Strava na conta e recalcula as métricas."""
    rep = import_strava_export(session, conta.user_id, caminho, with_streams=with_streams, progress=progress)
    rep["recalculo"] = recompute(session, conta)
    return rep


# ---------- sensações ----------


def add_sensation(
    session: Session,
    conta: Conta,
    text: str,
    rpe: float | None = None,
    activity_id: int | None = None,
    day: date | None = None,
    tags: list[str] | None = None,
) -> dict:
    if activity_id is not None:
        a = _treino(session, conta, activity_id)
        if a is None:
            raise ValueError(f"treino {activity_id} não existe")
        day = day or a.start_utc.astimezone(conta.tz).date()
    if rpe is not None and not 1 <= rpe <= 10:
        raise ValueError("percepção de esforço vai de 1 a 10")
    s = Sensation(
        user_id=conta.user_id,
        created_utc=datetime.now(UTC),
        day=day or datetime.now(conta.tz).date(),
        activity_id=activity_id,
        rpe=rpe,
        text=text.strip(),
        tags=tags or None,
    )
    session.add(s)
    session.flush()
    return _sensation_dict(s)


def _sensation_dict(s: Sensation) -> dict:
    return {
        "id": s.id,
        "dia": s.day.isoformat(),
        "treino_id": s.activity_id,
        "rpe": s.rpe,
        "texto": s.text,
        "tags": s.tags,
    }


def list_sensations(
    session: Session, conta: Conta, days: int | None = None, activity_id: int | None = None
) -> list[dict]:
    q = select(Sensation).where(Sensation.user_id == conta.user_id).order_by(Sensation.day.desc(), Sensation.id.desc())
    if activity_id is not None:
        q = q.where(Sensation.activity_id == activity_id)
    if days is not None:
        q = q.where(Sensation.day >= datetime.now(conta.tz).date() - timedelta(days=days))
    return [_sensation_dict(s) for s in session.scalars(q)]


# ---------- conversas do chat ----------


def create_conversation(session: Session, conta: Conta, provider: str, title: str | None = None) -> Conversation:
    now = datetime.now(UTC)
    c = Conversation(
        user_id=conta.user_id, created_utc=now, updated_utc=now, provider=provider, title=(title or "")[:200] or None
    )
    session.add(c)
    session.flush()
    return c


def add_chat_message(
    session: Session, conversation: Conversation, role: str, content: str, meta: dict | None = None
) -> ChatMessage:
    now = datetime.now(UTC)
    m = ChatMessage(conversation_id=conversation.id, created_utc=now, role=role, content=content, meta=meta)
    session.add(m)
    conversation.updated_utc = now
    session.flush()
    return m


def pode_usar_chat(session: Session, conta: Conta) -> bool:
    """O dono (primeira conta) sempre; outras contas só se o e-mail estiver em CHAT_EMAILS (a cota é do dono)."""
    dono = session.scalar(select(User.id).order_by(User.id).limit(1))
    if conta.user_id == dono:
        return True
    email = session.scalar(select(User.email).where(User.id == conta.user_id))
    return email is not None and email.lower() in conta.settings.emails_chat


def opcoes_chat(session: Session, conta: Conta) -> dict:
    """O que o painel mostra no chat: se a conta pode usar e com quais provedores."""
    s = conta.settings
    return {"liberado": pode_usar_chat(session, conta), "provedores": s.provedores_ia, "padrao": s.provedor_padrao}


def get_conversation(session: Session, conta: Conta, conversation_id: int) -> Conversation | None:
    """Conversa pelo id, só se for da conta."""
    c = session.get(Conversation, conversation_id)
    return c if c is not None and c.user_id == conta.user_id else None


def chat_history(session: Session, conversation_id: int) -> list[tuple[str, str]]:
    rows = session.execute(
        select(ChatMessage.role, ChatMessage.content)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id)
    ).all()
    return [(r, c) for r, c in rows]


def list_conversations(session: Session, conta: Conta, limit: int = 30) -> list[dict]:
    q = (
        select(Conversation)
        .where(Conversation.user_id == conta.user_id)
        .order_by(Conversation.updated_utc.desc())
        .limit(limit)
    )
    return [
        {"id": c.id, "titulo": c.title, "provedor": c.provider, "atualizada": _local(c.updated_utc, conta)}
        for c in session.scalars(q)
    ]


def conversation_detail(session: Session, conta: Conta, conversation_id: int) -> dict | None:
    c = get_conversation(session, conta, conversation_id)
    if c is None:
        return None
    return {
        "id": c.id,
        "titulo": c.title,
        "provedor": c.provider,
        "criada": _local(c.created_utc, conta),
        "mensagens": [
            {
                "id": m.id,
                "papel": m.role,
                "texto": m.content,
                "quando": _local(m.created_utc, conta),
                "ferramentas": (m.meta or {}).get("ferramentas"),
                **({"proposta": proposal_public(m.meta["proposta"])} if m.meta and m.meta.get("proposta") else {}),
            }
            for m in c.messages
        ],
    }


# ---------- planos de treino e aderência (ADR 0010) ----------

PLAN_SPORTS = {"run", "walk", "ride", "strength", "workout", "rest"}
PLAN_KINDS = {"rodagem", "longao", "intervalado", "ritmo", "regenerativo", "descanso", "musculacao", "outro"}
HR_ZONES = {"z1", "z2", "z3", "z4", "z5"}
SESSION_FIELDS = (
    "day",
    "sport",
    "kind",
    "description",
    "target_distance_km",
    "target_duration_min",
    "target_pace_min_s_km",
    "target_pace_max_s_km",
    "target_hr_zone",
    "target_rpe",
    "notes",
    "steps",
)
STEP_KINDS = ("aquecimento", "tiros", "desaquecimento")
WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def parse_pace(value: str | float | None) -> float | None:
    """'5:30' ou '5:30/km' viram 330 s/km. Número já em s/km passa direto."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    txt = str(value).strip().removesuffix("/km").strip()
    try:
        m, s = txt.split(":")
        secs = int(m) * 60 + int(s)
    except ValueError:
        raise ValueError(f"ritmo inválido: {value!r} (use m:ss, ex.: 5:30)") from None
    if not 120 <= secs <= 1200:
        raise ValueError(f"ritmo fora do razoável: {value!r}")
    return float(secs)


def _check_steps(steps: list[dict] | None) -> None:
    """Etapas no formato guardado (ADR 0022); números positivos e ritmo em s/km, mais rápido primeiro."""
    if not steps:
        return
    if len(steps) > 10:
        raise ValueError("no máximo 10 etapas por sessão")
    for e in steps:
        if e.get("tipo") not in STEP_KINDS:
            raise ValueError(f"etapa inválida: {e.get('tipo')} (use {', '.join(STEP_KINDS)})")
        for k in ("repeticoes", "distancia_km", "duracao_min", "ritmo_min_s_km", "ritmo_max_s_km", "recuperacao_min"):
            v = e.get(k)
            if v is not None and (not isinstance(v, (int, float)) or v <= 0):
                raise ValueError(f"etapa {e['tipo']}: {k} precisa ser um número positivo")
        if e["tipo"] == "tiros" and not (e.get("distancia_km") or e.get("duracao_min")):
            raise ValueError("etapa de tiros precisa de distância ou duração de cada tiro")
        if (e.get("repeticoes") or 1) > 50:
            raise ValueError("no máximo 50 repetições por etapa")
        lo, hi = e.get("ritmo_min_s_km"), e.get("ritmo_max_s_km")
        if lo and hi and lo > hi:
            raise ValueError("faixa de ritmo da etapa invertida: o mínimo (mais rápido) deve ser menor que o máximo")


def _steps_dict(steps: list[dict]) -> list[dict]:
    """Etapas para a API e a IA, com o ritmo legível."""
    out = []
    for e in steps:
        lo, hi = e.get("ritmo_min_s_km"), e.get("ritmo_max_s_km")
        d = {
            "tipo": e["tipo"],
            "repeticoes": e.get("repeticoes"),
            "distancia_km": e.get("distancia_km"),
            "duracao_min": e.get("duracao_min"),
            "ritmo": f"{pace_str(lo) or '-'} a {pace_str(hi) or '-'}" if lo or hi else None,
            "recuperacao_min": e.get("recuperacao_min"),
        }
        out.append({k: v for k, v in d.items() if v is not None})
    return out


def _check_session(s: PlannedSession, plan: TrainingPlan) -> None:
    if not plan.start_date <= s.day <= plan.end_date:
        raise ValueError(f"sessão em {s.day} fora do plano ({plan.start_date} a {plan.end_date})")
    if s.sport not in PLAN_SPORTS:
        raise ValueError(f"esporte inválido: {s.sport} (use {', '.join(sorted(PLAN_SPORTS))})")
    if s.sport == "rest":
        s.kind = "descanso"
    if s.kind not in PLAN_KINDS:
        raise ValueError(f"tipo inválido: {s.kind} (use {', '.join(sorted(PLAN_KINDS))})")
    if s.target_hr_zone and s.target_hr_zone not in HR_ZONES:
        raise ValueError(f"zona inválida: {s.target_hr_zone} (use z1 a z5)")
    if s.target_rpe is not None and not 1 <= s.target_rpe <= 10:
        raise ValueError("esforço alvo vai de 1 a 10")
    lo, hi = s.target_pace_min_s_km, s.target_pace_max_s_km
    if lo and hi and lo > hi:
        raise ValueError("faixa de ritmo invertida: o mínimo (mais rápido) deve ser menor que o máximo")
    _check_steps(s.steps)


def _session_dict(s: PlannedSession) -> dict:
    d = {
        "id": s.id,
        "dia": s.day.isoformat(),
        "dia_semana": WEEKDAYS[s.day.weekday()],
        "esporte": s.sport,
        "tipo": s.kind,
        "descricao": s.description,
        "distancia_km": s.target_distance_km,
        "duracao_min": s.target_duration_min,
        "ritmo": (
            f"{pace_str(s.target_pace_min_s_km) or '-'} a {pace_str(s.target_pace_max_s_km) or '-'}"
            if s.target_pace_min_s_km or s.target_pace_max_s_km
            else None
        ),
        "zona_fc": s.target_hr_zone,
        "esforco": s.target_rpe,
        "notas": s.notes,
        "etapas": _steps_dict(s.steps) if s.steps else None,
        "status": s.status if s.status != "planejada" else None,
    }
    return {k: v for k, v in d.items() if v is not None}


def plan_dict(plan: TrainingPlan, conta: Conta, with_sessions: bool = True) -> dict:
    d = {
        "id": plan.id,
        "titulo": plan.title,
        "objetivo": plan.goal,
        "inicio": plan.start_date.isoformat(),
        "fim": plan.end_date.isoformat(),
        "status": plan.status,
        "substituido_por": plan.replaced_by,
        "conversa_id": plan.conversation_id,
        "notas": plan.notes,
        "criado": _local(plan.created_utc, conta),
    }
    d = {k: v for k, v in d.items() if v is not None}
    if with_sessions:
        d["sessoes"] = [_session_dict(s) for s in plan.sessions]
    return d


def create_plan(
    session: Session,
    conta: Conta,
    title: str,
    start: date,
    end: date,
    sessions: list[dict],
    goal: str | None = None,
    notes: str | None = None,
    conversation_id: int | None = None,
) -> dict:
    """Cria o plano e o torna o ativo; o ativo anterior fica "substituido" apontando para este."""
    if end < start:
        raise ValueError("o fim do plano é antes do início")
    if (end - start).days > 366:
        raise ValueError("plano com mais de um ano; divida em blocos")
    if not sessions:
        raise ValueError("plano sem sessões")
    now = datetime.now(UTC)
    plan = TrainingPlan(
        user_id=conta.user_id,
        created_utc=now,
        updated_utc=now,
        title=title.strip()[:200],
        goal=goal,
        start_date=start,
        end_date=end,
        status="ativo",
        notes=notes,
        conversation_id=conversation_id,
    )
    for raw in sessions:
        s = PlannedSession(status="planejada", **{k: raw.get(k) for k in SESSION_FIELDS})
        _check_session(s, plan)
        plan.sessions.append(s)
    previous = session.scalars(
        select(TrainingPlan).where(TrainingPlan.user_id == conta.user_id, TrainingPlan.status == "ativo")
    ).all()
    session.add(plan)
    session.flush()
    for p in previous:
        p.status, p.replaced_by, p.updated_utc = "substituido", plan.id, now
    session.flush()
    return plan_dict(plan, conta)


def active_plan(session: Session, conta: Conta) -> TrainingPlan | None:
    return session.scalar(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == conta.user_id, TrainingPlan.status == "ativo")
        .order_by(TrainingPlan.id.desc())
        .limit(1)
    )


def get_plan(session: Session, conta: Conta, plan_id: int | None) -> TrainingPlan:
    """Plano pelo id (só da conta), ou o ativo quando plan_id é None."""
    plan = active_plan(session, conta) if plan_id is None else session.get(TrainingPlan, plan_id)
    if plan is not None and plan.user_id != conta.user_id:
        plan = None
    if plan is None:
        raise ValueError("nenhum plano ativo" if plan_id is None else f"plano {plan_id} não existe")
    return plan


def list_plans(session: Session, conta: Conta, limit: int = 20) -> list[dict]:
    q = select(TrainingPlan).where(TrainingPlan.user_id == conta.user_id).order_by(TrainingPlan.id.desc()).limit(limit)
    return [plan_dict(p, conta, with_sessions=False) for p in session.scalars(q)]


def add_session(session: Session, conta: Conta, plan_id: int | None, data: dict) -> dict:
    plan = get_plan(session, conta, plan_id)
    s = PlannedSession(status="planejada", **{k: data.get(k) for k in SESSION_FIELDS})
    _check_session(s, plan)
    plan.sessions.append(s)
    plan.updated_utc = datetime.now(UTC)
    session.flush()
    return _session_dict(s)


def update_session(
    session: Session, conta: Conta, session_id: int, changes: dict, cancel: bool = False, reactivate: bool = False
) -> dict:
    """Ajuste pontual: muda só os campos presentes em `changes` (valor None limpa a meta)."""
    s = session.get(PlannedSession, session_id)
    if s is None or s.plan.user_id != conta.user_id:
        raise ValueError(f"sessão {session_id} não existe")
    for k, v in changes.items():
        if k not in SESSION_FIELDS:
            raise ValueError(f"campo desconhecido: {k}")
        setattr(s, k, v)
    if cancel:
        s.status = "cancelada"
    elif reactivate:
        s.status = "planejada"
    _check_session(s, s.plan)
    s.plan.updated_utc = datetime.now(UTC)
    session.flush()
    return _session_dict(s)


def update_plan(session: Session, conta: Conta, plan_id: int | None, changes: dict) -> dict:
    """Muda título, objetivo ou notas do plano (só os presentes em `changes`; None limpa objetivo e notas)."""
    plan = get_plan(session, conta, plan_id)
    for k, v in changes.items():
        if k not in ("title", "goal", "notes"):
            raise ValueError(f"campo desconhecido: {k}")
        if k == "title" and not v:
            raise ValueError("o plano precisa de um título")
        setattr(plan, k, v)
    plan.updated_utc = datetime.now(UTC)
    session.flush()
    return plan_dict(plan, conta, with_sessions=False)


def archive_plan(session: Session, conta: Conta, plan_id: int | None) -> dict:
    """Encerra o plano sem apagar (fica no histórico). Sem plano ativo até salvar outro."""
    plan = get_plan(session, conta, plan_id)
    plan.status, plan.updated_utc = "arquivado", datetime.now(UTC)
    session.flush()
    return plan_dict(plan, conta, with_sessions=False)


def link_plans_to_conversation(session: Session, conta: Conta, conversation_id: int, since: datetime) -> None:
    """Planos criados durante uma resposta do chat ficam ligados à conversa em que nasceram."""
    for p in session.scalars(
        select(TrainingPlan).where(
            TrainingPlan.user_id == conta.user_id,
            TrainingPlan.conversation_id.is_(None),
            TrainingPlan.created_utc >= since,
        )
    ):
        p.conversation_id = conversation_id


def _faixa_das_semanas(session: Session, conta: Conta, sessoes: list[Sessao], rep: dict, today: date) -> None:
    """Acrescenta a cada semana do relatório de aderência os km de corrida (feitos e previstos: feito mais o
    que falta do plano) e a faixa contra as 4 semanas anteriores. As semanas futuras entram com o planejado,
    e cada uma serve de base para as seguintes, como o plano foi pensado (decisão 2 da fase 10)."""
    tz = conta.tz
    semanas = rep["semanas"]
    if not semanas:
        return
    seg0 = date.fromisoformat(semanas[0]["semana"])
    since = datetime.combine(seg0 - timedelta(weeks=SEMANAS_BASE), datetime.min.time(), tzinfo=tz)
    km: dict[date, float] = defaultdict(float)
    for a in session.scalars(
        select(Activity).where(
            _meus(conta), Activity.sport == "run", Activity.start_utc >= since, Activity.possible_duplicate_of.is_(None)
        )
    ):
        d = a.start_utc.astimezone(tz).date()
        if d <= today:
            km[d - timedelta(days=d.weekday())] += (a.distance_m or 0) / 1000
    alvo = {s.id: s.target_distance_km or 0.0 for s in sessoes if s.sport == "run"}
    falta: dict[date, float] = defaultdict(float)
    for linha in rep["sessoes"]:
        if linha["status"] in ("futura", "pendente_hoje") and linha["sessao_id"] in alvo:
            d = date.fromisoformat(linha["dia"])
            falta[d - timedelta(days=d.weekday())] += alvo[linha["sessao_id"]]
    valores = [km[seg0 - timedelta(weeks=i)] for i in range(SEMANAS_BASE, 0, -1)]
    primeira = _primeira_corrida(session, conta)
    for w in semanas:
        seg = date.fromisoformat(w["semana"])
        f = faixa(
            valores[-SEMANAS_BASE:],
            km[seg],
            falta[seg],
            historico_suficiente=_tem_historico(primeira, seg),
            em_andamento=seg <= today <= seg + timedelta(days=6),
        )
        valores.append(f.previsto)
        w.update(
            km_corrida_feitos=round(f.feito, 1),
            km_corrida_previstos=round(f.previsto, 1),
            proporcao=f.proporcao,
            faixa=f.estado,
            faixa_km=[round(f.minimo, 1), round(f.maximo, 1)]
            if f.minimo is not None and f.maximo is not None
            else None,
        )


def _sessao_core(s: PlannedSession) -> Sessao:
    return Sessao(
        id=s.id,
        day=s.day,
        sport=s.sport,
        kind=s.kind,
        status=s.status,
        description=s.description,
        target_distance_km=s.target_distance_km,
        target_duration_min=s.target_duration_min,
        target_pace_min_s_km=s.target_pace_min_s_km,
        target_pace_max_s_km=s.target_pace_max_s_km,
        target_hr_zone=s.target_hr_zone,
        target_rpe=s.target_rpe,
        steps=s.steps,
    )


def _amostras_para_tiros(
    session: Session, conta: Conta, acts: list[Activity], sessoes: list[Sessao]
) -> dict[int, list[Amostra]]:
    """Amostras só dos treinos que podem cumprir sessões com tiros (mesmo esporte, até um dia de distância)."""
    tz = conta.tz
    alvos = {(s.sport, s.day + timedelta(days=d)) for s in sessoes if s.tem_tiros for d in (-1, 0, 1)}
    ids = [a.id for a in acts if (a.sport, a.start_utc.astimezone(tz).date()) in alvos]
    out: dict[int, list[Amostra]] = {i: [] for i in ids}
    if ids:
        rows = session.execute(
            select(Sample.activity_id, Sample.t_s, Sample.dist_m, Sample.hr)
            .where(Sample.activity_id.in_(ids), Sample.dist_m.is_not(None))
            .order_by(Sample.activity_id, Sample.t_s)
        )
        for aid, t, dist, hr in rows:
            if dist is not None:
                out[aid].append(Amostra(t, dist, hr))
    return out


def _relatorio_plano(session: Session, conta: Conta, plan: TrainingPlan, sessoes: list[Sessao], today: date) -> dict:
    """Aderência e faixa de cada semana para uma lista de sessões (as do banco ou uma versão simulada)."""
    tz = conta.tz
    lo = datetime.combine(plan.start_date - timedelta(days=1), datetime.min.time(), tzinfo=tz)
    hi = datetime.combine(plan.end_date + timedelta(days=2), datetime.min.time(), tzinfo=tz)
    acts = session.scalars(
        select(Activity).where(
            _meus(conta), Activity.start_utc >= lo, Activity.start_utc < hi, Activity.possible_duplicate_of.is_(None)
        )
    ).all()
    amostras = _amostras_para_tiros(session, conta, list(acts), sessoes)
    treinos = []
    for a in acts:
        km = a.distance_m / 1000 if a.distance_m else None
        treinos.append(
            Treino(
                id=a.id,
                day=a.start_utc.astimezone(tz).date(),
                sport=a.sport,
                name=a.name,
                distance_km=km,
                duration_min=a.moving_s / 60 if a.moving_s else None,
                pace_s_km=a.moving_s / km if km and a.moving_s and a.sport in ("run", "walk") else None,
                zones_s=a.hr_zones_s or {},
                rpe=a.rpe,
                amostras=amostras.get(a.id),
            )
        )
    rep = aderencia(sessoes, treinos, plan.start_date, plan.end_date, today)
    _faixa_das_semanas(session, conta, sessoes, rep, today)
    return rep


def plan_adherence(session: Session, conta: Conta, plan_id: int | None = None, today: date | None = None) -> dict:
    plan = get_plan(session, conta, plan_id)
    today = today or datetime.now(conta.tz).date()
    rep = _relatorio_plano(session, conta, plan, [_sessao_core(s) for s in plan.sessions], today)
    _, origem = resolve_fc_max(session, conta)
    out = {"plano": plan_dict(plan, conta, with_sessions=False), **rep}
    if origem == "estimada":
        out["observacao"] = "zonas de FC calculadas com FC máxima ESTIMADA"
    return out


# ---------- proposta de mudanças no plano feita pela IA no chat (fase 10, decisão 5) ----------

_CAMPOS_SESSAO = (*SESSION_FIELDS, "status")


def _copia_sessao(s: PlannedSession) -> PlannedSession:
    """Cópia solta (fora da sessão do banco): dá para mudar e validar sem gravar nada."""
    return PlannedSession(id=s.id, **{k: getattr(s, k) for k in _CAMPOS_SESSAO})


def _semana_resumo(w: dict) -> dict:
    return {
        "feito": w["km_corrida_feitos"],
        "previsto": w["km_corrida_previstos"],
        "proporcao": w["proporcao"],
        "estado": w["faixa"],
        "rotulo": ROTULO_FAIXA[w["faixa"]],
        "tom": TOM_FAIXA[w["faixa"]],
        "faixa_km": w["faixa_km"],
    }


def _json_mudancas(mudancas: dict) -> dict:
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in mudancas.items()}


def _de_json_mudancas(mudancas: dict) -> dict:
    return {k: date.fromisoformat(v) if k == "day" and v else v for k, v in mudancas.items()}


def propose_changes(
    session: Session,
    conta: Conta,
    plan_id: int | None,
    alteracoes: list[dict],
    novas: list[dict],
    resumo: str = "",
    today: date | None = None,
) -> dict:
    """Simula mudanças no plano SEM gravar: valida com as mesmas regras de update_session e add_session e calcula
    a faixa de cada semana afetada antes e depois. `alteracoes`: {"sessao_id", "mudancas" (campos de
    SESSION_FIELDS), "cancelar", "reativar"}; `novas`: sessões no formato de add_session.
    Devolve a proposta com o que for preciso para aplicar depois (`aplicar`)."""
    plan = get_plan(session, conta, plan_id)
    if plan.status != "ativo":
        raise ValueError("só dá para propor mudanças no plano ativo")
    today = today or datetime.now(conta.tz).date()
    if not alteracoes and not novas:
        raise ValueError("a proposta precisa de pelo menos uma mudança")
    originais = {s.id: s for s in plan.sessions}
    copias = {i: _copia_sessao(s) for i, s in originais.items()}
    itens: list[dict] = []
    dias: set[date] = set()
    for alt in alteracoes:
        sid = alt["sessao_id"]
        if sid not in copias:
            raise ValueError(f"sessão {sid} não é do plano ativo")
        s = copias[sid]
        for k, v in alt.get("mudancas", {}).items():
            if k not in SESSION_FIELDS:
                raise ValueError(f"campo desconhecido: {k}")
            setattr(s, k, v)
        if alt.get("cancelar"):
            s.status = "cancelada"
        elif alt.get("reativar"):
            s.status = "planejada"
        _check_session(s, plan)
        acao = "cancelar" if alt.get("cancelar") else "reativar" if alt.get("reativar") else "alterar"
        itens.append({"acao": acao, "antes": _session_dict(originais[sid]), "depois": _session_dict(s)})
        dias |= {originais[sid].day, s.day}
    for i, n in enumerate(novas, start=1):
        s = PlannedSession(id=-i, status="planejada", **{k: n.get(k) for k in SESSION_FIELDS})
        _check_session(s, plan)
        itens.append({"acao": "adicionar", "antes": None, "depois": _session_dict(s)})
        dias.add(s.day)

    antes = _relatorio_plano(session, conta, plan, [_sessao_core(s) for s in originais.values()], today)
    depois = _relatorio_plano(
        session,
        conta,
        plan,
        [_sessao_core(s) for s in copias.values()]
        + [
            _sessao_core(PlannedSession(id=-i, status="planejada", **{k: n.get(k) for k in SESSION_FIELDS}))
            for i, n in enumerate(novas, start=1)
        ],
        today,
    )
    segundas = sorted({d - timedelta(days=d.weekday()) for d in dias})
    por_semana_antes = {w["semana"]: w for w in antes["semanas"]}
    por_semana_depois = {w["semana"]: w for w in depois["semanas"]}
    semanas = [
        {
            "semana": seg.isoformat(),
            "antes": _semana_resumo(por_semana_antes[seg.isoformat()]),
            "depois": _semana_resumo(por_semana_depois[seg.isoformat()]),
        }
        for seg in segundas
        if seg.isoformat() in por_semana_depois
    ]
    return {
        "plano_id": plan.id,
        "resumo": resumo,
        "itens": sorted(itens, key=lambda x: x["depois"]["dia"]),
        "semanas": semanas,
        "estado": "pendente",
        "aplicar": {
            "alterar": [
                {
                    "sessao_id": alt["sessao_id"],
                    "mudancas": _json_mudancas(alt.get("mudancas", {})),
                    "cancelar": bool(alt.get("cancelar")),
                    "reativar": bool(alt.get("reativar")),
                }
                for alt in alteracoes
            ],
            "adicionar": [_json_mudancas({k: n.get(k) for k in SESSION_FIELDS}) for n in novas],
        },
    }


def proposal_public(proposta: dict) -> dict:
    """A proposta como o painel vê: sem o bloco interno `aplicar`."""
    return {k: v for k, v in proposta.items() if k != "aplicar"}


def decide_proposal(session: Session, conta: Conta, conversation_id: int, message_id: int, salvar: bool) -> dict:
    """Salva no plano (com update_session e add_session, tudo ou nada) ou descarta a proposta guardada na
    mensagem do chat. Só a dona da conversa decide, e só uma vez."""
    c = get_conversation(session, conta, conversation_id)
    m = session.get(ChatMessage, message_id)
    if c is None or m is None or m.conversation_id != c.id:
        raise LookupError("mensagem não encontrada")
    proposta = (m.meta or {}).get("proposta")
    if not proposta:
        raise LookupError("esta mensagem não tem proposta")
    if proposta.get("estado") != "pendente":
        raise ValueError(f"esta proposta já foi {'salva' if proposta.get('estado') == 'salva' else 'descartada'}")
    if salvar:
        plan = session.get(TrainingPlan, proposta["plano_id"])
        if plan is None or plan.user_id != conta.user_id or plan.status != "ativo":
            raise ValueError("o plano desta proposta não é mais o ativo; peça uma proposta nova no chat")
        aplicar = proposta["aplicar"]
        for alt in aplicar["alterar"]:
            s = session.get(PlannedSession, alt["sessao_id"])
            if s is None or s.plan_id != plan.id:
                raise ValueError(f"a sessão {alt['sessao_id']} não está mais no plano; peça uma proposta nova")
            update_session(
                session, conta, alt["sessao_id"], _de_json_mudancas(alt["mudancas"]), alt["cancelar"], alt["reativar"]
            )
        for n in aplicar["adicionar"]:
            add_session(session, conta, plan.id, _de_json_mudancas(n))
    m.meta = {**(m.meta or {}), "proposta": {**proposta, "estado": "salva" if salvar else "descartada"}}
    session.flush()
    return proposal_public(m.meta["proposta"])


# ---------- treinos enviados pelo app Android (ADR 0013) ----------


def receive_app_workouts(
    session: Session,
    conta: Conta,
    fonte: str,
    treinos: list[dict],
    apagados: list[str] | None = None,
    now: datetime | None = None,
) -> dict:
    """Grava os treinos lidos no celular, recalcula a carga e registra a sincronização da fonte.
    Devolve os treinos novos que não são duplicata (para a notificação)."""
    now = now or datetime.now(UTC)
    recebidos = [converter_treino_app(fonte, t) for t in treinos]
    rep = gravar_treinos_app(session, conta.user_id, recebidos, [(fonte, i) for i in apagados or []])
    rc = recompute(session, conta)
    novos = [
        activity_summary(a, conta)
        for a in session.scalars(
            select(Activity)
            .where(Activity.id.in_(rep["novos_ids"]), Activity.possible_duplicate_of.is_(None))
            .order_by(Activity.start_utc)
        )
    ]
    result = {
        "status": "ok",
        "fonte": fonte,
        "recebidos": len(recebidos),
        "novos": len(rep["novos_ids"]),
        "novos_duplicados": len(rep["novos_ids"]) - len(novos),
        "atualizados": rep["atualizados"],
        "apagados": rep["apagados"],
        "fc_max": rc["fc_max"],
        "fc_max_origem": rc["fc_max_origem"],
    }
    st = session.get(SyncState, (conta.user_id, fonte)) or SyncState(user_id=conta.user_id, source=fonte)
    session.add(st)
    st.last_attempt_utc = st.last_success_utc = now
    st.last_error, st.last_result = None, result
    return {**result, "treinos_novos": novos}


def reprocess_app_workouts(session: Session, conta: Conta) -> dict:
    """Refaz amostras, parciais e qualidade dos treinos vindos do app a partir das leituras guardadas
    (ex.: depois de corrigir o conversor). Não precisa reenviar nada do celular."""
    from .ingest.files import Point
    from .ingest.streams_store import save_streams
    from .ingest.treinos_app import FONTES, gps_valido, mesclar_proximos

    feitos = 0
    for a in session.scalars(select(Activity).where(_meus(conta), Activity.source.in_(FONTES))).all():
        amostras = session.scalars(select(Sample).where(Sample.activity_id == a.id).order_by(Sample.t_s)).all()
        if not amostras:
            continue
        pontos = [
            Point(
                time=a.start_utc + timedelta(seconds=s.t_s),
                lat=s.lat if gps_valido(s.lat, s.lon) else None,
                lon=s.lon if gps_valido(s.lat, s.lon) else None,
                ele=s.ele_m if gps_valido(s.lat, s.lon) else None,
                hr=s.hr_raw,
                cadence=s.cadence_spm,
                speed=s.speed_ms,
            )
            for s in amostras
        ]
        pontos = mesclar_proximos(pontos)
        save_streams(session, a, pontos, a.source)
        extra = dict(a.extra or {})
        extra["pontos_gps"] = sum(1 for p in pontos if p.lat is not None)
        a.extra = extra
        feitos += 1
    rc = recompute(session, conta)
    return {"reprocessados": feitos, "fc_max": rc["fc_max"]}


# --- App Android: atualização pelo próprio app (fase 7, etapa 4b) ---

APK_NOME = "pace-lab.apk"


def publish_app(settings: Settings, pasta_build: Path, now: datetime | None = None) -> dict:
    """Copia o APK do build do Gradle para a pasta do app e grava a versão (lida do `output-metadata.json`,
    que o Android Gradle Plugin escreve ao lado do APK). Não aceita versão menor que a já publicada."""
    meta_path = Path(pasta_build) / "output-metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"{meta_path} não existe; compile o app antes (gradlew assembleDebug)")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("applicationId") != "app.pacelab" or not meta.get("elements"):
        raise ValueError("o build não é do app Pace Lab")
    el = meta["elements"][0]
    apk = Path(pasta_build) / el["outputFile"]
    codigo = int(el["versionCode"])
    atual = app_version(settings)
    if atual and codigo < atual["codigo"]:
        raise ValueError(f"versão {codigo} é menor que a publicada ({atual['codigo']})")
    pasta = settings.app_dir
    pasta.mkdir(parents=True, exist_ok=True)
    dados = apk.read_bytes()
    (pasta / APK_NOME).write_bytes(dados)
    info = {
        "codigo": codigo,
        "nome": el.get("versionName"),
        "tamanho": len(dados),
        "sha256": hashlib.sha256(dados).hexdigest(),
        "publicado_em": (now or datetime.now(UTC)).astimezone(settings.tz).isoformat(timespec="minutes"),
    }
    (pasta / "versao.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def app_version(settings: Settings) -> dict | None:
    p = settings.app_dir / "versao.json"
    if not p.exists() or not (settings.app_dir / APK_NOME).exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def app_apk_path(settings: Settings) -> Path | None:
    p = settings.app_dir / APK_NOME
    return p if p.exists() else None
