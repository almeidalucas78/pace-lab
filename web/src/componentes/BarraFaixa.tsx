import { numero } from '../util/formato'

/** Escala com passos redondos (1, 2 ou 5 vezes uma potência de 10) que cobre `maior`: [0, 10, 20, 30, 40]. */
export function escalaRedonda(maior: number, passos = 4): number[] {
  if (!(maior > 0)) return [0, 1]
  const bruto = maior / passos
  const pot = 10 ** Math.floor(Math.log10(bruto))
  const passo = [1, 2, 5, 10].map((m) => m * pot).find((p) => p >= bruto) ?? 10 * pot
  const n = Math.ceil(maior / passo)
  return Array.from({ length: n + 1 }, (_, i) => i * passo)
}

/**
 * Barra da semana com a faixa ideal (visual da fase 10, como a "pista" da referência): o que já foi feito em
 * cor sólida, o que falta do plano hachurado, duas linhas marcando a faixa e um triângulo onde a semana
 * fecha. Passar do limite de cima pinta o excesso e o marcador de vermelho.
 */
export function BarraFaixa({ feito, previsto, faixa, maximo, marcas, unidade = '', rotulo }: {
  feito: number
  /** total previsto para o fim do período (feito + o que falta do plano); sem plano, igual ao feito */
  previsto?: number
  /** limites de baixo e de cima da faixa ideal; sem faixa, só a barra */
  faixa?: [number, number] | null
  /** fim da escala; por padrão um pouco além do maior valor */
  maximo?: number
  /** valores da escala embaixo da barra */
  marcas?: number[]
  unidade?: string
  /** descrição para leitores de tela */
  rotulo: string
}) {
  const fim = previsto ?? feito
  const escala = marcas ?? escalaRedonda(maximo ?? Math.max(fim, faixa?.[1] ?? 0, feito) * 1.1)
  const topo = maximo ?? escala[escala.length - 1]
  const pct = (v: number) => `${Math.min(100, Math.max(0, (100 * v) / topo))}%`
  const passou = faixa != null && fim > faixa[1]
  return (
    <div className="barra-faixa" role="img" aria-label={rotulo}>
      <div className="barra-faixa-area">
        {faixa && faixa.map((v, i) => (
          <span key={i} className="barra-faixa-limite" style={{ left: pct(v) }}>{numero(v, 0)}</span>
        ))}
        <div className="barra-faixa-trilho">
          <div className="barra-faixa-feito" style={{ width: pct(feito) }} />
          {fim > feito && (
            <div className={`barra-faixa-plano${passou ? ' passou' : ''}`}
                 style={{ left: pct(feito), width: `calc(${pct(fim)} - ${pct(feito)})` }} />
          )}
        </div>
        {faixa && faixa.map((v, i) => <div key={i} className="barra-faixa-linha" style={{ left: pct(v) }} />)}
        <svg className={`barra-faixa-marcador${passou ? ' passou' : ''}`} style={{ left: pct(fim) }}
             viewBox="0 0 12 9" aria-hidden="true">
          <path d="M6 0 L12 9 L0 9 Z" fill="currentColor" />
        </svg>
      </div>
      <div className="barra-faixa-escala">
        {escala.map((v, i) => (
          <span key={i}>{numero(v, 0)}{i === escala.length - 1 && unidade ? ` ${unidade}` : ''}</span>
        ))}
      </div>
    </div>
  )
}
