import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/cliente'
import type { Conversa, Proposta, SemanaProposta } from '../api/tipos'
import { dataExtenso, numero } from '../util/formato'
import { BarraFaixa } from './BarraFaixa'
import { EtiquetaFaixa } from './Etiquetas'
import { metaPrincipal, titulo } from './SemanasPlano'

const SITUACAO: Record<Proposta['itens'][number]['acao'], [string, string]> = {
  alterar: ['', ''],
  cancelar: ['cancelada', 'tinta-ruim'],
  reativar: ['reativada', 'tinta-bom'],
  adicionar: ['nova', 'tinta-bom'],
}

function Item({ item }: { item: Proposta['itens'][number] }) {
  const { acao, antes, depois } = item
  const metaAntes = antes ? metaPrincipal(antes) : ''
  const metaDepois = metaPrincipal(depois)
  const mudouDia = antes != null && antes.dia !== depois.dia
  const [situacao, tinta] = SITUACAO[acao]
  const cancelada = acao === 'cancelar'
  return (
    <div className={`proposta-item${cancelada ? ' riscado' : ''}`}>
      <div className="proposta-item-texto">
        <strong>{dataExtenso(depois.dia)} · {titulo(depois)}</strong>
        <span className={`pequeno ${tinta || 'fraco'}`}>
          {[situacao, mudouDia && `antes em ${dataExtenso(antes.dia)}`].filter(Boolean).join(' · ')
            || depois.descricao || depois.notas || 'metas ajustadas'}
        </span>
      </div>
      {(metaAntes || metaDepois) && (
        <span className="proposta-item-meta">
          {acao === 'alterar' && metaAntes && metaAntes !== metaDepois && <s>{metaAntes}</s>}
          <span className={acao === 'alterar' && metaAntes !== metaDepois ? 'tinta-atencao' : ''}>
            {cancelada ? metaAntes || metaDepois : metaDepois}
          </span>
        </span>
      )}
    </div>
  )
}

const km = (v: number) => numero(v, v % 1 ? 1 : 0)
const resumoSemana = (s: SemanaProposta) => `${km(s.previsto)} km${s.proporcao != null ? ` · ${numero(s.proporcao, 2)}` : ''}`

/**
 * Proposta de mudanças no plano feita pela IA (fase 10, decisão 5): o que muda em cada sessão, a semana antes e
 * depois na faixa e os botões. Nada é gravado até "Salvar no plano".
 */
export function CartaoProposta({ proposta, conversaId, mensagemId }: {
  proposta: Proposta
  conversaId: number
  /** sem id (mensagem recém-chegada, ainda sem recarregar), os botões esperam */
  mensagemId?: number
}) {
  const qc = useQueryClient()
  const decidir = useMutation({
    mutationFn: (salvar: boolean) => api<Proposta>(
      `/chat/conversas/${conversaId}/mensagens/${mensagemId}/proposta`,
      { method: 'POST', body: JSON.stringify({ salvar }) },
    ),
    onSuccess: async (nova) => {
      qc.setQueryData<Conversa>(['conversas', conversaId], (c) => c && {
        ...c, mensagens: c.mensagens.map((m) => (m.id === mensagemId ? { ...m, proposta: nova } : m)),
      })
      if (nova.estado === 'salva') {
        await Promise.all([qc.invalidateQueries({ queryKey: ['planos'] }), qc.invalidateQueries({ queryKey: ['treinos'] })])
      }
    },
  })
  const [primeira] = proposta.semanas
  const d = primeira?.depois
  return (
    <section className="cartao-proposta" aria-label="Proposta de mudanças no plano">
      <div className="cartao-cab">
        <span className="rotulo">Proposta{primeira && ` · semana de ${dataExtenso(primeira.semana, false)}`}</span>
        {d && <EtiquetaFaixa faixa={d} />}
      </div>
      <div className="proposta-itens">
        {proposta.itens.map((item, i) => <Item key={i} item={item} />)}
      </div>
      {proposta.semanas.map((w) => (
        <div key={w.semana} className="linha entre proposta-semana">
          <span className="fraco">{proposta.semanas.length > 1 ? `Semana de ${dataExtenso(w.semana, false)}` : 'Semana'}</span>
          <span>
            {resumoSemana(w.antes) !== resumoSemana(w.depois) && <s className="fraco">{resumoSemana(w.antes)}</s>}{' '}
            <strong>{resumoSemana(w.depois)}</strong>
          </span>
        </div>
      ))}
      {d && (
        <BarraFaixa feito={d.feito} previsto={d.previsto} faixa={d.faixa_km} unidade="km"
                    rotulo={`Depois da mudança a semana fecha em ${km(d.previsto)} km${
                      d.faixa_km ? `, faixa de ${numero(d.faixa_km[0])} a ${numero(d.faixa_km[1])} km` : ''}`} />
      )}
      {proposta.estado === 'pendente' ? (
        <div className="linha proposta-botoes">
          <button type="button" className="botao" disabled={mensagemId == null || decidir.isPending}
                  onClick={() => decidir.mutate(true)}>Salvar no plano</button>
          <button type="button" className="link-botao" disabled={mensagemId == null || decidir.isPending}
                  onClick={() => decidir.mutate(false)}>Agora não</button>
        </div>
      ) : proposta.estado === 'salva'
        ? <div className="ok-caixa">Salvo no plano.</div>
        : <div className="fraco pequeno">Proposta descartada. O plano ficou como estava.</div>}
      {decidir.isError && <div className="erro-caixa">{decidir.error.message}</div>}
    </section>
  )
}
