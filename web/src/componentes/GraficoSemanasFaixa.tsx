import type { EstadoFaixa } from '../api/tipos'
import { dataExtenso, numero } from '../util/formato'
import { escalaRedonda } from './BarraFaixa'

const ALTURA = 200
const SEM_FAIXA = new Set<EstadoFaixa>(['aprendendo', 'em_andamento'])

export interface BarraSemana {
  /** segunda-feira da semana (AAAA-MM-DD) */
  semana: string
  feito: number
  /** feito mais o que falta do plano; maior que o feito desenha o tracejado */
  previsto?: number
  faixa: EstadoFaixa
  /** semana sobre a média das 4 anteriores, mostrada embaixo quando `proporcoes` */
  proporcao?: number | null
}

/** "11 de 12 semanas sem passar da faixa": conta só as semanas que já têm faixa. */
export function resumoFaixas(barras: BarraSemana[]): { dentro: number; total: number } {
  const com = barras.filter((b) => !SEM_FAIXA.has(b.faixa))
  return { dentro: com.filter((b) => b.faixa === 'na_faixa' || b.faixa === 'abaixo').length, total: com.length }
}

/** Rótulo do eixo: o mês aparece na primeira semana e quando ele muda ("14 set", "21", "28", "5 out"). */
function rotuloX(barras: BarraSemana[], i: number): string {
  const mes = barras[i].semana.slice(5, 7)
  const novo = i === 0 || barras[i - 1].semana.slice(5, 7) !== mes
  return novo ? dataExtenso(barras[i].semana, false) : String(Number(barras[i].semana.slice(8, 10)))
}

/**
 * Km de corrida por semana com a faixa atrás das barras. A cor da barra diz o estado da semana contra as 4
 * anteriores; semana com plano pela frente mostra o feito sólido dentro do previsto tracejado.
 */
export function GraficoSemanasFaixa({ barras, faixa, rotulo, chamada, proporcoes = false }: {
  barras: BarraSemana[]
  /** faixa desta semana em km, desenhada atrás das barras */
  faixa?: [number, number] | null
  rotulo: string
  chamada: string
  proporcoes?: boolean
}) {
  const maior = Math.max(...barras.map((b) => Math.max(b.feito, b.previsto ?? 0)), faixa?.[1] ?? 0)
  const escala = escalaRedonda(maior * 1.1)
  const topo = escala[escala.length - 1]
  const px = (v: number) => (ALTURA * v) / topo
  const temPlano = barras.some((b) => (b.previsto ?? 0) > b.feito)
  return (
    <div className="pilha" style={{ gap: 14 }}>
      <div className="pilha" style={{ gap: 4 }}>
        <span className="rotulo">{rotulo}</span>
        <span className="cartao-chamada">{chamada}</span>
      </div>
      <div className="semanas-faixa" role="img"
           aria-label={barras.map((b) => `${dataExtenso(b.semana, false)}: ${numero(b.previsto ?? b.feito, 1)} km`).join('; ')}>
        <div className="semanas-faixa-area">
          {faixa && (
            <div className="semanas-faixa-banda" style={{ bottom: px(faixa[0]), height: px(faixa[1] - faixa[0]) }} />
          )}
          <div className="semanas-faixa-base" />
          <div className="semanas-faixa-barras">
            {barras.map((b) => {
              const planejada = (b.previsto ?? 0) > b.feito
              const total = planejada ? b.previsto! : b.feito
              return (
                <div key={b.semana} className="semana-col"
                     title={`Semana de ${dataExtenso(b.semana, false)}: ${numero(b.feito, 1)} km feitos${
                       planejada ? `, ${numero(total, 1)} km previstos` : ''}`}>
                  <span className={planejada ? 'tinta-bom' : ''}>{numero(total)}</span>
                  {planejada ? (
                    <div className="semana-barra atual" style={{ height: px(total) }}>
                      {b.feito > 0 && <div style={{ height: px(b.feito) }} />}
                    </div>
                  ) : (
                    <div className={`semana-barra ${b.faixa}`} style={{ height: px(b.feito) }} />
                  )}
                </div>
              )
            })}
          </div>
        </div>
        {faixa && faixa.map((v) => (
          <span key={v} className="semanas-faixa-y" style={{ bottom: px(v) }}>{numero(v)}</span>
        ))}
      </div>
      <div className="semanas-faixa-x" aria-hidden="true">
        {barras.map((b, i) => <span key={b.semana}>{rotuloX(barras, i)}</span>)}
      </div>
      {proporcoes && (
        <div className="semanas-faixa-x proporcoes">
          {barras.map((b) => (
            <span key={b.semana} className={b.faixa === 'fora_da_faixa' ? 'tinta-ruim' : b.faixa === 'no_limite' ? 'tinta-atencao' : 'tinta-bom'}>
              {b.proporcao != null ? numero(b.proporcao, 2) : '-'}
            </span>
          ))}
        </div>
      )}
      <div className="legenda">
        <span><span className="amostra barra" />na faixa</span>
        <span><span className="amostra abaixo" />abaixo da faixa</span>
        <span><span className="amostra atencao" />no limite</span>
        <span><span className="amostra ruim" />fora da faixa</span>
        {temPlano && <span><span className="amostra planejado" />planejado</span>}
        {faixa && <span><span className="amostra faixa" />faixa desta semana: {numero(faixa[0])} a {numero(faixa[1])} km</span>}
        {proporcoes && <span>número de baixo: semana ÷ média das 4 anteriores</span>}
      </div>
    </div>
  )
}
