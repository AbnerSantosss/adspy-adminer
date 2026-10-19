import { useState } from 'react'
import { ImageSquare, Images, Play, VideoCamera } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { solicitarMiniatura, useEnsureThumb } from '@/hooks/useEnsureThumbs'
import { formatName } from '@/lib/format'
import { cn } from '@/lib/utils'

interface CreativeThumbProps {
  src: string | null | undefined
  format: string | null | undefined
  alt: string
  /** Mostra tudo em tons de cinza (criativo pausado). */
  muted?: boolean
  /** Texto do bloco quando não há imagem (padrão: nome do formato). */
  emptyLabel?: string
  className?: string
  /** Esconde o ícone de play decorativo (quem usa põe um botão de play de verdade por cima). */
  hidePlay?: boolean
  /** Id do criativo: sem `src`, a miniatura é pedida ao servidor quando o cartão aparece na tela. */
  creativeId?: number | null
}

/**
 * Miniatura 4:5 por padrão (a proporção pode ser trocada pelo `className`).
 * Sem imagem e com `creativeId`, pede a miniatura sob demanda e mostra um brilho enquanto ela
 * chega. Sem fonte ou se falhar, mostra um bloco neutro com o ícone do formato (nunca a imagem
 * quebrada).
 */
export function CreativeThumb({ src: srcLista, format, alt, muted, emptyLabel, className, hidePlay, creativeId }: CreativeThumbProps) {
  const { ref, src, estado } = useEnsureThumb(creativeId, srcLista)
  const [falhou, setFalhou] = useState(false)
  const [srcAnterior, setSrcAnterior] = useState(src)
  if (src !== srcAnterior) {
    setSrcAnterior(src)
    setFalhou(false)
  }
  const carregando = !src && estado === 'carregando'

  const f = (format ?? '').toLowerCase()
  const ehVideo = f === 'video'
  const Icone = ehVideo ? VideoCamera : f === 'carousel' ? Images : ImageSquare

  return (
    <div ref={ref} className={cn('relative aspect-[4/5] w-full overflow-hidden rounded-md bg-muted', className)}>
      {src && !falhou ? (
        <img
          src={src}
          alt={alt}
          loading="lazy"
          decoding="async"
          draggable={false}
          onError={() => {
            setFalhou(true)
            // arquivo sumiu do disco: o servidor baixa de novo (vale na próxima visita)
            if (creativeId) solicitarMiniatura(creativeId)
          }}
          className={cn('size-full object-cover', muted && 'grayscale opacity-70')}
        />
      ) : carregando ? (
        <Skeleton className="size-full rounded-none" title="Carregando a miniatura…" />
      ) : (
        <div className="flex size-full flex-col items-center justify-center gap-2 text-muted-foreground">
          <Icone weight="duotone" className="size-9" aria-hidden="true" />
          <span className="text-xs">{emptyLabel ?? (f ? formatName(f) : 'Sem imagem')}</span>
        </div>
      )}
      {ehVideo && src && !falhou && !hidePlay ? (
        <span className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <span className="flex size-10 items-center justify-center rounded-full bg-black/55 text-white">
            <Play weight="duotone" className="size-5 translate-x-0.5" aria-hidden="true" />
          </span>
        </span>
      ) : null}
    </div>
  )
}
