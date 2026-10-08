import { useState } from 'react'
import { Image as ImageIcon, Images, Play, Video } from 'lucide-react'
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
}

/** Miniatura 4:5. Se faltar ou falhar, mostra um bloco neutro com o ícone do formato (nunca a imagem quebrada). */
export function CreativeThumb({ src, format, alt, muted, emptyLabel, className }: CreativeThumbProps) {
  const [falhou, setFalhou] = useState(false)
  const [srcAnterior, setSrcAnterior] = useState(src)
  if (src !== srcAnterior) {
    setSrcAnterior(src)
    setFalhou(false)
  }

  const f = (format ?? '').toLowerCase()
  const ehVideo = f === 'video'
  const Icone = ehVideo ? Video : f === 'carousel' ? Images : ImageIcon

  return (
    <div className={cn('relative aspect-[4/5] w-full overflow-hidden rounded-md bg-muted', className)}>
      {src && !falhou ? (
        <img
          src={src}
          alt={alt}
          loading="lazy"
          onError={() => setFalhou(true)}
          className={cn('size-full object-cover', muted && 'grayscale opacity-70')}
        />
      ) : (
        <div className="flex size-full flex-col items-center justify-center gap-2 text-muted-foreground">
          <Icone className="size-9" />
          <span className="text-xs">{emptyLabel ?? (f ? formatName(f) : 'Sem imagem')}</span>
        </div>
      )}
      {ehVideo && src && !falhou ? (
        <span className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <span className="flex size-10 items-center justify-center rounded-full bg-black/55 text-white">
            <Play className="size-5 translate-x-0.5 fill-current" />
          </span>
        </span>
      ) : null}
    </div>
  )
}
