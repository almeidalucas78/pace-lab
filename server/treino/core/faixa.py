"""Faixa da semana e estado da forma (fase 10, decisões 2 e 3 em docs/fases/fase-10.md).

Faixa: a semana comparada com a média das 4 semanas anteriores. Proporção de 0,80 a 1,30 é "na faixa";
até 1,50 "no limite"; acima disso "fora da faixa"; abaixo de 0,80 "abaixo". Com menos de 4 semanas de
histórico não há faixa ("aprendendo"). Vale para km e para carga (TRIMP).

Forma: fitness menos fadiga, em cinco estados. Limites no costume do intervals.icu (conferido em fontes de
terceiros, 08/12/2026): abaixo de -30 sobrecarga; -30 a -10 treino produtivo; -10 a +5 equilibrado;
+5 a +20 descansado; acima de +20 destreinando.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FAIXA_BAIXA = 0.80
FAIXA_ALTA = 1.30
LIMITE = 1.50
SEMANAS_BASE = 4

EstadoFaixa = Literal["na_faixa", "no_limite", "fora_da_faixa", "abaixo", "em_andamento", "aprendendo"]
ROTULO_FAIXA: dict[str, str] = {
    "na_faixa": "Na faixa",
    "no_limite": "No limite",
    "fora_da_faixa": "Fora da faixa",
    "abaixo": "Abaixo",
    "em_andamento": "Em andamento",
    "aprendendo": "Aprendendo seu ritmo",
}

EstadoForma = Literal["sobrecarga", "treinando_forte", "equilibrado", "descansado", "destreinando"]
ROTULO_FORMA: dict[str, str] = {
    "sobrecarga": "Sobrecarga",
    "treinando_forte": "Treinando forte",
    "equilibrado": "Equilibrado",
    "descansado": "Descansado",
    "destreinando": "Destreinando",
}
# tom da cor no painel: bom, atencao, ruim ou abaixo
TOM_FAIXA: dict[str, str] = {
    "na_faixa": "bom",
    "no_limite": "atencao",
    "fora_da_faixa": "ruim",
    "abaixo": "abaixo",
    "em_andamento": "abaixo",
    "aprendendo": "abaixo",
}
TOM_FORMA: dict[str, str] = {
    "sobrecarga": "ruim",
    "treinando_forte": "bom",
    "equilibrado": "abaixo",
    "descansado": "bom",
    "destreinando": "atencao",
}


def estado_da_proporcao(proporcao: float) -> EstadoFaixa:
    """Classifica a proporção já arredondada a 2 casas (1,30 ainda está na faixa; 1,31 não)."""
    r = round(proporcao, 2)
    if r < FAIXA_BAIXA:
        return "abaixo"
    if r <= FAIXA_ALTA:
        return "na_faixa"
    if r <= LIMITE:
        return "no_limite"
    return "fora_da_faixa"


@dataclass(frozen=True)
class Faixa:
    estado: EstadoFaixa
    media: float | None  # média das 4 semanas anteriores
    minimo: float | None  # 0,80 x média
    maximo: float | None  # 1,30 x média
    feito: float
    previsto: float  # feito + o que falta do plano (igual ao feito sem plano)
    proporcao: float | None  # previsto / média
    proporcao_feito: float | None  # feito / média

    @property
    def rotulo(self) -> str:
        return ROTULO_FAIXA[self.estado]

    @property
    def tom(self) -> str:
        return TOM_FAIXA[self.estado]


def faixa(
    anteriores: list[float],
    feito: float,
    falta_planejado: float = 0.0,
    *,
    historico_suficiente: bool = True,
    em_andamento: bool = False,
) -> Faixa:
    """Faixa de um período (semana ou 7 dias) a partir dos valores dos 4 períodos anteriores.

    `em_andamento`: o período ainda não acabou; sem plano, ficar abaixo da faixa no meio da semana não é
    "abaixo", é "em andamento". Com plano, vale o total previsto.
    """
    previsto = feito + max(falta_planejado, 0.0)
    base = anteriores[-SEMANAS_BASE:]
    media = sum(base) / SEMANAS_BASE if len(base) == SEMANAS_BASE else 0.0
    if not historico_suficiente or media <= 0:
        return Faixa("aprendendo", None, None, None, feito, previsto, None, None)
    proporcao = previsto / media
    estado = estado_da_proporcao(proporcao)
    if estado == "abaixo" and em_andamento and falta_planejado <= 0:
        estado = "em_andamento"
    return Faixa(
        estado=estado,
        media=media,
        minimo=FAIXA_BAIXA * media,
        maximo=FAIXA_ALTA * media,
        feito=feito,
        previsto=previsto,
        proporcao=round(proporcao, 2),
        proporcao_feito=round(feito / media, 2),
    )


def estado_da_forma(forma: float) -> EstadoForma:
    """Forma (fitness menos fadiga) em um dos cinco estados; limites de baixo inclusos na faixa de cima."""
    if forma < -30:
        return "sobrecarga"
    if forma < -10:
        return "treinando_forte"
    if forma < 5:
        return "equilibrado"
    if forma <= 20:
        return "descansado"
    return "destreinando"
