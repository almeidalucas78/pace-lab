import { lazy, Suspense, useCallback, useEffect, useReducer, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router'
import { usePerfil, useSituacaoSync } from './api/consultas'
import { entrou, lerSessao } from './api/cliente'
import { AvisoConexao, BotaoAtualizar } from './componentes/Conexao'
import { ErroTela } from './componentes/ErroTela'
import {
  IconeCelular, IconeChat, IconeConta, IconePlano, IconeTreinos, IconeVisao, Logo,
} from './componentes/Icones'
import { AtualizacaoApp } from './componentes/AtualizacaoApp'
import { Sincronizacao } from './componentes/Sincronizacao'
import { VersaoNova } from './componentes/VersaoNova'
import { ConectarApp, desafioPendente } from './paginas/ConectarApp'
import { Entrar } from './paginas/Entrar'
import { EntrarApp } from './paginas/EntrarApp'
import { AbrirChat } from './contexto'
import { ehApp } from './plataforma'
import { haQuanto } from './util/formato'

// Cada página (e o chat) vira um arquivo separado: gráficos, mapa e markdown só carregam quando abertos.
const VisaoGeral = lazy(() => import('./paginas/VisaoGeral').then((m) => ({ default: m.VisaoGeral })))
const Treinos = lazy(() => import('./paginas/Treinos').then((m) => ({ default: m.Treinos })))
const Treino = lazy(() => import('./paginas/Treino').then((m) => ({ default: m.Treino })))
const Plano = lazy(() => import('./paginas/Plano').then((m) => ({ default: m.Plano })))
const Conectar = lazy(() => import('./paginas/Conectar').then((m) => ({ default: m.Conectar })))
const Conta = lazy(() => import('./paginas/Conta').then((m) => ({ default: m.Conta })))
const Chat = lazy(() => import('./componentes/Chat').then((m) => ({ default: m.Chat })))

const carregando = <div className="carregando">Carregando...</div>

/** Se há alguém logado: tokens no app, marca da sessão no navegador (o login em si fica no cookie). */
function useEntrou() {
  const [sim, setSim] = useState(entrou)
  useEffect(() => {
    const atualizar = () => setSim(entrou())
    window.addEventListener('pace-lab:token', atualizar)
    window.addEventListener('pace-lab:sessao', atualizar)
    return () => {
      window.removeEventListener('pace-lab:token', atualizar)
      window.removeEventListener('pace-lab:sessao', atualizar)
    }
  }, [])
  return sim
}

/** Pé do menu lateral: quando o celular mandou treinos pela última vez e a conta. */
function RodapeMenu({ email }: { email?: string }) {
  const sync = useSituacaoSync()
  const perfil = usePerfil()
  const fonte = sync.data?.fontes.find((f) => f.ultimo_sucesso) ?? sync.data?.fontes[0]
  const fc = perfil.data
  return (
    <div className="rodape">
      {fonte && (
        <div className="situacao-sync" title={fonte.ultimo_erro ?? undefined}>
          <span className={`ponto ${fonte.ultimo_erro ? 'ponto-ruim' : 'ponto-bom'}`} />
          {fonte.fonte === 'samsung_health' ? 'Samsung Health' : 'Health Connect'} · {haQuanto(fonte.ultimo_sucesso)}
        </div>
      )}
      <NavLink to="/conta" className="conta-menu" title={email}>
        <span className="avatar"><IconeConta /></span>
        <span className="conta-texto">
          <span className="conta-nome">Conta</span>
          <span className="conta-detalhe">
            {fc?.fc_max ? `FC máx. ${fc.fc_max}${fc.fc_repouso ? ` · repouso ${fc.fc_repouso}` : ''}` : email}
          </span>
        </span>
      </NavLink>
    </div>
  )
}

export function App() {
  const logado = useEntrou()
  const [chatAberto, setChatAberto] = useState(false)
  const [, refazer] = useReducer((n: number) => n + 1, 0)
  const abrirChat = useCallback(() => setChatAberto(true), [])
  // navegador do celular aberto pelo app para entrar: depois do login, devolve ao app (ConectarApp)
  const desafio = ehApp() ? null : desafioPendente()
  if (!logado) return ehApp() ? <EntrarApp /> : <Entrar paraApp={desafio !== null} />
  if (desafio) return <ConectarApp desafio={desafio} aoTerminar={refazer} />
  const usuario = lerSessao()

  return (
    <AbrirChat.Provider value={abrirChat}>
    <div className={`app ${chatAberto ? 'com-chat' : ''}`}>
      <nav className="menu" aria-label="Navegação principal">
        <div className="marca"><Logo /> Pace Lab</div>
        <NavLink to="/" end><IconeVisao /> Visão geral</NavLink>
        <NavLink to="/treinos"><IconeTreinos /> Treinos</NavLink>
        <NavLink to="/plano"><IconePlano /> Plano</NavLink>
        <button type="button" className={`item-menu${chatAberto ? ' active' : ''}`} aria-pressed={chatAberto}
                onClick={() => setChatAberto(!chatAberto)}>
          <IconeChat /> Chat
        </button>
        <NavLink to="/conectar"><IconeCelular /> Conectar app</NavLink>
        <RodapeMenu email={usuario?.email} />
      </nav>

      <main className="conteudo">
        <div className="topo-celular">
          <div className="marca"><Logo tamanho={26} /> Pace Lab</div>
          <div className="linha" style={{ gap: 6 }}>
            <BotaoAtualizar />
            <NavLink to="/conta" className="botao-icone" aria-label="Conta"><IconeConta /></NavLink>
          </div>
        </div>
        {ehApp() && <Sincronizacao />}
        <AvisoConexao />
        <ErroTela area="a página">
        <Suspense fallback={carregando}>
          <Routes>
            <Route path="/" element={<VisaoGeral />} />
            <Route path="/treinos" element={<Treinos />} />
            <Route path="/treinos/:id" element={<Treino />} />
            <Route path="/plano" element={<Plano />} />
            <Route path="/plano/:id" element={<Plano />} />
            <Route path="/chat" element={<Chat pagina />} />
            <Route path="/conectar" element={<Conectar />} />
            <Route path="/conta" element={<Conta />} />
            <Route path="*" element={<div className="vazio">Página não encontrada.</div>} />
          </Routes>
        </Suspense>
        </ErroTela>
      </main>

      {chatAberto && (
        <ErroTela area="o chat">
          <Suspense fallback={null}><Chat fechar={() => setChatAberto(false)} /></Suspense>
        </ErroTela>
      )}

      <nav className="barra-inferior" aria-label="Navegação principal">
        <NavLink to="/" end><IconeVisao /> Visão geral</NavLink>
        <NavLink to="/treinos"><IconeTreinos /> Treinos</NavLink>
        <NavLink to="/plano"><IconePlano /> Plano</NavLink>
        <NavLink to="/chat"><IconeChat /> Chat</NavLink>
      </nav>
      {ehApp() ? <AtualizacaoApp /> : <VersaoNova /> /* no app os arquivos vêm no APK; atualização baixa um APK novo do servidor */}
    </div>
    </AbrirChat.Provider>
  )
}
