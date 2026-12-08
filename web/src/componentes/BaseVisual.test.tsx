// Componentes da base visual da fase 10: cabeçalho de estado e barra com a faixa ideal.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { BarraFaixa, escalaRedonda } from './BarraFaixa'
import { CabecalhoEstado } from './CabecalhoEstado'
import { MedidorForma } from './MedidorForma'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

let raiz: Root
let el: HTMLDivElement
beforeEach(() => { el = document.createElement('div'); document.body.appendChild(el); raiz = createRoot(el) })
afterEach(() => { act(() => raiz.unmount()); el.remove() })
const mostra = (n: React.ReactNode) => act(() => raiz.render(n))

describe('CabecalhoEstado', () => {
  it('mostra contexto, palavra com a cor do estado e resumo', () => {
    mostra(<CabecalhoEstado contexto="Visão geral · ter 8 dez" palavra="Pronto" tom="bom" resumo="Forma +12,5." />)
    const h1 = el.querySelector('h1')!
    expect(h1.textContent).toBe('Pronto')
    expect(h1.className).toContain('tinta-bom')
    expect(el.textContent).toContain('Visão geral · ter 8 dez')
    expect(el.textContent).toContain('Forma +12,5.')
  })

  it('sem tom, a palavra fica na cor do texto', () => {
    mostra(<CabecalhoEstado contexto="Treinos" palavra="59 corridas" />)
    expect(el.querySelector('h1')!.className).toBe('estado-palavra')
  })
})

describe('BarraFaixa', () => {
  it('desenha feito, planejado, as duas linhas da faixa e os limites', () => {
    mostra(<BarraFaixa feito={14} previsto={31} faixa={[21, 34]} maximo={40} marcas={[0, 10, 20, 30, 40]}
                       unidade="km" rotulo="14 km feitos, semana fecha em 31 km, faixa de 21 a 34" />)
    expect(el.querySelector('[role="img"]')!.getAttribute('aria-label')).toContain('faixa de 21 a 34')
    expect((el.querySelector('.barra-faixa-feito') as HTMLElement).style.width).toBe('35%')
    expect(el.querySelector('.barra-faixa-plano')).not.toBeNull()
    expect(el.querySelectorAll('.barra-faixa-linha')).toHaveLength(2)
    expect(el.querySelector('.barra-faixa-plano.passou')).toBeNull()
    expect(el.textContent).toContain('40 km')
  })

  it('passar do limite de cima marca o excesso', () => {
    mostra(<BarraFaixa feito={20} previsto={38} faixa={[21, 34]} maximo={40} rotulo="passou" />)
    expect(el.querySelector('.barra-faixa-plano.passou')).not.toBeNull()
    expect(el.querySelector('.barra-faixa-marcador.passou')).not.toBeNull()
  })

  it('sem faixa (menos de 4 semanas) mostra só o que foi feito', () => {
    mostra(<BarraFaixa feito={12} rotulo="12 km" />)
    expect(el.querySelectorAll('.barra-faixa-linha')).toHaveLength(0)
    expect(el.querySelector('.barra-faixa-plano')).toBeNull()
  })
})

describe('escalaRedonda', () => {
  it('usa passos de 1, 2 ou 5 vezes uma potência de 10', () => {
    expect(escalaRedonda(37)).toEqual([0, 10, 20, 30, 40])
    expect(escalaRedonda(1016)).toEqual([0, 500, 1000, 1500])
    expect(escalaRedonda(0)).toEqual([0, 1])
  })
})

describe('MedidorForma', () => {
  it('põe o ponto na posição da forma e mostra só o nome do estado de hoje', () => {
    mostra(<MedidorForma forma={-10} estado="equilibrado" />)
    // escala de -45 a +35: -10 fica a 35/80 do começo
    expect((el.querySelector('.medidor-ponto') as HTMLElement).style.left).toBe('43.75%')
    expect(el.querySelector('.medidor-nomes')!.textContent).toBe('Equilibrado')
    expect(el.querySelector('[role="img"]')!.getAttribute('aria-label')).toBe('Forma -10,0: Equilibrado')
  })

  it('forma fora da escala fica presa na ponta', () => {
    mostra(<MedidorForma forma={-80} estado="sobrecarga" />)
    expect((el.querySelector('.medidor-ponto') as HTMLElement).style.left).toBe('0%')
  })
})
