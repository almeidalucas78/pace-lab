import { numero } from '../util/formato'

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
  const topo = maximo ?? (Math.max(fim, faixa?.[1] ?? 0, feito) * 1.15 || 1)
  const pct = (v: number) => `${Math.min(100, Math.max(0, (100 * v) / topo))}%`
  const passou = faixa != null && fim > faixa[1]
  const escala = marcas ?? [0, topo / 4, topo / 2, (3 * topo) / 4, topo].map((v) => Math.round(v))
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
