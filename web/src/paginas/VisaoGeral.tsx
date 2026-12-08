import { useState } from 'react'
import { Link } from 'react-router'
import {
  useAderenciaAtiva, useCargaAtual, useIndicadores, usePlanoAtivo, useSemanas, useSerieCarga, useTreino, useTreinos,
} from '../api/consultas'
import type { CargaAtual, EstadoForma, Indicadores, Plano, ResumoTreino, Semana } from '../api/tipos'
import { BarraFaixa } from '../componentes/BarraFaixa'
import { BarraZonas } from '../componentes/BarraZonas'
import { CabecalhoEstado } from '../componentes/CabecalhoEstado'
import { Estado } from '../componentes/Estado'
import { EtiquetaFaixa } from '../componentes/Etiquetas'
import { GraficoNoventaDias } from '../componentes/GraficoNoventaDias'
import { GraficoSemanasFaixa, resumoFaixas } from '../componentes/GraficoSemanasFaixa'
import { IconeSeta } from '../componentes/Icones'
import { ListaSemana, resumoDaSemana } from '../componentes/ListaSemana'
import { MedidorForma } from '../componentes/MedidorForma'
import { hojeLocal } from '../componentes/SemanasPlano'
import { useDescreverPagina, useFalarNoChat } from '../contexto'
import { dataExtenso, duracao, hora, numero, variacao } from '../util/formato'

/** O que cada estado da forma sugere para hoje (os mesmos nomes do prompt da IA). */
const FRASE_FORMA: Record<EstadoForma, string> = {
  sobrecarga: 'A fadiga passou muito do condicionamento: hora de aliviar.',
  treinando_forte: 'Carga alta e produtiva. Cuide do sono e da recuperação.',
  equilibrado: 'Carga e recuperação em equilíbrio.',
  descansado: 'Bom momento para o treino forte da semana ou para uma prova.',
  destreinando: 'Muitos dias de pouca carga: o condicionamento está caindo.',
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

function Cabecalho({ ind, carga }: { ind: Indicadores | undefined; carga: CargaAtual | undefined }) {
  const falar = useFalarNoChat()
  const forma = ind?.forma
  const antes = carga?.ha_7_dias
  const fadiga = forma && antes ? (forma.fadiga < antes.fadiga ? 'caindo' : 'subindo') : null
  return (
    <CabecalhoEstado
      contexto={`Visão geral · ${dataExtenso(ind?.dia ?? hojeLocal())}`}
      palavra={forma ? forma.rotulo : 'Aprendendo'}
      tom={forma?.tom ?? 'neutro'}
      resumo={forma ? (
        <>Forma <b>{variacao(forma.valor)}</b>{fadiga && ` e fadiga ${fadiga}`}. {FRASE_FORMA[forma.estado]}</>
      ) : 'Ainda não há carga registrada. Importe o Strava ou conecte o app.'}
      acoes={<button type="button" className="botao" onClick={falar}>Falar com o treinador</button>}
    />
  )
}

function CartaoForma({ ind, carga }: { ind: Indicadores; carga: CargaAtual | undefined }) {
  const f = ind.forma
  if (!f) return <div className="cartao vazio">Sem carga registrada ainda.</div>
  const antes = carga?.ha_7_dias
  const em7 = (agora: number, ha7?: number) => (ha7 === undefined ? undefined : `${variacao(agora - ha7)} em 7 dias`)
  return (
    <section className="cartao cartao-col">
      <div className="cartao-cab">
        <span className="rotulo">Forma do dia</span>
        <EtiquetaFaixa faixa={{ rotulo: `${f.rotulo} · ${variacao(f.valor, 0)}`, tom: f.tom, proporcao: null }} />
      </div>
      <MedidorForma forma={f.valor} estado={f.estado} />
      <div className="mini-numeros">
        <Mini rotulo="Fitness" valor={numero(f.fitness, 1)} detalhe={em7(f.fitness, antes?.fitness)} />
        <Mini rotulo="Fadiga" valor={numero(f.fadiga, 1)} detalhe={em7(f.fadiga, antes?.fadiga)} />
        <Mini rotulo="Forma" valor={variacao(f.valor)} detalhe={em7(f.valor, antes?.forma)} />
      </div>
    </section>
  )
}

/** "Semana 2 de 6" do plano ativo, contando a partir do início dele. */
function semanaDoPlano(plano: Plano, segunda: string): string | null {
  const dias = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000)
  const n = Math.floor(dias(plano.inicio, segunda) / 7) + 1
  const total = Math.ceil((dias(plano.inicio, plano.fim) + 1) / 7)
  return n >= 1 && n <= total ? `Semana ${n} de ${total}` : null
}

function CartaoSemana({ ind, plano }: { ind: Indicadores; plano: Plano | null | undefined }) {
  const s = ind.semana_km
  const temFaixa = s.minimo != null && s.maximo != null
  const comPlano = plano != null && s.planejado_restante > 0
  const qual = plano ? semanaDoPlano(plano, s.semana) : null
  return (
    <section className="cartao cartao-col">
      <div className="cartao-cab">
        <span className="rotulo">{plano ? 'Esta semana no plano' : 'Esta semana'}</span>
        <EtiquetaFaixa faixa={s} />
      </div>
      <div className="linha entre" style={{ alignItems: 'flex-end' }}>
        <div className="pilha" style={{ gap: 2 }}>
          <span className="rotulo">Feito</span>
          <span className="numero-grande">{numero(s.feito, 1)} <span className="unidade">km</span></span>
        </div>
        <div className="pilha" style={{ gap: 2, alignItems: 'flex-end' }}>
          <span className="rotulo">Faixa</span>
          <span className="numero-grande">{temFaixa ? `${numero(s.minimo)} a ${numero(s.maximo)}` : '-'}</span>
        </div>
      </div>
      <BarraFaixa feito={s.feito} previsto={s.previsto} faixa={temFaixa ? [s.minimo!, s.maximo!] : null} unidade="km"
                  rotulo={`${numero(s.feito, 1)} km feitos${comPlano ? `, semana fecha em ${numero(s.previsto, 1)} km` : ''}${
                    temFaixa ? `, faixa de ${numero(s.minimo)} a ${numero(s.maximo)} km` : ''}`} />
      <span className="rotulo">
        {[qual, comPlano ? `fecha em ${numero(s.previsto, 1)} km` : null].filter(Boolean).join(' · ')
          || (temFaixa ? `Média das 4 semanas anteriores: ${numero(s.media_4_semanas, 1)} km.`
            : 'Com menos de 4 semanas de corrida ainda não há faixa.')}
      </span>
    </section>
  )
}

function CartaoCarga({ ind }: { ind: Indicadores }) {
  const c = ind.carga_7_dias
  const temFaixa = c.minimo != null && c.maximo != null
  return (
    <section className="cartao cartao-col">
      <div className="cartao-cab">
        <span className="rotulo">Carga dos últimos 7 dias</span>
        <EtiquetaFaixa faixa={c} />
      </div>
      <span className="numero-grande">{numero(c.feito)} <span className="unidade">TRIMP</span></span>
      <BarraFaixa feito={c.feito} faixa={temFaixa ? [c.minimo!, c.maximo!] : null}
                  rotulo={`${numero(c.feito)} de carga em 7 dias${temFaixa ? `, faixa de ${numero(c.minimo)} a ${numero(c.maximo)}` : ''}`} />
      <span className="rotulo">
        {temFaixa ? `0,80 a 1,30 vezes a média de 4 semanas (${numero(c.media_4_semanas)}).`
          : 'Com menos de 4 semanas de carga ainda não há faixa.'}
      </span>
    </section>
  )
}

function UltimaCorrida({ t }: { t: ResumoTreino }) {
  const detalhe = useTreino(t.id)
  const zonas = detalhe.data?.zonas_fc_min
  return (
    <section className="cartao cartao-col">
      <div className="cartao-cab">
        <span className="rotulo">Última corrida</span>
        <span className="rotulo">{dataExtenso(t.data)}, {hora(t.data)}</span>
      </div>
      <span className="titulo-treino">{t.nome ?? 'Corrida'}</span>
      <span className="numero-grande">{numero(t.distancia_km, 1)} <span className="unidade">km</span></span>
      <div className="mini-numeros duas">
        <Mini rotulo="Tempo" valor={duracao(t.tempo_movimento_min)} />
        <Mini rotulo="Ritmo" valor={t.ritmo ?? '-'} />
        <Mini rotulo="FC média" valor={t.fc_media ? `${numero(t.fc_media)} bpm` : '-'} />
        <Mini rotulo="Carga" valor={numero(t.carga)} />
      </div>
      {zonas && Object.keys(zonas).length > 0 && (
        <>
          <span className="rotulo">Tempo em cada zona de FC</span>
          <BarraZonas zonas={zonas} compacto />
        </>
      )}
      <Link className="link-seta" to={`/treinos/${t.id}`}>Ver o treino <IconeSeta /></Link>
    </section>
  )
}

function SemanasCorrida({ semanas, atual }: { semanas: Semana[]; atual: Indicadores['semana_km'] | undefined }) {
  const barras = semanas.map((s) => ({
    semana: s.semana, feito: s.km, faixa: s.faixa,
    previsto: s.semana === atual?.semana ? atual.previsto : undefined,
  }))
  // a semana atual não conta: ainda está em andamento
  const { dentro, total } = resumoFaixas(barras.filter((b) => b.semana !== atual?.semana))
  const faixa = atual?.minimo != null && atual.maximo != null ? [atual.minimo, atual.maximo] as [number, number] : null
  return (
    <GraficoSemanasFaixa barras={barras} faixa={faixa} rotulo={`Corrida por semana · ${semanas.length} semanas`}
                         chamada={total ? `${dentro} de ${total} semanas sem passar da faixa` : 'Aprendendo seu ritmo'} />
  )
}

export function VisaoGeral() {
  useDescreverPagina('o usuário está na visão geral do painel (forma do dia, faixa da semana, carga de 7 dias, '
    + 'últimos 90 dias, corrida por semana, última corrida e a semana do plano)')
  const ind = useIndicadores()
  const carga = useCargaAtual()
  const serie = useSerieCarga(90)
  const semanas = useSemanas(12)
  const ultimo = useTreinos('run', 1, 0)
  const plano = usePlanoAtivo()
  const aderencia = useAderenciaAtiva()
  const [hojeNavegador] = useState(hojeLocal)
  const hoje = ind.data?.dia ?? hojeNavegador // o servidor sabe o dia no fuso da conta
  const semanaKm = ind.data?.semana_km

  return (
    <div className="pilha" style={{ gap: 20 }}>
      <Cabecalho ind={ind.data} carga={carga.data} />

      <Estado consulta={ind}>
        {(d) => (
          <div className="fila">
            <div className="estreito"><CartaoForma ind={d} carga={carga.data} /></div>
            <div className="estreito"><CartaoSemana ind={d} plano={plano.data} /></div>
            <div className="estreito"><CartaoCarga ind={d} /></div>
          </div>
        )}
      </Estado>

      <div className="fila">
        <div className="largo">
          <section className="cartao">
            <Estado consulta={serie} vazio="Sem carga registrada.">{(d) => <GraficoNoventaDias dados={d} />}</Estado>
          </section>
        </div>
        <div className="estreito">
          <Estado consulta={ultimo} vazio="Nenhuma corrida ainda.">{([t]) => <UltimaCorrida t={t} />}</Estado>
        </div>
      </div>

      <div className="fila">
        <div className="largo">
          <section className="cartao">
            <Estado consulta={semanas}>
              {(d) => <SemanasCorrida semanas={d} atual={semanaKm} />}
            </Estado>
          </section>
        </div>
        <div className="estreito">
          <section className="cartao cartao-col" style={{ gap: 8 }}>
            <div className="cartao-cab">
              <span className="rotulo">Esta semana</span>
              <span className="rotulo">{resumoDaSemana(aderencia.data, hoje)}</span>
            </div>
            <Estado consulta={plano} vazio="Nenhum plano ativo. Peça um no chat.">
              {(p) => <ListaSemana sessoes={p.sessoes ?? []} aderencia={aderencia.data} hoje={hoje} />}
            </Estado>
            {plano.data && <Link className="link-seta" to="/plano">Ver o plano <IconeSeta /></Link>}
          </section>
        </div>
      </div>

      {carga.data?.fc_max_origem === 'estimada' && (
        <div className="fraco pequeno">
          Zonas e carga usam FC máxima <strong>estimada</strong> de {carga.data.fc_max_usada} bpm.
        </div>
      )}
    </div>
  )
}
