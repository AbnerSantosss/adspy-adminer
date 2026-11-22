import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowSquareOut, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { ProductImage } from '@/components/product/ProductCardView'
import { Thermometer } from '@/components/product/Thermometer'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Textarea } from '@/components/ui/input'
import { useDeletePipelineCard, useUpdatePipelineCard } from '@/hooks/usePipeline'
import { ApiError } from '@/lib/api'
import { formatDateTime } from '@/lib/format'
import { CheckPop, useRecibo } from '@/lib/motion'
import { ETAPAS, PRIORIDADES, tituloDoCartao } from '@/lib/pipeline'
import type { PipelineCard, PipelinePatch, PipelinePriority, PipelineStageKey } from '@/lib/types'

interface PipelineSheetProps {
  card: PipelineCard | null
  onClose: () => void
}

/** Painel lateral do cartão da esteira: anotações, prioridade, mudança de etapa e remoção. */
export function PipelineSheet({ card, onClose }: PipelineSheetProps) {
  return (
    <Sheet open={card !== null} onOpenChange={(aberto) => (aberto ? null : onClose())}>
      <SheetContent>
        {card ? <Conteudo key={card.id} card={card} onClose={onClose} /> : null}
      </SheetContent>
    </Sheet>
  )
}

function Conteudo({ card, onClose }: { card: PipelineCard; onClose: () => void }) {
  const atualizar = useUpdatePipelineCard()
  const remover = useDeletePipelineCard()
  const [nota, setNota] = useState(card.notes ?? '')
  const [confirmando, setConfirmando] = useState(false)
  const titulo = tituloDoCartao(card)
  const notaMudou = nota.trim() !== (card.notes ?? '').trim()
  // Check curto ao lado do botão quando a anotação é salva (recibo do movimento-hyperframes).
  const notaSalva = useRecibo()

  async function gravar(patch: PipelinePatch, sucesso?: string) {
    try {
      await atualizar.mutateAsync({ id: card.id, patch })
      if (patch.notes !== undefined) notaSalva.disparar()
      if (sucesso) toast.success(sucesso)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.')
    }
  }

  async function tirar() {
    try {
      await remover.mutateAsync(card.id)
      toast.success('Tirado da esteira.')
      setConfirmando(false)
      onClose()
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui tirar da esteira. Tente de novo.')
    }
  }

  return (
    <>
      <SheetHeader className="pr-6">
        <SheetTitle className="break-words">{titulo}</SheetTitle>
        <SheetDescription>
          Na esteira desde {formatDateTime(card.created_at)}. As mudanças valem na hora.
        </SheetDescription>
      </SheetHeader>

      <div className="flex gap-3">
        <ProductImage
          src={card.product?.image_url}
          creativeId={card.creative?.id}
          thumbUrl={card.creative?.thumb_url}
          alt={titulo}
          className="size-20"
        />
        <div className="grid min-w-0 flex-1 content-start gap-2 text-sm">
          {card.product ? <Thermometer temperature={card.product.temperature} band={card.product.band} /> : null}
          <div className="flex flex-wrap gap-2">
            {card.product ? (
              <Button asChild variant="outline" size="sm">
                <Link to={`/produtos/${card.product.id}`}>
                  <ArrowSquareOut weight="duotone" />
                  Ver produto
                </Link>
              </Button>
            ) : null}
            {card.creative ? (
              <Button asChild variant="outline" size="sm">
                <Link to={`/criativos/${card.creative.id}`}>
                  <ArrowSquareOut weight="duotone" />
                  Ver criativo
                </Link>
              </Button>
            ) : null}
          </div>
        </div>
      </div>

      <div className="grid gap-1.5">
        <label htmlFor="esteira-mover" className="text-sm font-medium">
          Mover para
        </label>
        <Select
          id="esteira-mover"
          value={card.stage}
          disabled={atualizar.isPending}
          onChange={(e) => {
            const etapa = e.target.value as PipelineStageKey
            if (etapa !== card.stage) void gravar({ stage: etapa }, 'Cartão movido.')
          }}
          className="w-full"
        >
          {ETAPAS.map((e) => (
            <option key={e.key} value={e.key}>
              {e.label}
            </option>
          ))}
        </Select>
      </div>

      <div className="grid gap-1.5">
        <label htmlFor="esteira-prioridade" className="text-sm font-medium">
          Prioridade
        </label>
        <Select
          id="esteira-prioridade"
          value={card.priority}
          disabled={atualizar.isPending}
          onChange={(e) => void gravar({ priority: e.target.value as PipelinePriority }, 'Prioridade salva.')}
          className="w-full"
        >
          {PRIORIDADES.map((p) => (
            <option key={p.value} value={p.value}>
              {p.curto}
            </option>
          ))}
        </Select>
      </div>

      <div className="grid gap-1.5">
        <label htmlFor="esteira-notas" className="text-sm font-medium">
          Anotações
        </label>
        <Textarea
          id="esteira-notas"
          value={nota}
          onChange={(e) => {
            setNota(e.target.value)
            notaSalva.limpar()
          }}
          rows={6}
          placeholder="Escreva o que você pensou sobre este item: ideias de ângulo, preço, fornecedor…"
        />
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            loading={atualizar.isPending && atualizar.variables?.patch.notes !== undefined}
            disabled={!notaMudou || atualizar.isPending}
            onClick={() => void gravar({ notes: nota.trim() }, 'Anotação salva.')}
          >
            Salvar anotação
          </Button>
          <CheckPop show={notaSalva.ativo && !notaMudou} label="Anotação salva" />
          {notaMudou ? <span className="text-xs text-muted-foreground">Você tem alterações não salvas.</span> : null}
        </div>
      </div>

      <div className="mt-auto border-t pt-4">
        <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={() => setConfirmando(true)}>
          <Trash weight="duotone" />
          Tirar da esteira
        </Button>
      </div>

      <ConfirmDialog
        open={confirmando}
        onOpenChange={setConfirmando}
        title="Tirar da esteira?"
        description={`“${titulo}” sai do quadro e as anotações deste cartão se perdem. O produto e o criativo continuam no sistema.`}
        confirmLabel="Tirar da esteira"
        destructive
        pending={remover.isPending}
        onConfirm={tirar}
      />
    </>
  )
}
