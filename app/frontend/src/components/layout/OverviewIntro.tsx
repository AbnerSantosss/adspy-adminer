import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  Broadcast,
  CalendarDots,
  CaretLeft,
  CaretRight,
  Eye,
  FilmSlate,
  Flask,
  Pause,
  Play,
  TrendUp,
  Trophy,
  type Icon,
} from '@phosphor-icons/react'
import type { TodayData } from '@/lib/types'
import { formatNumber } from '@/lib/format'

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

export function OverviewIntro({ data }: { data?: TodayData }) {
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

  const stats: { label: string; value: number | null | undefined; hint: string; icon: Icon }[] = [
    { label: 'Anúncios vistos hoje', value: data?.collect?.ads_seen_today, hint: 'Volume da coleta diária', icon: FilmSlate },
    { label: 'Campeões em destaque', value: data?.new_champions?.length, hint: 'Seleção das últimas 24 horas', icon: Trophy },
    { label: 'Concorrentes com novidades', value: data?.competitor_news?.length, hint: 'Páginas monitoradas no painel', icon: Eye },
    { label: 'Coletas realizadas', value: data?.collect?.runs_today, hint: 'Execuções de hoje', icon: Broadcast },
  ]
  const dataReferencia = data?.date ? new Date(`${data.date.slice(0, 10)}T12:00:00`) : new Date()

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
        <p className="overview-carousel-kicker"><span />Seu radar de oportunidades</p>
        <p className="overview-carousel-category">{destaque.rotulo}</p>
        <h1 key={destaque.titulo}>{destaque.titulo}</h1>
        <p className="overview-carousel-description">{destaque.texto}</p>
        <Link className="overview-carousel-cta" to={destaque.link}>
          {destaque.acao}<ArrowUpRight size={17} weight="duotone" aria-hidden="true" />
        </Link>
      </div>
      <div className="overview-carousel-controls" aria-label="Controles dos destaques">
        <span className="overview-carousel-count" aria-hidden="true">{String(indice + 1).padStart(2, '0')} <i>/</i> 04</span>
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
    <div className="overview-intro-meta">
      <span>Panorama do seu radar</span>
      <span className="overview-date"><CalendarDots size={15} weight="duotone" aria-hidden="true" />{dataReferencia.toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', timeZone: 'America/Fortaleza' })}</span>
    </div>
    <div className="overview-stats" aria-label="Resumo do dia">
      {stats.map((stat) => <div key={stat.label} className="overview-stat"><div className="stat-top"><span>{stat.label}</span><span className="stat-icon"><stat.icon size={18} weight="duotone" aria-hidden="true" /></span></div><strong>{stat.value == null ? '-' : formatNumber(stat.value)}</strong><small>{stat.hint}</small></div>)}
    </div>
    <nav className="discovery-path" aria-label="Fluxo de trabalho">
      <Link to="/criativos"><span className="path-icon"><FilmSlate size={20} weight="duotone" /></span><span><strong>Explore a biblioteca</strong><small>Descubra anúncios com sinais de escala</small></span><ArrowUpRight size={17} weight="duotone" /></Link>
      <Link to="/modelar"><span className="path-icon"><TrendUp size={20} weight="duotone" /></span><span><strong>Modele uma ideia</strong><small>Da referência ao seu roteiro</small></span><ArrowUpRight size={17} weight="duotone" /></Link>
      <Link to="/esteira"><span className="path-icon"><Flask size={20} weight="duotone" /></span><span><strong>Organize seus testes</strong><small>Acompanhe cada etapa da validação</small></span><ArrowUpRight size={17} weight="duotone" /></Link>
    </nav>
  </>
}
