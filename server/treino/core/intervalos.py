"""Tiros de um treino intervalado, achados no registro de velocidade (ADR 0022).

O Samsung Health não entrega as etapas do modo intervalado para outros apps, então os blocos rápidos são
procurados na distância acumulada das amostras. A régua é a meta de ritmo da sessão: conta como tiro o trecho
mais rápido que o ritmo mais lento aceito, com folga. Sem meta, só vale um contraste forte entre rápido e lento.

Cálculo puro: recebe listas e devolve dataclasses e dicts.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass

from .formato import pace_str

JANELA_S = 10  # meia janela da média móvel de velocidade
JUNTAR_S = 12  # trechos rápidos separados por menos que isso viram um só (oscilação do GPS)
# queda curta no meio do tiro (cruzamento, curva, GPS): junta se o trecho inteiro, com a queda, segue no ritmo
JUNTAR_QUEDA_S = 50  # a suavização alonga a queda em uns 16 s; recuperação de 1 min aparece como 72 s
MIN_DURACAO_S = 30
MIN_DISTANCIA_M = 100
FOLGA_LIMIAR = 1.12  # trecho até 12% mais lento que o ritmo mais lento aceito ainda conta como tiro (lento)
TOLERANCIA_RITMO_S = 5  # tiro a até 5 s/km fora da faixa ainda está no ritmo
TOLERANCIA_TAMANHO = 0.25  # tiro até 25% maior ou menor que o pedido (distância ou tempo) ainda vale
# sem meta de ritmo: o grupo rápido precisa ser bem mais rápido que o lento e ocupar menos da metade do treino
SEM_META_RAZAO = 1.4
CONTRASTE_MINIMO = 1.15  # abaixo disso os dois grupos são só oscilação de uma corrida contínua
SEM_META_FRACAO = 0.5


@dataclass
class Amostra:
    t_s: float
    dist_m: float
    fc: float | None = None


@dataclass
class TiroPedido:
    """Uma repetição pedida pelo plano (as etapas de tiros já expandidas)."""

    distancia_m: float | None = None
    duracao_s: float | None = None
    ritmo_min_s_km: float | None = None  # mais rápido aceito
    ritmo_max_s_km: float | None = None  # mais lento aceito


@dataclass
class Bloco:
    inicio_s: float
    duracao_s: float
    distancia_m: float
    fc_media: float | None

    @property
    def ritmo_s_km(self) -> float:
        return self.duracao_s / self.distancia_m * 1000


def pedidos_das_etapas(
    etapas: list[dict], ritmo_min_s_km: float | None = None, ritmo_max_s_km: float | None = None
) -> list[TiroPedido]:
    """Uma entrada por repetição das etapas de tiros; sem ritmo na etapa, vale a meta de ritmo da sessão."""
    out = []
    for e in etapas:
        if e.get("tipo") != "tiros":
            continue
        lo, hi = e.get("ritmo_min_s_km"), e.get("ritmo_max_s_km")
        if not lo and not hi:
            lo, hi = ritmo_min_s_km, ritmo_max_s_km
        km, minutos = e.get("distancia_km"), e.get("duracao_min")
        pedido = TiroPedido(km * 1000 if km else None, minutos * 60 if minutos else None, lo, hi)
        out += [pedido] * int(e.get("repeticoes") or 1)
    return out


def _velocidades(t: list[float], d: list[float]) -> list[float]:
    out = []
    for ti in t:
        a = bisect_left(t, ti - JANELA_S)
        b = min(bisect_left(t, ti + JANELA_S), len(t) - 1)
        dt = t[b] - t[a]
        out.append((d[b] - d[a]) / dt if dt > 0 else 0.0)
    return out


def _dois_grupos(v: list[float]) -> tuple[float, float]:
    """Centros do grupo lento e do rápido (k-médias em uma dimensão, ignorando paradas)."""
    xs = sorted(x for x in v if x > 0.5)
    if len(xs) < 10:
        return 0.0, 0.0
    lento, rapido = xs[len(xs) // 5], xs[int(len(xs) * 0.95)]
    for _ in range(30):
        meio = (lento + rapido) / 2
        a = [x for x in xs if x < meio]
        b = [x for x in xs if x >= meio]
        if not a or not b:
            break
        lento, rapido = sum(a) / len(a), sum(b) / len(b)
    return lento, rapido


def _trechos(t: list[float], rapido: list[bool]) -> list[tuple[int, int]]:
    trechos: list[list[int]] = []
    ini = None
    for i, r in enumerate(rapido):
        if r and ini is None:
            ini = i
        elif not r and ini is not None:
            trechos.append([ini, i - 1])
            ini = None
    if ini is not None:
        trechos.append([ini, len(rapido) - 1])
    juntos: list[list[int]] = []
    for tr in trechos:
        if juntos and t[tr[0]] - t[juntos[-1][1]] <= JUNTAR_S:
            juntos[-1][1] = tr[1]
        else:
            juntos.append(tr)
    return [(a, b) for a, b in juntos]


def _juntar_quedas(
    t: list[float], d: list[float], trechos: list[tuple[int, int]], limiar: float, maior: float
) -> list[tuple[int, int]]:
    """Junta dois trechos rápidos vizinhos separados por uma queda curta quando o conjunto, com a queda, ainda
    está acima da régua e não passa do `maior` tiro (o pedido ou, sem tamanho pedido, o maior trecho achado),
    com a tolerância. Um tiro partido ao meio cabe nesse tamanho; dois tiros com recuperação curta, não."""
    out: list[tuple[int, int]] = []
    for a, b in trechos:
        if out:
            a0, b0 = out[-1]
            dur, dist = t[b] - t[a0], d[b] - d[a0]
            curto = t[a] - t[b0] <= JUNTAR_QUEDA_S
            no_ritmo = dur > 0 and dist / dur >= limiar
            cabe = dist <= maior * (1 + TOLERANCIA_TAMANHO)
            if curto and no_ritmo and cabe:
                out[-1] = (a0, b)
                continue
        out.append((a, b))
    return out


def _parecido(b: Bloco, p: TiroPedido) -> float:
    """Quanto o bloco se afasta do tiro pedido (0 = igual); sem tamanho pedido, os maiores vêm primeiro."""
    if p.distancia_m:
        return abs(b.distancia_m - p.distancia_m) / p.distancia_m
    if p.duracao_s:
        return abs(b.duracao_s - p.duracao_s) / p.duracao_s
    return -b.distancia_m


def detectar_blocos(
    amostras: list[Amostra], pedidos: list[TiroPedido] | None = None, limitar: bool = True
) -> list[Bloco]:
    """Blocos rápidos em ordem de tempo. A meta de ritmo dos `pedidos` é a régua; com `limitar`, no máximo
    um bloco por tiro pedido."""
    pts = sorted((a for a in amostras if a.dist_m is not None), key=lambda a: a.t_s)
    if len(pts) < 30:
        return []
    t = [a.t_s for a in pts]
    d = [a.dist_m for a in pts]
    v = _velocidades(t, d)
    lentos = [p.ritmo_max_s_km or p.ritmo_min_s_km for p in pedidos or []]
    ritmo_max = max((x for x in lentos if x), default=None)
    lento, rapido = _dois_grupos(v)
    if ritmo_max:
        # a meta dá a régua; o meio entre o grupo lento e o rápido impede o aquecimento de virar tiro
        limiar = 1000 / (ritmo_max * FOLGA_LIMIAR)
        if lento and rapido >= lento * CONTRASTE_MINIMO:
            limiar = max(limiar, (lento + rapido) / 2)
    else:
        if not lento or rapido < lento * SEM_META_RAZAO:
            return []  # sem contraste: corrida contínua
        limiar = (lento + rapido) / 2
        if sum(x >= limiar for x in v) > SEM_META_FRACAO * len(v):
            return []
    trechos = _trechos(t, [x >= limiar for x in v])
    pedidas = [p.distancia_m for p in pedidos or [] if p.distancia_m]
    maior = max(pedidas, default=0) or max((d[b] - d[a] for a, b in trechos), default=0)
    trechos = _juntar_quedas(t, d, trechos, limiar, maior)
    blocos = []
    for a, b in trechos:
        dur, dist = t[b] - t[a], d[b] - d[a]
        if dur < MIN_DURACAO_S or dist < MIN_DISTANCIA_M:
            continue
        fc = [x.fc for x in pts[a : b + 1] if x.fc]
        blocos.append(Bloco(t[a], dur, dist, sum(fc) / len(fc) if fc else None))
    if limitar and pedidos and len(blocos) > len(pedidos):
        # o pedido mais comum serve de molde (pirâmides são raras); fica com os N mais parecidos
        molde = pedidos[0]
        blocos = sorted(sorted(blocos, key=lambda x: _parecido(x, molde))[: len(pedidos)], key=lambda x: x.inicio_s)
    return blocos


def _situacao(ritmo: float, p: TiroPedido) -> str:
    if p.ritmo_min_s_km and ritmo < p.ritmo_min_s_km - TOLERANCIA_RITMO_S:
        return "mais_rapido"
    if p.ritmo_max_s_km and ritmo > p.ritmo_max_s_km + TOLERANCIA_RITMO_S:
        return "mais_lento"
    return "dentro"


def _tamanho(b: Bloco, p: TiroPedido) -> str | None:
    feito, pedido = (b.distancia_m, p.distancia_m) if p.distancia_m else (b.duracao_s, p.duracao_s)
    if not pedido:
        return None
    if feito < pedido * (1 - TOLERANCIA_TAMANHO):
        return "curto"
    if feito > pedido * (1 + TOLERANCIA_TAMANHO):
        return "longo"
    return "ok"


def avaliar_tiros(blocos: list[Bloco], pedidos: list[TiroPedido]) -> dict:
    """Compara cada bloco com o tiro pedido na mesma posição.

    Um tiro está no alvo com o ritmo dentro da faixa e o tamanho perto do pedido; `ok` exige todos os tiros
    pedidos, todos no alvo.
    """
    tiros = []
    acertos = []
    for i, b in enumerate(blocos):
        p = pedidos[min(i, len(pedidos) - 1)] if pedidos else TiroPedido()
        tem_ritmo = p.ritmo_min_s_km or p.ritmo_max_s_km
        situacao = _situacao(b.ritmo_s_km, p) if tem_ritmo else None
        tamanho = _tamanho(b, p)
        acertos.append(situacao in ("dentro", None) and tamanho in ("ok", None))
        tiros.append(
            {
                "distancia_m": round(b.distancia_m),
                "duracao_s": round(b.duracao_s),
                "ritmo": pace_str(b.ritmo_s_km),
                "fc_media": round(b.fc_media) if b.fc_media else None,
                "situacao": situacao,
                "tamanho": tamanho,
                "no_alvo": acertos[-1],
            }
        )
    no_alvo = sum(acertos)
    p0 = pedidos[0] if pedidos else TiroPedido()
    alvo = (
        f"{pace_str(p0.ritmo_min_s_km) or '-'} a {pace_str(p0.ritmo_max_s_km) or '-'}"
        if p0.ritmo_min_s_km or p0.ritmo_max_s_km
        else None
    )
    return {
        "pedidos": len(pedidos),
        "feitos": len(tiros),
        "no_alvo": no_alvo,
        "alvo": alvo,
        "tiros": tiros,
        "ok": bool(tiros) and len(tiros) >= len(pedidos) and no_alvo == len(tiros),
    }


def analisar(
    amostras: list[Amostra],
    pedidos: list[TiroPedido],
    ritmo_min_s_km: float | None = None,
    ritmo_max_s_km: float | None = None,
) -> dict | None:
    """Tiros de um treino contra o que a sessão pede.

    Com `pedidos` (etapas da sessão), procura um bloco por tiro. Sem eles (sessão antiga, sem etapas), usa a
    meta de ritmo da sessão como molde e aceita quantos blocos houver. None quando não há amostras ou, sem
    etapas, nenhum bloco rápido: aí vale a comparação pela média do treino.
    """
    if not amostras:
        return None
    molde = TiroPedido(ritmo_min_s_km=ritmo_min_s_km, ritmo_max_s_km=ritmo_max_s_km)
    referencia = pedidos or ([molde] if ritmo_min_s_km or ritmo_max_s_km else [])
    blocos = detectar_blocos(amostras, referencia, limitar=bool(pedidos))
    if not blocos and not pedidos:
        return None
    r = avaliar_tiros(blocos, referencia)
    r["pedidos"] = len(pedidos)
    return r
