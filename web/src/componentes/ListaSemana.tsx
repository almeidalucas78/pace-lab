import { useState } from 'react'
import type { Aderencia, SessaoPlano, StatusSessao } from '../api/tipos'
import { dataExtenso, STATUS_SESSAO } from '../util/formato'
import { DetalheSessao, metaPrincipal, segundaDa, titulo } from './SemanasPlano'

const CLASSE_SITUACAO: Record<StatusSessao, string> = {
  feita: 'feita', feita_outro_dia: 'feita', perdida: 'perdida', futura: 'futura', pendente_hoje: 'hoje',
  cancelada: 'cancelada', descanso: 'descanso',
}

const TINTA_STATUS: Partial<Record<StatusSessao, string>> = { perdida: 'tinta-ruim', cancelada: 'tinta-ruim' }

/** Situação sem a aderência (ainda carregando ou sem treinos): pela data. */
function situacaoPelaData(s: SessaoPlano, hoje: string): StatusSessao {
  if (s.status === 'cancelada') return 'cancelada'
  if (s.esporte === 'rest') return 'descanso'
  return s.dia < hoje ? 'perdida' : s.dia === hoje ? 'pendente_hoje' : 'futura'
}

export function IconeSituacao({ status }: { status: StatusSessao }) {
  const feita = status === 'feita' || status === 'feita_outro_dia'
  return (
    <span className={`situacao ${CLASSE_SITUACAO[status]}`} role="img" aria-label={STATUS_SESSAO[status]}>
      {feita && (
        <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M5 12.5 L10 17 L19 7" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round"
                strokeLinejoin="round" />
        </svg>
      )}
    </span>
  )
}

/** Sessões da semana de `hoje` em lista: círculo da situação, dia, tipo e a meta; toque abre o detalhe. */
export function ListaSemana({ sessoes, aderencia, hoje, comStatus = false }: {
  sessoes: SessaoPlano[]
  aderencia: Aderencia | null | undefined
  hoje: string
  /** coluna do meio com a situação por extenso ("Feita · no alvo"), na tela do plano */
  comStatus?: boolean
}) {
  const [aberta, setAberta] = useState<SessaoPlano | null>(null)
  const segunda = segundaDa(hoje)
  const daSemana = sessoes.filter((s) => segundaDa(s.dia) === segunda).sort((a, b) => a.dia.localeCompare(b.dia))
  const linhas = new Map(aderencia?.sessoes.map((l) => [l.sessao_id, l]))
  if (!daSemana.length) return <div className="vazio">Nada planejado para esta semana.</div>
  return (
    <div className="lista-semana">
      {daSemana.map((s) => {
        const linha = linhas.get(s.id)
        const status = linha?.status ?? situacaoPelaData(s, hoje)
        const meta = metaPrincipal(s)
        return (
          <button key={s.id} type="button" onClick={() => setAberta(s)}
                  className={`item-semana limpo${status === 'cancelada' ? ' riscado' : ''}`}
                  aria-label={`${titulo(s)} de ${dataExtenso(s.dia)}, ${STATUS_SESSAO[status]}: ver detalhes`}>
            <IconeSituacao status={status} />
            <span className="item-semana-texto">
              <span className="item-semana-dia">{dataExtenso(s.dia)}{s.dia === hoje && ' · hoje'}</span>
              <span className="item-semana-tipo">{titulo(s)}</span>
            </span>
            {comStatus && status !== 'descanso' && (
              <span className={`item-semana-status ${TINTA_STATUS[status] ?? ''}${linha?.no_alvo === false ? ' tinta-atencao' : ''}`}>
                {STATUS_SESSAO[status]}{linha?.no_alvo === true ? ' · no alvo' : linha?.no_alvo === false ? ' · fora do alvo' : ''}
              </span>
            )}
            {meta && <span className="item-semana-meta">{meta}</span>}
          </button>
        )
      })}
      {aberta && <DetalheSessao s={aberta} linha={linhas.get(aberta.id)} fechar={() => setAberta(null)} />}
    </div>
  )
}

export function resumoDaSemana(aderencia: Aderencia | null | undefined, hoje: string): string | null {
  const w = aderencia?.semanas.find((x) => x.semana === segundaDa(hoje))
  return w && w.planejadas > 0 ? `${w.feitas} de ${w.planejadas} feitas` : null
}
