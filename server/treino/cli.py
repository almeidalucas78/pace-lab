"""Comandos de linha: treino --help"""

from __future__ import annotations

import json
from pathlib import Path

import typer

from . import services
from .config import ROOT, get_settings
from .db import init_db, session_scope

app = typer.Typer(add_completion=False, help="Painel de treinos: importação, métricas e API.")


def _print(obj) -> None:
    typer.echo(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _dono(s):
    """Os comandos no PC agem na conta do dono (a primeira do banco; ADR 0018)."""
    from .conta import SemConta, do_dono

    try:
        return do_dono(s)
    except SemConta as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        raise typer.Exit(1) from e


@app.command()
def init():
    """Cria o banco de dados (seguro rodar de novo)."""
    init_db()
    typer.echo(f"Banco pronto em {get_settings().database_url}")


@app.command("criar-usuario")
def criar_usuario(
    email: str = typer.Argument(..., help="e-mail da conta"),
    nome: str = typer.Option("", help="nome para mostrar"),
    sem_senha: bool = typer.Option(False, "--sem-senha", help="conta só para entrar com o Google"),
):
    """Cria uma conta (sem passar pela lista de cadastro; quem roda tem o PC ou o servidor). Se houver a conta
    provisória do dono (criada pela migração 0006), ela é assumida por este e-mail, com os dados antigos."""
    from .auth.contas import ErroConta, assumir_provisoria
    from .auth.contas import criar_usuario as criar

    senha = None if sem_senha else typer.prompt("Senha", hide_input=True, confirmation_prompt="Repita a senha")
    init_db()
    try:
        with session_scope() as s:
            u = assumir_provisoria(s, email, senha, nome)
            if u is not None:
                typer.echo(f"Conta provisória {u.id} (com os dados antigos) agora é de {u.email}")
            else:
                u = criar(s, get_settings(), email, senha, nome, livre=True)
                typer.echo(f"Conta {u.id} criada: {u.email}")
    except ErroConta as e:
        typer.echo(f"Erro: {e}", err=True)
        raise typer.Exit(1) from e


@app.command("derrubar-sessoes")
def derrubar_sessoes(
    email: str = typer.Argument(..., help="e-mail da conta"),
    nova_senha: bool = typer.Option(False, "--nova-senha", help="também define uma senha nova (pede no terminal)"),
):
    """Tira o acesso de todos os aparelhos da conta (runbook docs/runbooks/derrubar-sessoes.md). Para quando a
    pessoa não consegue entrar no painel para usar "Sair de todos os aparelhos" (ex.: alguém trocou a senha)."""
    from sqlalchemy import select

    from .auth import senhas
    from .auth.contas import log, normaliza_email, revogar_todas
    from .db.models import User

    senha = typer.prompt("Senha nova", hide_input=True, confirmation_prompt="Repita a senha") if nova_senha else None
    if senha is not None and (motivo := senhas.problema(senha)):
        typer.secho(motivo, fg=typer.colors.RED, err=True)
        raise typer.Exit(1)
    init_db()
    with session_scope() as s:
        u = s.scalar(select(User).where(User.email == normaliza_email(email)))
        if u is None:
            typer.secho(f"nenhuma conta com o e-mail {email}", fg=typer.colors.RED, err=True)
            raise typer.Exit(1)
        revogar_todas(s, u.id, "comando")
        if senha is not None:
            u.password_hash = senhas.gerar_hash(senha)
        log.warning("conta: sessões derrubadas pelo comando usuario=%s senha_nova=%s", u.id, senha is not None)
        typer.echo(f"Sessões da conta {u.id} derrubadas" + (" e senha trocada" if senha is not None else ""))


@app.command("ajustar-conta")
def ajustar_conta(
    fc_max: int = typer.Option(None, help="FC máxima medida, em bpm (0 = voltar a estimar pelos treinos)"),
    fc_repouso: int = typer.Option(None, help="FC de repouso, em bpm (0 = apagar)"),
    fuso: str = typer.Option(None, help="fuso horário, ex.: America/Sao_Paulo"),
):
    """Ajusta FC máxima, FC de repouso e fuso da conta do dono e recalcula zonas e carga."""
    init_db()
    with session_scope() as s:
        try:
            p = services.ajustar_conta(s, _dono(s), fc_max, fc_repouso, fuso)
        except ValueError as e:
            typer.secho(str(e), fg=typer.colors.RED, err=True)
            raise typer.Exit(1) from e
    typer.echo(f"FC máxima: {p['fc_max']} ({p['fc_max_origem']}); FC de repouso: {p['fc_repouso']}; fuso: {p['fuso']}")


@app.command("importar-strava")
def importar_strava(
    caminho: Path = typer.Argument(..., help="Pasta descompactada do export do Strava ou o arquivo .zip"),
    sem_arquivos: bool = typer.Option(False, help="Importa só o activities.csv, sem ler os arquivos dos treinos"),
):
    """Importa (ou atualiza) todo o histórico do export do Strava e recalcula as métricas."""
    init_db()
    with typer.progressbar(length=1, label="Importando") as bar:
        state = {"total": None}

        def progress(n, total):
            if state["total"] is None:
                state["total"] = total
                bar.length = total
            bar.update(1)

        with session_scope() as s:
            conta = _dono(s)
            rep = services.importar_strava(s, conta, caminho, with_streams=not sem_arquivos, progress=progress)
    _print(rep)
    rc = rep["recalculo"]
    if rc["fc_max_origem"] == "estimada":
        typer.secho(
            f"\nAtenção: FC máxima ESTIMADA em {rc['fc_max']:.0f} bpm a partir dos seus treinos. "
            "Zonas e carga dependem dela; se tiver um valor medido, rode "
            "`treino ajustar-conta --fc-max N`.",
            fg=typer.colors.YELLOW,
        )


@app.command("copiar-banco")
def copiar_banco(
    origem: Path = typer.Argument(..., help="Cópia do banco do PC (treino.db), feita com o banco fechado"),
):
    """Copia o banco do PC para o banco configurado (o Postgres do servidor), conferindo linha a linha (#9)."""
    from .db.copiar import ErroCopia, copiar
    from .db.session import get_engine

    if not origem.is_file():
        typer.echo(f"Arquivo não encontrado: {origem}")
        raise typer.Exit(1)
    init_db()  # destino na migração mais nova
    fonte = get_engine.__wrapped__(f"sqlite:///{origem.resolve().as_posix()}")
    try:
        rel = copiar(fonte, get_engine())
    except ErroCopia as e:
        typer.echo(f"Cópia recusada: {e}")
        raise typer.Exit(1) from e
    finally:
        fonte.dispose()
    typer.echo(rel.texto())
    typer.echo("Tudo conferido: cada tabela é igual nos dois bancos.")


@app.command()
def recalcular():
    """Recalcula duplicatas, zonas, carga e fitness/fadiga/forma (use após mudar FC_MAX)."""
    with session_scope() as s:
        _print(services.recompute(s, _dono(s)))


@app.command()
def resumo(semanas: int = typer.Option(8, help="Quantas semanas mostrar")):
    """Visão geral e volume semanal de corrida."""
    with session_scope() as s:
        conta = _dono(s)
        _print(services.overview(s, conta))
        typer.echo("\nCorrida por semana (segunda a domingo):")
        for w in services.weekly_summary(s, conta, weeks=semanas):
            typer.echo(
                f"  {w['semana']}  {w['treinos']} treino(s)  {w['km']:5.1f} km  "
                f"ritmo {w['ritmo_medio'] or '-':>9}  maior {w['maior_treino_km']:4.1f} km  carga {w['carga']}"
            )
        load = services.load_series(s, conta, days=1)
        if load:
            d = load[-1]
            typer.echo(f"\nHoje: fitness {d['fitness']}  fadiga {d['fadiga']}  forma {d['forma']}")


@app.command()
def atividades(
    esporte: str = typer.Option("run", help="run, walk, ride, strength, workout ou 'todos'"), limite: int = 10
):
    """Lista os treinos mais recentes."""
    with session_scope() as s:
        rows = services.list_activities(s, _dono(s), None if esporte == "todos" else esporte, limite)
    for r in rows:
        typer.echo(
            f"#{r['id']:<4} {r['data'][:16]}  {r['esporte']:<8} {r['distancia_km'] or 0:6.2f} km  "
            f"{r['ritmo'] or '':>9}  FC {r['fc_media'] or '-'}  carga {r['carga'] or '-'}  {r['nome'] or ''}"
        )


@app.command()
def atividade(id: int):
    """Detalhe de um treino: parciais por km, zonas e qualidade dos dados."""
    with session_scope() as s:
        d = services.activity_detail(s, _dono(s), id)
    if d is None:
        raise typer.Exit(code=1)
    _print(d)


@app.command()
def fc():
    """Mostra a FC máxima usada nos cálculos e de onde ela veio."""
    with session_scope() as s:
        v, src = services.resolve_fc_max(s, _dono(s))
    typer.echo(f"FC máxima: {v} ({src})")


@app.command("publicar-app")
def publicar_app(
    pasta: Path = typer.Argument(
        ROOT / "android/app/build/outputs/apk/debug", help="Pasta do build com o APK e o output-metadata.json"
    ),
):
    """Publica o APK compilado para o app no celular oferecer a atualização (fase 7)."""
    try:
        _print(services.publish_app(get_settings(), pasta))
    except (FileNotFoundError, ValueError) as e:
        typer.echo(f"Erro: {e}")
        raise typer.Exit(1) from e


@app.command("reprocessar-app")
def reprocessar_app():
    """Refaz parciais, mapa e zonas dos treinos vindos do app (Samsung Health) com o conversor atual."""
    init_db()
    with session_scope() as s:
        _print(services.reprocess_app_workouts(s, _dono(s)))


@app.command("status-sync")
def status_sync():
    """Mostra quando o app enviou treinos pela última vez e se deu erro."""
    init_db()
    with session_scope() as s:
        _print(services.sync_status(s, _dono(s)))


STATUS_SESSAO = {
    "feita": "ok",
    "feita_outro_dia": "ok*",
    "perdida": "X",
    "futura": "..",
    "pendente_hoje": "hoje",
    "cancelada": "cancel",
    "descanso": "desc",
}


@app.command()
def plano(
    id: int = typer.Argument(None, help="id do plano (padrão: o ativo)"),
    listar: bool = typer.Option(False, "--listar", help="Mostra o histórico de planos"),
):
    """Plano de treino com a situação de cada sessão (ok* = feita em dia vizinho, X = perdida)."""
    init_db()
    with session_scope() as s:
        conta = _dono(s)
        if listar:
            for p in services.list_plans(s, conta):
                typer.echo(f"#{p['id']:<3} {p['inicio']} a {p['fim']}  {p['status']:<11} {p['titulo']}")
            return
        try:
            rep = services.plan_adherence(s, conta, id)
            metas = {x["id"]: x for x in services.plan_dict(services.get_plan(s, conta, id), conta)["sessoes"]}
        except ValueError as e:
            typer.secho(str(e), fg=typer.colors.YELLOW)
            raise typer.Exit(code=1) from e
    p, r = rep["plano"], rep["resumo"]
    typer.echo(f"{p['titulo']} ({p['inicio']} a {p['fim']}, {p['status']})")
    if p.get("objetivo"):
        typer.echo(f"Objetivo: {p['objetivo']}")
    for l in rep["sessoes"]:
        m = metas[l["sessao_id"]]
        alvo = ", ".join(
            str(v)
            for v in (
                f"{m['distancia_km']} km" if m.get("distancia_km") else None,
                f"{m['duracao_min']:.0f} min" if m.get("duracao_min") else None,
                m.get("ritmo"),
                m.get("zona_fc"),
            )
            if v
        )
        feito = ""
        if "treino_id" in l:
            feito = f"  -> treino #{l['treino_id']}" + (
                "" if l.get("no_alvo") is None else (" no alvo" if l["no_alvo"] else " fora do alvo")
            )
        typer.echo(f"  {l['dia']} {m['dia_semana']}  {STATUS_SESSAO[l['status']]:<6} {l['tipo']:<12} {alvo}{feito}")
    for ex in rep["extras"]:
        typer.echo(f"  {ex['dia']}      extra  {ex['esporte']:<12} treino #{ex['treino_id']} {ex.get('nome') or ''}")
    if r["sessoes_vencidas"]:
        typer.echo(
            f"\nFeitas {r['feitas']} de {r['sessoes_vencidas']} ({r['pct_feitas']}%), "
            f"{r['feitas_no_alvo']} no alvo; {r['futuras']} por vir; {r['extras']} extra(s)."
        )
    if rep.get("observacao"):
        typer.secho(rep["observacao"], dim=True)


@app.command()
def chat(
    provedor: str = typer.Option(None, help="claude ou gemini (padrão: IA_PROVEDOR do .env)"),
    conversa: int = typer.Option(None, help="id de uma conversa para continuar"),
):
    """Conversa com o treinador (IA) no terminal. Linha vazia ou 'sair' encerra."""
    import asyncio

    from .ia.chat import conversar
    from .ia.provedores import ErroIA

    init_db()
    while True:
        try:
            msg = input("\nvocê> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if msg.lower() in ("", "sair"):
            break
        try:
            r = asyncio.run(conversar(msg, conversa, provedor))
        except ErroIA as e:
            typer.secho(f"Erro: {e}", fg=typer.colors.RED)
            continue
        conversa = r["conversa_id"]
        if r["ferramentas"]:
            typer.secho(f"[{r['provedor']} consultou: {', '.join(r['ferramentas'])}]", dim=True)
        typer.echo(f"\ntreinador> {r['resposta']}")
    if conversa:
        typer.echo(f"\nConversa {conversa} salva. Para continuar: treino chat --conversa {conversa}")


@app.command()
def mcp(
    http: bool = typer.Option(False, help="Serve por HTTP em vez de stdio"),
    porta: int = typer.Option(8001, help="Porta do modo HTTP"),
):
    """Servidor MCP com as ferramentas de treino (Claude Desktop, Claude Code, agy)."""
    import logging

    from .ia.mcp_server import criar_servidor

    logging.basicConfig(level=logging.WARNING)  # stdio: nada pode ir para o stdout além do protocolo
    init_db()
    servidor = criar_servidor()
    if http:
        servidor.run(transport="streamable-http", host="127.0.0.1", port=porta)
    else:
        servidor.run()


def _porta_ocupada(host: str, porta: int) -> str | None:
    """Explica quem está na porta, ou None se ela está livre."""
    import socket

    import httpx

    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex((host, porta)) != 0:
            return None
    base = f"http://{host}:{porta}"
    try:
        if httpx.get(f"{base}/api/health", timeout=2).status_code == 200:
            return "o Treino já está aberto nessa porta (outra janela ou processo)."
        if httpx.get(f"{base}/health", timeout=2).status_code == 200:
            return "um Treino de versão antiga (de antes do painel) está rodando nessa porta."
    except httpx.HTTPError:
        pass
    return "outro programa está usando essa porta."


def _serve(host: str, porta: int) -> None:
    import logging

    import uvicorn

    from .api.app import PAINEL

    ocupada = _porta_ocupada(host, porta)
    if ocupada:
        typer.secho(
            f"Não dá para abrir em http://{host}:{porta}: {ocupada}\n"
            "Feche a outra janela do Treino ou encerre o processo (Gerenciador de Tarefas > Detalhes, "
            f"ou no PowerShell: Get-NetTCPConnection -LocalPort {porta} -State Listen | "
            "ForEach-Object { Stop-Process -Id $_.OwningProcess }). Ou use outra porta: --porta 8002.",
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=1)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("alembic", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    init_db()
    if (PAINEL / "index.html").exists():
        typer.secho(f"Painel: http://{host}:{porta}  (API em /api, documentação em /api/docs)", fg=typer.colors.GREEN)
        url_celular = get_settings().painel_url_celular
        if url_celular:
            typer.secho(f"No celular (Tailscale): {url_celular}  (QR code em Conectar celular)", fg=typer.colors.GREEN)
    else:
        typer.secho(
            "Painel não compilado: rode `npm install` e `npm run build` na pasta web. "
            f"Por enquanto só a API, em http://{host}:{porta}/api/docs",
            fg=typer.colors.YELLOW,
        )
    uvicorn.run("treino.api.app:app", host=host, port=porta)


@app.command()
def api(host: str = "127.0.0.1", porta: int = 8000):
    """Sobe a API e o painel."""
    _serve(host, porta)


@app.command()
def servico(host: str = "127.0.0.1", porta: int = 8000):
    """Sobe o painel e a API; o app no celular envia os treinos (deixe a janela aberta)."""
    _serve(host, porta)


if __name__ == "__main__":
    app()
