import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CaretLeft,
  CaretRight,
  MagnifyingGlass,
  Pause,
  Play,
} from '@phosphor-icons/react'
import { SwapText } from '@/lib/motion'

/** Cada destaque tem a sua arte (identidade Minerus Ads), em 1920 e 960 px de largura. */
const ARTES = '/images/brand/'
const TAMANHOS_ARTE = '(max-width: 639px) 100vw, 66vw'
/* ?v= muda quando as artes são trocadas, para o navegador não mostrar a versão antiga em cache. */
const VERSAO_ARTE = '?v=2'
const fontesDaArte = (arte: string) => `${ARTES}${arte}-960.webp${VERSAO_ARTE} 960w, ${ARTES}${arte}.webp${VERSAO_ARTE} 1920w`

const DESTAQUES = [
  {
    rotulo: 'CENTRAL DE CRIATIVOS',
    titulo: 'Descubra os anúncios que',
    destaque: 'estão escalando.',
    texto: 'Encontre criativos validados, campanhas ativas e referências para as suas próximas campanhas.',
    acao: 'Explorar a biblioteca',
    link: '/criativos',
    arte: 'hero-minerus',
    arteAlt: 'Sala de criação à noite: mural com centenas de provas fotográficas, mesa de luz com negativos e luminária.',
  },
  {
    rotulo: 'SINAIS DE CRESCIMENTO',
    titulo: 'Veja o que',
    destaque: 'ganhou força.',
    texto: 'Acompanhe criativos em ascensão, variações novas e produtos que estão esquentando.',
    acao: 'Ver anúncios em alta',
    link: '/criativos?badge=ascensao',
    arte: 'hero-crescimento',
    arteAlt: 'Estufa à noite com fileiras de mudas que crescem da esquerda para a direita sob luz azul-turquesa.',
  },
  {
    rotulo: 'MOVIMENTO DOS CONCORRENTES',
    titulo: 'Descubra o que mudou',
    destaque: 'no mercado.',
    texto: 'Veja quem lançou novidades, quais anúncios continuam no ar e onde aparecem novos sinais.',
    acao: 'Acompanhar concorrentes',
    link: '/concorrentes',
    arte: 'hero-concorrentes',
    arteAlt: 'Observatório à noite: telescópio de latão apontado para a cidade, mapas estelares e luminária na mesa.',
  },
  {
    rotulo: 'PRODUTOS EM ALTA',
    titulo: 'Da boa referência',
    destaque: 'ao próximo teste.',
    texto: 'Cruze criativos, ofertas e sinais do produto para decidir o que vale estudar melhor.',
    acao: 'Explorar produtos quentes',
    link: '/produtos',
    arte: 'hero-produtos',
    arteAlt: 'Loja conceito fechada à noite, com vitrines iluminadas de cosméticos, fone de ouvido, relógio e tênis.',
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
    const espera = window.setTimeout(() => {
      for (const item of DESTAQUES) {
        const imagem = new Image()
        imagem.sizes = TAMANHOS_ARTE
        imagem.srcset = fontesDaArte(item.arte)
      }
    }, 1500)
    return () => window.clearTimeout(espera)
  }, [])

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
      <img
        key={destaque.arte}
        className="overview-carousel-art"
        src={`${ARTES}${destaque.arte}.webp${VERSAO_ARTE}`}
        srcSet={fontesDaArte(destaque.arte)}
        sizes={TAMANHOS_ARTE}
        alt={destaque.arteAlt}
      />
      <div className="overview-carousel-copy" aria-live="off">
        <p className="overview-carousel-kicker"><span className="sr-only">Seu radar de oportunidades: </span><SwapText value={indice}>{destaque.rotulo}</SwapText></p>
        <h1 key={destaque.titulo}>{destaque.titulo} <em>{destaque.destaque}</em></h1>
        <p className="overview-carousel-description">{destaque.texto}</p>
        <Link className="overview-carousel-cta" to={destaque.link}>
          <MagnifyingGlass size={20} weight="bold" aria-hidden="true" />{destaque.acao}<ArrowRight size={19} weight="bold" aria-hidden="true" />
        </Link>
      </div>
      <div className="overview-carousel-controls" aria-label="Controles dos destaques">
        {/* O número do destaque troca junto com a arte (a arte e o título entram pelo CSS a cada troca). */}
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
