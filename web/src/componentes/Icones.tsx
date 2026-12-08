// Ícones de traço fino do visual da fase 10 (desenho do Claude Design). Cor pelo `currentColor`.
const BASE = {
  width: 22, height: 22, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.6,
  strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true, style: { flex: 'none' },
} as const

export const IconeVisao = () => (
  <svg {...BASE}><rect x="3.5" y="3.5" width="7" height="7" rx="2" /><rect x="13.5" y="3.5" width="7" height="7" rx="2" />
    <rect x="3.5" y="13.5" width="7" height="7" rx="2" /><rect x="13.5" y="13.5" width="7" height="7" rx="2" /></svg>
)
export const IconeTreinos = () => <svg {...BASE}><path d="M3 12h4l3-7 4 14 3-7h4" /></svg>
export const IconePlano = () => (
  <svg {...BASE}><rect x="3.5" y="5" width="17" height="15.5" rx="3" /><path d="M8 3v4M16 3v4M3.5 10h17" /></svg>
)
export const IconeChat = () => (
  <svg {...BASE}><path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v8a2.5 2.5 0 0 1-2.5 2.5H10l-4.5 3.5V17H6.5A2.5 2.5 0 0 1 4 14.5z" /></svg>
)
export const IconeCelular = () => <svg {...BASE}><rect x="7" y="3" width="10" height="18" rx="2.5" /><path d="M11 18h2" /></svg>
export const IconeConta = () => (
  <svg {...BASE}><circle cx="12" cy="8.5" r="3.8" /><path d="M4.5 20c1.3-3.6 4.2-5.5 7.5-5.5s6.2 1.9 7.5 5.5" /></svg>
)
export const IconeSeta = () => <svg {...BASE} width={16} height={16}><path d="M9 6l6 6-6 6" /></svg>
export const IconeMais = () => <svg {...BASE} width={20} height={20}><path d="M12 5v14M5 12h14" /></svg>
export const IconeEnviar = () => <svg {...BASE} width={20} height={20} strokeWidth={2}><path d="M12 19V5M6 11l6-6 6 6" /></svg>
export const IconeAbrir = () => <svg {...BASE} width={14} height={14}><path d="M6 9l6 6 6-6" /></svg>
export const IconeFechar = () => <svg {...BASE} width={18} height={18}><path d="M6 6l12 12M18 6L6 18" /></svg>

/** Marca do Pace Lab: quadrado na cor da pista com a linha de evolução. */
export const Logo = ({ tamanho = 30 }: { tamanho?: number }) => (
  <svg width={tamanho} height={tamanho} viewBox="0 0 30 30" aria-hidden="true" style={{ flex: 'none' }}>
    <rect width="30" height="30" rx="9" fill="#4334E6" />
    <path d="M7 20 L12.5 13.5 L16.5 17 L23 9" fill="none" stroke="#45F0B8" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)
