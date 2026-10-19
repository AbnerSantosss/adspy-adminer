import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  CaretLeft,
  CaretRight,
  Pause,
  Play,
} from '@phosphor-icons/react'
import { SwapText } from '@/lib/motion'

const DESTAQUES = [
  {
    rotulo: 'CENTRAL DE CRIATIVOS',
    titulo: 'O próximo criativo começa aqui.',
    texto: 'Encontre anúncios que já chamaram atenção e leve boas referências para a sua próxima campanha.',
    acao: 'Explorar a biblioteca',
    link: '/criativos',
    imagem: '/images/banners/radar-ideias.svg',
    alt: 'Colagem ilustrada com quatro produtos em cenas de anúncio: cuidados pessoais, casa, tecnologia e conteúdo digital.',
  },
  {
    rotulo: 'SINAIS DE CRESCIMENTO',
    titulo: 'Veja o que ganhou força.',
    texto: 'Acompanhe criativos em ascensão, variações novas e produtos que estão esquentando.',
    acao: 'Ver anúncios em alta',
    link: '/criativos?badge=ascensao',
    imagem: '/images/banners/radar-crescimento.svg',
    alt: 'Quatro cenas ilustradas de campanhas crescendo: gráfico desenhado, produtos repetidos, comentários e uma etiqueta de destaque.',
  },
  {
    rotulo: 'MOVIMENTO DOS CONCORRENTES',
    titulo: 'Descubra o que mudou no mercado.',
    texto: 'Veja quem lançou novidades, quais anúncios continuam no ar e onde aparecem novos sinais.',
    acao: 'Acompanhar concorrentes',
    link: '/concorrentes',
    imagem: '/images/banners/radar-concorrentes.svg',
    alt: 'Painel editorial com quatro cenas ilustradas de lojas, anúncios, rastreamento e novos lançamentos.',
  },
  {
    rotulo: 'PRODUTOS EM ALTA',
    titulo: 'Da boa referência ao próximo teste.',
    texto: 'Cruze criativos, ofertas e sinais do produto para decidir o que vale estudar melhor.',
    acao: 'Explorar produtos quentes',
    link: '/produtos',
    imagem: '/images/banners/radar-produtos.svg',
    alt: 'Quatro cenas ilustradas de produtos, roteiro, teste de oferta e uma ideia pronta para ser modelada.',
  },
] as const

function proximoAleatorio(atual: number) {
  const opcoes = DESTAQUES.map((_, indice) => indice).filter((indice) => indice !== atual)
  return opcoes[Math.floor(Math.random() * opcoes.length)]
}

export function OverviewIntro() {
  const [indice, setIndice] = useState(() => Math.floor(Math.random() * DESTAQUES.length))
  const [pausado, setPausado] = useState(false)
  const [emFoco, setEmFoco] = useState(false)
  const [movimentoReduzido, setMovimentoReduzido] = useState(false)
  const [retomadaSolicitada, setRetomadaSolicitada] = useState(false)
  const destaque = DESTAQUES[indice]

  useEffect(() => {
    const consulta = window.matchMedia('(prefers-reduced-motion: reduce)')
    const atualizar = () => setMovimentoReduzido(consulta.matches)
    atualizar()
    consulta.addEventListener('change', atualizar)
    return () => consulta.removeEventListener('change', atualizar)
  }, [])

  useEffect(() => {
    if (pausado || (emFoco && !retomadaSolicitada) || (movimentoReduzido && !retomadaSolicitada)) return
    const temporizador = window.setInterval(() => {
      if (!document.hidden) setIndice((atual) => proximoAleatorio(atual))
    }, 7200)
    return () => window.clearInterval(temporizador)
  }, [emFoco, movimentoReduzido, pausado, retomadaSolicitada])

  function trocarPara(indiceAlvo: number) {
    setIndice(indiceAlvo)
    setPausado(true)
    setRetomadaSolicitada(false)
  }

  return <>
    <section
      className="overview-carousel"
      aria-label="Destaques do seu radar de oportunidades"
      aria-roledescription="carrossel"
      onMouseEnter={() => setEmFoco(true)}
      onMouseLeave={() => setEmFoco(false)}
      onFocus={() => setEmFoco(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setEmFoco(false)
      }}
    >
      <img key={destaque.imagem} className="overview-carousel-art" src={destaque.imagem} alt={destaque.alt} />
      <div className="overview-carousel-copy" aria-live="off">
        <p className="overview-carousel-kicker"><span />Seu radar de oportunidades<b className="overview-carousel-category">{destaque.rotulo}</b></p>
        <h1 key={destaque.titulo}>{destaque.titulo}</h1>
        <p className="overview-carousel-description">{destaque.texto}</p>
        <Link className="overview-carousel-cta" to={destaque.link}>
          {destaque.acao}<ArrowUpRight size={17} weight="duotone" aria-hidden="true" />
        </Link>
      </div>
      <div className="overview-carousel-controls" aria-label="Controles dos destaques">
        {/* O número do destaque troca junto com a arte (a arte e o título já entram pelo CSS). */}
        <span className="overview-carousel-count" aria-hidden="true"><SwapText value={indice}>{String(indice + 1).padStart(2, '0')}</SwapText> <i>/</i> 04</span>
        <div className="overview-carousel-dots" role="group" aria-label="Escolher destaque">
          {DESTAQUES.map((item, itemIndex) => (
            <button
              key={item.rotulo}
              type="button"
              className={itemIndex === indice ? 'is-active' : ''}
              aria-label={`Mostrar destaque ${itemIndex + 1}: ${item.rotulo.toLocaleLowerCase('pt-BR')}`}
              aria-current={itemIndex === indice ? 'true' : undefined}
              onClick={() => trocarPara(itemIndex)}
            />
          ))}
        </div>
        <button type="button" className="overview-carousel-arrow" aria-label="Destaque anterior" onClick={() => trocarPara((indice + DESTAQUES.length - 1) % DESTAQUES.length)}><CaretLeft size={17} weight="duotone" /></button>
        <button type="button" className="overview-carousel-arrow" aria-label="Próximo destaque" onClick={() => trocarPara((indice + 1) % DESTAQUES.length)}><CaretRight size={17} weight="duotone" /></button>
        <button
          type="button"
          className="overview-carousel-arrow overview-carousel-toggle"
          aria-label={pausado || movimentoReduzido ? 'Retomar troca automática' : 'Pausar troca automática'}
          title={pausado || movimentoReduzido ? 'Retomar troca automática' : 'Pausar troca automática'}
          onClick={() => {
            const retomar = pausado || movimentoReduzido
            setPausado(!retomar)
            setRetomadaSolicitada(retomar)
          }}
        >{pausado || movimentoReduzido ? <Play size={16} weight="duotone" /> : <Pause size={16} weight="duotone" />}</button>
      </div>
    </section>
  </>
}
