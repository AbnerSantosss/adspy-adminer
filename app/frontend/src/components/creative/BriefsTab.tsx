import { CircleNotch, DownloadSimple, FileText, PencilSimpleLine } from '@phosphor-icons/react'
import { CopyButton } from '@/components/common/CopyButton'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { MarkdownLite } from '@/components/common/MarkdownLite'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDateTime, formatUsd } from '@/lib/format'
import type { Brief } from '@/lib/types'
import { SkeletonBlock } from '@/components/common/Skeleton'

interface BriefsTabProps {
  creativeId: number
  briefs: Brief[]
  carregando: boolean
  erro: Error | null
  onRetry: () => void
  /** Há um roteiro sendo escrito agora. */
  modelando: boolean
  onModelar: () => void
}

function nomeDoArquivo(creativeId: number, b: Brief) {
  const produto = (b.my_product?.name ?? 'produto')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
  const modo = b.mode === 'ia' ? '-video-com-ia' : ''
  return `roteiro-criativo-${creativeId}-${produto || 'produto'}${modo}-${b.id}.md`
}

function baixarMarkdown(creativeId: number, b: Brief) {
  const blob = new Blob([b.output_md], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nomeDoArquivo(creativeId, b)
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function CartaoDoRoteiro({ creativeId, brief: b }: { creativeId: number; brief: Brief }) {
  const produto = b.my_product?.name?.trim()
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-start justify-between gap-2 space-y-0 pb-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="text-base">Roteiro para {produto ? `“${produto}”` : 'um produto'}</CardTitle>
            {b.mode === 'ia' ? <Badge variant="secondary">Vídeo com IA</Badge> : null}
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Criado em {formatDateTime(b.created_at)}
            {b.model ? ` · modelo ${b.model}` : ''}
            {b.cost_usd !== null && b.cost_usd !== undefined ? ` · custo ${formatUsd(b.cost_usd)}` : ''}
          </p>
        </div>
        <div className="flex gap-2">
          <CopyButton text={b.output_md} label="Copiar" />
          <Button variant="outline" size="sm" onClick={() => baixarMarkdown(creativeId, b)}>
            <DownloadSimple weight="duotone" />
            Baixar .md
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {b.output_md.trim() ? (
          <MarkdownLite texto={b.output_md} />
        ) : (
          <p className="text-sm text-muted-foreground">A IA devolveu um roteiro em branco. Tente gerar de novo.</p>
        )}
      </CardContent>
    </Card>
  )
}

export function BriefsTab({ creativeId, briefs, carregando, erro, onRetry, modelando, onModelar }: BriefsTabProps) {
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          Roteiros novos, escritos pela IA com a estrutura deste anúncio e o seu produto.
        </p>
        <Button onClick={onModelar} disabled={modelando}>
          {modelando ? <CircleNotch weight="duotone" className="animate-spin" /> : <PencilSimpleLine weight="duotone" />}
          {modelando ? 'Escrevendo o roteiro…' : 'Modelar para o meu produto'}
        </Button>
      </div>

      {modelando ? (
        <p role="status" className="flex items-center gap-2 rounded-md border bg-muted/40 px-3 py-2 text-sm">
          <CircleNotch weight="duotone" className="size-4 animate-spin" />A IA está escrevendo o roteiro. Ele aparece aqui sozinho, em
          instantes.
        </p>
      ) : null}

      {erro ? (
        <ErrorState message={erro.message} onRetry={onRetry} />
      ) : carregando ? (
        <div className="grid gap-3">
          <SkeletonBlock variant="relatorio" count={2} label="Carregando os roteiros…" />
        </div>
      ) : briefs.length === 0 ? (
        modelando ? null : (
          <EmptyState
            icon={FileText}
            title="Nenhum roteiro ainda"
            description="Escolha um dos seus produtos (ou descreva um novo) e a IA adapta este anúncio para ele, com as cenas para gravar ou com os prompts para gerar o vídeo com IA. Antes, o criativo precisa estar analisado na aba Anatomia."
            action={
              <Button onClick={onModelar}>
                <PencilSimpleLine weight="duotone" />
                Modelar para o meu produto
              </Button>
            }
          />
        )
      ) : (
        briefs.map((b) => <CartaoDoRoteiro key={b.id} creativeId={creativeId} brief={b} />)
      )}
    </div>
  )
}
