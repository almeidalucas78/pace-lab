import type { ReactNode } from 'react'

export type Tom = 'bom' | 'atencao' | 'ruim' | 'abaixo' | 'neutro'

/**
 * Topo das telas no visual da fase 10: linha pequena de contexto ("Visão geral · ter 8 dez"), uma palavra
 * grande colorida pelo estado ("Pronto", "Na faixa") e uma frase de resumo. A cor nunca vem sozinha: a
 * palavra já diz o estado.
 */
export function CabecalhoEstado({ contexto, palavra, tom = 'neutro', resumo, acoes }: {
  contexto: string
  palavra: string
  tom?: Tom
  resumo?: ReactNode
  acoes?: ReactNode
}) {
  return (
    <header className="linha entre" style={{ alignItems: 'flex-end', gap: 20 }}>
      <div className="estado">
        <span className="estado-contexto">{contexto}</span>
        <h1 className={`estado-palavra${tom === 'neutro' ? '' : ` tinta-${tom}`}`}>{palavra}</h1>
        {resumo && <p className="estado-resumo">{resumo}</p>}
      </div>
      {acoes && <div className="linha" style={{ marginBottom: 24 }}>{acoes}</div>}
    </header>
  )
}
