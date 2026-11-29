import { useMemo, useRef, useState, type DragEvent } from 'react'
import { Link } from 'react-router-dom'
import { DotsSixVertical, Flask } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao, type TomDaSecao } from '@/components/layout/Secao'
import { PipelineSheet } from '@/components/pipeline/PipelineSheet'
import { ProductImage } from '@/components/product/ProductCardView'
import { Thermometer } from '@/components/product/Thermometer'
import { Button } from '@/components/ui/button'
import { usePipeline, useUpdatePipelineCard } from '@/hooks/usePipeline'
import { ApiError } from '@/lib/api'
import { ETAPAS, infoDaPrioridade, tituloDoCartao } from '@/lib/pipeline'
import type { PipelineCard, PipelineStage, PipelineStageKey } from '@/lib/types'
import { SkeletonSwap, SwapText } from '@/lib/motion'
import { cn } from '@/lib/utils'

/** Tom de cada coluna pelo sentido da etapa (em andamento neutro, validado verde, descartado âmbar). */
const TOM_DA_ETAPA: Record<PipelineStageKey, TomDaSecao> = {
  minerado: 'faixa',
  em_analise: 'faixa',
  criativos_prontos: 'faixa',
  subido: 'faixa',
  validado: 'positivo',
  descartado: 'aviso',
}

interface Alvo {
  stage: PipelineStageKey
  index: number
}

export default function Pipeline() {
  const { data, isPending, isError, error, refetch } = usePipeline()
  const atualizar = useUpdatePipelineCard()
  const [abertoId, setAbertoId] = useState<number | null>(null)
  const [arrastandoId, setArrastandoId] = useState<number | null>(null)
  const [alvo, setAlvo] = useState<Alvo | null>(null)
  const colunas = useRef<Record<string, HTMLElement | null>>({})

  // As seis colunas aparecem sempre, mesmo que a API não devolva alguma delas.
  const etapas: PipelineStage[] = useMemo(
    () =>
      ETAPAS.map((e) => {
        const da = data?.stages.find((s) => s.key === e.key)
        return { key: e.key, label: da?.label ?? e.label, count: da?.cards.length ?? da?.count ?? 0, cards: da?.cards ?? [] }
      }),
    [data],
  )
  const total = etapas.reduce((soma, e) => soma + e.cards.length, 0)
  const aberto = etapas.flatMap((e) => e.cards).find((c) => c.id === abertoId) ?? null

  /** Posição de soltura dentro da coluna, olhando a altura do mouse em relação aos cartões que não estão sendo arrastados. */
  function indiceDeSoltura(etapa: PipelineStageKey, y: number): number {
    const lista = colunas.current[etapa]
    if (!lista) return 0
    const cartoes = Array.from(lista.querySelectorAll<HTMLElement>('[data-card-id]')).filter(
      (el) => Number(el.dataset.cardId) !== arrastandoId,
    )
    let indice = cartoes.length
    for (let i = 0; i < cartoes.length; i++) {
      const caixa = cartoes[i].getBoundingClientRect()
      if (y < caixa.top + caixa.height / 2) {
        indice = i
        break
      }
    }
    return indice
  }

  function aoArrastarSobre(e: DragEvent, etapa: PipelineStageKey) {
    if (arrastandoId === null) return
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    const index = indiceDeSoltura(etapa, e.clientY)
    setAlvo((atual) => (atual && atual.stage === etapa && atual.index === index ? atual : { stage: etapa, index }))
  }

  async function mover(card: PipelineCard, etapa: PipelineStageKey, posicao: number) {
    const atual = etapas.find((s) => s.key === card.stage)
    const ordemAtual = atual?.cards.findIndex((c) => c.id === card.id) ?? -1
    if (card.stage === etapa && ordemAtual === posicao) return
    try {
      await atualizar.mutateAsync({ id: card.id, patch: { stage: etapa, position: posicao } })
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui mover o cartão. Ele voltou ao lugar de antes.')
    }
  }

  function aoSoltar(e: DragEvent, etapa: PipelineStageKey) {
    e.preventDefault()
    const id = arrastandoId ?? Number(e.dataTransfer.getData('text/plain'))
    const posicao = indiceDeSoltura(etapa, e.clientY)
    setArrastandoId(null)
    setAlvo(null)
    const card = etapas.flatMap((s) => s.cards).find((c) => c.id === id)
    if (card) void mover(card, etapa, posicao)
  }

  return (
    <div>
      <PageHeader
        title="Esteira de testes"
        description="Acompanhe cada produto do achado até a validação. Arraste os cartões entre as colunas ou abra um para anotar e mudar a etapa."
      />

      <SkeletonSwap
        loading={isPending}
        skeleton={
          <div className="flex gap-[18px] overflow-x-auto pb-2">
            {ETAPAS.map((e) => (
              <Skeleton key={e.key} className="h-80 w-72 shrink-0" />
            ))}
          </div>
        }
      >
        {() =>
          isError ? (
            <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
          ) : !data ? null : total === 0 ? (
            <EmptyState
              icon={Flask}
              title="A esteira está vazia"
              description="Para colocar algo aqui, abra um criativo ou um produto e use o botão “Mandar para a esteira”. No cartão da grade, ele está no menu dos três pontinhos."
              action={
                <>
                  <Button asChild>
                    <Link to="/criativos">Ver criativos</Link>
                  </Button>
                  <Button asChild variant="outline">
                    <Link to="/produtos">Ver produtos quentes</Link>
                  </Button>
                </>
              }
            />
          ) : (
            <div className="flex items-start gap-[18px] overflow-x-auto pb-3">
              {etapas.map((etapa) => {
                const info = ETAPAS.find((x) => x.key === etapa.key)
                const soltandoAqui = alvo?.stage === etapa.key
                const semArrastado = etapa.cards.filter((c) => c.id !== arrastandoId)
                return (
                  // As regras de arrastar ficam no invólucro (os eventos sobem da coluna para ele).
                  <div
                    key={etapa.key}
                    onDragOver={(e) => aoArrastarSobre(e, etapa.key)}
                    onDrop={(e) => aoSoltar(e, etapa.key)}
                    onDragLeave={(e) => {
                      if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
                        setAlvo((a) => (a?.stage === etapa.key ? null : a))
                      }
                    }}
                    className={cn(
                      'flex w-72 shrink-0 flex-col rounded-lg transition-shadow',
                      soltandoAqui && 'ring-2 ring-primary',
                    )}
                  >
                  <Secao
                    tom={TOM_DA_ETAPA[etapa.key] ?? 'faixa'}
                    compacta
                    className="flex-1"
                    titulo={etapa.label}
                    descricao={info?.ajuda}
                    // Contagem troca quando um cartão entra ou sai da coluna.
                    contagem={<SwapText value={etapa.cards.length} />}
                  >
                    <div
                      ref={(el) => {
                        colunas.current[etapa.key] = el
                      }}
                      className="flex min-h-24 flex-col gap-2"
                    >
                      {etapa.cards.length === 0 && !soltandoAqui ? (
                        <p className="rounded-md border border-dashed px-3 py-6 text-center text-xs text-muted-foreground">
                          Nada aqui. Arraste um cartão para esta coluna.
                        </p>
                      ) : null}
                      {etapa.cards.map((card) => {
                        const posicaoSemArrastado = semArrastado.findIndex((c) => c.id === card.id)
                        const marcaAntes =
                          soltandoAqui && card.id !== arrastandoId && alvo.index === posicaoSemArrastado
                        return (
                          <div key={card.id} className="contents">
                            {marcaAntes ? <MarcaDeSoltura /> : null}
                            <CartaoDaEsteira
                              card={card}
                              arrastando={arrastandoId === card.id}
                              onAbrir={() => setAbertoId(card.id)}
                              onDragStart={(e) => {
                                e.dataTransfer.effectAllowed = 'move'
                                e.dataTransfer.setData('text/plain', String(card.id))
                                setArrastandoId(card.id)
                              }}
                              onDragEnd={() => {
                                setArrastandoId(null)
                                setAlvo(null)
                              }}
                            />
                          </div>
                        )
                      })}
                      {soltandoAqui && alvo.index >= semArrastado.length ? <MarcaDeSoltura /> : null}
                    </div>
                  </Secao>
                  </div>
                )
              })}
            </div>
          )
        }
      </SkeletonSwap>

      <PipelineSheet card={aberto} onClose={() => setAbertoId(null)} />
    </div>
  )
}

function MarcaDeSoltura() {
  return <div aria-hidden="true" className="h-1.5 rounded-full bg-primary" />
}

function CartaoDaEsteira({
  card,
  arrastando,
  onAbrir,
  onDragStart,
  onDragEnd,
}: {
  card: PipelineCard
  arrastando: boolean
  onAbrir: () => void
  onDragStart: (e: DragEvent) => void
  onDragEnd: () => void
}) {
  const titulo = tituloDoCartao(card)
  const prioridade = infoDaPrioridade(card.priority)
  return (
    <div
      role="button"
      tabIndex={0}
      draggable
      data-card-id={card.id}
      aria-label={`Abrir ${titulo}`}
      onClick={onAbrir}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          onAbrir()
        }
      }}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      className={cn(
        'flex cursor-grab flex-col gap-2 rounded-lg border bg-card p-3 text-left shadow-sm transition hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing',
        arrastando && 'opacity-40',
      )}
    >
      <div className="flex items-start gap-2">
        <ProductImage
          src={card.product?.image_url}
          creativeId={card.creative?.id}
          thumbUrl={card.creative?.thumb_url}
          alt={titulo}
          className="size-12"
        />
        <div className="min-w-0 flex-1">
          <p className="line-clamp-2 text-sm font-semibold leading-snug">{titulo}</p>
          <p className="mt-0.5 text-2xs text-muted-foreground">
            {card.product && card.creative
              ? 'Produto e criativo'
              : card.product
                ? 'Produto'
                : card.creative
                  ? `Criativo${card.creative.score != null ? ` · nota ${Math.round(card.creative.score)}` : ''}`
                  : ''}
          </p>
        </div>
        <DotsSixVertical weight="bold" className="mt-0.5 size-4 shrink-0 text-muted-foreground/60" aria-hidden="true" />
      </div>
      {card.product ? (
        <Thermometer temperature={card.product.temperature} band={card.product.band} hideLabel />
      ) : null}
      <div className="flex items-center gap-2">
        <span className={cn('rounded-full px-2 py-0.5 text-2xs font-medium', prioridade.classe)}>
          {prioridade.label}
        </span>
      </div>
      {card.notes?.trim() ? (
        <p className="line-clamp-2 text-xs text-muted-foreground">{card.notes}</p>
      ) : null}
    </div>
  )
}
