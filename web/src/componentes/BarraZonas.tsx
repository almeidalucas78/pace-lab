import { duracao } from '../util/formato'

// cores das zonas em estilo.css (--z0 a --z5, rampa segura para daltonismo; o rótulo vai sempre junto)
const cor = (z: string) => `var(--${z})`
const corTexto = (z: string) => `var(--${z}-texto)`

/** Tempo em cada zona de FC (minutos), com as faixas em bpm quando conhecidas. */
export function BarraZonas({ zonas, faixas, compacto = false }: {
  zonas: Record<string, number>
  faixas?: Record<string, string> | null
  /** só a barra e os minutos de cada zona, em três colunas (cartão da visão geral) */
  compacto?: boolean
}) {
  const total = Object.values(zonas).reduce((a, b) => a + b, 0)
  if (!total) return <div className="vazio">Sem dados de FC.</div>
  const ordem = ['z0', 'z1', 'z2', 'z3', 'z4', 'z5'].filter((z) => z in zonas)
  return (
    <div className="pilha" style={{ gap: 10 }}>
      <div className="barra-zonas">
        {ordem.map((z) => (
          <div key={z} title={`${z.toUpperCase()}: ${duracao(zonas[z])}`}
               style={{ width: `${(100 * zonas[z]) / total}%`, background: cor(z) }} />
        ))}
      </div>
      {compacto ? (
        <div className="zonas-compactas">
          {ordem.map((z) => (
            <span key={z}>
              <span className="zona-chip" style={{ background: cor(z), color: corTexto(z) }}>{z.toUpperCase()}</span>
              <b>{duracao(zonas[z])}</b>
            </span>
          ))}
        </div>
      ) : (
        <table>
          <tbody>
            {ordem.map((z) => (
              <tr key={z}>
                <td><span className="zona-chip" style={{ background: cor(z), color: corTexto(z) }}>{z.toUpperCase()}</span></td>
                <td className="fraco pequeno">{faixas?.[z] ?? ''}</td>
                <td className="num">{duracao(zonas[z])}</td>
                <td className="num fraco">{Math.round((100 * zonas[z]) / total)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
