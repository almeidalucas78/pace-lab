"""Banco dos testes: SQLite (padrão, rápido) ou Postgres, quando TESTE_POSTGRES_URL estiver definida (ADR 0015).

Postgres local: `docker compose -f infra/teste/docker-compose.yml up -d` e
`TESTE_POSTGRES_URL=postgresql+psycopg://teste:teste@127.0.0.1:55432/teste` (no CI, um serviço do GitHub Actions).
Cada teste recebe o banco zerado (o esquema `public` é apagado e recriado).
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine

POSTGRES = os.environ.get("TESTE_POSTGRES_URL", "")


def url_banco(tmp_path: Path, nome: str = "t.db") -> str:
    if not POSTGRES:
        return f"sqlite:///{tmp_path.as_posix()}/{nome}"
    eng = create_engine(POSTGRES)
    with eng.begin() as c:
        # Conexões que sobraram de testes anteriores seguram o esquema; derruba antes de apagar.
        c.exec_driver_sql(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = current_database() AND pid <> pg_backend_pid()"
        )
        c.exec_driver_sql("DROP SCHEMA IF EXISTS public CASCADE")
        c.exec_driver_sql("CREATE SCHEMA public")
    eng.dispose()
    return POSTGRES


# Sessão de login sintética do dono, para os testes chamarem a API sem passar pela tela de entrar.
TOKEN_DONO = "pla_teste-do-dono"


def entrar_dono(user_id: int) -> None:
    """Grava uma sessão válida por um dia cujo token de acesso é TOKEN_DONO (banco da sessão padrão)."""
    from datetime import UTC, datetime, timedelta

    from treino.auth.contas import hash_token
    from treino.db import session_scope
    from treino.db.models import AuthSession

    agora = datetime.now(UTC)
    with session_scope() as s:
        s.add(
            AuthSession(
                user_id=user_id,
                family="familia-teste-dono",
                access_hash=hash_token(TOKEN_DONO),
                access_expires_utc=agora + timedelta(days=1),
                refresh_hash=hash_token("plr_teste-do-dono"),
                refresh_expires_utc=agora + timedelta(days=1),
                device="testes",
                created_utc=agora,
            )
        )
