import { useEffect, useRef } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowSquareOut, CaretLeft, CaretRight, ThumbsUp } from '@phosphor-icons/react'
import { BadgeSelo } from './BadgeSelo'
import { CreativeThumb } from './CreativeThumb'
import { CountryTag } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { Button } from '@/components/ui/button'
import { usePageCreatives } from '@/hooks/useCreatives'
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { formatNumber } from '@/lib/format'
import type { CreativeListItem, PageFull, PageRef } from '@/lib/types'
import { cn } from '@/lib/utils'

interface CompetitorCreativesProps {
  page: PageFull | PageRef | null | undefined
  /** Criativo aberto no dossiê: fica destacado e a lista rola até ele. */
  currentId: number
  className?: string
}

/** Ativos primeiro; dentro de cada grupo, pela nota (a API já manda por nota). */
function ordenar(itens: CreativeListItem[]) {
  return [...itens].sort((a, b) => Number(b.is_active) - Number(a.is_active))
}

function Item({ c, atual }: { c: CreativeListItem; atual: boolean }) {
  const texto = c.body_text || c.title || 'Anúncio sem texto'
  const variacoes = c.active_ads !== null && c.active_ads !== undefined ? `${c.active_ads} var.` : ''
  const dias = c.days_active !== null && c.days_active !== undefined ? `${c.days_active} d` : ''
  return (
    <Link
      to={`/criativos/${c.id}`}
      aria-current={atual ? 'page' : undefined}
      data-atual={atual ? '' : undefined}
      className={cn(
        'flex gap-2 rounded-md border p-1.5 transition-colors hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        atual ? 'border-primary bg-primary/5' : 'bg-card',
      )}
    >
      <CreativeThumb
        src={c.thumb_url}
        creativeId={c.id}
        format={c.display_format}
        alt={texto.slice(0, 60)}
        muted={!c.is_active}
        className="w-11 shrink-0"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <div className="flex items-center gap-1.5">
          <BadgeSelo
            badge={c.badge}
            days={c.days_active}
            variations={c.active_ads}
            className="px-1.5 py-0 text-2xs"
          />
          {c.score !== null && c.score !== undefined ? (
            <span className="text-2xs font-semibold">Nota {Math.round(c.score)}</span>
          ) : null}
          {!c.is_active ? <span className="text-2xs text-muted-foreground">Pausado</span> : null}
          {atual ? <span className="ml-auto text-2xs font-medium text-primary">Aberto</span> : null}
        </div>
        <p className="line-clamp-2 text-2xs leading-snug">{texto}</p>
        <p className="text-2xs text-muted-foreground">{[variacoes, dias].filter(Boolean).join(' · ')}</p>
      </div>
    </Link>
  )
}

/**
 * Coluna "Criativos deste concorrente": a página anunciante e todos os anúncios dela
 * (ativos e pausados), com o criativo aberto destacado e setas para ir ao anterior e ao próximo.
 */
export function CompetitorCreatives({ page, currentId, className }: CompetitorCreativesProps) {
  const { data, isPending, isError } = usePageCreatives(page?.id)
  const navigate = useNavigate()
  const abrirAnunciante = useAdvertiserSheet()
  const listaRef = useRef<HTMLDivElement>(null)

  const itens = ordenar(data?.items ?? [])
  const indice = itens.findIndex((c) => c.id === currentId)
  const anterior = indice > 0 ? itens[indice - 1] : null
  const proximo = indice >= 0 && indice < itens.length - 1 ? itens[indice + 1] : null

  useEffect(() => {
    // Rola só a lista. `scrollIntoView` rolava também a página do dossiê quando ela tinha rolagem.
    const lista = listaRef.current
    const item = lista?.querySelector('[data-atual]')
    if (!lista || !item || lista.scrollHeight <= lista.clientHeight) return
    const caixa = lista.getBoundingClientRect()
    const alvo = item.getBoundingClientRect()
    if (alvo.top < caixa.top) lista.scrollTop -= caixa.top - alvo.top
    else if (alvo.bottom > caixa.bottom) lista.scrollTop += alvo.bottom - caixa.bottom
  }, [currentId, itens.length])

  useEffect(() => {
    function aoTeclar(e: KeyboardEvent) {
      const alvo = e.target as HTMLElement | null
      if (alvo && ['INPUT', 'TEXTAREA', 'SELECT'].includes(alvo.tagName)) return
      if (alvo?.isContentEditable || e.altKey || e.ctrlKey || e.metaKey) return
      // Com um diálogo aberto, as setas são dele.
      if (document.querySelector('[role="dialog"][data-state="open"]')) return
      if (e.key === 'ArrowLeft' && anterior) navigate(`/criativos/${anterior.id}`)
      if (e.key === 'ArrowRight' && proximo) navigate(`/criativos/${proximo.id}`)
    }
    window.addEventListener('keydown', aoTeclar)
    return () => window.removeEventListener('keydown', aoTeclar)
  }, [anterior, proximo, navigate])

  if (!page) {
    return (
      <div className={cn('rounded-lg border border-dashed p-3 text-sm text-muted-foreground', className)}>
        Este criativo não está ligado a nenhuma página anunciante.
      </div>
    )
  }

  const cheia = 'home_country' in page ? page : null
  const ativos = itens.filter((c) => c.is_active).length
  const linkLista = `/criativos?page_id=${page.id}&status=all`

  return (
    <div className={cn('flex min-h-0 flex-col gap-2', className)}>
      <div className="grid gap-1">
        <p className="text-2xs uppercase tracking-wide text-muted-foreground">Concorrente</p>
        <Link to={`/paginas/${page.id}`} className="truncate text-sm font-semibold hover:underline" title={page.name}>
          {page.name}
        </Link>
        <p className="flex flex-wrap items-center gap-x-2 text-2xs text-muted-foreground">
          {cheia?.home_country ? (
            <CountryTag code={cheia.home_country} withName />
          ) : null}
          {page.like_count !== null && page.like_count !== undefined ? (
            <span className="inline-flex items-center gap-0.5">
              <ThumbsUp weight="bold" className="size-3" /> {formatNumber(page.like_count)}
            </span>
          ) : null}
          {data ? (
            <span>
              {formatNumber(data.total)} {data.total === 1 ? 'criativo' : 'criativos'} · {formatNumber(ativos)} ativos
            </span>
          ) : null}
          {cheia?.profile_uri ? (
            <a
              href={cheia.profile_uri}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-0.5 hover:underline"
            >
              perfil <ArrowSquareOut weight="bold" className="size-3" />
            </a>
          ) : null}
        </p>
      </div>

      <div className="flex items-center gap-1">
        <Button
          variant="outline"
          size="xs"
          disabled={!anterior}
          onClick={() => anterior && navigate(`/criativos/${anterior.id}`)}
          title="Criativo anterior (seta para a esquerda)"
        >
          <CaretLeft weight="duotone" />
          Anterior
        </Button>
        <Button
          variant="outline"
          size="xs"
          disabled={!proximo}
          onClick={() => proximo && navigate(`/criativos/${proximo.id}`)}
          title="Próximo criativo (seta para a direita)"
        >
          Próximo
          <CaretRight weight="duotone" />
        </Button>
        {indice >= 0 ? (
          <span className="ml-auto text-2xs text-muted-foreground">
            {indice + 1} de {itens.length}
          </span>
        ) : null}
      </div>

      <div ref={listaRef} className="grid min-h-0 flex-1 content-start gap-1.5 overflow-y-auto pr-1">
        {isPending ? (
          <>
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </>
        ) : isError ? (
          <ErrorState className="px-3 py-6" message="Não consegui carregar os criativos desta página." />
        ) : itens.length === 0 ? (
          <EmptyState
            className="px-3 py-6"
            title="Nenhum criativo desta página"
            description="Os anúncios aparecem aqui conforme a coleta encontra esta página."
          />
        ) : (
          itens.map((c) => <Item key={c.id} c={c} atual={c.id === currentId} />)
        )}
      </div>

      <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-2xs text-muted-foreground">
        {data && data.total > itens.length ? <span>Mostrando os {itens.length} de maior nota.</span> : null}
        <button
          type="button"
          onClick={() => abrirAnunciante({ id: page.id, name: page.name })}
          className="rounded-sm font-medium text-foreground underline-offset-2 hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          Ver todos e os que estão crescendo
        </button>
        <Link to={linkLista} className="hover:underline">
          Abrir na lista com filtros
        </Link>
      </p>
    </div>
  )
}
