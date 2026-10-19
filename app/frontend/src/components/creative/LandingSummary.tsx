import { ArrowSquareOut, Camera, FileMagnifyingGlass, Hourglass, ShieldWarning, Warning } from '@phosphor-icons/react'
import { JobButton } from '@/components/common/JobButton'
import { Badge } from '@/components/ui/badge'
import { formatPrice } from '@/lib/format'
import type { LandingInfo } from '@/lib/types'

interface LandingSummaryProps {
  landing: LandingInfo | null | undefined
  /** Link do anúncio, para abrir a página mesmo antes de ela ser lida. */
  linkDoAnuncio?: string | null
  onRead?: () => Promise<unknown> | void
  reading?: boolean
  /** Abre a aba Funil com o painel completo. */
  onVerTudo?: () => void
}

function Dado({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-2xs uppercase tracking-wide text-muted-foreground">{rotulo}</dt>
      <dd className="truncate text-sm font-medium">{children}</dd>
    </div>
  )
}

const NAO = <span className="font-normal text-muted-foreground">não identificado</span>

/**
 * Resumo da página de venda para o dossiê caber numa tela: captura pequena, título, preço,
 * checkout, plataforma, pixels e o link. O painel completo continua na aba Funil.
 */
export function LandingSummary({ landing, linkDoAnuncio, onRead, reading, onVerTudo }: LandingSummaryProps) {
  const link = landing?.final_url ?? landing?.first_url ?? linkDoAnuncio ?? null

  if (!landing) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-dashed px-3 py-3 text-sm">
        <FileMagnifyingGlass weight="duotone" className="size-5 shrink-0 text-muted-foreground" />
        {/* `basis-56`: sem uma base, o texto encolhia até uma palavra por linha em vez de quebrar a fila. */}
        <p className="min-w-0 flex-1 basis-56 text-muted-foreground">
          A página de venda ainda não foi lida. Ao ler, o sistema descobre preço, checkout, plataforma e tira uma
          captura.
        </p>
        {link ? (
          <a
            href={link}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-xs font-medium hover:underline"
          >
            Abrir link do anúncio
            <ArrowSquareOut weight="bold" className="size-3" />
          </a>
        ) : null}
        {onRead ? (
          <JobButton kind="enrich_landing" onRun={onRead} busy={reading} size="sm">
            <FileMagnifyingGlass weight="duotone" />
            Ler página de venda
          </JobButton>
        ) : null}
      </div>
    )
  }

  const pixels = landing.pixels ?? {}
  const achados = (['Meta', 'TikTok', 'Google'] as const).filter((p) => pixels[p] === true)
  const pendente = landing.status === 'pending'
  const falhou = landing.status === 'failed'
  const plataforma = landing.info_platform ?? landing.store_platform ?? null
  const preco = landing.price_note
    ? 'vários preços'
    : landing.price !== null && landing.price !== undefined
      ? formatPrice(landing.price, landing.currency)
      : null

  return (
    <div className="grid gap-2 rounded-lg border p-3">
      <div className="flex gap-3">
        {landing.screenshot_url ? (
          <a
            href={landing.screenshot_url}
            target="_blank"
            rel="noreferrer"
            title="Abrir a captura inteira"
            className="h-28 w-20 shrink-0 overflow-hidden rounded-md border bg-muted"
          >
            <img
              src={landing.screenshot_url}
              alt="Captura da página de venda"
              loading="lazy"
              decoding="async"
              className="h-full w-full object-cover object-top"
            />
          </a>
        ) : (
          <div className="flex h-28 w-20 shrink-0 flex-col items-center justify-center gap-1 rounded-md border border-dashed text-center text-2xs text-muted-foreground">
            <Camera weight="duotone" className="size-4" />
            sem captura
          </div>
        )}
        <dl className="grid min-w-0 flex-1 grid-cols-2 content-start gap-x-3 gap-y-1.5 sm:grid-cols-3">
          <div className="col-span-2 min-w-0 sm:col-span-3">
            <dt className="sr-only">Título da página</dt>
            <dd className="truncate text-sm font-semibold" title={landing.title ?? undefined}>
              {landing.title ?? landing.domain ?? NAO}
            </dd>
          </div>
          <Dado rotulo="Preço">{preco ?? NAO}</Dado>
          <Dado rotulo="Checkout">{landing.checkout ?? NAO}</Dado>
          <Dado rotulo="Plataforma">{plataforma ?? NAO}</Dado>
          <Dado rotulo="Player da VSL">{landing.vsl_player ?? NAO}</Dado>
          <div className="col-span-2 min-w-0 sm:col-span-2">
            <dt className="text-2xs uppercase tracking-wide text-muted-foreground">Pixels</dt>
            <dd className="flex flex-wrap gap-1">
              {achados.length ? (
                achados.map((p) => (
                  <Badge key={p} variant="success" className="px-1.5 py-0 text-2xs">
                    {p}
                  </Badge>
                ))
              ) : (
                <span className="text-sm text-muted-foreground">
                  {landing.status === 'ok' ? 'nenhum' : 'não identificado'}
                </span>
              )}
            </dd>
          </div>
        </dl>
      </div>

      {landing.cloaker_suspect ? (
        <p className="flex items-start gap-1.5 rounded-md border border-perigo/40 bg-perigo/10 px-2 py-1.5 text-xs text-perigo">
          <ShieldWarning weight="regular" className="mt-0.5 size-3.5 shrink-0" />
          Suspeita de cloaker: a página que o robô viu pode ser diferente da que o público vê.
        </p>
      ) : null}
      {pendente ? (
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Hourglass weight="regular" className="size-3.5" /> Na fila para ser lida.
        </p>
      ) : null}
      {falhou ? (
        <p className="flex items-center gap-1.5 text-xs text-perigo">
          <Warning weight="regular" className="size-3.5" /> Não consegui ler esta página
          {landing.http_status ? ` (código ${landing.http_status})` : ''}.
        </p>
      ) : null}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
        {link ? (
          <a
            href={link}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-w-0 max-w-full items-center gap-1 font-medium hover:underline"
            title={link}
          >
            <span className="truncate">{landing.domain ?? link}</span>
            <ArrowSquareOut weight="bold" className="size-3 shrink-0" />
          </a>
        ) : null}
        {onRead ? (
          <JobButton kind="enrich_landing" onRun={onRead} busy={reading} size="xs" variant="ghost">
            <FileMagnifyingGlass weight="duotone" />
            {landing.status === 'ok' ? 'Ler de novo' : falhou ? 'Tentar de novo' : 'Ler página'}
          </JobButton>
        ) : null}
        {onVerTudo ? (
          <button type="button" onClick={onVerTudo} className="ml-auto text-muted-foreground hover:text-foreground hover:underline">
            Ver tudo do funil
          </button>
        ) : null}
      </div>
    </div>
  )
}
