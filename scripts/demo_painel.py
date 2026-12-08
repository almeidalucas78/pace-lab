"""Banco de demonstração com dados inventados, para ver e fotografar o painel sem dados reais.

Cria `data/demo/demo.db` (fora do git) com uma conta, 16 semanas de corridas sintéticas num percurso
em volta de um parque público e um plano ativo. Uso, na raiz do repositório:

    .venv/Scripts/python.exe scripts/demo_painel.py
    DATABASE_URL=sqlite:///data/demo/demo.db .venv/Scripts/treino.exe api --porta 8010

Depois entre em http://127.0.0.1:8010 com demo@exemplo.com e a senha impressa no fim.
"""

from __future__ import annotations

import gzip
import io
import math
import os
import random
import sys
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BANCO = RAIZ / "data" / "demo" / "demo.db"
EMAIL = "demo@exemplo.com"
SENHA = "corrida-de-teste-2026"
CENTRO = (-23.5874, -46.6576)  # Parque Ibirapuera, lugar público
MESES = ["jan.", "fev.", "mar.", "abr.", "mai.", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."]
CABECALHO = (
    "ID da atividade,Data da atividade,Nome da atividade,Tipo de atividade,Tempo decorrido,Distância,"
    "Frequência cardíaca máxima,Nome do arquivo,Tempo decorrido,Tempo de movimentação,Distância,"
    "Cadência média,Frequência cardíaca média"
)
# tipo -> (ritmo base em s/km, FC base, km base)
TIPOS = {
    "Rodagem": (345, 148, 6.0),
    "Intervalado": (310, 160, 7.0),
    "Longão": (360, 150, 13.0),
    "Regenerativo": (390, 135, 4.5),
}


def data_strava(dt: datetime) -> str:
    return f"{dt.day} de {MESES[dt.month - 1]} de {dt.year}, {dt:%H:%M:%S}"


def gpx(inicio: datetime, km: float, ritmo: float, fc: float, intervalado: bool, rnd: random.Random) -> bytes:
    """Volta em torno do parque, um ponto a cada 2 s, com FC e ritmo variando."""
    passo_s = 2
    total_s = int(km * ritmo)
    raio_m = 900.0
    pts = []
    dist = 0.0
    for i in range(0, total_s, passo_s):
        fase = (i // 240) % 2 if intervalado else 0
        v = 1000 / ritmo * (1.12 if fase else 1.0) * (1 + rnd.uniform(-0.04, 0.04))
        dist += v * passo_s
        ang = dist / raio_m
        lat = CENTRO[0] + (raio_m * math.sin(ang)) / 111_320
        lon = CENTRO[1] + (raio_m * math.cos(ang)) / (111_320 * math.cos(math.radians(CENTRO[0])))
        alvo = fc + (14 if fase else 0) + min(i / 300, 1) * 6
        hr = int(alvo + rnd.uniform(-3, 3))
        ele = 745 + 6 * math.sin(ang * 3)
        t = (inicio + timedelta(seconds=i)).isoformat().replace("+00:00", "Z")
        pts.append(
            f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{ele:.1f}</ele><time>{t}</time>'
            f"<extensions><gpxtpx:TrackPointExtension><gpxtpx:hr>{hr}</gpxtpx:hr>"
            f"</gpxtpx:TrackPointExtension></extensions></trkpt>"
        )
    return (
        '<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1" '
        'xmlns:gpxtpx="http://www.garmin.com/xmlschemas/TrackPointExtension/v1" creator="demo">'
        f"<trk><trkseg>{''.join(pts)}</trkseg></trk></gpx>"
    ).encode()


def export_zip(hoje: date, rnd: random.Random) -> bytes:
    linhas = [CABECALHO]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        n = 0
        segunda = hoje - timedelta(days=hoje.weekday())
        for semana in range(16, -1, -1):
            base = segunda - timedelta(weeks=semana)
            fator = 0.75 if semana in (5, 11) else 1.0 + (16 - semana) * 0.015  # semanas leves
            for dia, tipo in ((1, "Intervalado"), (3, "Rodagem"), (5, "Longão"), (6, "Regenerativo")):
                d = base + timedelta(days=dia)
                if d >= hoje or (tipo == "Regenerativo" and rnd.random() < 0.4):
                    continue
                ritmo, fc, km = TIPOS[tipo]
                km = round(km * fator * rnd.uniform(0.92, 1.08), 2)
                inicio = datetime(d.year, d.month, d.day, 9, 50, tzinfo=UTC)  # 06:50 em São Paulo
                n += 1
                arq = f"activities/{n}.gpx.gz"
                z.writestr(arq, gzip.compress(gpx(inicio, km, ritmo, fc, tipo == "Intervalado", rnd)))
                tempo = int(km * ritmo)
                km_txt = f"{km:.2f}".replace(".", ",")
                linhas.append(
                    f'{n},"{data_strava(inicio)}",{tipo},Corrida,{tempo},"{km_txt}",'
                    f"{fc + 20},{arq},{tempo}.0,{tempo}.0,{km * 1000:.1f},84.0,{fc}.0"
                )
        z.writestr("activities.csv", "\n".join(linhas))
    return buf.getvalue()


def plano(hoje: date) -> dict:
    inicio = hoje - timedelta(days=hoje.weekday() + 7)
    fim = inicio + timedelta(weeks=6, days=-1)
    sessoes = []
    for semana in range(6):
        base = inicio + timedelta(weeks=semana)
        km = [6, 6.5, 7, 7.5, 5, 4][semana]
        longo = [12, 14, 15, 17, 10, 8][semana]
        sessoes += [
            {"day": base + timedelta(days=1), "sport": "run", "kind": "intervalado",
             "description": "5 x 1 km forte, 2 min trotando entre os tiros", "target_distance_km": 8,
             "target_pace_min_s_km": 285, "target_pace_max_s_km": 295, "target_hr_zone": "z4"},
            {"day": base + timedelta(days=2), "sport": "strength", "kind": "musculacao",
             "description": "Pernas e core", "target_duration_min": 45},
            {"day": base + timedelta(days=3), "sport": "run", "kind": "rodagem", "target_distance_km": km,
             "target_hr_zone": "z2"},
            {"day": base + timedelta(days=5), "sport": "run", "kind": "longao", "target_distance_km": longo,
             "target_hr_zone": "z2"},
        ]
    return {"title": "10 km em 50 min", "goal": "Correr 10 km em menos de 50 min", "start": inicio, "end": fim,
            "sessions": sessoes,
            "notes": "O volume sobe aos poucos, com uma semana leve na 5 e o polimento na 6. Os intervalados de "
                     "terça constroem o ritmo de prova; o longão de sábado segura a base em Z2."}


def main() -> None:
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    if BANCO.exists():
        BANCO.unlink()
    os.environ["DATABASE_URL"] = f"sqlite:///{BANCO.as_posix()}"
    sys.path.insert(0, str(RAIZ / "server"))
    from treino import services
    from treino.auth.contas import criar_usuario
    from treino.config import get_settings
    from treino.conta import da_conta
    from treino.db import init_db, session_scope
    from treino.ingest.strava_export import import_strava_export

    get_settings.cache_clear()
    init_db()
    rnd = random.Random(42)
    hoje = date.today()
    zpath = BANCO.parent / "export-demo.zip"
    zpath.write_bytes(export_zip(hoje, rnd))
    with session_scope() as s:
        u = criar_usuario(s, get_settings(), EMAIL, SENHA, "Demo", livre=True)
        u.fc_max, u.fc_repouso, u.timezone = 192, 52, "America/Sao_Paulo"
        s.flush()
        conta = da_conta(u)
        import_strava_export(s, conta.user_id, zpath)
        services.recompute(s, conta)
        p = plano(hoje)
        services.create_plan(s, conta, p["title"], p["start"], p["end"], p["sessions"], p["goal"], p["notes"])
    print(f"Banco: {BANCO}\nConta: {EMAIL}\nSenha: {SENHA}")


if __name__ == "__main__":
    main()
