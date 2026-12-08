// Tipos das respostas da API. Escritos à mão a partir de treino/services.py (ADR 0011):
// ao mudar um dict de resposta no Python, atualize aqui.

export type Esporte = 'run' | 'walk' | 'ride' | 'strength' | 'workout' | 'other' | 'rest'

export interface ResumoTreino {
  id: number
  data: string // ISO no fuso local
  esporte: Esporte
  tipo_original: string | null
  nome: string | null
  distancia_km: number | null
  tempo_movimento_min: number | null
  ritmo: string | null
  fc_media: number | null
  fc_max: number | null
  cadencia_ppm: number | null
  ganho_elevacao_m: number | null
  temperatura_c: number | null
  umidade_pct: number | null
  tenis: string | null
  carga: number | null
  qualidade_fc: 'ok' | 'suspeita' | 'suspeita_cadencia' | 'sem_fc'
  possivel_duplicata_de: number | null
  arquivo: string
}

export interface Parcial {
  km: number
  distancia_m: number
  ritmo: string | null
  fc_media: number | null
  elevacao_m: number | null
}

export interface Sensacao {
  id: number
  dia: string
  treino_id: number | null
  rpe: number | null
  texto: string
  tags: string[] | null
}

export interface DetalheTreino extends ResumoTreino {
  descricao: string | null
  percepcao_esforco: number | null
  zonas_fc_min: Record<string, number> | null
  parciais: Parcial[]
  observacoes_dados: Record<string, unknown>
  sensacoes: Sensacao[]
}

export interface Amostra {
  t: number
  lat: number | null
  lon: number | null
  ele: number | null
  fc: number | null
  cad: number | null
  vel: number | null
  dist: number | null
}

export interface Semana {
  semana: string
  treinos: number
  km: number
  tempo_min: number
  ritmo_medio: string | null
  maior_treino_km: number
  carga: number
  media_4_semanas_km: number | null
  proporcao: number | null
  faixa: EstadoFaixa
}

/** Tom da cor de um estado no painel (classes tinta-* e etiquetas). */
export type Tom = 'bom' | 'atencao' | 'ruim' | 'abaixo'

export type EstadoFaixa = 'na_faixa' | 'no_limite' | 'fora_da_faixa' | 'abaixo' | 'em_andamento' | 'aprendendo'

/** Faixa de um período (core/faixa.py): comparado com a média das 4 semanas anteriores. */
export interface Faixa {
  estado: EstadoFaixa
  rotulo: string
  tom: Tom
  media_4_semanas: number | null
  minimo: number | null
  maximo: number | null
  feito: number
  previsto: number
  proporcao: number | null
  proporcao_feito: number | null
}

export type EstadoForma = 'sobrecarga' | 'treinando_forte' | 'equilibrado' | 'descansado' | 'destreinando'

/** GET /api/indicadores (`services.indicadores`). */
export interface Indicadores {
  dia: string
  forma: {
    dia: string
    valor: number
    fitness: number
    fadiga: number
    estado: EstadoForma
    rotulo: string
    tom: Tom
  } | null
  semana_km: Faixa & { semana: string; planejado_restante: number }
  carga_7_dias: Faixa
  como_ler: string
}

export interface DiaCarga {
  dia: string
  carga: number
  fitness: number
  fadiga: number
  forma: number
}

export interface CargaAtual {
  hoje: DiaCarga
  ha_7_dias: DiaCarga | null
  ha_28_dias: DiaCarga | null
  carga_7_dias: number
  fc_max_usada: number | null
  fc_max_origem: string
  aviso?: string
}

export interface Perfil {
  fc_max: number | null
  fc_max_origem: 'configurada' | 'estimada' | 'indisponivel'
  fc_max_observacao: string | null
  fc_repouso: number | null
  zonas_fc: Record<string, string> | null
  fuso: string
}

/** GET /api/auth/eu (`contas.usuario_dict`). */
/** GET /api/sync/status: última sincronização de cada fonte do app Android */
export interface SituacaoSync {
  fontes: { fonte: string; ultimo_sucesso: string | null; ultima_tentativa: string | null; ultimo_erro: string | null }[]
  aviso: string | null
}

export interface Usuario {
  id: number
  email: string
  nome: string | null
  google: boolean // conta ligada ao Google
  senha: boolean // tem senha (conta só do Google não tem)
}

/** POST /api/importar/strava */
export interface RelatorioImportacao {
  atividades: number
  novas?: number
  atualizadas?: number
  erros: string[]
  fc_max: number | null
  fc_max_origem: Perfil['fc_max_origem']
}

export interface SessaoPlano {
  id: number
  dia: string
  dia_semana: string
  esporte: Esporte
  tipo: string
  descricao?: string
  distancia_km?: number
  duracao_min?: number
  ritmo?: string
  zona_fc?: string
  esforco?: number
  notas?: string
  etapas?: EtapaSessao[]
  status?: 'cancelada'
}

export interface EtapaSessao {
  tipo: 'aquecimento' | 'tiros' | 'desaquecimento'
  repeticoes?: number
  distancia_km?: number
  duracao_min?: number
  ritmo?: string
  recuperacao_min?: number
}

export interface Plano {
  id: number
  titulo: string
  objetivo?: string
  inicio: string
  fim: string
  status: 'ativo' | 'arquivado' | 'substituido'
  substituido_por?: number
  conversa_id?: number
  notas?: string
  criado: string
  sessoes?: SessaoPlano[]
}

export type StatusSessao = 'feita' | 'feita_outro_dia' | 'perdida' | 'futura' | 'pendente_hoje' | 'cancelada' | 'descanso'

/** Um tiro achado no registro de velocidade (ADR 0022). */
export interface TiroFeito {
  distancia_m: number
  duracao_s: number
  ritmo: string | null
  fc_media: number | null
  situacao: 'dentro' | 'mais_rapido' | 'mais_lento' | null
  tamanho: 'ok' | 'curto' | 'longo' | null
  no_alvo: boolean
}

/** `informativo`: em intervalado e ritmo, a média do treino inteiro não decide o alvo; os tiros decidem. */
export interface Comparacao {
  distancia?: { alvo_km: number; feito_km: number; pct: number | null; informativo?: boolean }
  duracao?: { alvo_min: number; feito_min: number; pct: number | null; informativo?: boolean }
  ritmo?: { alvo: string; feito: string | null; situacao: 'dentro' | 'mais_rapido' | 'mais_lento'; informativo?: boolean }
  zona_fc?: { alvo: string; pct_na_zona: number; pct_acima: number; pct_abaixo: number; informativo?: boolean }
  esforco?: { alvo: number; feito: number }
  tiros?: { pedidos: number; feitos: number; no_alvo: number; alvo: string | null; tiros: TiroFeito[]; ok: boolean }
}

export interface LinhaAderencia {
  sessao_id: number
  dia: string
  esporte: Esporte
  tipo: string
  descricao?: string
  status: StatusSessao
  treino_id?: number
  treino_dia?: string
  comparacao?: Comparacao
  no_alvo?: boolean
}

export interface Aderencia {
  plano: Plano
  resumo: {
    sessoes_vencidas: number
    feitas: number
    perdidas: number
    pct_feitas: number | null
    feitas_no_alvo: number
    futuras: number
    extras: number
  }
  semanas: {
    semana: string
    planejadas: number
    feitas: number
    perdidas: number
    no_alvo: number
    km_planejados: number
    km_feitos: number
    /** só corrida, como a faixa: feito e feito mais o que falta do plano */
    km_corrida_feitos: number
    km_corrida_previstos: number
    proporcao: number | null
    faixa: EstadoFaixa
    faixa_km: [number, number] | null
  }[]
  sessoes: LinhaAderencia[]
  extras: { treino_id: number; dia: string; esporte: Esporte; nome: string | null; distancia_km: number | null }[]
  observacao?: string
}

export type ProvedorIA = 'claude' | 'gemini'

/** GET /api/chat/opcoes: no servidor só o Gemini; o chat abre só para o dono (e quem estiver em CHAT_EMAILS). */
export interface OpcoesChat {
  liberado: boolean
  provedores: ProvedorIA[]
  padrao: ProvedorIA
}

export interface ConversaResumo {
  id: number
  titulo: string | null
  provedor: ProvedorIA
  atualizada: string
}

export interface MensagemChat {
  id?: number // falta na mensagem mostrada antes de a conversa recarregar
  papel: 'user' | 'assistant'
  texto: string
  quando: string
  ferramentas: string[] | null
  proposta?: Proposta
}

/** Faixa de uma semana numa proposta (antes ou depois das mudanças). */
export interface SemanaProposta {
  feito: number
  previsto: number
  proporcao: number | null
  estado: EstadoFaixa
  rotulo: string
  tom: Tom
  faixa_km: [number, number] | null
}

/** Mudanças no plano propostas pela IA (`services.propose_changes`): nada é gravado até salvar. */
export interface Proposta {
  plano_id: number
  resumo: string
  itens: { acao: 'alterar' | 'cancelar' | 'reativar' | 'adicionar'; antes: SessaoPlano | null; depois: SessaoPlano }[]
  semanas: { semana: string; antes: SemanaProposta; depois: SemanaProposta }[]
  estado: 'pendente' | 'salva' | 'descartada'
}

export interface Conversa extends ConversaResumo {
  criada: string
  mensagens: MensagemChat[]
}

export interface RespostaChat {
  conversa_id: number
  provedor: ProvedorIA
  resposta: string
  ferramentas: string[]
  mensagem_id: number
  proposta: Proposta | null
}
