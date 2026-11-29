import { useEffect, useRef, useState } from 'react'
import { CardsThree, DotsThree, Flask, FolderPlus, Heart, ShieldSlash, Trophy } from '@phosphor-icons/react'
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
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { cn } from '@/lib/utils'

interface FavoriteButtonProps {
  id: number
  favorite: boolean
  className?: string
  /** Versão com texto, usada no dossiê. */
  withLabel?: boolean
}

interface PedidoDeFavorito {
  n: number
  valor: boolean
}

/**
 * Quem de fato salva o favorito. Só é montado depois do primeiro clique, para a grade não criar
 * uma mutation por cartão; depois fica montado (o "pendente" e os avisos dependem dele).
 */
function SalvarFavorito({ id, pedido, onFim }: { id: number; pedido: PedidoDeFavorito; onFim: () => void }) {
  const { favoritar } = useCreativeActions(id)
  const feito = useRef(0)
  useEffect(() => {
    if (feito.current === pedido.n) return
    feito.current = pedido.n
    void favoritar(pedido.valor).finally(onFim)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pedido])
  return null
}

export function FavoriteButton({ id, favorite, className, withLabel }: FavoriteButtonProps) {
  const [pedido, setPedido] = useState<PedidoDeFavorito | null>(null)
  const [pendente, setPendente] = useState(false)
  const rotulo = favorite ? 'Tirar dos favoritos' : 'Favoritar'
  return (
    <>
    <Button
      variant={withLabel ? 'outline' : 'ghost'}
      size={withLabel ? 'sm' : 'icon'}
      aria-label={rotulo}
      aria-pressed={favorite}
      title={rotulo}
      disabled={pendente}
      className={cn(!withLabel && 'size-8', className)}
      onClick={() => {
        setPendente(true)
        setPedido((p) => ({ n: (p?.n ?? 0) + 1, valor: !favorite }))
      }}
    >
      <Heart weight={favorite ? 'fill' : 'duotone'} className={cn(favorite && 'text-favorito')} />
      {withLabel ? (favorite ? 'Favorito' : 'Favoritar') : null}
    </Button>
    {pedido ? <SalvarFavorito id={id} pedido={pedido} onFim={() => setPendente(false)} /> : null}
    </>
  )
}

interface CreativeMenuProps {
  id: number
  notChampion: boolean
  /** Página que anuncia. Com ela, o menu ganha "Mais deste anunciante". */
  page?: { id: number; name: string } | null
  className?: string
}

/**
 * Menu "⋯" do cartão. Até o primeiro uso é só o botão; o menu de verdade (com as mutations e o
 * seletor de coleção) é montado no primeiro clique ou tecla e continua montado dali em diante.
 */
export function CreativeMenu({ id, notChampion, page, className }: CreativeMenuProps) {
  const [montado, setMontado] = useState<'mouse' | 'teclado' | null>(null)
  if (montado) {
    return (
      <MenuMontado
        id={id}
        notChampion={notChampion}
        page={page}
        className={className}
        abertoPorTeclado={montado === 'teclado'}
      />
    )
  }
  return (
    <Button
      variant="ghost"
      size="icon"
      className={cn('size-8', className)}
      aria-label="Mais ações"
      aria-haspopup="menu"
      aria-expanded={false}
      data-state="closed"
      // `detail` 0 = clique vindo do teclado (Enter ou espaço).
      onClick={(e) => setMontado(e.detail === 0 ? 'teclado' : 'mouse')}
      onKeyDown={(e) => {
        if (e.key === 'ArrowDown') {
          e.preventDefault()
          setMontado('teclado')
        }
      }}
    >
      <DotsThree weight="duotone" />
    </Button>
  )
}

function MenuMontado({
  id,
  notChampion,
  page,
  className,
  abertoPorTeclado,
}: CreativeMenuProps & { abertoPorTeclado: boolean }) {
  const abrirAnunciante = useAdvertiserSheet()
  const { naoEhCampeao } = useCreativeActions(id)
  const { enviar } = useSendToPipeline()
  const [aberto, setAberto] = useState(true)
  const [colecaoAberta, setColecaoAberta] = useState(false)
  const conteudo = useRef<HTMLDivElement>(null)
  // Só a primeira abertura (a que montou o menu) precisa pôr o foco no primeiro item à mão;
  // nas seguintes o próprio menu já sabe que foi aberto pelo teclado.
  useEffect(() => {
    if (!abertoPorTeclado) return
    const quadro = requestAnimationFrame(() => {
      conteudo.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus({ preventScroll: true })
    })
    return () => cancelAnimationFrame(quadro)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return (
    <>
    <DropdownMenu open={aberto} onOpenChange={setAberto}>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className={cn('size-8', className)} aria-label="Mais ações">
          <DotsThree weight="duotone" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent ref={conteudo} align="end">
        {page ? (
          <DropdownMenuItem onSelect={() => abrirAnunciante({ id: page.id, name: page.name })}>
            <CardsThree weight="duotone" className="size-4" />
            Mais deste anunciante
          </DropdownMenuItem>
        ) : null}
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
      loading={pendente}
      onClick={() => void enviar({ creativeId, productId })}
    >
      <Flask weight="duotone" />
      {label ?? 'Mandar para a esteira'}
    </Button>
  )
}
