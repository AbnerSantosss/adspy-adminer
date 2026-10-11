import { forwardRef, useImperativeHandle, useRef, useState } from 'react'
import { CaretLeft, CaretRight, DownloadSimple, FilmStrip, Play } from '@phosphor-icons/react'
import { JobButton } from '@/components/common/JobButton'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { formatSeconds } from '@/lib/format'
import type { MediaItem } from '@/lib/types'
import { cn } from '@/lib/utils'

interface CreativePlayerProps {
  media: MediaItem[]
  thumbUrl: string | null
  format: string | null
  alt: string
  muted?: boolean
  /** Situação do arquivamento do vídeo ('full', 'failed', 'pending'...). */
  mediaStatus: string | null
  onArchive: () => Promise<unknown> | void
  archiving: boolean
  /** Storyboard recolhido (clique para abrir), para o texto do anúncio caber na tela. */
  storyboardCollapsed?: boolean
}

/** O que o dossiê pode pedir ao player: pular para um instante (storyboard, transcrição, linha do tempo). */
export interface CreativePlayerHandle {
  /** Pula o vídeo para o instante (em segundos) e toca. Devolve false se não há vídeo arquivado para tocar. */
  seek: (segundos: number) => boolean
}

const porPosicao = (a: MediaItem, b: MediaItem) => a.position - b.position
const utilizavel = (m: MediaItem) => m.status === 'ok' && !!m.url

function ImagensEmCarrossel({ imagens, alt, muted }: { imagens: MediaItem[]; alt: string; muted?: boolean }) {
  const [indice, setIndice] = useState(0)
  const atual = imagens[Math.min(indice, imagens.length - 1)]
  return (
    <div className="relative">
      <div className="relative aspect-[4/5] w-full overflow-hidden rounded-md bg-muted">
        <img
          src={atual.url ?? undefined}
          alt={`${alt} (imagem ${indice + 1} de ${imagens.length})`}
          className={cn('size-full object-contain', muted && 'grayscale opacity-70')}
        />
      </div>
      <button
        type="button"
        aria-label="Imagem anterior"
        disabled={indice === 0}
        onClick={() => setIndice((i) => Math.max(0, i - 1))}
        className="absolute left-2 top-1/2 flex size-8 -translate-y-1/2 items-center justify-center rounded-full bg-black/60 text-white disabled:opacity-30"
      >
        <CaretLeft weight="duotone" className="size-5" />
      </button>
      <button
        type="button"
        aria-label="Próxima imagem"
        disabled={indice >= imagens.length - 1}
        onClick={() => setIndice((i) => Math.min(imagens.length - 1, i + 1))}
        className="absolute right-2 top-1/2 flex size-8 -translate-y-1/2 items-center justify-center rounded-full bg-black/60 text-white disabled:opacity-30"
      >
        <CaretRight weight="duotone" className="size-5" />
      </button>
      <span className="absolute bottom-2 left-1/2 -translate-x-1/2 rounded bg-black/70 px-2 py-0.5 text-2xs font-medium text-white">
        {indice + 1} de {imagens.length}
      </span>
    </div>
  )
}

/**
 * Coluna da esquerda do dossiê: vídeo arquivado (com storyboard clicável), imagens do anúncio
 * ou a miniatura com o botão "Arquivar vídeo".
 */
export const CreativePlayer = forwardRef<CreativePlayerHandle, CreativePlayerProps>(function CreativePlayer(
  { media, thumbUrl, format, alt, muted, mediaStatus, onArchive, archiving, storyboardCollapsed },
  ref,
) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const [videoFalhou, setVideoFalhou] = useState(false)

  const video = media.find((m) => m.kind === 'video' && utilizavel(m))
  const miniatura = media.find((m) => m.kind === 'thumb' && utilizavel(m))?.url ?? thumbUrl
  const storyboard = media.filter((m) => m.kind === 'storyboard' && utilizavel(m)).sort(porPosicao)
  const imagens = media.filter((m) => (m.kind === 'image' || m.kind === 'card') && utilizavel(m)).sort(porPosicao)
  const ehVideo = (format ?? '').toLowerCase() === 'video'
  const temVideo = !!video && !videoFalhou

  function irPara(tempo: number | null | undefined): boolean {
    const el = videoRef.current
    if (!el || tempo === null || tempo === undefined) return false
    el.currentTime = tempo
    void el.play().catch(() => undefined)
    return true
  }

  useImperativeHandle(ref, () => ({
    seek: (segundos) => {
      const ok = irPara(segundos)
      if (ok) videoRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
      return ok
    },
  }))

  return (
    <div className="grid gap-3">
      {temVideo ? (
        <>
          <video
            ref={videoRef}
            src={video.url ?? undefined}
            poster={miniatura ?? undefined}
            controls
            playsInline
            preload="metadata"
            onError={() => setVideoFalhou(true)}
            className="aspect-[4/5] w-full rounded-md bg-black object-contain"
          >
            Seu navegador não consegue tocar este vídeo.
          </video>
          <a
            href={video.url ?? undefined}
            download
            className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground hover:underline"
          >
            <DownloadSimple weight="regular" className="size-3.5" />
            Baixar o vídeo
            {video.duration_s ? ` (${formatSeconds(video.duration_s)})` : ''}
          </a>
        </>
      ) : imagens.length > 1 ? (
        <ImagensEmCarrossel imagens={imagens} alt={alt} muted={muted} />
      ) : (
        <CreativeThumb
          src={imagens[0]?.url ?? miniatura}
          format={format}
          alt={alt}
          muted={muted}
          emptyLabel="Sem mídia"
        />
      )}

      {videoFalhou ? (
        <p role="alert" className="rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs">
          Não consegui tocar o vídeo arquivado. O arquivo pode ter sumido do disco: arquive de novo.
        </p>
      ) : null}

      {!temVideo && ehVideo ? (
        <div className="grid gap-1.5 rounded-lg border border-dashed p-3">
          <JobButton variant="outline" size="sm" className="h-auto min-h-9 whitespace-normal py-1.5" busy={archiving} onRun={onArchive}>
            <FilmStrip weight="duotone" />
            {mediaStatus === 'failed' || videoFalhou ? 'Tentar arquivar de novo' : 'Arquivar vídeo'}
          </JobButton>
          <p className="text-xs text-muted-foreground">
            {mediaStatus === 'failed'
              ? 'A última tentativa de baixar o vídeo falhou.'
              : 'Baixa o vídeo para o seu computador. Assim você assiste mesmo se o anúncio sair do ar, e o sistema gera o storyboard.'}
          </p>
        </div>
      ) : null}

      {temVideo && storyboard.length > 0 ? (
        <details open={!storyboardCollapsed} className="group grid gap-1.5">
          <summary className="flex cursor-pointer list-none items-center gap-1 text-sm font-medium marker:hidden">
            <CaretRight weight="duotone" className="size-4 shrink-0 transition-transform group-open:rotate-90" aria-hidden="true" />
            <span>Storyboard ({storyboard.length} quadros)</span>
          </summary>
          <p className="text-xs text-muted-foreground">Clique num quadro para ir direto àquele momento do vídeo.</p>
          <ul className="grid grid-cols-3 gap-2" aria-label="Quadros do vídeo">
            {storyboard.map((q, i) => (
              <li key={q.id}>
                <button
                  type="button"
                  onClick={() => irPara(q.time_s)}
                  title={q.time_s !== null && q.time_s !== undefined ? `Ir para ${formatSeconds(q.time_s)}` : 'Ir para este quadro'}
                  className="group relative block aspect-[4/5] w-full overflow-hidden rounded-md bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <img
                    src={q.url ?? undefined}
                    alt={`Quadro ${i + 1} do vídeo`}
                    loading="lazy"
                    className="size-full object-cover transition-transform group-hover:scale-105"
                  />
                  <span className="absolute inset-0 flex items-center justify-center bg-black/0 opacity-0 transition group-hover:bg-black/30 group-hover:opacity-100">
                    <Play weight="fill" className="size-6 text-white" />
                  </span>
                  {q.time_s !== null && q.time_s !== undefined ? (
                    <span className="absolute bottom-1 left-1 rounded bg-black/70 px-1 py-0.5 text-2xs font-semibold text-white">
                      {formatSeconds(q.time_s)}
                    </span>
                  ) : null}
                  {i < 3 ? (
                    <span className="absolute right-1 top-1 rounded bg-amber-400 px-1 py-0.5 text-2xs font-semibold text-amber-950">
                      gancho visual
                    </span>
                  ) : null}
                </button>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  )
})
