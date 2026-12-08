import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { usePerfil } from '../api/consultas'
import type { Aderencia, Comparacao, EtapaSessao, LinhaAderencia, SessaoPlano } from '../api/tipos'
import { dataCurta, duracao, esporte, numero, TIPOS_SESSAO } from '../util/formato'
import { EtiquetaAlvo, EtiquetaStatus } from './Etiquetas'

const DIAS = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom']
const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const DIAS_LONGOS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']

function isoDia(d: Date): string {
  return d.toISOString().slice(0, 10)
}

/** Hoje no fuso do navegador (AAAA-MM-DD). */
export function hojeLocal(): string {
  return new Date().toLocaleDateString('sv-SE')
}

/** Segunda-feira (ISO) da semana de uma data AAAA-MM-DD. */
export function segundaDa(iso: string): string {
  const [a, m, d] = iso.split('-').map(Number)
  const dt = new Date(Date.UTC(a, m - 1, d))
  dt.setUTCDate(dt.getUTCDate() - ((dt.getUTCDay() + 6) % 7))
  return isoDia(dt)
}

function diasDaSemana(segunda: string): string[] {
  const [a, m, d] = segunda.split('-').map(Number)
  return DIAS.map((_, i) => isoDia(new Date(Date.UTC(a, m - 1, d + i))))
}

function diaDaSemana(iso: string): number {
  const [a, m, d] = iso.split('-').map(Number)
  return (new Date(Date.UTC(a, m - 1, d)).getUTCDay() + 6) % 7
}

/** Passos da descrição ("15 min aq + 3x8 min ... + 10 min desaq" ou separados por ";"), para listar no detalhe. */
export function passos(descricao: string | undefined): string[] {
  if (!descricao) return []
  return descricao.split(/\s*;\s*|\s+\+\s+/).map((p) => p.trim()).filter(Boolean)
}

/** Nome do tipo e, se disser algo a mais, o esporte (evita "Musculação Musculação"). */
export function titulo(s: SessaoPlano): string {
  const tipo = TIPOS_SESSAO[s.tipo] ?? s.tipo
  const esp = s.esporte !== 'rest' && s.esporte !== 'run' ? esporte(s.esporte) : ''
  return esp && esp.toLowerCase() !== tipo.toLowerCase() ? `${tipo} · ${esp}` : tipo
}

export function metaPrincipal(s: SessaoPlano): string {
  return [s.distancia_km ? `${numero(s.distancia_km, s.distancia_km % 1 ? 1 : 0)} km` : null, s.duracao_min ? duracao(s.duracao_min) : null]
    .filter(Boolean).join(' · ')
}

function metaSecundaria(s: SessaoPlano): string {
  return [s.ritmo ?? null, s.zona_fc?.toUpperCase() ?? null, s.esforco ? `esforço ${s.esforco}` : null]
    .filter(Boolean).join(' · ')
}

function Sessao({ s, linha, abrir }: { s: SessaoPlano; linha?: LinhaAderencia; abrir: () => void }) {
  const status = linha?.status ?? 'futura'
  const principal = metaPrincipal(s)
  const secundaria = metaSecundaria(s)
  const descanso = s.esporte === 'rest'
  const conteudo = (
    <>
      <div className="cab">{titulo(s)}</div>
      {principal && <div className="meta-principal">{principal}</div>}
      {secundaria && <div className="fraco pequeno">{secundaria}</div>}
      {!descanso && (
        <div className="linha" style={{ gap: 4, marginTop: 'auto', flexWrap: 'wrap' }}>
          <EtiquetaStatus status={status} />
          <EtiquetaAlvo noAlvo={linha?.no_alvo} />
        </div>
      )}
    </>
  )
  if (descanso) return <div className={`dia-plano ${status}`}>{conteudo}</div>
  return (
    <button type="button" className={`dia-plano clicavel ${status}`} onClick={abrir}
            aria-label={`${titulo(s)} de ${dataCurta(s.dia, false)}: ver detalhes`}>
      {conteudo}
    </button>
  )
}

/** km sem zeros sobrando: 10, 7,58, 8,5. */
const kmCurto = (v: number) => numero(v, Number.isInteger(v) ? 0 : Number.isInteger(v * 10) ? 1 : 2)

const TIRO_FORA: Record<string, string> = { mais_lento: 'lento', mais_rapido: 'rápido demais', curto: 'curto', longo: 'longo' }

/** Tiros achados no treino (ADR 0022): um por linha, com o ritmo e se ficou no alvo. */
function Tiros({ t }: { t: NonNullable<Comparacao['tiros']> }) {
  const resumo = t.pedidos
    ? `${t.no_alvo} de ${t.pedidos} tiros no alvo`
    : `${t.no_alvo} de ${t.feitos} ${t.feitos === 1 ? 'bloco' : 'blocos'} no ritmo`
  return (
    <div className="pilha" style={{ gap: 4 }}>
      <div><strong>{resumo}</strong>{t.alvo && <span className="fraco"> (alvo {t.alvo})</span>}</div>
      <ol className="lista-tiros">
        {t.tiros.map((x, i) => {
          const fora = TIRO_FORA[x.situacao && x.situacao !== 'dentro' ? x.situacao : x.tamanho ?? ''] ?? null
          return (
            <li key={i} className={x.no_alvo ? '' : 'tinta-atencao'}>
              <span>{kmCurto(x.distancia_m / 1000)} km</span>
              <span>{x.ritmo ?? '-'}</span>
              <span className="fraco">{x.fc_media ? `${x.fc_media} bpm` : ''}</span>
              <span>{x.no_alvo ? 'no alvo' : fora}</span>
            </li>
          )
        })}
      </ol>
      {t.pedidos > t.feitos && (
        <div className="tinta-atencao pequeno">
          {t.pedidos - t.feitos === 1 ? 'Faltou 1 tiro' : `Faltaram ${t.pedidos - t.feitos} tiros`} (ou não deu para separar no registro).
        </div>
      )}
    </div>
  )
}

function Comparacao({ linha }: { linha: LinhaAderencia }) {
  const c = linha.comparacao
  if (!c) return null
  const itens = [
    c.distancia && `distância${c.distancia.informativo ? ' total' : ''}: ${kmCurto(c.distancia.feito_km)} km de ${kmCurto(c.distancia.alvo_km)} km`,
    c.duracao && `duração${c.duracao.informativo ? ' total' : ''}: ${duracao(c.duracao.feito_min)} de ${duracao(c.duracao.alvo_min)}`,
    c.ritmo && (c.ritmo.informativo
      ? `ritmo médio do treino inteiro: ${c.ritmo.feito ?? '-'}`
      : `ritmo: ${c.ritmo.feito ?? '-'} (alvo ${c.ritmo.alvo})`),
    c.zona_fc && `${Math.round(c.zona_fc.pct_na_zona)}% do tempo na ${c.zona_fc.alvo.toUpperCase()}`,
    c.esforco && `esforço: ${c.esforco.feito} (alvo ${c.esforco.alvo})`,
  ].filter(Boolean) as string[]
  if (!itens.length && !c.tiros) return null
  return (
    <div className="pilha" style={{ gap: 6 }}>
      <div className="rotulo">Como foi</div>
      {c.tiros && <Tiros t={c.tiros} />}
      {itens.length > 0 && (
        <>
          {c.tiros && <div className="rotulo">Treino inteiro (aquecimento e recuperação incluídos)</div>}
          <ul className="lista-detalhe">{itens.map((t) => <li key={t}>{t}</li>)}</ul>
        </>
      )}
    </div>
  )
}

/** Etapas em passos de texto, para quando a sessão não tem descrição. */
function passosDasEtapas(etapas: EtapaSessao[] | undefined): string[] {
  return (etapas ?? []).map((e) => {
    const tam = [e.distancia_km && `${numero(e.distancia_km, e.distancia_km % 1 ? 1 : 0)} km`, e.duracao_min && duracao(e.duracao_min)]
      .filter(Boolean).join(' / ')
    if (e.tipo !== 'tiros') return `${e.tipo === 'aquecimento' ? 'Aquecimento' : 'Desaquecimento'}${tam ? ` ${tam}` : ''}`
    return [`${e.repeticoes ?? 1}x ${tam}`, e.ritmo && `a ${e.ritmo}`, e.recuperacao_min && `com ${duracao(e.recuperacao_min)} de recuperação`]
      .filter(Boolean).join(' ')
  })
}

/** Detalhe de uma sessão: para que serve, como fazer, metas (com a zona em bpm) e, se feita, como foi. */
export function DetalheSessao({ s, linha, fechar }: { s: SessaoPlano; linha?: LinhaAderencia; fechar: () => void }) {
  const perfil = usePerfil()
  const status = linha?.status ?? 'futura'
  const lista = s.descricao ? passos(s.descricao) : passosDasEtapas(s.etapas)
  const zonaBpm = s.zona_fc ? perfil.data?.zonas_fc?.[s.zona_fc] : undefined
  const metas = [metaPrincipal(s), s.ritmo, s.esforco ? `esforço ${s.esforco} de 10` : null].filter(Boolean)

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => { if (e.key === 'Escape') fechar() }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [fechar])

  return (
    <div className="fundo-modal" onClick={fechar}>
      <div className="modal cartao pilha" role="dialog" aria-modal="true" aria-label={`Sessão de ${dataCurta(s.dia, false)}`}
           onClick={(e) => e.stopPropagation()}>
        <div className="linha entre">
          <div>
            <div className="fraco pequeno">{DIAS_LONGOS[diaDaSemana(s.dia)]}, {dataCurta(s.dia, false)}</div>
            <h2 style={{ margin: 0 }}>{titulo(s)}</h2>
          </div>
          <button type="button" className="botao-sec" onClick={fechar}>fechar</button>
        </div>
        <div className="linha" style={{ gap: 4 }}>
          <EtiquetaStatus status={status} />
          <EtiquetaAlvo noAlvo={linha?.no_alvo} />
        </div>
        {s.notas && (
          <div>
            <div className="rotulo">Para que serve</div>
            <div>{s.notas}</div>
          </div>
        )}
        {lista.length > 0 && (
          <div>
            <div className="rotulo">Como fazer</div>
            {lista.length > 1
              ? <ol className="lista-detalhe">{lista.map((p, i) => <li key={i}>{p}</li>)}</ol>
              : <div>{lista[0]}</div>}
          </div>
        )}
        {(metas.length > 0 || s.zona_fc) && (
          <div>
            <div className="rotulo">Metas</div>
            {metas.length > 0 && <div>{metas.join(' · ')}</div>}
            {s.zona_fc && (
              <div>
                {s.zona_fc.toUpperCase()}{zonaBpm ? `: ${zonaBpm}` : ''}
                {zonaBpm && perfil.data?.fc_max_origem === 'estimada' && (
                  <span className="fraco pequeno"> (pela FC máxima estimada)</span>
                )}
              </div>
            )}
          </div>
        )}
        {linha && <Comparacao linha={linha} />}
        {linha?.treino_id && <Link to={`/treinos/${linha.treino_id}`} onClick={fechar}>ver o treino feito</Link>}
        {!s.notas && !lista.length && s.esporte !== 'strength' && (
          <div className="fraco pequeno">Sem explicação salva. Peça no chat: "complete as notas desta sessão".</div>
        )}
      </div>
    </div>
  )
}

function Semana({ seg, hoje, porDia, porSessao, extrasPorDia, abrir }: {
  seg: string
  hoje: string
  porDia: Map<string, SessaoPlano[]>
  porSessao: Map<number, LinhaAderencia>
  extrasPorDia: Map<string, Aderencia['extras']>
  abrir: (s: SessaoPlano) => void
}) {
  return (
    <div className="semana-plano">
      {diasDaSemana(seg).map((dia, i) => {
        const doDia = porDia.get(dia) ?? []
        const extras = extrasPorDia.get(dia) ?? []
        const vazio = doDia.length === 0 && extras.length === 0
        return (
          <div key={dia} className={`dia-cal${vazio ? ' vazio' : ''}${dia === hoje ? ' hoje' : ''}${dia < hoje ? ' passado' : ''}`}>
            <div className="dia-cal-cab">
              <span className="dia-cal-semana">{DIAS[i]}</span>
              <span className="dia-cal-num" aria-label={dia === hoje ? `hoje, ${dataCurta(dia, false)}` : dataCurta(dia, false)}>
                {Number(dia.slice(8, 10))}
              </span>
              {dia.endsWith('-01') && <span className="dia-cal-mes">{MESES[Number(dia.slice(5, 7)) - 1]}</span>}
            </div>
            {doDia.map((s) => <Sessao key={s.id} s={s} linha={porSessao.get(s.id)} abrir={() => abrir(s)} />)}
            {extras.map((e) => (
              <Link key={e.treino_id} to={`/treinos/${e.treino_id}`} className="etiqueta e-destaque"
                    title="treino fora do plano">
                extra: {e.nome ?? esporte(e.esporte)}
              </Link>
            ))}
          </div>
        )
      })}
    </div>
  )
}

/** Semanas do plano (segunda a domingo), com a situação de cada sessão vinda da aderência. A semana atual fica em
 * destaque e as que já passaram, recolhidas. Clicar numa sessão abre o detalhe. */
export function SemanasPlano({ sessoes, aderencia, soSemanaDe }: {
  sessoes: SessaoPlano[]
  aderencia: Aderencia | null | undefined
  soSemanaDe?: string // AAAA-MM-DD: mostra só a semana desta data
}) {
  const [aberta, setAberta] = useState<SessaoPlano | null>(null)
  const [hoje] = useState(hojeLocal)
  const porSessao = new Map((aderencia?.sessoes ?? []).map((l) => [l.sessao_id, l]))
  const extrasPorDia = new Map<string, Aderencia['extras']>()
  for (const e of aderencia?.extras ?? []) extrasPorDia.set(e.dia, [...(extrasPorDia.get(e.dia) ?? []), e])
  const porDia = new Map<string, SessaoPlano[]>()
  for (const s of sessoes) porDia.set(s.dia, [...(porDia.get(s.dia) ?? []), s])
  const segundas = soSemanaDe ? [segundaDa(soSemanaDe)]
    : [...new Set(sessoes.map((s) => segundaDa(s.dia)))].sort()
  const resumoSemana = new Map((aderencia?.semanas ?? []).map((w) => [w.semana, w]))
  const segundaHoje = segundaDa(hoje)

  return (
    <div className="pilha">
      <div className="semana-plano cal-cabecalho" aria-hidden="true">
        {DIAS.map((d) => <span key={d}>{d}</span>)}
      </div>
      {segundas.map((seg, n) => {
        const w = resumoSemana.get(seg)
        const passada = !soSemanaDe && seg < segundaHoje
        const atual = seg === segundaHoje
        const cab = (
          <>
            <strong>
              {soSemanaDe ? 'Semana de' : `Semana ${n + 1} ·`} {dataCurta(seg, false)}
              {atual && !soSemanaDe && <span className="etiqueta e-destaque" style={{ marginLeft: 8 }}>semana atual</span>}
            </strong>
            {w && w.planejadas > 0 && (
              <span className="fraco pequeno">
                {w.feitas}/{w.planejadas} feitas · {numero(w.km_feitos, 1)} de {numero(w.km_planejados, 1)} km
              </span>
            )}
          </>
        )
        const grade = (
          <Semana seg={seg} hoje={hoje} porDia={porDia} porSessao={porSessao} extrasPorDia={extrasPorDia}
                  abrir={setAberta} />
        )
        if (passada) {
          return (
            <details key={seg} className="semana-passada">
              <summary className="linha entre">{cab}</summary>
              <div style={{ marginTop: 8 }}>{grade}</div>
            </details>
          )
        }
        return (
          <div key={seg} className={`pilha${atual && !soSemanaDe ? ' semana-atual' : ''}`} style={{ gap: 8 }}>
            <div className="linha entre">{cab}</div>
            {grade}
          </div>
        )
      })}
      {aberta && <DetalheSessao s={aberta} linha={porSessao.get(aberta.id)} fechar={() => setAberta(null)} />}
    </div>
  )
}
