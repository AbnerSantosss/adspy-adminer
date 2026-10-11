import { useState } from 'react'
import { DotsThree, Flask, FolderPlus, Heart, ShieldSlash, Trophy } from '@phosphor-icons/react'
import { CollectionPicker } from '@/components/creative/CollectionPicker'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useCreativeActions } from '@/hooks/useCreativeActions'
import { useSendToPipeline } from '@/hooks/usePipeline'
import { cn } from '@/lib/utils'

interface FavoriteButtonProps {
  id: number
  favorite: boolean
  className?: string
  /** Versão com texto, usada no dossiê. */
  withLabel?: boolean
}

export function FavoriteButton({ id, favorite, className, withLabel }: FavoriteButtonProps) {
  const { favoritar, pendente } = useCreativeActions(id)
  const rotulo = favorite ? 'Tirar dos favoritos' : 'Favoritar'
  return (
    <Button
      variant={withLabel ? 'outline' : 'ghost'}
      size={withLabel ? 'sm' : 'icon'}
      aria-label={rotulo}
      aria-pressed={favorite}
      title={rotulo}
      disabled={pendente}
      className={cn(!withLabel && 'size-8', className)}
      onClick={() => favoritar(!favorite)}
    >
      <Heart weight={favorite ? 'fill' : 'duotone'} className={cn(favorite && 'text-red-500')} />
      {withLabel ? (favorite ? 'Favorito' : 'Favoritar') : null}
    </Button>
  )
}

interface CreativeMenuProps {
  id: number
  notChampion: boolean
  className?: string
}

/** Menu "⋯" do cartão. */
export function CreativeMenu({ id, notChampion, className }: CreativeMenuProps) {
  const { naoEhCampeao } = useCreativeActions(id)
  const { enviar } = useSendToPipeline()
  const [colecaoAberta, setColecaoAberta] = useState(false)
  return (
    <>
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className={cn('size-8', className)} aria-label="Mais ações">
          <DotsThree weight="duotone" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onSelect={() => setColecaoAberta(true)}>
          <FolderPlus weight="duotone" className="size-4" />
          Adicionar à coleção
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => void enviar({ creativeId: id })}>
          <Flask weight="duotone" className="size-4" />
          Mandar para a esteira
        </DropdownMenuItem>
        {notChampion ? (
          <DropdownMenuItem onSelect={() => naoEhCampeao(false)}>
            <Trophy weight="duotone" className="size-4" />
            Voltar a considerar campeão
          </DropdownMenuItem>
        ) : (
          <DropdownMenuItem onSelect={() => naoEhCampeao(true)}>
            <ShieldSlash weight="duotone" className="size-4" />
            Não é campeão
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
    {colecaoAberta ? (
      <CollectionPicker open onOpenChange={setColecaoAberta} mode="add" creativeIds={[id]} />
    ) : null}
    </>
  )
}

interface SendToPipelineButtonProps {
  creativeId?: number
  productId?: number
  className?: string
  label?: string
}

/** Botão "Mandar para a esteira" (dossiê do criativo e cabeçalho do produto). */
export function SendToPipelineButton({ creativeId, productId, className, label }: SendToPipelineButtonProps) {
  const { enviar, pendente } = useSendToPipeline()
  return (
    <Button
      variant="outline"
      size="sm"
      className={className}
      disabled={pendente}
      onClick={() => void enviar({ creativeId, productId })}
    >
      <Flask weight="duotone" />
      {label ?? 'Mandar para a esteira'}
    </Button>
  )
}
