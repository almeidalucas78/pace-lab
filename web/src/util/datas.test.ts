import { describe, expect, it } from 'vitest'
import { dataExtenso, haQuanto } from './formato'

describe('datas por extenso', () => {
  it('dia da semana, dia e mês abreviado, sem converter o fuso', () => {
    expect(dataExtenso('2026-12-08')).toBe('ter 8 dez')
    expect(dataExtenso('2026-12-03T23:50-03:00')).toBe('qui 3 dez')
    expect(dataExtenso('2027-01-17', false)).toBe('17 jan')
  })

  it('há quanto tempo', () => {
    const agora = new Date('2026-12-08T10:00-03:00').getTime()
    expect(haQuanto('2026-12-08T09:59:40-03:00', agora)).toBe('agora')
    expect(haQuanto('2026-12-08T09:48-03:00', agora)).toBe('há 12 min')
    expect(haQuanto('2026-12-08T07:00-03:00', agora)).toBe('há 3 h')
    expect(haQuanto('2026-12-07T08:00-03:00', agora)).toBe('ontem')
    expect(haQuanto('2026-12-04T10:00-03:00', agora)).toBe('há 4 dias')
    expect(haQuanto('2026-11-20T10:00-03:00', agora)).toBe('20 nov')
    expect(haQuanto(null, agora)).toBe('-')
  })
})
