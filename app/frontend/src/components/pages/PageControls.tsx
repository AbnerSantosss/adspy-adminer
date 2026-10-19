import { toast } from 'sonner'
import { JobButton } from '@/components/common/JobButton'
import { Select } from '@/components/ui/select'
import { useCollectPage, useUpdatePage } from '@/hooks/usePages'
import { ApiError } from '@/lib/api'
import { TRACKING_OPTIONS } from '@/lib/tracking'
import type { Tracking } from '@/lib/types'
import type { ButtonProps } from '@/components/ui/button'

/** Botão "Coletar agora": põe a coleta completa da página na fila e avisa com um toast. */
export function CollectNowButton({
  pageId,
  pageName,
  variant = 'outline',
  size = 'sm',
}: {
  pageId: number
  pageName?: string
  variant?: ButtonProps['variant']
  size?: ButtonProps['size']
}) {
  const coletar = useCollectPage()
  return (
    <JobButton
      kind="collect_page"
      variant={variant}
      size={size}
      onRun={async () => {
        try {
          await coletar.mutateAsync(pageId)
          toast.success(
            `${pageName ? `Coleta de “${pageName}”` : 'Coleta'} colocada na fila. Acompanhe na aba Execuções da tela Coleta.`,
          )
        } catch (err) {
          toast.error(err instanceof ApiError ? err.detail : 'Não consegui iniciar a coleta.')
        }
      }}
    >
      Coletar agora
    </JobButton>
  )
}

/** Seletor de acompanhamento (Não acompanhar, Acompanhar de perto, Automática). Grava ao escolher. */
export function TrackingSelect({
  pageId,
  value,
  pageName,
  className,
}: {
  pageId: number
  value: Tracking
  pageName?: string
  className?: string
}) {
  const atualizar = useUpdatePage()
  return (
    <Select
      className={className}
      aria-label={pageName ? `Acompanhamento de ${pageName}` : 'Acompanhamento'}
      value={value}
      disabled={atualizar.isPending}
      onChange={async (e) => {
        const novo = e.target.value as Tracking
        try {
          await atualizar.mutateAsync({ id: pageId, patch: { tracking: novo } })
          toast.success('Acompanhamento atualizado.')
        } catch (err) {
          toast.error(err instanceof ApiError ? err.detail : 'Não consegui mudar o acompanhamento.')
        }
      }}
    >
      {TRACKING_OPTIONS.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </Select>
  )
}
