import type { EstadoForma, Tom } from '../api/tipos'
import { variacao } from '../util/formato'

/** Os cinco estados da forma (core/faixa.py), com os limites de cada um; as pontas só fecham a escala. */
export const ESTADOS_FORMA: { estado: EstadoForma; rotulo: string; de: number; ate: number; tom: Tom }[] = [
  { estado: 'sobrecarga', rotulo: 'Sobrecarga', de: -45, ate: -30, tom: 'ruim' },
  { estado: 'treinando_forte', rotulo: 'Treinando forte', de: -30, ate: -10, tom: 'bom' },
  { estado: 'equilibrado', rotulo: 'Equilibrado', de: -10, ate: 5, tom: 'abaixo' },
  { estado: 'descansado', rotulo: 'Descansado', de: 5, ate: 20, tom: 'bom' },
  { estado: 'destreinando', rotulo: 'Destreinando', de: 20, ate: 35, tom: 'atencao' },
]
const INICIO = ESTADOS_FORMA[0].de
const TOTAL = ESTADOS_FORMA[ESTADOS_FORMA.length - 1].ate - INICIO
const pct = (v: number) => (100 * (Math.min(Math.max(v, INICIO), INICIO + TOTAL) - INICIO)) / TOTAL

/** Régua da forma: os cinco estados em cores, os limites entre eles e o ponto de hoje. */
export function MedidorForma({ forma, estado }: { forma: number; estado: EstadoForma }) {
  const atual = ESTADOS_FORMA.find((e) => e.estado === estado)
  return (
    <div className="pilha" style={{ gap: 6 }}>
      <div className="medidor" role="img" aria-label={`Forma ${variacao(forma)}: ${atual?.rotulo ?? estado}`}>
        <div className="medidor-trilho">
          {ESTADOS_FORMA.map((e) => (
            <span key={e.estado} className={`fundo-${e.tom}`} style={{ width: `${(100 * (e.ate - e.de)) / TOTAL}%` }} />
          ))}
        </div>
        <span className="medidor-ponto" style={{ left: `${pct(forma)}%` }} />
        {ESTADOS_FORMA.slice(1).map((e) => (
          <span key={e.estado} className="medidor-marca" style={{ left: `${pct(e.de)}%` }}>{variacao(e.de, 0)}</span>
        ))}
      </div>
      <div className="medidor-nomes" aria-hidden="true">
        {ESTADOS_FORMA.map((e) => (
          // só o nome do estado de hoje: os cinco juntos não cabem no cartão
          <span key={e.estado} className={e.estado === estado ? `atual tinta-${e.tom}` : ''}
                style={{ width: `${(100 * (e.ate - e.de)) / TOTAL}%` }}>{e.estado === estado ? e.rotulo : ''}</span>
        ))}
      </div>
    </div>
  )
}
