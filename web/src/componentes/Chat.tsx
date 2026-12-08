import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api } from '../api/cliente'
import { useConversa, useConversas, useOpcoesChat } from '../api/consultas'
import type { Conversa, MensagemChat, ProvedorIA, RespostaChat } from '../api/tipos'
import { useContextoPagina } from '../contexto'
import { CartaoProposta } from './CartaoProposta'
import { IconeAbrir, IconeEnviar, IconeFechar, IconeMais, Logo } from './Icones'

// Ferramentas que gravam algo: depois delas, os dados da tela são recarregados.
const GRAVAM = new Set(['salvar_plano', 'alterar_plano', 'alterar_sessao', 'adicionar_sessao', 'arquivar_plano', 'registrar_sensacao'])

const NOMES_FERRAMENTAS: Record<string, string> = {
  ultimo_treino: 'último treino', detalhe_treino: 'detalhe do treino', listar_treinos: 'lista de treinos',
  resumo_semanas: 'semanas', carga_atual: 'carga', perfil_atleta: 'perfil', registrar_sensacao: 'registrou sensação',
  ver_sensacoes: 'sensações', status_sincronizacao: 'sincronização', salvar_plano: 'salvou o plano',
  plano_atual: 'plano', aderencia_plano: 'aderência', alterar_plano: 'alterou o plano', alterar_sessao: 'alterou sessão',
  adicionar_sessao: 'acrescentou sessão', arquivar_plano: 'arquivou o plano', listar_planos: 'planos',
  propor_mudancas: 'propôs mudanças', faixa_da_semana: 'faixa da semana',
}

const NOME_PROVEDOR: Record<ProvedorIA, string> = { claude: 'Claude', gemini: 'Gemini' }

// A resposta da IA nunca mostra imagens: uma instrução escondida nos dados (prompt injection) poderia pedir uma
// imagem de outro site com dados no endereço, e só carregar a imagem já os entregaria. A CSP do servidor também
// bloqueia imagens de fora; isto vale ainda no app, onde o painel roda sem ela.
const SEM_IMAGENS = ['img']

// O Gemini às vezes escreve códigos de emoji (":check_mark:", ":bullet_point:") no lugar de listas em Markdown.
// Os que marcam item viram item de lista; os outros somem. Só pega nomes em letras minúsculas e "_" entre dois-pontos
// com espaço ou começo de linha antes, então horários e ritmos (4:40/km) não são tocados.
const MARCA_DE_ITEM = /(^|\s):(bullet_point|check_mark|white_check_mark|heavy_check_mark|check_mark_button|small_blue_diamond|small_orange_diamond|arrow_right|point_right|black_small_square|white_small_square):\s*/g
const CODIGO_EMOJI = /(^|\s):[a-z]+(?:_[a-z]+)*:(?=\s|$)/g

export function limparEmojis(texto: string): string {
  return texto.replace(MARCA_DE_ITEM, '\n- ').replace(CODIGO_EMOJI, '$1').replace(/\n{3,}/g, '\n\n')
}

function Mensagem({ m, conversaId }: {
  m: Pick<MensagemChat, 'papel' | 'texto' | 'ferramentas' | 'id' | 'proposta'>
  conversaId?: number | null
}) {
  if (m.papel === 'user') return <div className="msg user">{m.texto}</div>
  return (
    <div className="msg assistant">
      <div className="msg-autor"><Logo tamanho={16} /> Treinador</div>
      <Markdown remarkPlugins={[remarkGfm]} disallowedElements={SEM_IMAGENS}>{limparEmojis(m.texto)}</Markdown>
      {m.proposta && conversaId != null && <CartaoProposta proposta={m.proposta} conversaId={conversaId} mensagemId={m.id} />}
      {m.ferramentas?.length ? (
        <div className="ferramentas">
          consultou
          {[...new Set(m.ferramentas.map((f) => NOMES_FERRAMENTAS[f] ?? f))].map((f) => <span key={f} className="pilula">{f}</span>)}
        </div>
      ) : null}
    </div>
  )
}

/** No PC abre ao lado (com `fechar`); no celular é a página /chat (`pagina`). */
export function Chat({ fechar, pagina }: { fechar?: () => void; pagina?: boolean }) {
  const qc = useQueryClient()
  const { descricao } = useContextoPagina()
  const [conversaId, setConversaId] = useState<number | null>(null)
  const [escolhido, setEscolhido] = useState<ProvedorIA | null>(null)
  const [texto, setTexto] = useState('')
  const [usarContexto, setUsarContexto] = useState(true)
  const conversas = useConversas()
  const opcoes = useOpcoesChat()
  // O servidor diz quais provedores valem aqui (no servidor, só o Gemini) e se esta conta pode usar o chat.
  const permitidos = opcoes.data?.provedores ?? []
  const provedor: ProvedorIA = escolhido && permitidos.includes(escolhido) ? escolhido : (opcoes.data?.padrao ?? 'gemini')
  const conversa = useConversa(conversaId)
  const fim = useRef<HTMLDivElement>(null)

  const enviar = useMutation({
    mutationFn: (mensagem: string) => api<RespostaChat>('/chat', {
      method: 'POST',
      body: JSON.stringify({
        mensagem, conversa_id: conversaId, provedor: conversaId ? null : provedor,
        contexto: usarContexto ? descricao : null,
      }),
    }),
    onSuccess: async (r, mensagem) => {
      // Mostra pergunta e resposta na hora, sem esperar buscar a conversa de novo (no celular isso demora
      // e a tela ficava vazia). A busca logo abaixo confirma com o que ficou gravado no PC.
      qc.setQueryData<Conversa>(['conversas', r.conversa_id], (antes) => ({
        ...(antes ?? { id: r.conversa_id, titulo: mensagem.slice(0, 80), provedor: r.provedor, atualizada: '', criada: '' }),
        mensagens: [
          ...(antes?.mensagens ?? []),
          { papel: 'user', texto: mensagem, quando: '', ferramentas: null },
          {
            id: r.mensagem_id, papel: 'assistant', texto: r.resposta, quando: '', ferramentas: r.ferramentas,
            ...(r.proposta ? { proposta: r.proposta } : {}),
          },
        ],
      }))
      setConversaId(r.conversa_id)
      await qc.invalidateQueries({ queryKey: ['conversas'] })
      if (r.ferramentas.some((f) => GRAVAM.has(f))) {
        await Promise.all([qc.invalidateQueries({ queryKey: ['planos'] }), qc.invalidateQueries({ queryKey: ['treinos'] })])
      }
    },
  })

  const mensagens = conversa.data?.mensagens ?? []
  // Com chaves de propósito: o efeito não pode devolver nada. No Chrome scrollIntoView devolve uma Promise,
  // e o React tentava chamá-la como função de limpeza ao enviar ("destroy is not a function").
  useEffect(() => {
    fim.current?.scrollIntoView?.({ behavior: 'smooth' })
    // As dependências são o gatilho de propósito: rolar quando chega mensagem ou quando começa o envio.
    // oxlint-disable-next-line react/exhaustive-effect-dependencies
  }, [mensagens.length, enviar.isPending])

  function mandar() {
    const m = texto.trim()
    if (!m || enviar.isPending) return
    setTexto('')
    enviar.mutate(m)
  }

  function teclado(ev: KeyboardEvent<HTMLTextAreaElement>) {
    if (ev.key === 'Enter' && !ev.shiftKey) {
      ev.preventDefault()
      mandar()
    }
  }

  const provedorAtual = conversa.data?.provedor ?? provedor
  const liberado = opcoes.data?.liberado ?? true
  // Conversa antiga com um provedor que não vale aqui (ex.: Claude, vinda do PC): dá para ler, não para continuar.
  const conversaParada = conversaId != null && conversa.data != null && opcoes.data != null
    && !permitidos.includes(conversa.data.provedor)

  const titulo = conversaId == null ? 'Nova conversa' : (conversa.data?.titulo ?? `Conversa ${conversaId}`)
  // "na visão geral do painel" ou "vendo o plano #3": a parte antes do parêntese, sem o começo
  const vendo = descricao?.split(' (')[0].replace('o usuário está ', '')

  return (
    <aside className={`chat${pagina ? ' pagina' : ''}`}>
      <div className="chat-cab">
        <div className="chat-titulo">
          <h2>Treinador</h2>
          <label className="chat-conversa">
            <span className="so-leitor">Conversa</span>
            <select value={conversaId ?? ''} onChange={(e) => setConversaId(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Nova conversa</option>
              {(conversas.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.titulo ?? `Conversa ${c.id}`} ({NOME_PROVEDOR[c.provedor] ?? c.provedor})</option>
              ))}
            </select>
            <span aria-hidden="true">{titulo} · com {NOME_PROVEDOR[provedorAtual]}</span>
            <IconeAbrir />
          </label>
        </div>
        {conversaId != null && (
          <button type="button" className="botao-icone" onClick={() => setConversaId(null)} aria-label="Nova conversa"
                  title="Nova conversa"><IconeMais /></button>
        )}
        {fechar && (
          <button type="button" className="botao-icone" onClick={fechar} aria-label="Fechar o chat" title="Fechar o chat">
            <IconeFechar />
          </button>
        )}
      </div>

      <div className="chat-msgs">
        {conversaId == null && !enviar.isPending && (
          <div className="chat-inicio">
            <p>Pergunte sobre seus treinos, peça um plano ou conte como se sentiu. Os números vêm do banco; a IA interpreta.</p>
            <p className="fraco pequeno">
              O treinador não substitui médico nem fisioterapeuta: com dor que piora ao correr, pare e procure um.
            </p>
          </div>
        )}
        {mensagens.map((m, i) => <Mensagem key={m.id ?? `nova-${i}`} m={m} conversaId={conversaId} />)}
        {enviar.isPending && (
          <>
            <Mensagem m={{ papel: 'user', texto: enviar.variables ?? '', ferramentas: null }} />
            <div className="msg assistant fraco">
              <div className="msg-autor"><Logo tamanho={16} /> Treinador</div>
              <span className="pensando">{NOME_PROVEDOR[provedorAtual]} pensando</span>
            </div>
          </>
        )}
        {enviar.isError && <div className="erro-caixa">{enviar.error.message}</div>}
        {conversaParada && (
          <div className="aviso-caixa">
            Esta conversa foi com o {NOME_PROVEDOR[provedorAtual]}, que não está disponível aqui. Dá para ler;
            para continuar, comece uma nova conversa.
          </div>
        )}
        <div ref={fim} />
      </div>

      {!liberado ? (
        <div className="chat-form fraco pequeno">
          O chat está liberado só para o dono do Pace Lab por enquanto.
        </div>
      ) : (
      <div className="chat-form">
        {vendo && (
          <label className="contexto-chat">
            <input type="checkbox" checked={usarContexto} onChange={(e) => setUsarContexto(e.target.checked)} />
            <span>Mandar o que estou vendo · <b>{vendo}</b></span>
          </label>
        )}
        <div className="chat-campo">
          <textarea value={texto} onChange={(e) => setTexto(e.target.value)} onKeyDown={teclado}
                    aria-label="Mensagem" placeholder="Pergunte ou conte como se sentiu" />
          <button type="button" className="chat-enviar" onClick={mandar} aria-label="Enviar" title="Enviar (Enter)"
                  disabled={!texto.trim() || enviar.isPending || conversaParada}>
            <IconeEnviar />
          </button>
        </div>
        {conversaId == null && permitidos.length > 1 && (
          <div className="abas pequenas" role="group" aria-label="Quem responde">
            {permitidos.map((p) => (
              <button key={p} type="button" className={provedor === p ? 'ativa' : ''} onClick={() => setEscolhido(p)}>
                {NOME_PROVEDOR[p]}
              </button>
            ))}
          </div>
        )}
      </div>
      )}
    </aside>
  )
}
