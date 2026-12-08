import type { FormEvent, ReactNode } from 'react'
import { Logo } from './Icones'

/** Semanas de enfeite ao lado do formulário: altura relativa e estado na faixa (só desenho, sem dado real). */
const ENFEITE: [number, string][] = [
  [46, 'na_faixa'], [52, 'na_faixa'], [40, 'abaixo'], [58, 'na_faixa'], [64, 'na_faixa'], [80, 'no_limite'],
  [60, 'na_faixa'], [70, 'na_faixa'],
]

/**
 * Telas de fora da conta (entrar, entrar pelo app, conectar o app) no visual da fase 10: a marca e uma palavra
 * grande de um lado, o cartão do outro. No celular, tudo numa coluna.
 */
export function TelaEntrada({ contexto, palavra, resumo, aoEnviar, children }: {
  contexto: string
  palavra: string
  resumo: ReactNode
  /** com ele, o cartão é um formulário */
  aoEnviar?: (ev: FormEvent) => void
  children: ReactNode
}) {
  const cartao = aoEnviar
    ? <form className="cartao pilha entrada-cartao" onSubmit={aoEnviar}>{children}</form>
    : <div className="cartao pilha entrada-cartao">{children}</div>
  return (
    <main className="tela-entrada">
      <div className="entrada-marca">
        <div className="marca"><Logo /> Pace Lab</div>
        <div className="estado">
          <span className="estado-contexto">{contexto}</span>
          <h1 className="estado-palavra">{palavra}</h1>
          <p className="estado-resumo">{resumo}</p>
        </div>
        <div className="entrada-barras" aria-hidden="true">
          {ENFEITE.map(([h, faixa], i) => <span key={i} className={`semana-barra ${faixa}`} style={{ height: `${h}%` }} />)}
        </div>
      </div>
      {cartao}
    </main>
  )
}
