import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useAderencia, useAderenciaAtiva, usePlano, usePlanoAtivo, usePlanos } from '../api/consultas'
import type { Aderencia, Plano as TPlano } from '../api/tipos'
import { Estado } from '../componentes/Estado'
import { hojeLocal, SemanasPlano, segundaDa } from '../componentes/SemanasPlano'
import { useDescreverPagina } from '../contexto'
import { dataCurta } from '../util/formato'

const STATUS_PLANO: Record<TPlano['status'], string> = { ativo: 'ativo', arquivado: 'arquivado', substituido: 'substituído' }

function Resumo({ a }: { a: Aderencia }) {
  const r = a.resumo
  return (
    <div className="grade grade-4">
      <div className="cartao">
        <div className="rotulo">Sessões feitas</div>
        <div className="numero-grande">{r.pct_feitas != null ? `${r.pct_feitas}%` : '-'}</div>
        <div className="fraco pequeno">{r.feitas} de {r.sessoes_vencidas} até hoje</div>
      </div>
      <div className="cartao">
        <div className="rotulo">No alvo</div>
        <div className="numero-grande">{r.feitas_no_alvo}</div>
        <div className="fraco pequeno">das {r.feitas} feitas</div>
      </div>
      <div className="cartao"><div className="rotulo">Perdidas</div><div className="numero-grande">{r.perdidas}</div></div>
      <div className="cartao">
        <div className="rotulo">Por vir / extras</div>
        <div className="numero-grande">{r.futuras} / {r.extras}</div>
        <div className="fraco pequeno">sessões futuras / treinos fora do plano</div>
      </div>
    </div>
  )
}

/** "semana 2 de 5" pelo calendário (segunda a domingo); nada antes do início nem depois do fim. */
function semanaDoPlano(inicio: string, fim: string, hoje: string): string | null {
  const dias = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000)
  const primeira = segundaDa(inicio)
  const total = Math.floor(dias(primeira, segundaDa(fim)) / 7) + 1
  if (hoje < inicio || hoje > fim) return null
  return `semana ${Math.floor(dias(primeira, segundaDa(hoje)) / 7) + 1} de ${total}`
}

function VerPlano({ plano, aderencia }: { plano: TPlano; aderencia: Aderencia | null | undefined }) {
  useDescreverPagina(`o usuário está vendo o plano #${plano.id} ("${plano.titulo}", ${plano.inicio} a ${plano.fim}, `
    + `${plano.status}); use plano_atual e aderencia_plano com esse id`)
  const [hoje] = useState(hojeLocal)
  const semana = plano.status === 'ativo' ? semanaDoPlano(plano.inicio, plano.fim, hoje) : null
  return (
    <div className="pilha">
      <div>
        <div className="linha entre">
          <h1>{plano.titulo}</h1>
          <span className={`etiqueta ${plano.status === 'ativo' ? 'e-ok' : 'e-neutro'}`}>{STATUS_PLANO[plano.status]}</span>
        </div>
        <p className="subtitulo">
          {dataCurta(plano.inicio)} a {dataCurta(plano.fim)}
          {semana && <> · {semana}</>}
          {plano.substituido_por && <> · substituído pelo <Link to={`/plano/${plano.substituido_por}`}>plano #{plano.substituido_por}</Link></>}
        </p>
      </div>
      {(plano.objetivo || plano.notas) && (
        <div className="cartao pilha cabecalho-plano">
          {plano.objetivo && <div><span className="rotulo">Objetivo</span><div className="objetivo-plano">{plano.objetivo}</div></div>}
          {plano.notas && <div><span className="rotulo">Como funciona</span><div className="notas-plano">{plano.notas}</div></div>}
        </div>
      )}
      {!plano.notas && plano.status === 'ativo' && (
        <div className="fraco pequeno">
          Para ver a lógica do plano aqui, peça no chat: "complete as notas do plano e de cada sessão".
        </div>
      )}
      {aderencia && <Resumo a={aderencia} />}
      {aderencia?.observacao && <div className="fraco pequeno">{aderencia.observacao}</div>}
      <div className="cartao">
        <SemanasPlano sessoes={plano.sessoes ?? []} aderencia={aderencia} />
        <div className="fraco pequeno" style={{ marginTop: 12 }}>Toque numa sessão para ver para que serve e como fazer.</div>
      </div>
    </div>
  )
}

function Historico() {
  const planos = usePlanos()
  return (
    <div className="cartao">
      <h2>Histórico de planos</h2>
      <Estado consulta={planos} vazio="Nenhum plano ainda.">
        {(lista) => (
          <table>
            <tbody>
              {lista.map((p) => (
                <tr key={p.id}>
                  <td><Link to={`/plano/${p.id}`}>{p.titulo}</Link></td>
                  <td className="fraco">{dataCurta(p.inicio, false)} a {dataCurta(p.fim, false)}</td>
                  <td>{STATUS_PLANO[p.status]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Estado>
    </div>
  )
}

function PlanoAtivo() {
  const plano = usePlanoAtivo()
  const aderencia = useAderenciaAtiva()
  return (
    <div className="pilha">
      <Estado consulta={plano} vazio={
        <div className="cartao pilha">
          <h1>Nenhum plano ativo</h1>
          <p className="fraco" style={{ margin: 0 }}>
            Abra o chat e peça um, por exemplo: "quero correr 10 km em 50 min em dezembro, posso treinar
            segunda, quarta e sábado". O treinador mostra o plano e só salva depois que você confirmar.
          </p>
        </div>
      }>
        {(p) => <VerPlano plano={p} aderencia={aderencia.data} />}
      </Estado>
      <Historico />
    </div>
  )
}

function PlanoPorId({ id }: { id: number }) {
  const plano = usePlano(id)
  const aderencia = useAderencia(id)
  return (
    <div className="pilha">
      <Link to="/plano" className="pequeno">voltar para o plano ativo</Link>
      <Estado consulta={plano}>{(p) => <VerPlano plano={p} aderencia={aderencia.data} />}</Estado>
    </div>
  )
}

export function Plano() {
  const { id } = useParams()
  return id ? <PlanoPorId id={Number(id)} /> : <PlanoAtivo />
}
