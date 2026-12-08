import { Link, useParams } from 'react-router'
import { useAmostras, usePerfil, useTreino } from '../api/consultas'
import type { DetalheTreino } from '../api/tipos'
import { BarraZonas } from '../componentes/BarraZonas'
import { CabecalhoEstado } from '../componentes/CabecalhoEstado'
import { Estado } from '../componentes/Estado'
import { EtiquetaQualidadeFc } from '../componentes/Etiquetas'
import { GraficosTreino } from '../componentes/GraficosTreino'
import { Mapa } from '../componentes/Mapa'
import { useDescreverPagina, useFalarNoChat } from '../contexto'
import { dataCurta, dataExtenso, duracao, esporte, hora, km, numero } from '../util/formato'

function Dado({ rotulo, valor }: { rotulo: string; valor: string }) {
  return (
    <div className="mini">
      <span className="mini-rotulo">{rotulo}</span>
      <span className="mini-valor">{valor}</span>
    </div>
  )
}

function Resumo({ t }: { t: DetalheTreino }) {
  const endurance = ['run', 'walk', 'ride'].includes(t.esporte)
  return (
    <div className="mini-numeros auto">
      {endurance && <Dado rotulo="Distância" valor={km(t.distancia_km)} />}
      <Dado rotulo="Tempo em movimento" valor={duracao(t.tempo_movimento_min)} />
      {t.ritmo && <Dado rotulo="Ritmo médio" valor={t.ritmo} />}
      <Dado rotulo="FC média / máx." valor={`${numero(t.fc_media)} / ${numero(t.fc_max)} bpm`} />
      <Dado rotulo="Carga (TRIMP)" valor={numero(t.carga)} />
      {t.cadencia_ppm && <Dado rotulo="Cadência" valor={`${numero(t.cadencia_ppm)} ppm`} />}
      {t.ganho_elevacao_m != null && <Dado rotulo="Ganho de elevação" valor={`${numero(t.ganho_elevacao_m)} m`} />}
      {t.temperatura_c != null && (
        <Dado rotulo="Clima" valor={`${numero(t.temperatura_c)} °C${t.umidade_pct != null ? `, ${t.umidade_pct}%` : ''}`} />
      )}
      {t.percepcao_esforco != null && <Dado rotulo="Esforço percebido" valor={`${t.percepcao_esforco}/10`} />}
      {t.tenis && <Dado rotulo="Tênis" valor={t.tenis} />}
    </div>
  )
}

/** Segundos por km de "5:27/km". */
function segundos(r: string | null): number | null {
  const m = r?.match(/^(\d+):(\d{2})/)
  return m ? Number(m[1]) * 60 + Number(m[2]) : null
}

function Parciais({ t }: { t: DetalheTreino }) {
  if (!t.parciais.length) return <div className="vazio">Sem parciais.</div>
  const ritmos = t.parciais.map((p) => segundos(p.ritmo)).filter((v): v is number => v != null)
  const [rapido, lento] = [Math.min(...ritmos), Math.max(...ritmos)]
  // barra maior = km mais rápido; o mais lento ainda aparece com 35%
  const largura = (s: number | null) => (s == null ? 0 : lento === rapido ? 100 : 35 + (65 * (lento - s)) / (lento - rapido))
  return (
    <table className="parciais">
      <thead>
        <tr><th>Km</th><th>Ritmo</th><th className="num">FC</th><th className="num">Elevação</th></tr>
      </thead>
      <tbody>
        {t.parciais.map((p) => {
          const s = segundos(p.ritmo)
          return (
            <tr key={p.km}>
              <td>{p.distancia_m < 990 ? `${p.km} (${p.distancia_m} m)` : p.km}</td>
              <td>
                <span className="parcial-ritmo">
                  <span className="parcial-trilho">
                    <span className={`parcial-barra${s === rapido ? ' rapido' : ''}`} style={{ width: `${largura(s)}%` }} />
                  </span>
                  <span>{p.ritmo ?? '-'}</span>
                </span>
              </td>
              <td className="num">{numero(p.fc_media)}</td>
              <td className="num">{p.elevacao_m != null ? `${p.elevacao_m > 0 ? '+' : ''}${numero(p.elevacao_m, 0)} m` : '-'}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

export function Treino() {
  const id = Number(useParams().id)
  const treino = useTreino(id)
  const amostras = useAmostras(id)
  const perfil = usePerfil()
  const atual = treino.data
  const falar = useFalarNoChat()
  useDescreverPagina(atual ? `o usuário está vendo o treino #${atual.id} (${esporte(atual.esporte)} de ${dataCurta(atual.data)}`
    + `${atual.distancia_km ? `, ${km(atual.distancia_km)}` : ''}); use detalhe_treino com esse id` : null)

  return (
    <Estado consulta={treino}>
      {(t) => (
        <div className="pilha" style={{ gap: 20 }}>
          <div>
            <Link to="/treinos" className="link-seta">voltar para treinos</Link>
            <CabecalhoEstado
              contexto={`${esporte(t.esporte)} · ${dataExtenso(t.data)}, ${hora(t.data)} · #${t.id}`}
              palavra={t.nome ?? esporte(t.esporte)}
              resumo={[t.distancia_km ? km(t.distancia_km, 1) : null, duracao(t.tempo_movimento_min),
                t.ritmo, t.fc_media ? `FC média ${numero(t.fc_media)} bpm` : null].filter(Boolean).join(' · ')}
              acoes={<>
                {t.possivel_duplicata_de && (
                  <Link to={`/treinos/${t.possivel_duplicata_de}`} className="etiqueta e-neutro">duplicata de #{t.possivel_duplicata_de}</Link>
                )}
                <EtiquetaQualidadeFc qualidade={t.qualidade_fc} />
                <button type="button" className="botao" onClick={falar}>Perguntar sobre este treino</button>
              </>}
            />
          </div>
          {t.descricao && <div className="cartao">{t.descricao}</div>}
          <section className="cartao"><Resumo t={t} /></section>

          <Estado consulta={amostras} vazio={<div className="cartao vazio">Este treino não tem arquivo com dados ao longo do tempo.</div>}>
            {(a) => (
              <div className="fila">
                <div className="largo">
                  <section className="cartao cartao-col"><span className="rotulo">Percurso</span><Mapa amostras={a} /></section>
                </div>
                <div className="estreito">
                  <section className="cartao cartao-col">
                    <span className="rotulo">Ao longo do treino</span>
                    <GraficosTreino amostras={a} mostrarRitmo={t.esporte === 'run' || t.esporte === 'walk'} />
                  </section>
                </div>
              </div>
            )}
          </Estado>

          <div className="fila">
            <div className="largo">
              <section className="cartao cartao-col"><span className="rotulo">Parciais por km</span><Parciais t={t} /></section>
            </div>
            <div className="estreito" style={{ gap: 20 }}>
              <section className="cartao cartao-col">
                <span className="rotulo">Tempo por zona de FC</span>
                {t.zonas_fc_min ? <BarraZonas zonas={t.zonas_fc_min} faixas={perfil.data?.zonas_fc} />
                  : <div className="vazio">Sem zonas para este treino.</div>}
                {perfil.data?.fc_max_origem === 'estimada' && (
                  <div className="fraco pequeno" style={{ marginTop: 8 }}>
                    Zonas por % da FC máxima <strong>estimada</strong> ({perfil.data.fc_max} bpm).
                  </div>
                )}
              </section>
              <section className="cartao cartao-col">
                <span className="rotulo">Sensações</span>
                {t.sensacoes.length === 0
                  ? <div className="fraco">Nada registrado. Conte no chat como foi.</div>
                  : t.sensacoes.map((s) => (
                    <div key={s.id} style={{ marginBottom: 8 }}>
                      {s.rpe != null && <span className="etiqueta e-destaque">esforço {s.rpe}/10</span>} {s.texto}
                      {s.tags?.length ? <div className="fraco pequeno">{s.tags.join(', ')}</div> : null}
                    </div>
                  ))}
              </section>
            </div>
          </div>
        </div>
      )}
    </Estado>
  )
}
