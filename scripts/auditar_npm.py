"""Auditoria das ferramentas de build do painel (CI): falha em alerta alto ou crítico, menos as exceções com prazo.

Uso (na pasta web): npm audit --json | python ../scripts/auditar_npm.py

Exceções existem só enquanto a correção não tem as duas semanas de idade que o projeto pede para uma versão nova.
Cada uma tem motivo e prazo; passado o prazo, o alerta volta a falhar o CI.
"""

from __future__ import annotations

import json
import sys
from datetime import date

GRAVES = {"high", "critical"}

# pacote: (válida até, motivo)
EXCECOES: dict[str, tuple[date, str]] = {
    "tar": (
        date(2026, 12, 16),
        "via @capacitor/cli (pede tar ^7); correções no tar 8.x de 30/11 a 02/12; só compila o app no PC e no CI. "
        "Em 16/12: versão nova do @capacitor/cli ou override do tar 8 no package.json.",
    ),
    "cross-spawn": (
        date(2026, 12, 16),
        "via @capacitor/cli (@ionic/utils-subprocess); correção 7.1.x de 29/11; só roda ao compilar o app.",
    ),
}


def main() -> int:
    hoje = date.today()
    dados = json.load(sys.stdin)
    falhas, ignorados = [], []
    for nome, v in sorted(dados.get("vulnerabilities", {}).items()):
        if v.get("severity") not in GRAVES:
            continue
        excecao = EXCECOES.get(nome)
        if excecao and hoje <= excecao[0]:
            ignorados.append(f"{nome} ({v['severity']}): ignorado até {excecao[0]:%d/%m/%Y}. {excecao[1]}")
        else:
            falhas.append(f"{nome} ({v['severity']}), versões {v.get('range')}")
    for linha in ignorados:
        print(f"aviso: {linha}")
    for linha in falhas:
        print(f"FALHOU: {linha}")
    if falhas:
        return 1
    print("Sem alertas graves fora das exceções.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
