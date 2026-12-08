"""Erro inesperado na API: 500 em JSON que o app consegue ler (CORS), sem detalhe interno na resposta."""

from fastapi.testclient import TestClient

from treino import services
from treino.api.app import ORIGEM_APP, app


def test_excecao_vira_500_com_cors_para_o_app(db, monkeypatch):
    def quebra(*_a, **_k):
        raise ZeroDivisionError("float division by zero")

    monkeypatch.setattr(services, "weekly_summary", quebra)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/weeks", headers={"Authorization": "Bearer pla_teste-do-dono", "Origin": ORIGEM_APP})
    assert r.status_code == 500
    assert r.json() == {"detail": "erro interno no servidor"}  # nada de "division by zero" para fora
    assert r.headers["access-control-allow-origin"] == ORIGEM_APP  # sem isso o app via "fora do ar"


def test_respostas_normais_seguem_iguais(db):
    with TestClient(app) as c:
        r = c.get("/api/health", headers={"Origin": ORIGEM_APP})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == ORIGEM_APP
