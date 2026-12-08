"""Proteções antes do endereço público (fase 9, #5): cabeçalhos, limite de tamanho, sem documentação aberta e
registro dos eventos de conta."""

import logging

import pytest
from fastapi.testclient import TestClient

from treino.api.app import ORIGEM_APP, app
from treino.api.auth import mascarar
from treino.api.protecao import LIMITE_PADRAO, MB, limite_de
from treino.auth.limite import limite
from treino.config import get_settings

from apoio import TOKEN_DONO

A = {"Authorization": f"Bearer {TOKEN_DONO}"}
URL = "https://testserver"
SENHA = "corrida-no-parque-42"  # sintética


@pytest.fixture
def cli(db, monkeypatch):
    monkeypatch.setenv("CADASTRO_EMAILS", "ana@exemplo.com")
    get_settings.cache_clear()
    limite.zera()
    with TestClient(app, base_url=URL) as c:
        yield c
    limite.zera()


def test_cabecalhos_de_seguranca_na_api_e_no_painel(cli):
    for caminho in ("/api/health", "/", "/treinos/1"):
        h = cli.get(caminho).headers
        csp = h["content-security-policy"]
        assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
        # imagens só do próprio site e dos ladrilhos do mapa: uma imagem externa numa resposta da IA não carrega
        assert "img-src 'self' data: blob: https://tile.openstreetmap.org" in csp
        assert h["strict-transport-security"].startswith("max-age=")
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        # o OpenStreetMap bloqueia os ladrilhos sem Referer: same-origin ou no-referrer quebram o mapa
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"


def test_sem_documentacao_automatica_da_api(cli):
    for caminho in ("/api/docs", "/api/openapi.json", "/docs", "/openapi.json", "/redoc"):
        r = cli.get(caminho)
        assert "swagger" not in r.text.lower() and '"openapi"' not in r.text, caminho


def test_corpo_acima_do_limite_vira_413_legivel_pelo_app(cli):
    grande = b"x" * (LIMITE_PADRAO + 1)
    r = cli.post("/api/chat", content=grande, headers=A | {"Origin": ORIGEM_APP, "Content-Type": "application/json"})
    assert r.status_code == 413
    assert "1 MB" in r.json()["detail"]
    assert r.headers["access-control-allow-origin"] == ORIGEM_APP  # sem isso o app mostraria "sem conexão"
    assert "content-security-policy" in r.headers


def test_corpo_em_partes_sem_tamanho_tambem_e_contado(cli):
    def partes():
        for _ in range(3):
            yield b"x" * (LIMITE_PADRAO // 2)

    r = cli.post("/api/perfil/ajustes", content=partes(), headers=A | {"Content-Type": "application/json"})
    assert r.status_code == 413


def test_limites_por_rota():
    assert limite_de("/api/saude/treinos") == 32 * MB
    assert limite_de("/api/importar/strava") == 1024 * MB
    assert limite_de("/api/auth/entrar") == LIMITE_PADRAO


def test_envio_normal_continua_passando(cli):
    r = cli.post("/api/perfil/ajustes", json={"fc_repouso": 50}, headers=A)
    assert r.status_code == 200


def test_eventos_de_login_vao_para_o_registro_sem_senha(cli, caplog):
    cli.post("/api/auth/cadastro", json={"email": "ana@exemplo.com", "senha": SENHA})
    with caplog.at_level(logging.INFO, logger="uvicorn.error.conta"):
        cli.post("/api/auth/entrar", json={"email": "ana@exemplo.com", "senha": "errada-de-proposito"})
        cli.post("/api/auth/entrar", json={"email": "ana@exemplo.com", "senha": SENHA})
    textos = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error.conta"]
    falha = next(t for t in textos if "login falhou" in t)
    assert "a***@exemplo.com" in falha and "ana@" not in falha
    assert any(t.startswith("conta: login ip=") and "usuario=" in t for t in textos)
    assert not any(SENHA in t or "errada-de-proposito" in t for t in textos)
    assert [r.levelno for r in caplog.records if "login falhou" in r.getMessage()] == [logging.WARNING]


def test_mascarar_email():
    assert mascarar("ana@exemplo.com") == "a***@exemplo.com"
    assert mascarar("sem-arroba") == "***"


def test_comando_derruba_as_sessoes_e_troca_a_senha(cli):
    from typer.testing import CliRunner

    from treino.cli import app as comandos

    cli.post("/api/auth/cadastro", json={"email": "ana@exemplo.com", "senha": SENHA})
    entrou = cli.post("/api/auth/entrar", json={"email": "ana@exemplo.com", "senha": SENHA, "cliente": "app"}).json()
    sessao = {"Authorization": f"Bearer {entrou['acesso']}"}
    assert cli.get("/api/auth/eu", headers=sessao).status_code == 200

    nova = "trilha-na-serra-77"  # sintética
    r = CliRunner().invoke(comandos, ["derrubar-sessoes", "ANA@exemplo.com", "--nova-senha"], input=f"{nova}\n{nova}\n")
    assert r.exit_code == 0, r.output
    assert cli.get("/api/auth/eu", headers=sessao).status_code == 401
    assert cli.post("/api/auth/entrar", json={"email": "ana@exemplo.com", "senha": SENHA}).status_code == 401
    assert cli.post("/api/auth/entrar", json={"email": "ana@exemplo.com", "senha": nova}).status_code == 200
    # a outra conta (o dono) não foi afetada
    assert cli.get("/api/auth/eu", headers=A).status_code == 200

    assert CliRunner().invoke(comandos, ["derrubar-sessoes", "ninguem@exemplo.com"]).exit_code == 1
