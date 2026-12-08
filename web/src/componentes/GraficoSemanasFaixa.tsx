import type { Semana } from '../api/tipos'
import { dataExtenso, numero } from '../util/formato'
import { escalaRedonda } from './BarraFaixa'

const ALTURA = 200
const SEM_FAIXA = new Set(['aprendendo', 'em_andamento'])

/** Rótulo do eixo: o mês aparece na primeira semana e quando ele muda ("14 set", "21", "28", "5 out"). */
function rotuloX(semanas: Semana[], i: number): string {
  const mes = semanas[i].semana.slice(5, 7)
  const novo = i === 0 || semanas[i - 1].semana.slice(5, 7) !== mes
  return novo ? dataExtenso(semanas[i].semana, false) : String(Number(semanas[i].semana.slice(8, 10)))
}

/**
 * Km de corrida por semana, com a faixa desta semana atrás das barras. A cor da barra diz o estado da semana
 * em relação às 4 anteriores; a semana atual mostra o feito sólido e o previsto do plano tracejado.
 */
export function GraficoSemanasFaixa({ semanas, atual }: {
  semanas: Semana[]
  /** semana corrente: previsto (feito + o que falta do plano) e a faixa, de /api/indicadores */
  atual?: { semana: string; previsto: number; minimo: number | null; maximo: number | null }
}) {
  const maior = Math.max(...semanas.map((s) => s.km), atual?.previsto ?? 0, atual?.maximo ?? 0)
  const escala = escalaRedonda(maior * 1.1)
  const topo = escala[escala.length - 1]
  const px = (v: number) => (ALTURA * v) / topo
  const faixa = atual?.minimo != null && atual.maximo != null ? [atual.minimo, atual.maximo] : null
  const fechadas = semanas.filter((s) => s.semana !== atual?.semana && !SEM_FAIXA.has(s.faixa))
  const semPassar = fechadas.filter((s) => s.faixa === 'na_faixa' || s.faixa === 'abaixo').length
  return (
    <div className="pilha" style={{ gap: 14 }}>
      <div className="pilha" style={{ gap: 4 }}>
        <span className="rotulo">Corrida por semana · {semanas.length} semanas</span>
        <span className="cartao-chamada">
          {fechadas.length ? `${semPassar} de ${fechadas.length} semanas sem passar da faixa` : 'Aprendendo seu ritmo'}
        </span>
      </div>
      <div className="semanas-faixa" role="img"
           aria-label={semanas.map((s) => `${dataExtenso(s.semana, false)}: ${numero(s.km, 1)} km`).join('; ')}>
        <div className="semanas-faixa-area">
          {faixa && (
            <div className="semanas-faixa-banda" style={{ bottom: px(faixa[0]), height: px(faixa[1] - faixa[0]) }} />
          )}
          <div className="semanas-faixa-base" />
          <div className="semanas-faixa-barras">
            {semanas.map((s) => {
              const ehAtual = s.semana === atual?.semana
              const total = ehAtual ? Math.max(atual.previsto, s.km) : s.km
              return (
                <div key={s.semana} className="semana-col"
                     title={`Semana de ${dataExtenso(s.semana, false)}: ${numero(s.km, 1)} km em ${s.treinos} treino(s)`}>
                  <span className={ehAtual ? 'tinta-bom' : ''}>{numero(total)}</span>
                  {ehAtual ? (
                    <div className="semana-barra atual" style={{ height: px(total) }}>
                      <div style={{ height: px(s.km) }} />
                    </div>
                  ) : (
                    <div className={`semana-barra ${s.faixa}`} style={{ height: px(s.km) }} />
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
        {semanas.map((s, i) => <span key={s.semana}>{rotuloX(semanas, i)}</span>)}
      </div>
      <div className="legenda">
        <span><span className="amostra barra" />na faixa</span>
        <span><span className="amostra abaixo" />abaixo da faixa</span>
        <span><span className="amostra atencao" />no limite</span>
        <span><span className="amostra ruim" />fora da faixa</span>
        {atual && <span><span className="amostra planejado" />planejado</span>}
        {faixa && <span><span className="amostra faixa" />faixa desta semana: {numero(faixa[0])} a {numero(faixa[1])} km</span>}
      </div>
    </div>
  )
}
