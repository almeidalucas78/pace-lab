import { Link, useSearchParams } from 'react-router'
import { useSemanas, useTreinos } from '../api/consultas'
import type { ResumoTreino } from '../api/tipos'
import { CabecalhoEstado } from '../componentes/CabecalhoEstado'
import { Estado } from '../componentes/Estado'
import { EtiquetaQualidadeFc } from '../componentes/Etiquetas'
import { IconeSeta } from '../componentes/Icones'
import { useDescreverPagina } from '../contexto'
import { dataExtenso, duracao, esporte, hora, numero } from '../util/formato'

const FILTROS = [['run', 'Corrida'], ['walk', 'Caminhada'], ['ride', 'Pedalada'], ['strength', 'Musculação'], ['', 'Todos']]
const PLURAL: Record<string, string> = {
  run: 'Corridas', walk: 'Caminhadas', ride: 'Pedaladas', strength: 'Musculação', '': 'Todos os treinos',
}
const COM_DISTANCIA = new Set(['run', 'walk', 'ride'])
const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const POR_PAGINA = 25

/** Resumo das últimas 4 semanas do esporte escolhido (só os que têm distância). */
function Resumo({ filtro }: { filtro: string }) {
  const semanas = useSemanas(4, filtro || 'run')
  if (!COM_DISTANCIA.has(filtro) || !semanas.data) return <>Do mais recente para o mais antigo.</>
  const km = semanas.data.reduce((s, w) => s + w.km, 0)
  const n = semanas.data.reduce((s, w) => s + w.treinos, 0)
  return <>Nas últimas 4 semanas: <b>{numero(km, 1)} km</b> em <b>{n}</b> {n === 1 ? 'treino' : 'treinos'}.</>
}

function LinhaTreino({ t, mostrarEsporte }: { t: ResumoTreino; mostrarEsporte: boolean }) {
  const [, m, d] = t.data.slice(0, 10).split('-').map(Number)
  const avisos = t.possivel_duplicata_de || t.qualidade_fc !== 'ok'
  return (
    <Link to={`/treinos/${t.id}`} className={`linha-treino${t.possivel_duplicata_de ? ' duplicata' : ''}`}>
      <span className="data-chip" aria-hidden="true"><b>{d}</b>{MESES[m - 1]}</span>
      <span className="linha-treino-texto">
        <strong>{t.nome ?? esporte(t.esporte)}</strong>
        <span className="fraco pequeno">
          {dataExtenso(t.data)}, {hora(t.data)}{mostrarEsporte && ` · ${esporte(t.esporte)}`}
        </span>
        {avisos && (
          <span className="linha" style={{ gap: 4 }}>
            {t.possivel_duplicata_de && <span className="etiqueta e-neutro">duplicata</span>}
            {t.qualidade_fc !== 'ok' && <EtiquetaQualidadeFc qualidade={t.qualidade_fc} />}
          </span>
        )}
      </span>
      <span className="linha-treino-num destaque">
        {t.distancia_km ? <>{numero(t.distancia_km, 1)} <small>km</small></> : duracao(t.tempo_movimento_min)}
      </span>
      <span className="linha-treino-num so-desktop">{t.distancia_km ? duracao(t.tempo_movimento_min) : ''}</span>
      <span className="linha-treino-num">{t.ritmo ?? ''}</span>
      <span className="linha-treino-num so-desktop">{t.fc_media ? `${numero(t.fc_media)} bpm` : ''}</span>
      <span className="linha-treino-num so-desktop">{t.carga ? numero(t.carga) : ''}</span>
      <IconeSeta />
    </Link>
  )
}

export function Treinos() {
  const [params, setParams] = useSearchParams()
  const filtro = params.get('esporte') ?? 'run'
  const pagina = Number(params.get('pagina') ?? '0')
  const treinos = useTreinos(filtro || null, POR_PAGINA, pagina * POR_PAGINA)
  useDescreverPagina(`o usuário está vendo a lista de treinos (${filtro ? esporte(filtro) : 'todos os esportes'})`)

  const ir = (mudancas: Record<string, string>) => setParams({ esporte: filtro, pagina: String(pagina), ...mudancas })

  return (
    <div className="pilha" style={{ gap: 20 }}>
      <CabecalhoEstado contexto="Treinos" palavra={PLURAL[filtro] ?? 'Treinos'} resumo={<Resumo filtro={filtro} />} />
      <div className="abas" role="tablist" aria-label="Esporte">
        {FILTROS.map(([valor, nome]) => (
          <button key={valor} type="button" role="tab" aria-selected={filtro === valor}
                  className={filtro === valor ? 'ativa' : ''} onClick={() => ir({ esporte: valor, pagina: '0' })}>
            {nome}
          </button>
        ))}
      </div>
      <section className="cartao cartao-col" style={{ gap: 4 }}>
        <div className="linha-treino cabecalho so-desktop" aria-hidden="true">
          <span /><span>Treino</span>
          <span className="linha-treino-num">Distância</span><span className="linha-treino-num">Tempo</span>
          <span className="linha-treino-num">Ritmo</span><span className="linha-treino-num">FC média</span>
          <span className="linha-treino-num">Carga</span><span />
        </div>
        <Estado consulta={treinos} vazio="Nenhum treino.">
          {(lista) => (
            <div className="lista-treinos">
              {lista.map((t) => <LinhaTreino key={t.id} t={t} mostrarEsporte={!filtro} />)}
            </div>
          )}
        </Estado>
        <div className="linha entre" style={{ marginTop: 12 }}>
          <button type="button" className="botao-sec" disabled={pagina === 0} onClick={() => ir({ pagina: String(pagina - 1) })}>
            Mais recentes
          </button>
          <span className="fraco pequeno">página {pagina + 1}</span>
          <button type="button" className="botao-sec" disabled={(treinos.data?.length ?? 0) < POR_PAGINA}
                  onClick={() => ir({ pagina: String(pagina + 1) })}>
            Mais antigos
          </button>
        </div>
      </section>
    </div>
  )
}
