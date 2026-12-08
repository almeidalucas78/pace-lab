// Teste de fumaça: cada página renderiza com respostas da API no formato real (dados sintéticos).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { salvarSessao } from '../api/cliente'
import { App } from '../App'
import { ProvedorContexto } from '../contexto'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const treino = {
  id: 4, data: '2026-10-20T07:52-03:00', esporte: 'run', tipo_original: 'Corrida', nome: 'Corrida matinal',
  distancia_km: 10.03, tempo_movimento_min: 49.8, ritmo: '4:58/km', fc_media: 144, fc_max: 208, cadencia_ppm: 172,
  ganho_elevacao_m: 54, temperatura_c: null, umidade_pct: null, tenis: null, carga: 112.2, qualidade_fc: 'ok',
  possivel_duplicata_de: null, arquivo: 'ok',
}
const dia = (d: string) => ({ dia: d, carga: 10, fitness: 23.7, fadiga: 10.4, forma: 12.3 })
const sessoes = [
  { id: 1, dia: '2026-10-19', dia_semana: 'seg', esporte: 'run', tipo: 'rodagem', distancia_km: 6, zona_fc: 'z2',
    descricao: '10 min leve + 4 km em Z2 + 4 acelerações', notas: 'Constrói base aeróbica sem cansar.' },
  { id: 2, dia: '2026-10-21', dia_semana: 'qua', esporte: 'rest', tipo: 'descanso' },
  { id: 3, dia: '2026-10-23', dia_semana: 'sex', esporte: 'strength', tipo: 'musculacao' },
]
const plano = { id: 1, titulo: 'Teste', objetivo: '5 km em 25 min', notas: 'Segunda é rodagem leve; sexta, musculação.',
  inicio: '2026-10-19', fim: '2026-10-25', status: 'ativo', criado: '2026-10-28T22:00-03:00', sessoes }
const aderencia = {
  plano, resumo: { sessoes_vencidas: 1, feitas: 1, perdidas: 0, pct_feitas: 100, feitas_no_alvo: 0, futuras: 0, extras: 1 },
  semanas: [{ semana: '2026-10-19', planejadas: 1, feitas: 1, perdidas: 0, no_alvo: 0, km_planejados: 6, km_feitos: 10,
    km_corrida_feitos: 10, km_corrida_previstos: 16, proporcao: 0.94, faixa: 'na_faixa' }],
  sessoes: [{ sessao_id: 1, dia: '2026-10-19', esporte: 'run', tipo: 'rodagem', status: 'feita_outro_dia', treino_id: 4,
    treino_dia: '2026-10-20', no_alvo: false, comparacao: {
      distancia: { alvo_km: 6, feito_km: 10, pct: 167, informativo: true },
      tiros: { pedidos: 3, feitos: 2, no_alvo: 1, alvo: '4:40/km a 4:50/km', ok: false, tiros: [
        { distancia_m: 1590, duracao_s: 449, ritmo: '4:42/km', fc_media: 180, situacao: 'dentro', tamanho: 'ok', no_alvo: true },
        { distancia_m: 1600, duracao_s: 496, ritmo: '5:10/km', fc_media: 176, situacao: 'mais_lento', tamanho: 'ok', no_alvo: false },
      ] } } },
  { sessao_id: 2, dia: '2026-10-21', esporte: 'rest', tipo: 'descanso', status: 'descanso' }],
  extras: [{ treino_id: 9, dia: '2026-10-22', esporte: 'strength', nome: 'Perna', distancia_km: null }],
}
const amostras = Array.from({ length: 60 }, (_, i) => ({
  t: i * 5, lat: -23.5 + i * 1e-4, lon: -46.6, ele: 700 + i, fc: 140 + (i % 10), cad: 170, vel: 3.3, dist: i * 16.5,
}))

const USUARIO = { id: 1, email: 'bia@exemplo.com', nome: 'Bia', google: false, senha: true }
let logadoNoServidor = true // cookie válido (o JavaScript não vê; o servidor responde /auth/eu)
const OPCOES_PC = { liberado: true, provedores: ['claude', 'gemini'], padrao: 'claude' }
let opcoesChat: unknown = OPCOES_PC // /api/chat/opcoes: no servidor só o Gemini

const ROTAS: [RegExp, unknown][] = [
  [/\/api\/carga\/atual/, { hoje: dia('2026-10-28'), ha_7_dias: dia('2026-10-21'), ha_28_dias: null, carga_7_dias: 0, fc_max_usada: 214, fc_max_origem: 'estimada' }],
  [/\/api\/load/, [dia('2026-10-27'), dia('2026-10-28')]],
  [/\/api\/weeks/, [
    { semana: '2026-10-12', treinos: 3, km: 24, tempo_min: 130, ritmo_medio: '5:25/km', maior_treino_km: 11, carga: 260,
      media_4_semanas_km: 15, proporcao: 1.6, faixa: 'fora_da_faixa' },
    { semana: '2026-10-19', treinos: 1, km: 10, tempo_min: 50, ritmo_medio: '4:58/km', maior_treino_km: 10, carga: 112,
      media_4_semanas_km: 17, proporcao: 0.59, faixa: 'em_andamento' }]],
  [/\/api\/indicadores/, {
    dia: '2026-10-20',
    forma: { dia: '2026-10-20', valor: -12.3, fitness: 23.7, fadiga: 36, estado: 'treinando_forte', rotulo: 'Treinando forte', tom: 'bom' },
    semana_km: { semana: '2026-10-19', planejado_restante: 6, estado: 'na_faixa', rotulo: 'Na faixa', tom: 'bom',
      media_4_semanas: 17, minimo: 13.6, maximo: 22.1, feito: 10, previsto: 16, proporcao: 0.94, proporcao_feito: 0.59 },
    carga_7_dias: { estado: 'aprendendo', rotulo: 'Aprendendo seu ritmo', tom: 'abaixo', media_4_semanas: null, minimo: null,
      maximo: null, feito: 112, previsto: 112, proporcao: null, proporcao_feito: null },
    como_ler: 'Faixa = 0,80 a 1,30 vezes a média.' }],
  [/\/api\/activities\/4\/samples/, amostras],
  [/\/api\/activities\/4$/, { ...treino, descricao: null, percepcao_esforco: null, zonas_fc_min: { z0: 1, z2: 30, z3: 10 },
    parciais: [{ km: 1, distancia_m: 1000, ritmo: '5:27/km', fc_media: 135, elevacao_m: 2 }], observacoes_dados: {},
    sensacoes: [{ id: 1, dia: '2026-10-20', treino_id: 4, rpe: 7, texto: 'pernas pesadas', tags: null }] }],
  [/\/api\/activities/, [treino]],
  [/\/api\/perfil/, { fc_max: 214, fc_max_origem: 'estimada', fc_max_observacao: '', fc_repouso: null, zonas_fc: { z2: '128 a 149 bpm' }, fuso: 'America/Sao_Paulo' }],
  [/\/api\/auth\/opcoes/, { google: true }],
  [/\/api\/auth\/eu/, USUARIO],
  [/\/api\/planos\/ativo\/aderencia/, aderencia],
  [/\/api\/planos\/ativo/, plano],
  [/\/api\/planos$/, [plano]],
  [/\/api\/chat\/conversas$/, []],
  [/\/api\/sync\/status/, { fontes: [{ fonte: 'samsung_health', ultimo_sucesso: '2026-10-28T07:40-03:00', ultima_tentativa: null, ultimo_erro: null }], aviso: null }],
  [/\/api\/painel\/config/, { url_celular: 'https://pacelab.teste.ts.net' }],
]

beforeAll(() => {
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
    if (!logadoNoServidor && /\/api\/auth\/(eu|renovar)/.test(String(url))) {
      return new Response(JSON.stringify({ detail: 'faça login' }), { status: 401 })
    }
    if (/\/api\/chat\/opcoes/.test(String(url))) return new Response(JSON.stringify(opcoesChat), { status: 200 })
    const rota = ROTAS.find(([re]) => re.test(String(url)))
    return new Response(JSON.stringify(rota ? rota[1] : {}), { status: rota ? 200 : 404 })
  })
})

beforeEach(() => {
  logadoNoServidor = true
  opcoesChat = OPCOES_PC
  salvarSessao(USUARIO)
})

let raiz: ReturnType<typeof createRoot> | null = null
afterEach(() => {
  act(() => raiz?.unmount())
  document.body.innerHTML = ''
})

async function renderizar(caminho: string): Promise<string> {
  const div = document.createElement('div')
  document.body.appendChild(div)
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  raiz = createRoot(div)
  await act(async () => {
    raiz!.render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[caminho]}><ProvedorContexto><App /></ProvedorContexto></MemoryRouter>
      </QueryClientProvider>,
    )
  })
  // páginas carregam sob demanda: espera sumir o "Carregando..." (até ~20 s, a 1ª carga é lenta com a suíte toda)
  for (let i = 0; i < 400 && (i < 5 || (div.textContent ?? '').includes('Carregando')); i++) {
    await act(async () => { await new Promise((r) => setTimeout(r, 50)) })
  }
  return div.textContent ?? ''
}

describe('páginas', { timeout: 30_000 }, () => {
  it('visão geral', async () => {
    const txt = await renderizar('/')
    expect(document.querySelector('h1')!.textContent).toBe('Treinando forte')
    expect(document.querySelector('h1')!.className).toContain('tinta-bom')
    expect(txt).toContain('Na faixa · 0,94')
    expect(txt).toContain('14 a 22') // faixa da semana em km
    expect(txt).toContain('Aprendendo seu ritmo') // carga sem 4 semanas de histórico
    expect(txt).toContain('Fitness')
    expect(txt).toContain('Corrida matinal')
    // o primeiro bloco: próximo treino do plano (qua é descanso, então sexta) e o último treino feito
    // o destaque único da página é o último treino, que vem antes do próximo
    expect(document.querySelector('.cartao-foco')!.textContent).toContain('Último treino')
    expect(txt.indexOf('Último treino')).toBeLessThan(txt.indexOf('Próximo treinosex 23 outMusculação'))
    expect(txt).toContain('Cumpriu: Rodagemfora do alvo')
    expect(txt).toContain('0 de 1 semanas sem passar da faixa')
    expect(document.querySelector('.semana-barra.fora_da_faixa')).not.toBeNull()
    expect(document.querySelector('.semana-barra.atual')).not.toBeNull()
    expect(document.querySelectorAll('.item-semana')).toHaveLength(3) // as três sessões da semana
    expect(txt).toContain('estimada')
  })

  it('menu lateral: itens com ícone, chat abre ao lado, sincronização e conta no pé', async () => {
    const txt = await renderizar('/')
    const menu = document.querySelector('nav.menu')!
    expect(menu.querySelectorAll('svg').length).toBeGreaterThanOrEqual(6)
    expect(txt).toContain('Samsung Health')
    expect(txt).toContain('FC máx. 214')
    const chat = [...menu.querySelectorAll('button')].find((b) => b.textContent?.includes('Chat'))!
    expect(chat.getAttribute('aria-pressed')).toBe('false')
    await act(async () => { chat.click(); await new Promise((r) => setTimeout(r, 300)) })
    expect(chat.getAttribute('aria-pressed')).toBe('true')
    expect(document.querySelector('.app.com-chat')).not.toBeNull()
  })

  it('lista de treinos', async () => {
    const txt = await renderizar('/treinos')
    expect(txt).toContain('Corrida matinal')
    expect(txt).toContain('4:58/km')
  })

  it('detalhe do treino', async () => {
    const txt = await renderizar('/treinos/4')
    expect(document.querySelector('h1')!.textContent).toBe('Corrida matinal')
    expect(txt).toContain('Perguntar sobre este treino')
    expect(document.querySelector('.parcial-barra')).not.toBeNull()
    expect(txt).toContain('Parciais por km')
    expect(txt).toContain('5:27/km')
    expect(txt).toContain('pernas pesadas')
    expect(txt).toContain('128 a 149 bpm')
  })

  it('chat em página própria (celular)', async () => {
    const txt = await renderizar('/chat')
    expect(txt).toContain('Pergunte sobre seus treinos')
    expect(txt).toContain('não substitui médico') // aviso de saúde no começo da conversa
    expect(document.querySelector('button[aria-label="Enviar"]')).not.toBeNull()
  })

  it('chat no servidor: só o Gemini, sem o botão do Claude', async () => {
    opcoesChat = { liberado: true, provedores: ['gemini'], padrao: 'gemini' }
    const txt = await renderizar('/chat')
    expect(txt).toContain('com Gemini')
    expect([...document.querySelectorAll('.chat-form button')].map((b) => b.getAttribute('aria-label'))).toEqual(['Enviar'])
  })

  it('chat de conta sem permissão mostra o aviso e não o formulário', async () => {
    opcoesChat = { liberado: false, provedores: ['gemini'], padrao: 'gemini' }
    const txt = await renderizar('/chat')
    expect(txt).toContain('liberado só para o dono')
    expect(document.querySelector('.chat textarea')).toBeNull()
  })

  it('conectar celular mostra o endereço e o QR do navegador, sem token', async () => {
    const txt = await renderizar('/conectar')
    expect(txt).toContain('https://pacelab.teste.ts.net')
    expect(txt).toContain('Mostrar QR code')
    expect(txt).toContain('entre com a sua conta')
    expect(txt).not.toContain('QR do app Android') // o navegador não tem token para passar ao app
  })

  it('conta: e-mail, FC, fuso, importação, senha e sair', async () => {
    const txt = await renderizar('/conta')
    expect(txt).toContain('bia@exemplo.com')
    expect(document.querySelector('h1')!.textContent).toBe('Bia')
    expect(txt).toContain('Frequência cardíaca e fuso')
    expect((document.querySelector('input[placeholder="estimada: 214"]'))).not.toBeNull()
    expect((document.querySelector('select') as HTMLSelectElement | null)?.value).toBe('America/Sao_Paulo')
    expect(txt).toContain('Importar do Strava')
    expect(document.querySelector('input[type="file"]')).not.toBeNull()
    expect(txt).toContain('Trocar senha')
    expect(txt).toContain('Sair de todos os aparelhos')
    expect(document.querySelector('.topo-celular a[href="/conta"]')).not.toBeNull() // celular
    expect(document.querySelector('.menu a[href="/conta"]')).not.toBeNull() // PC
  })

  it('sem login mostra a tela de entrar, com o Google e o criar conta', async () => {
    logadoNoServidor = false
    salvarSessao(null)
    const txt = await renderizar('/')
    expect(txt).toContain('Entre na sua conta')
    expect(document.querySelector('a[href="/api/auth/google/iniciar"]')).not.toBeNull()
    expect(txt).toContain('Criar conta')
    expect(txt).not.toContain('API_TOKEN')
    expect(txt).not.toContain('Fitness')
  })

  it('volta do Google: o servidor diz quem entrou e o painel abre', async () => {
    salvarSessao(null) // o cookie existe, mas o navegador ainda não marcou quem entrou
    const txt = await renderizar('/')
    expect(txt).toContain('Fitness')
  })

  it('login pedido pelo app: entra no navegador e confirma a volta ao app', async () => {
    sessionStorage.setItem('pace-lab.desafio-app', 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM')
    try {
      logadoNoServidor = false
      salvarSessao(null)
      let txt = await renderizar('/')
      expect(txt).toContain('Entre na sua conta para usar no app')
      expect(document.querySelector('h1')!.textContent).toBe('Entrar')
      act(() => raiz?.unmount())
      document.body.innerHTML = ''
      logadoNoServidor = true
      salvarSessao(USUARIO)
      txt = await renderizar('/')
      expect(txt).toContain('Conectar o app')
      expect(txt).toContain('bia@exemplo.com')
      expect(txt).not.toContain('Fitness')
    } finally {
      sessionStorage.clear() // o pedido guardado mudaria as telas dos testes seguintes
    }
  })

  it('treinos: uma linha por treino, com as colunas extras só no PC', async () => {
    const txt = await renderizar('/treinos')
    expect(document.querySelectorAll('.lista-treinos .linha-treino')).toHaveLength(1)
    expect(document.querySelectorAll('.lista-treinos .linha-treino .so-desktop').length).toBeGreaterThan(0)
    expect(document.querySelector('h1')!.textContent).toBe('Corridas')
    expect(txt).toContain('Nas últimas 4 semanas')
    expect(document.querySelectorAll('.barra-inferior a').length).toBe(4)
  })

  it('plano com aderência', async () => {
    const txt = await renderizar('/plano')
    expect(document.querySelector('h1')!.textContent).toBe('Na faixa') // faixa da semana no topo
    expect(txt).toContain('Ajustar a semana no chat')
    expect(txt).toContain('Feito até agora10,0 km')
    expect(txt).toContain('Todas as 1 semanas dentro ou abaixo da faixa')
    expect(txt).toContain('0,94')
    expect(txt).toContain('Calendário do planoesta semana: 1 de 1 feitas') // o calendário inteiro já aberto
    expect(txt).toContain('10,0 de 6,0 km') // números da semana no formato brasileiro
    expect(txt).toContain('Feita em outro dia')
    expect(txt).toContain('fora do alvo')
    expect(txt).toContain('extra: Perna')
    expect(txt).toContain('Objetivo · Teste5 km em 25 min')
    expect(txt).toContain('Como o plano funcionaSegunda é rodagem leve')
    expect(txt).not.toContain('MusculaçãoMusculação') // tipo e esporte iguais aparecem uma vez só
    expect(document.querySelector('[role="dialog"]')).toBeNull()

    const sessao = [...document.querySelectorAll('button.dia-plano')].find((b) => b.textContent?.includes('Rodagem'))!
    await act(async () => { (sessao as HTMLButtonElement).click() })
    await act(async () => { await new Promise((r) => setTimeout(r, 50)) })
    const detalhe = document.querySelector('[role="dialog"]')!
    expect(detalhe.textContent).toContain('Para que serveConstrói base aeróbica')
    expect([...detalhe.querySelectorAll('ol.lista-detalhe li')].map((li) => li.textContent)).toEqual(
      ['10 min leve', '4 km em Z2', '4 acelerações'])
    expect(detalhe.textContent).toContain('Z2: 128 a 149 bpm')
    expect(detalhe.textContent).toContain('1 de 3 tiros no alvo (alvo 4:40/km a 4:50/km)')
    expect([...detalhe.querySelectorAll('.lista-tiros li')].map((li) => li.textContent)).toEqual(
      ['1,59 km4:42/km180 bpmno alvo', '1,6 km5:10/km176 bpmlento'])
    expect(detalhe.textContent).toContain('Faltou 1 tiro')
    expect(detalhe.textContent).toContain('distância total: 10 km de 6 km') // média do treino inteiro, só informação
    await act(async () => { window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })) })
    expect(document.querySelector('[role="dialog"]')).toBeNull()
  })
})
