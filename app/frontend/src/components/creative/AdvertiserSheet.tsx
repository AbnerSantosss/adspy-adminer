import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { CardsThree, MagnifyingGlass, TrendUp } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { Skeleton } from '@/components/common/Skeleton'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import {
  ADVERTISER_PAGE_SIZE,
  useAdvertiserCreatives,
  useAdvertiserTotal,
  type AdvertiserSort,
  type AdvertiserView,
} from '@/hooks/useCreatives'
import { AdvertiserSheetContext, type AbrirAnunciante, type AnuncianteAlvo } from '@/lib/advertiserSheet'
import { plural, textoDeCrescimento } from '@/lib/crescimento'
import { formatNumber } from '@/lib/format'
import type { CreativeListItem } from '@/lib/types'
import { cn } from '@/lib/utils'
import { BadgeSelo } from './BadgeSelo'
import { CreativeThumb } from './CreativeThumb'

const ORDENS: { valor: AdvertiserSort; rotulo: string }[] = [
  { valor: 'score', rotulo: 'Maior nota' },
  { valor: 'growth', rotulo: 'Crescendo mais' },
  { valor: 'newest', rotulo: 'Mais recentes' },
  { valor: 'days', rotulo: 'Mais tempo no ar' },
]

const VAZIO: Record<AdvertiserView, { titulo: string; descricao: string }> = {
  all: {
    titulo: 'Nenhum anúncio guardado',
    descricao: 'Os anúncios aparecem aqui conforme a coleta encontra esta página.',
  },
  active: {
    titulo: 'Nenhum anúncio ativo agora',
    descricao: 'Este anunciante não tinha anúncio no ar na última coleta. Veja os pausados.',
  },
  growing: {
    titulo: 'Nenhum anúncio crescendo agora',
    descricao:
      'O crescimento compara duas coletas do mesmo anúncio. Sem duas coletas na última semana, ainda não dá para medir.',
  },
  inactive: {
    titulo: 'Nenhum anúncio pausado',
    descricao: 'Tudo o que a coleta guardou deste anunciante continua no ar.',
  },
}

/** Uma linha da lista: miniatura, selo, nota, texto e, quando existe, o crescimento medido. */
function Item({ c, atual, onAbrir }: { c: CreativeListItem; atual: boolean; onAbrir: () => void }) {
  const texto = c.body_text || c.title || 'Anúncio sem texto'
  const crescimento = c.is_active ? textoDeCrescimento(c) : null
  const numeros = [
    typeof c.active_ads === 'number' ? plural(c.active_ads, 'variação', 'variações') : null,
    typeof c.days_active === 'number' ? `${plural(c.days_active, 'dia', 'dias')} no ar` : null,
  ].filter(Boolean)
  return (
    <Link
      to={`/criativos/${c.id}`}
      onClick={onAbrir}
      aria-current={atual ? 'page' : undefined}
      className={cn(
        'flex gap-3 rounded-lg border p-2.5 transition-[border-color,transform] duration-rapida ease-saida hover:border-primary/60 active:scale-[var(--escala-press)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        atual ? 'border-primary bg-primary/5' : 'bg-card',
      )}
    >
      <CreativeThumb
        src={c.thumb_url}
        creativeId={c.id}
        format={c.display_format}
        alt={texto.slice(0, 60)}
        muted={!c.is_active}
        className="w-16 shrink-0"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          <BadgeSelo badge={c.badge} days={c.days_active} variations={c.active_ads} />
          {c.score !== null && c.score !== undefined ? (
            <span className="text-xs font-semibold tabular-nums">Nota {Math.round(c.score)}</span>
          ) : null}
          {!c.is_active ? <span className="text-2xs text-muted-foreground">Pausado</span> : null}
          {atual ? <span className="ml-auto text-2xs font-medium text-primary">Aberto agora</span> : null}
        </div>
        <p className="line-clamp-2 text-xs leading-snug">{texto}</p>
        {crescimento ? (
          <p className="inline-flex items-center gap-1 text-2xs font-medium text-success">
            <TrendUp weight="regular" className="size-3.5 shrink-0" aria-hidden="true" />
            {crescimento}
          </p>
        ) : null}
        {numeros.length ? (
          <p className="mt-auto text-2xs tabular-nums text-muted-foreground">{numeros.join(' · ')}</p>
        ) : null}
      </div>
    </Link>
  )
}

function ListaCarregando() {
  return (
    <div role="status" aria-label="Carregando os anúncios do anunciante…" className="grid gap-2">
      {Array.from({ length: 5 }, (_, i) => (
        <div key={i} className="flex gap-3 rounded-lg border p-2.5">
          <Skeleton className="aspect-[4/5] w-16 shrink-0" />
          <div className="flex flex-1 flex-col gap-2 py-0.5">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-2/3" />
          </div>
        </div>
      ))}
    </div>
  )
}

/** O que aparece dentro do painel. Montado com `key` = página, então filtro e página zeram a cada anunciante. */
function Conteudo({ alvo, onFechar }: { alvo: AnuncianteAlvo; onFechar: () => void }) {
  const [recorte, setRecorte] = useState<AdvertiserView>('all')
  const [ordem, setOrdem] = useState<AdvertiserSort>('score')
  const [pagina, setPagina] = useState(1)
  const topoDaLista = useRef<HTMLDivElement>(null)
  const { pathname } = useLocation()

  const lista = useAdvertiserCreatives(alvo.id, { view: recorte, sort: ordem, page: pagina })
  const todos = useAdvertiserTotal(alvo.id, 'all').data
  const ativos = useAdvertiserTotal(alvo.id, 'active').data
  const crescendo = useAdvertiserTotal(alvo.id, 'growing').data
  const pausados = todos !== undefined && ativos !== undefined ? Math.max(0, todos - ativos) : undefined

  const abertoAgora = Number(/^\/criativos\/(\d+)/.exec(pathname)?.[1] ?? Number.NaN)
  const itens = lista.data?.items ?? []

  function escolherRecorte(novo: AdvertiserView) {
    setRecorte(novo)
    setPagina(1)
  }

  const resumo =
    todos === undefined || ativos === undefined
      ? 'Contando os anúncios…'
      : todos === 0
        ? 'Nenhum anúncio guardado ainda.'
        : [
            `${formatNumber(todos)} ${todos === 1 ? 'anúncio guardado' : 'anúncios guardados'}`,
            `${formatNumber(ativos)} ${ativos === 1 ? 'ativo' : 'ativos'} agora`,
            crescendo ? `${formatNumber(crescendo)} crescendo` : null,
          ]
            .filter(Boolean)
            .join(' · ')

  return (
    <>
      <SheetHeader className="pr-8">
        <SheetTitle className="break-words">{alvo.name}</SheetTitle>
        <SheetDescription className="tabular-nums">{resumo}</SheetDescription>
      </SheetHeader>

      <div ref={topoDaLista} className="flex scroll-mt-6 flex-wrap items-center gap-2">
        <div role="group" aria-label="Quais anúncios mostrar" className="flex flex-wrap gap-1.5">
          <Chip ativo={recorte === 'all'} onClick={() => escolherRecorte('all')} contagem={todos}>
            Todos
          </Chip>
          <Chip ativo={recorte === 'active'} onClick={() => escolherRecorte('active')} contagem={ativos}>
            Ativos
          </Chip>
          <Chip
            ativo={recorte === 'growing'}
            onClick={() => escolherRecorte('growing')}
            contagem={crescendo}
            icone={<TrendUp weight="regular" className="size-4 shrink-0" aria-hidden="true" />}
            title="Ativos que ganharam variações entre duas coletas (7 dias ou 72 horas)"
          >
            Crescendo
          </Chip>
          <Chip ativo={recorte === 'inactive'} onClick={() => escolherRecorte('inactive')} contagem={pausados}>
            Pausados
          </Chip>
        </div>
        <Select
          aria-label="Ordenar por"
          value={ordem}
          onChange={(e) => {
            setOrdem(e.target.value as AdvertiserSort)
            setPagina(1)
          }}
          className="ml-auto w-44"
        >
          {ORDENS.map((o) => (
            <option key={o.valor} value={o.valor}>
              {o.rotulo}
            </option>
          ))}
        </Select>
      </div>

      {lista.isPending ? (
        <ListaCarregando />
      ) : lista.isError ? (
        <ErrorState
          className="px-3 py-8"
          error={lista.error}
          message="Não consegui carregar os anúncios deste anunciante."
          onRetry={() => void lista.refetch()}
        />
      ) : itens.length === 0 ? (
        <EmptyState
          compact
          className="px-3 py-8"
          icon={recorte === 'growing' ? TrendUp : undefined}
          title={VAZIO[recorte].titulo}
          description={VAZIO[recorte].descricao}
          action={
            recorte !== 'all' ? (
              <Button variant="outline" size="sm" onClick={() => escolherRecorte('all')}>
                Ver todos
              </Button>
            ) : undefined
          }
        />
      ) : (
        <ul
          aria-busy={lista.isPlaceholderData}
          className={cn(
            'grid gap-2 transition-opacity duration-rapida ease-saida',
            lista.isPlaceholderData && 'opacity-60',
          )}
        >
          {itens.map((c) => (
            <li key={c.id}>
              <Item c={c} atual={c.id === abertoAgora} onAbrir={onFechar} />
            </li>
          ))}
        </ul>
      )}

      <Pagination
        page={pagina}
        pageSize={ADVERTISER_PAGE_SIZE}
        total={lista.data?.total ?? 0}
        onChange={(nova) => {
          setPagina(nova)
          topoDaLista.current?.scrollIntoView({ block: 'start' })
        }}
      />

      <div className="mt-auto flex flex-wrap gap-2 border-t pt-4">
        <Button asChild variant="outline" size="sm">
          <Link to={`/paginas/${alvo.id}`} onClick={onFechar}>
            <MagnifyingGlass weight="duotone" />
            Pesquisar anunciante
          </Link>
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link to={`/criativos?page_id=${alvo.id}&status=all`} onClick={onFechar}>
            <CardsThree weight="duotone" />
            Abrir na lista com filtros
          </Link>
        </Button>
      </div>
    </>
  )
}

/**
 * Painel "Mais deste anunciante", um só para o app inteiro. Qualquer tela abre com
 * `useAdvertiserSheet()`; o painel mostra os anúncios da página, quais estão crescendo e leva ao
 * dossiê de cada um.
 */
export function AdvertiserSheetProvider({ children }: { children: ReactNode }) {
  // O alvo fica guardado depois de fechar, para o conteúdo não sumir no meio da animação de saída.
  const [alvo, setAlvo] = useState<AnuncianteAlvo | null>(null)
  const [aberto, setAberto] = useState(false)
  const { pathname } = useLocation()

  const abrir = useCallback<AbrirAnunciante>((novo) => {
    setAlvo(novo)
    setAberto(true)
  }, [])
  const fechar = useCallback(() => setAberto(false), [])

  // Mudou de tela (ex.: clicou num anúncio da lista): o painel sai da frente.
  useEffect(() => {
    setAberto(false)
  }, [pathname])

  return (
    <AdvertiserSheetContext.Provider value={abrir}>
      {children}
      <Sheet open={aberto} onOpenChange={setAberto}>
        <SheetContent className="sm:max-w-xl">
          {alvo ? <Conteudo key={alvo.id} alvo={alvo} onFechar={fechar} /> : null}
        </SheetContent>
      </Sheet>
    </AdvertiserSheetContext.Provider>
  )
}
