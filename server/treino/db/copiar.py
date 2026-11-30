"""Cópia do banco do PC (SQLite) para o banco do servidor (Postgres), fase 9, etapa 5 (#9).

Copia todas as tabelas com os mesmos ids, numa transação só, e confere linha a linha antes de gravar: cada tabela
tem uma impressão digital (SHA-256 dos valores, em ordem de chave) que precisa ser igual nos dois bancos. Se algo
não bater, nada é gravado. Sessões de login e passos de login em andamento não vêm: são do PC e entra-se de novo.
O destino precisa estar vazio e na mesma migração do Alembic que a origem.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy import Connection, Engine, Row, Table, func, select, text

from .models import Base

FORA = {"auth_sessions", "auth_pending"}  # login do PC não vale no servidor
LOTE = 2000


class ErroCopia(Exception):
    """Cópia recusada ou que não bateu; nada foi gravado no destino."""


@dataclass
class Relatorio:
    linhas: dict[str, int] = field(default_factory=dict)
    km_por_ano: dict[str, float] = field(default_factory=dict)  # "2026 run" -> km
    treinos_por_ano: dict[str, int] = field(default_factory=dict)
    carga_total: float = 0.0
    contas: list[str] = field(default_factory=list)

    def texto(self) -> str:
        partes = ["Linhas por tabela:"]
        partes += [f"  {t}: {n}" for t, n in self.linhas.items()]
        partes.append("Treinos e km por ano e esporte:")
        partes += [
            f"  {k}: {self.treinos_por_ano[k]} treinos, {self.km_por_ano[k]:.1f} km" for k in sorted(self.km_por_ano)
        ]
        partes.append(f"Carga (TRIMP) somada: {self.carga_total:.1f}")
        partes.append(f"Contas: {', '.join(self.contas)}")
        return "\n".join(partes)


def tabelas() -> list[Table]:
    return [t for t in Base.metadata.sorted_tables if t.name not in FORA]


def _versao(conn: Connection) -> str | None:
    try:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:
        return None


def _normal(v: Any) -> Any:
    """Valor comparável entre SQLite e Postgres (datas em ISO, JSON com chaves ordenadas)."""
    if isinstance(v, datetime | date):
        return v.isoformat()
    if isinstance(v, dict | list):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)
    if isinstance(v, bytes):
        return v.hex()
    return v


def _linhas(conn: Connection, t: Table) -> Iterator[Row[Any]]:
    ordem = list(t.primary_key.columns) or list(t.columns)
    yield from conn.execute(select(t).order_by(*ordem)).yield_per(LOTE)


def impressao(conn: Connection, t: Table) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    for linha in _linhas(conn, t):
        h.update(repr(tuple(_normal(v) for v in linha)).encode())
        n += 1
    return n, h.hexdigest()


def relatorio(conn: Connection) -> Relatorio:
    from .models import Activity, DailyLoad, User

    r = Relatorio()
    for t in Base.metadata.sorted_tables:
        r.linhas[t.name] = conn.execute(select(func.count()).select_from(t)).scalar_one()
    km: dict[str, float] = defaultdict(float)
    n: dict[str, int] = defaultdict(int)
    for inicio, esporte, dist in conn.execute(select(Activity.start_utc, Activity.sport, Activity.distance_m)):
        chave = f"{inicio.year} {esporte}"
        km[chave] += (dist or 0) / 1000
        n[chave] += 1
    r.km_por_ano, r.treinos_por_ano = dict(km), dict(n)
    r.carga_total = conn.execute(select(func.coalesce(func.sum(DailyLoad.trimp), 0.0))).scalar_one()
    r.contas = list(conn.execute(select(User.email).order_by(User.id)).scalars())
    return r


def _acertar_sequencias(conn: Connection) -> None:
    """No Postgres, ids copiados não avançam o contador: o próximo id novo precisa vir depois do maior."""
    if conn.dialect.name != "postgresql":
        return
    for t in Base.metadata.sorted_tables:
        pk = list(t.primary_key.columns)
        if len(pk) != 1 or not pk[0].autoincrement or pk[0].type.python_type is not int:
            continue
        seq = conn.execute(text("SELECT pg_get_serial_sequence(:t, :c)"), {"t": t.name, "c": pk[0].name}).scalar()
        if seq:
            conn.execute(
                text(f'SELECT setval(:s, COALESCE((SELECT MAX("{pk[0].name}") FROM "{t.name}"), 0) + 1, false)'),
                {"s": seq},
            )


def _copiar_tabela(src: Connection, dst: Connection, t: Table) -> None:
    """Copia em lotes. Referência à própria tabela (plano que aponta para o plano que o substituiu, de id maior)
    entra vazia e é preenchida no fim, porque o Postgres confere a chave estrangeira a cada linha."""
    proprias = [fk.parent.name for fk in t.foreign_keys if fk.column.table is t]
    adiadas: list[dict] = []
    lote: list[dict] = []
    for linha in _linhas(src, t):
        valores = dict(linha._mapping)
        for col in proprias:
            if valores[col] is not None:
                adiadas.append({"_id": valores["id"], "_col": col, "_valor": valores[col]})
                valores[col] = None
        lote.append(valores)
        if len(lote) >= LOTE:
            dst.execute(t.insert(), lote)
            lote = []
    if lote:
        dst.execute(t.insert(), lote)
    for a in adiadas:
        dst.execute(t.update().where(t.c.id == a["_id"]).values({a["_col"]: a["_valor"]}))


def copiar(origem: Engine, destino: Engine) -> Relatorio:
    """Copia origem para destino e devolve o relatório do destino. Levanta ErroCopia sem gravar nada se recusar."""
    with origem.connect() as src, destino.begin() as dst:
        v_src, v_dst = _versao(src), _versao(dst)
        if v_src is None or v_src != v_dst:
            raise ErroCopia(f"versões do banco diferentes: origem {v_src}, destino {v_dst}; atualize os dois")
        ocupadas = [
            t.name for t in Base.metadata.sorted_tables if dst.execute(select(func.count()).select_from(t)).scalar_one()
        ]
        if ocupadas:
            raise ErroCopia(f"o destino não está vazio ({', '.join(ocupadas)}); a cópia só entra num banco novo")

        for t in tabelas():
            _copiar_tabela(src, dst, t)
        _acertar_sequencias(dst)

        diferentes = [t.name for t in tabelas() if impressao(src, t) != impressao(dst, t)]
        if diferentes:
            raise ErroCopia(f"conferência falhou em {', '.join(diferentes)}; nada foi gravado")
        r_src, r_dst = relatorio(src), relatorio(dst)
        for nome in FORA:
            r_src.linhas[nome] = r_dst.linhas[nome] = 0
        if (r_src.linhas, r_src.km_por_ano, r_src.treinos_por_ano, r_src.contas) != (
            r_dst.linhas,
            r_dst.km_por_ano,
            r_dst.treinos_por_ano,
            r_dst.contas,
        ) or abs(r_src.carga_total - r_dst.carga_total) > 1e-6:
            raise ErroCopia("totais diferentes entre origem e destino; nada foi gravado")
        return r_dst
