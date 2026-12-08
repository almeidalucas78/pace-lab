import { useState } from 'react'
import {
  Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis,
  YAxis,
} from 'recharts'
import type { DiaCarga } from '../api/tipos'
import { dataCurta, dataExtenso, numero, variacao } from '../util/formato'

type Aba = 'forma' | 'fitness' | 'carga'
const ABAS: [Aba, string][] = [['forma', 'Forma'], ['fitness', 'Fitness e fadiga'], ['carga', 'Carga']]
const NOMES: Record<string, string> = { carga: 'Carga do dia', fitness: 'Fitness', fadiga: 'Fadiga', forma: 'Forma' }
// forma fora de sobrecarga e de destreinando (core/faixa.py)
const FAIXA_FORMA: [number, number] = [-30, 20]

function chamada(aba: Aba, dados: DiaCarga[]): string {
  const hoje = dados[dados.length - 1]
  if (aba === 'forma') {
    const dentro = dados.filter((d) => d.forma >= FAIXA_FORMA[0] && d.forma <= FAIXA_FORMA[1]).length
    return `Forma entre -30 e +20 em ${dentro} de ${dados.length} dias`
  }
  if (aba === 'fitness') return `Fitness ${numero(hoje.fitness, 1)} e fadiga ${numero(hoje.fadiga, 1)} hoje`
  const total = dados.reduce((s, d) => s + d.carga, 0)
  return `${numero(total)} de carga (TRIMP) em ${dados.length} dias`
}

/** Últimos 90 dias em três abas: forma com a faixa saudável, fitness e fadiga, e a carga de cada dia. */
export function GraficoNoventaDias({ dados }: { dados: DiaCarga[] }) {
  const [aba, setAba] = useState<Aba>('forma')
  const eixo = { tick: { fill: 'var(--texto-2)', fontSize: 11 }, stroke: 'var(--borda)' }
  return (
    <div className="pilha" style={{ gap: 18 }}>
      <div className="cartao-cab" style={{ alignItems: 'flex-start' }}>
        <div className="pilha" style={{ gap: 4 }}>
          <span className="rotulo">Últimos {dados.length} dias</span>
          <span className="cartao-chamada">{chamada(aba, dados)}</span>
        </div>
        <div className="abas" role="tablist">
          {ABAS.map(([id, nome]) => (
            <button key={id} type="button" role="tab" aria-selected={aba === id} className={aba === id ? 'ativa' : ''}
                    onClick={() => setAba(id)}>{nome}</button>
          ))}
        </div>
      </div>
      <ResponsiveContainer width="100%" height={240}>
        <ComposedChart data={dados} margin={{ top: 8, right: 4, bottom: 0, left: -18 }}>
          <CartesianGrid stroke="var(--borda)" vertical={false} strokeDasharray="3 4" />
          <XAxis dataKey="dia" tickFormatter={(d) => dataExtenso(d, false)} minTickGap={32} {...eixo} />
          <YAxis {...eixo} ticks={aba === 'forma' ? [-30, -10, 0, 5, 20] : undefined} tickFormatter={(v) => (aba === 'forma' ? variacao(v, 0) : numero(v))}
                 domain={aba === 'forma' ? [(m: number) => Math.min(m, -35), (m: number) => Math.max(m, 25)] : [0, 'auto']} />
          <Tooltip
            contentStyle={{ background: 'var(--superficie)', border: '1px solid var(--borda)', borderRadius: 12 }}
            labelFormatter={(d) => dataCurta(String(d))}
            formatter={(v, nome) => [numero(Number(v), 1), NOMES[String(nome)] ?? nome]}
          />
          {aba === 'forma' && (
            <>
              <ReferenceArea y1={FAIXA_FORMA[0]} y2={FAIXA_FORMA[1]} fill="var(--faixa)" fillOpacity={1}
                             stroke="var(--pista)" strokeWidth={1.5} />
              <ReferenceLine y={0} stroke="var(--borda)" strokeDasharray="3 4" />
              <Line dataKey="forma" stroke="var(--texto)" strokeWidth={2} dot={false} isAnimationActive={false} />
            </>
          )}
          {aba === 'fitness' && (
            <>
              <Legend formatter={(nome) => NOMES[nome] ?? nome} wrapperStyle={{ fontSize: 12 }} />
              <Line dataKey="fitness" stroke="var(--fitness)" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line dataKey="fadiga" stroke="var(--fadiga)" strokeWidth={2} dot={false} isAnimationActive={false} />
            </>
          )}
          {aba === 'carga' && (
            <Bar dataKey="carga" fill="var(--barra)" radius={[3, 3, 0, 0]} maxBarSize={8} isAnimationActive={false} />
          )}
        </ComposedChart>
      </ResponsiveContainer>
      {aba === 'forma' && (
        <div className="legenda">
          <span><span className="amostra faixa" />entre -30 e +20: sem sobrecarga e sem destreinar</span>
          <span>Forma = fitness menos fadiga</span>
        </div>
      )}
    </div>
  )
}
