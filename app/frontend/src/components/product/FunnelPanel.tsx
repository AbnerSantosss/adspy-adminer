import type { ReactNode } from 'react'
import { ArrowSquareOut, Camera, FileMagnifyingGlass, Hourglass, ShieldWarning, Warning } from '@phosphor-icons/react'
import { JobButton } from '@/components/common/JobButton'
import { Badge } from '@/components/ui/badge'
import { formatDateTime, formatPrice } from '@/lib/format'
import type { LandingInfo } from '@/lib/types'

interface FunnelPanelProps {
  landing: LandingInfo | null | undefined
  /** "Ler página de venda" (ou "Ler página de novo"). Sem ele, o botão não aparece. */
  onRead?: () => Promise<unknown> | void
  /** Texto do botão de leitura. */
  readLabel?: string
  /** Mostra "Na fila…" no botão de leitura. */
  reading?: boolean
  /** "Capturar página": tira a captura de tela. Só aparece se informado. */
  onCapture?: () => Promise<unknown> | void
  capturing?: boolean
}

const NAO_IDENTIFICADO = 'não identificado'

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5 sm:grid-cols-[10rem_1fr] sm:gap-3">
      <dt className="text-xs text-muted-foreground sm:pt-0.5">{rotulo}</dt>
      <dd className="min-w-0 break-words text-sm font-medium">{children}</dd>
    </div>
  )
}

function Valor({ v }: { v: string | null | undefined }) {
  return v ? <>{v}</> : <span className="font-normal text-muted-foreground">{NAO_IDENTIFICADO}</span>
}

function Link({ href }: { href: string }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex max-w-full items-start gap-1 break-all hover:underline"
    >
      <span className="min-w-0">{href}</span>
      <ArrowSquareOut weight="bold" className="mt-1 size-3 shrink-0" />
    </a>
  )
}

/**
 * Painel do funil de venda: captura da página, título, preço, checkout, plataforma, player, pixels e link final.
 * Usado na aba Funil do dossiê e na tela do produto.
 */
export function FunnelPanel({ landing, onRead, readLabel = 'Ler página de venda', reading, onCapture, capturing }: FunnelPanelProps) {
  if (!landing) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed px-6 py-12 text-center">
        <div className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
          <FileMagnifyingGlass weight="duotone" className="size-6" />
        </div>
        <h2 className="text-base font-semibold">A página de venda ainda não foi lida</h2>
        <p className="max-w-md text-sm text-muted-foreground">
          Ao ler a página, o sistema descobre o preço, o checkout, a plataforma, o player do vídeo de vendas e tira uma
          captura de tela.
        </p>
        {onRead ? (
          <JobButton kind="enrich_landing" onRun={onRead} busy={reading}>
            <FileMagnifyingGlass weight="duotone" />
            {readLabel}
          </JobButton>
        ) : null}
        {onCapture ? (
          <JobButton kind="render_landing" onRun={onCapture} busy={capturing} variant="outline">
            <Camera weight="duotone" />
            Capturar página
          </JobButton>
        ) : null}
      </div>
    )
  }

  const pixels = landing.pixels ?? {}
  const nomesDePixel: { chave: 'Meta' | 'TikTok' | 'Google'; nome: string }[] = [
    { chave: 'Meta', nome: 'Meta' },
    { chave: 'TikTok', nome: 'TikTok' },
    { chave: 'Google', nome: 'Google' },
  ]
  const algumPixel = nomesDePixel.some((p) => pixels[p.chave] === true)
  const pendente = landing.status === 'pending'
  const falhou = landing.status === 'failed'
  const linkFinal = landing.final_url ?? landing.first_url
  const linkInicial = landing.first_url && landing.first_url !== landing.final_url ? landing.first_url : null

  return (
    <div className="grid gap-4">
      {landing.cloaker_suspect ? (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-perigo/40 bg-perigo/10 px-3 py-2.5 text-sm text-perigo"
        >
          <ShieldWarning weight="duotone" className="mt-0.5 size-4 shrink-0" />
          <p>
            <strong>Suspeita de cloaker.</strong> A página que o robô viu pode ser diferente da que o público vê. Abra o
            link do anúncio num navegador comum para conferir.
          </p>
        </div>
      ) : null}

      {pendente ? (
        <div className="flex items-start gap-2 rounded-lg border bg-muted/50 px-3 py-2.5 text-sm text-muted-foreground">
          <Hourglass weight="duotone" className="mt-0.5 size-4 shrink-0" />
          <p>Esta página está na fila para ser lida. Os dados aparecem aqui em instantes.</p>
        </div>
      ) : null}
      {falhou ? (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-2 rounded-lg border border-perigo/30 bg-perigo/5 px-3 py-2.5 text-sm"
        >
          <Warning weight="duotone" className="size-4 shrink-0 text-perigo" />
          <p className="min-w-0 flex-1">
            Não consegui ler esta página
            {landing.http_status ? ` (a página respondeu com o código ${landing.http_status})` : ''}.
            {landing.last_checked_at ? ` Última tentativa em ${formatDateTime(landing.last_checked_at)}.` : ''}
            {landing.last_error ? <span className="block text-xs text-muted-foreground">Motivo: {landing.last_error}</span> : null}
          </p>
          {onRead ? (
            <JobButton kind="enrich_landing" onRun={onRead} busy={reading} size="sm" variant="outline">
              Tentar de novo
            </JobButton>
          ) : null}
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,18rem)_1fr]">
        <div className="min-w-0">
          {landing.screenshot_url ? (
            <div className="max-h-[28rem] overflow-y-auto rounded-lg border bg-muted">
              <img
                src={landing.screenshot_url}
                alt="Captura de tela da página de venda"
                loading="lazy"
                decoding="async"
                className="w-full"
              />
            </div>
          ) : (
            <div className="flex min-h-48 flex-col items-center justify-center gap-3 rounded-lg border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
              <Camera weight="duotone" className="size-8" />
              <p>Ainda não há captura de tela desta página.</p>
              {onCapture ? (
                <JobButton kind="render_landing" onRun={onCapture} busy={capturing} size="sm" variant="outline">
                  <Camera weight="duotone" />
                  Capturar página
                </JobButton>
              ) : null}
            </div>
          )}
        </div>

        <div className="grid min-w-0 content-start gap-3">
          <dl className="grid gap-2.5">
            <Linha rotulo="Título da página">
              <Valor v={landing.title} />
            </Linha>
            <Linha rotulo="Preço">
              {landing.price_note ? (
                <span title="A página mostra vários produtos; não há um preço único.">vários preços (página de catálogo)</span>
              ) : landing.price !== null && landing.price !== undefined ? (
                formatPrice(landing.price, landing.currency)
              ) : (
                <Valor v={null} />
              )}
            </Linha>
            <Linha rotulo="Checkout">
              <Valor v={landing.checkout} />
            </Linha>
            <Linha rotulo="Plataforma de infoproduto">
              <Valor v={landing.info_platform} />
            </Linha>
            <Linha rotulo="Plataforma da loja">
              <Valor v={landing.store_platform} />
            </Linha>
            <Linha rotulo="Player do vídeo de vendas">
              <Valor v={landing.vsl_player} />
            </Linha>
            <Linha rotulo="Pixels de rastreio">
              <span className="flex flex-wrap items-center gap-1.5">
                {nomesDePixel.map((p) => {
                  const achou = pixels[p.chave] === true
                  return (
                    <Badge key={p.chave} variant={achou ? 'success' : 'secondary'} className={achou ? '' : 'opacity-60'}>
                      {p.nome}
                      {achou ? '' : ' (não achei)'}
                    </Badge>
                  )
                })}
                {!algumPixel && landing.status === 'ok' ? (
                  <span className="text-xs font-normal text-muted-foreground">Nenhum pixel encontrado.</span>
                ) : null}
              </span>
            </Linha>
            <Linha rotulo="Link final">{linkFinal ? <Link href={linkFinal} /> : <Valor v={null} />}</Linha>
            {linkInicial ? (
              <Linha rotulo="Link do anúncio">
                <Link href={linkInicial} />
              </Linha>
            ) : null}
            <Linha rotulo="Lida em">
              {landing.last_checked_at ? formatDateTime(landing.last_checked_at) : <Valor v={null} />}
            </Linha>
          </dl>

          {landing.text_excerpt ? (
            <details className="rounded-lg border bg-muted/30 px-3 py-2 text-sm">
              <summary className="cursor-pointer text-xs font-medium text-muted-foreground">
                Trecho do texto da página
              </summary>
              <p className="mt-2 whitespace-pre-line break-words text-sm">{landing.text_excerpt}</p>
            </details>
          ) : null}

          {onRead || onCapture ? (
            <div className="flex flex-wrap gap-2 pt-1">
              {onRead && !falhou ? (
                <JobButton kind="enrich_landing" onRun={onRead} busy={reading} size="sm" variant="outline">
                  <FileMagnifyingGlass weight="duotone" />
                  {landing.status === 'ok' ? 'Ler página de novo' : readLabel}
                </JobButton>
              ) : null}
              {onCapture && landing.screenshot_url ? (
                <JobButton kind="render_landing" onRun={onCapture} busy={capturing} size="sm" variant="outline">
                  <Camera weight="duotone" />
                  Capturar página
                </JobButton>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  )
}
