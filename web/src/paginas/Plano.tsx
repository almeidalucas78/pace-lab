import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useAderencia, useAderenciaAtiva, useIndicadores, usePlano, usePlanoAtivo, usePlanos } from '../api/consultas'
import type { Aderencia, Indicadores, Plano as TPlano } from '../api/tipos'
import { BarraFaixa } from '../componentes/BarraFaixa'
import { CabecalhoEstado } from '../componentes/CabecalhoEstado'
import { Estado } from '../componentes/Estado'
import { EtiquetaFaixa } from '../componentes/Etiquetas'
import { GraficoSemanasFaixa, resumoFaixas } from '../componentes/GraficoSemanasFaixa'
import { IconeSeta } from '../componentes/Icones'
import { ListaSemana, resumoDaSemana } from '../componentes/ListaSemana'
import { hojeLocal, SemanasPlano, segundaDa } from '../componentes/SemanasPlano'
import { useDescreverPagina, useFalarNoChat } from '../contexto'
import { dataExtenso, numero } from '../util/formato'

const STATUS_PLANO: Record<TPlano['status'], string> = { ativo: 'ativo', arquivado: 'arquivado', substituido: 'substituído' }
const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const mes = (iso: string) => MESES[Number(iso.slice(5, 7)) - 1]

const dias = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000)

/** Semana do plano em que `hoje` cai (1 a total) pelo calendário de segunda a domingo; null fora do plano. */
function semanaDoPlano(plano: TPlano, hoje: string): { n: number; total: number } | null {
  const primeira = segundaDa(plano.inicio)
  const total = Math.floor(dias(primeira, segundaDa(plano.fim)) / 7) + 1
  if (hoje < plano.inicio || hoje > plano.fim) return null
  return { n: Math.floor(dias(primeira, segundaDa(hoje)) / 7) + 1, total }
}

function Mini({ rotulo, valor, detalhe }: { rotulo: string; valor: string; detalhe?: string }) {
  return (
    <div className="mini">
      <span className="mini-rotulo">{rotulo}</span>
      <span className="mini-valor">{valor}</span>
      {detalhe && <span className="mini-detalhe">{detalhe}</span>}
    </div>
  )
}

function Cabecalho({ plano, ind, hoje }: { plano: TPlano; ind: Indicadores | undefined; hoje: string }) {
  const falar = useFalarNoChat()
  const semana = plano.status === 'ativo' ? semanaDoPlano(plano, hoje) : null
  const s = ind?.semana_km
  const contexto = ['Plano', semana && `semana ${semana.n} de ${semana.total}`, dataExtenso(hoje)].filter(Boolean).join(' · ')
  if (!semana || !s) {
    return (
      <CabecalhoEstado contexto={`Plano · ${STATUS_PLANO[plano.status]}`} palavra={plano.titulo}
                       resumo={`${dataExtenso(plano.inicio, false)} a ${dataExtenso(plano.fim, false)}${
                         plano.objetivo ? `. ${plano.objetivo}` : ''}`} />
    )
  }
  return (
    <CabecalhoEstado
      contexto={contexto}
      palavra={s.rotulo}
      tom={s.tom}
      resumo={<>
        {plano.objetivo ?? plano.titulo}. A semana fecha em <b>{numero(s.previsto, 1)} km
        {s.proporcao != null && ` · ${numero(s.proporcao, 2)}`}</b>.
      </>}
      acoes={<button type="button" className="botao" onClick={falar}>Ajustar a semana no chat</button>}
    />
  )
}

function CartaoSemana({ ind, semana, segunda }: { ind: Indicadores; semana: { n: number; total: number }; segunda: string }) {
  const s = ind.semana_km
  const temFaixa = s.minimo != null && s.maximo != null
  const domingo = new Date(Date.parse(segunda) + 6 * 86_400_000).toISOString().slice(0, 10)
  const intervalo = mes(segunda) === mes(domingo)
    ? `${Number(segunda.slice(8))} a ${dataExtenso(domingo, false)}`
    : `${dataExtenso(segunda, false)} a ${dataExtenso(domingo, false)}`
  return (
    <section className="cartao cartao-col">
      <div className="cartao-cab">
        <span className="rotulo">Semana {semana.n} de {semana.total} · {intervalo}</span>
        <EtiquetaFaixa faixa={s} />
      </div>
      <div className="linha entre" style={{ alignItems: 'flex-end' }}>
        <div className="pilha" style={{ gap: 2 }}>
          <span className="rotulo">Feito até agora</span>
          <span className="numero-grande">{numero(s.feito, 1)} <span className="unidade">km</span></span>
        </div>
        <div className="pilha" style={{ gap: 2, alignItems: 'flex-end' }}>
          <span className="rotulo">Faixa da semana</span>
          <span className="numero-grande">{temFaixa ? `${numero(s.minimo)} a ${numero(s.maximo)}` : '-'}</span>
        </div>
      </div>
      <BarraFaixa feito={s.feito} previsto={s.previsto} faixa={temFaixa ? [s.minimo!, s.maximo!] : null} unidade="km"
                  rotulo={`${numero(s.feito, 1)} km feitos, semana fecha em ${numero(s.previsto, 1)} km${
                    temFaixa ? `, faixa de ${numero(s.minimo)} a ${numero(s.maximo)} km` : ''}`} />
      <span className="rotulo">
        {temFaixa
          ? `Faixa: de 0,80 a 1,30 vezes a média das 4 semanas anteriores (${numero(s.media_4_semanas, 1)} km). `
            + `O plano fecha em ${numero(s.previsto, 1)} km.`
          : 'Com menos de 4 semanas de corrida ainda não há faixa.'}
      </span>
    </section>
  )
}

function CartaoObjetivo({ plano, a, hoje }: { plano: TPlano; a: Aderencia | null | undefined; hoje: string }) {
  const semana = semanaDoPlano(plano, hoje)
  const total = a?.semanas.length ?? Math.floor(dias(segundaDa(plano.inicio), segundaDa(plano.fim)) / 7) + 1
  const r = a?.resumo
  const perdidas = a?.sessoes.filter((l) => l.status === 'perdida') ?? []
  const atual = semana?.n ?? (hoje > plano.fim ? total + 1 : 0)
  return (
    <section className="cartao cartao-col">
      <span className="rotulo">{plano.objetivo ? `Objetivo · ${plano.titulo}` : 'Plano'}</span>
      <span className="titulo-treino">{plano.objetivo ?? plano.titulo}</span>
      <span className="rotulo">
        {dataExtenso(plano.inicio)} a {dataExtenso(plano.fim)} · {total} {total === 1 ? 'semana' : 'semanas'}
      </span>
      <div className="pilha" style={{ gap: 6 }}>
        <div className="linha-tempo" role="img" aria-label={semana ? `semana ${semana.n} de ${total}` : `${total} semanas`}>
          {Array.from({ length: total }, (_, i) => (
            <span key={i} className={i + 1 < atual ? 'passada' : i + 1 === atual ? 'atual' : ''} />
          ))}
        </div>
        <div className="linha entre fraco pequeno">
          <span>{dataExtenso(plano.inicio, false)}</span>
          {semana && <strong>semana {semana.n}</strong>}
          <span>{dataExtenso(plano.fim, false)}</span>
        </div>
      </div>
      {r && (
        <div className="mini-numeros duas">
          <Mini rotulo="Sessões feitas" valor={`${r.feitas} de ${r.sessoes_vencidas}`}
                detalhe={r.pct_feitas != null ? `${r.pct_feitas}% até hoje` : 'nada vencido ainda'} />
          <Mini rotulo="No alvo" valor={`${r.feitas_no_alvo} de ${r.feitas}`} detalhe="das feitas" />
          <Mini rotulo="Perdidas" valor={String(r.perdidas)}
                detalhe={perdidas.length ? dataExtenso(perdidas[perdidas.length - 1].dia) : undefined} />
          <Mini rotulo="Fora do plano" valor={String(r.extras)} detalhe="treinos extras" />
        </div>
      )}
    </section>
  )
}

function ComoFunciona({ plano }: { plano: TPlano }) {
  const [tudo, setTudo] = useState(false)
  const notas = plano.notas
  if (!notas) {
    return (
      <section className="cartao cartao-col">
        <span className="rotulo">Como o plano funciona</span>
        <p className="fraco" style={{ margin: 0 }}>
          Para ver a lógica do plano aqui, peça no chat: "complete as notas do plano e de cada sessão".
        </p>
      </section>
    )
  }
  const longo = notas.length > 420
  return (
    <section className="cartao cartao-col">
      <span className="rotulo">Como o plano funciona</span>
      <div className="notas-plano">{longo && !tudo ? `${notas.slice(0, 400).trimEnd()}...` : notas}</div>
      {longo && (
        <button type="button" className="link-seta limpo" onClick={() => setTudo(!tudo)}>
          {tudo ? 'Mostrar menos' : 'Ler tudo'} <IconeSeta />
        </button>
      )}
    </section>
  )
}

function SemanasDoPlano({ a, ind }: { a: Aderencia; ind: Indicadores | undefined }) {
  const barras = a.semanas.map((w) => ({
    semana: w.semana, feito: w.km_corrida_feitos, previsto: w.km_corrida_previstos, faixa: w.faixa, proporcao: w.proporcao,
  }))
  const { dentro, total } = resumoFaixas(barras)
  const s = ind?.semana_km
  const faixa = s && s.minimo != null && s.maximo != null && barras.some((b) => b.semana === s.semana)
    ? [s.minimo, s.maximo] as [number, number] : null
  const chamada = !total ? 'Aprendendo seu ritmo'
    : dentro === total ? `Todas as ${total} semanas dentro ou abaixo da faixa`
      : `${dentro} de ${total} semanas dentro ou abaixo da faixa`
  return <GraficoSemanasFaixa barras={barras} faixa={faixa} rotulo="Semanas do plano" chamada={chamada} proporcoes />
}

function PlanosAnteriores({ atual }: { atual: number }) {
  const planos = usePlanos()
  const outros = planos.data?.filter((p) => p.id !== atual) ?? []
  return (
    <section className="cartao cartao-col" style={{ gap: 8 }}>
      <span className="rotulo">Planos anteriores</span>
      {outros.length === 0 ? <div className="vazio">Nenhum outro plano.</div> : (
        <div className="lista-semana">
          {outros.map((p) => (
            <Link key={p.id} to={`/plano/${p.id}`} className="item-semana limpo">
              <span className="item-semana-texto">
                <span className="item-semana-dia">{p.titulo}</span>
                <span className="item-semana-tipo">{mes(p.inicio)} a {mes(p.fim)} · {STATUS_PLANO[p.status]}</span>
              </span>
              <IconeSeta />
            </Link>
          ))}
        </div>
      )}
    </section>
  )
}

function VerPlano({ plano, aderencia }: { plano: TPlano; aderencia: Aderencia | null | undefined }) {
  useDescreverPagina(`o usuário está vendo o plano #${plano.id} ("${plano.titulo}", ${plano.inicio} a ${plano.fim}, `
    + `${plano.status}); use plano_atual e aderencia_plano com esse id, e faixa_da_semana para a semana atual`)
  const ind = useIndicadores()
  const [hojeNavegador] = useState(hojeLocal)
  const hoje = ind.data?.dia ?? hojeNavegador
  const semana = plano.status === 'ativo' ? semanaDoPlano(plano, hoje) : null
  const resumo = resumoDaSemana(aderencia, hoje)
  return (
    <div className="pilha" style={{ gap: 20 }}>
      <Cabecalho plano={plano} ind={ind.data} hoje={hoje} />
      {plano.substituido_por && (
        <div className="aviso-caixa">
          Este plano foi substituído pelo <Link to={`/plano/${plano.substituido_por}`}>plano #{plano.substituido_por}</Link>.
        </div>
      )}

      <div className="fila">
        {semana && ind.data && (
          <div className="largo"><CartaoSemana ind={ind.data} semana={semana} segunda={segundaDa(hoje)} /></div>
        )}
        <div className={semana && ind.data ? 'estreito' : 'largo'}><CartaoObjetivo plano={plano} a={aderencia} hoje={hoje} /></div>
      </div>
      {aderencia?.observacao && <div className="fraco pequeno">{aderencia.observacao}</div>}

      <div className="fila">
        <div className="largo">
          <section className="cartao cartao-col" style={{ gap: 8 }}>
            {semana && (
              <>
                <div className="cartao-cab">
                  <h2 className="titulo-treino" style={{ margin: 0 }}>Esta semana</h2>
                  <span className="rotulo">{[resumo, 'toque numa sessão para ver detalhes'].filter(Boolean).join(' · ')}</span>
                </div>
                <ListaSemana sessoes={plano.sessoes ?? []} aderencia={aderencia} hoje={hoje} comStatus />
              </>
            )}
            <details className="todas-semanas" open={!semana}>
              <summary>Todas as sessões do plano</summary>
              <div style={{ marginTop: 12 }}>
                <SemanasPlano sessoes={plano.sessoes ?? []} aderencia={aderencia} />
              </div>
            </details>
          </section>
        </div>
        <div className="estreito"><ComoFunciona plano={plano} /></div>
      </div>

      <div className="fila">
        {aderencia && aderencia.semanas.length > 0 && (
          <div className="largo"><section className="cartao"><SemanasDoPlano a={aderencia} ind={ind.data} /></section></div>
        )}
        <div className="estreito"><PlanosAnteriores atual={plano.id} /></div>
      </div>
    </div>
  )
}

function PlanoAtivo() {
  const plano = usePlanoAtivo()
  const aderencia = useAderenciaAtiva()
  return (
    <Estado consulta={plano} vazio={
      <div className="pilha" style={{ gap: 20 }}>
        <CabecalhoEstado contexto="Plano" palavra="Sem plano"
                         resumo={'Abra o chat e peça um, por exemplo: "quero correr 10 km em 50 min em dezembro, posso '
                           + 'treinar segunda, quarta e sábado". O treinador mostra o plano e só salva depois que você confirmar.'} />
        <PlanosAnteriores atual={0} />
      </div>
    }>
      {(p) => <VerPlano plano={p} aderencia={aderencia.data} />}
    </Estado>
  )
}

function PlanoPorId({ id }: { id: number }) {
  const plano = usePlano(id)
  const aderencia = useAderencia(id)
  return (
    <div className="pilha">
      <Link to="/plano" className="link-seta">voltar para o plano ativo</Link>
      <Estado consulta={plano}>{(p) => <VerPlano plano={p} aderencia={aderencia.data} />}</Estado>
    </div>
  )
}

export function Plano() {
  const { id } = useParams()
  return id ? <PlanoPorId id={Number(id)} /> : <PlanoAtivo />
}
