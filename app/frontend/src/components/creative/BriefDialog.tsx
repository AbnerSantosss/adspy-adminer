import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Sparkle } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Select } from '@/components/ui/select'
import { MyProductFields } from '@/components/myproducts/MyProductFields'
import { AvisoNaoModelar } from '@/components/sensitive/RoteiroConforme'
import { useMyProducts } from '@/hooks/useMyProducts'
import { Skeleton } from '@/components/common/Skeleton'
import { erroDoLinkDaFoto, limparProduto, PRODUTO_VAZIO } from '@/lib/myProducts'
import { cn } from '@/lib/utils'
import type { PedidoDeRoteiro } from '@/hooks/useCreativeAi'
import type { BriefMode, MyProductInput } from '@/lib/types'

interface BriefDialogProps {
  open: boolean
  onOpenChange: (aberto: boolean) => void
  /** Já existe anatomia deste criativo? Sem ela a API recusa o roteiro. */
  temAnatomia: boolean
  /** Motivo pelo qual a IA não pode ser usada agora (desligada ou teto atingido). */
  motivoIaBloqueada: string | null
  enfileirando: boolean
  /** Enfileira o roteiro. Devolve true se a API aceitou (o diálogo fecha). */
  onConfirm: (pedido: PedidoDeRoteiro) => Promise<boolean>
  /** Criativo "não modelar" (plano v5): no lugar do formulário, o aviso e o roteiro em conformidade. */
  naoModelar?: { creativeId: number; motivos: string[] } | null
}

const NOVO = 'novo'

/** Os dois jeitos de fazer o vídeo: o que muda é a última seção do roteiro. */
const MODOS: ReadonlyArray<{ valor: BriefMode; rotulo: string; explica: string }> = [
  {
    valor: 'gravar',
    rotulo: 'Vou gravar',
    explica: 'O roteiro termina com a lista de cenas para você filmar.',
  },
  {
    valor: 'ia',
    rotulo: 'Vou gerar com IA',
    explica:
      'O roteiro termina com um kit: para cada bloco, um prompt de imagem e um de vídeo para colar no gerador. Nenhum vídeo é gerado aqui.',
  },
]

/** O que falta no produto para o kit de vídeo com IA sair completo (não impede o pedido). */
function avisoDoKit(aparencia: string | null | undefined, foto: string | null | undefined): string | null {
  const semAparencia = !(aparencia ?? '').trim()
  const semFoto = !(foto ?? '').trim()
  if (semAparencia && semFoto)
    return 'Falta dizer como é o produto e informar o link da foto. Sem isso, o kit sai com “[preencher: como é o produto]” no lugar da aparência.'
  if (semAparencia)
    return 'Falta dizer como é o produto. Sem isso, o kit sai com “[preencher: como é o produto]” no lugar da aparência.'
  if (semFoto)
    return 'Falta o link da foto. Os prompts pedem a foto real como referência: tenha a foto em mãos na hora de gerar.'
  return null
}

/** "Modelar para o meu produto": escolhe um produto salvo ou preenche um novo e pede o roteiro à IA. */
export function BriefDialog({
  open,
  onOpenChange,
  temAnatomia,
  motivoIaBloqueada,
  enfileirando,
  onConfirm,
  naoModelar,
}: BriefDialogProps) {
  const { data: produtos, isPending: carregandoProdutos } = useMyProducts()
  const [escolha, setEscolha] = useState<string>(NOVO)
  const [form, setForm] = useState<MyProductInput>(PRODUTO_VAZIO)
  const [salvar, setSalvar] = useState(false)
  const [modo, setModo] = useState<BriefMode>('gravar')

  const lista = produtos ?? []
  // Sem produto salvo, só resta o formulário.
  const usandoSalvo = escolha !== NOVO && lista.some((p) => String(p.id) === escolha)
  const salvo = usandoSalvo ? lista.find((p) => String(p.id) === escolha) : undefined

  const limpo = limparProduto(form)
  const nomeFaltando = !usandoSalvo && limpo.name === ''
  const linkInvalido = !usandoSalvo && erroDoLinkDaFoto(limpo.image_url) !== null
  const bloqueio = motivoIaBloqueada ?? (!temAnatomia ? 'Analise o criativo antes de modelar. A análise fica na aba Anatomia.' : null)

  const modoAtual = MODOS.find((m) => m.valor === modo) ?? MODOS[0]
  const faltaNoKit =
    modo === 'ia' && !linkInvalido
      ? avisoDoKit(salvo ? salvo.appearance : limpo.appearance, salvo ? salvo.image_url : limpo.image_url)
      : null

  async function confirmar() {
    const pedido: PedidoDeRoteiro = usandoSalvo
      ? { my_product_id: Number(escolha), mode: modo }
      : { my_product: limpo, save: salvar, mode: modo }
    const ok = await onConfirm(pedido)
    if (ok) {
      onOpenChange(false)
      setForm(PRODUTO_VAZIO)
      setSalvar(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Modelar para o meu produto</DialogTitle>
          <DialogDescription>
            A IA reescreve a estrutura deste anúncio para o seu produto: mesmo gancho e mesma ordem de argumentos,
            com as suas palavras. O roteiro aparece na aba Roteiros.
          </DialogDescription>
        </DialogHeader>

        {naoModelar ? (
          <>
            <AvisoNaoModelar
              creativeId={naoModelar.creativeId}
              motivos={naoModelar.motivos}
              detalhe="Ele não pode ser copiado para o seu produto. Dá para pedir um roteiro novo, dentro das regras."
            />
            <DialogFooter>
              <Button variant="ghost" onClick={() => onOpenChange(false)}>
                Fechar
              </Button>
            </DialogFooter>
          </>
        ) : (
          <>
            {bloqueio ? (
              <p role="alert" className="rounded-md border border-aviso/40 bg-aviso/10 px-3 py-2 text-sm">
                {bloqueio}{' '}
                {motivoIaBloqueada ? (
                  <Link to="/config" className="font-medium underline" onClick={() => onOpenChange(false)}>
                    Abrir Configurações
                  </Link>
                ) : null}
              </p>
            ) : null}

            <div className="grid gap-4">
              <div className="grid gap-1.5">
                <span id="brief-modo-rotulo" className="text-sm font-medium">
                  Como o vídeo vai ser feito?
                </span>
                <div
                  role="group"
                  aria-labelledby="brief-modo-rotulo"
                  aria-describedby="brief-modo-explica"
                  className="inline-flex w-fit max-w-full rounded-md bg-muted p-0.5"
                >
                  {MODOS.map((m) => (
                    <button
                      key={m.valor}
                      type="button"
                      aria-pressed={modo === m.valor}
                      onClick={() => setModo(m.valor)}
                      className={cn(
                        'rounded px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                        modo === m.valor ? 'bg-background shadow' : 'text-muted-foreground hover:text-foreground',
                      )}
                    >
                      {m.rotulo}
                    </button>
                  ))}
                </div>
                <p id="brief-modo-explica" className="text-xs text-muted-foreground">
                  {modoAtual.explica}
                </p>
              </div>

              {carregandoProdutos ? (
                <div className="grid gap-1.5" role="status" aria-label="Carregando os seus produtos…">
                  <Skeleton className="h-4 w-28" />
                  <Skeleton className="h-10 w-full" />
                </div>
              ) : lista.length > 0 ? (
                <div className="grid gap-1.5">
                  <label htmlFor="brief-produto" className="text-sm font-medium">
                    Qual produto?
                  </label>
                  <Select id="brief-produto" value={escolha} onChange={(e) => setEscolha(e.target.value)}>
                    <option value={NOVO}>Outro produto (preencher abaixo)</option>
                    {lista.map((p) => (
                      <option key={p.id} value={String(p.id)}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Você ainda não cadastrou nenhum produto. Preencha abaixo; se quiser, ele fica salvo para os próximos
                  roteiros.
                </p>
              )}

              {salvo ? (
                <dl className="grid gap-1 rounded-md border bg-muted/40 p-3 text-sm">
                  {(
                    [
                      ['Público', salvo.audience],
                      ['Promessa', salvo.promise],
                      ['Preço', salvo.price],
                      ['Prova', salvo.proof],
                      ['Observações', salvo.notes],
                      ['Como é', salvo.appearance],
                    ] as const
                  ).map(([rotulo, valor]) =>
                    valor ? (
                      <div key={rotulo} className="flex gap-2">
                        <dt className="w-24 shrink-0 text-muted-foreground">{rotulo}</dt>
                        <dd className="min-w-0 break-words">{valor}</dd>
                      </div>
                    ) : null,
                  )}
                  {salvo.image_url ? (
                    <div className="flex gap-2">
                      <dt className="w-24 shrink-0 text-muted-foreground">Foto</dt>
                      <dd className="min-w-0">
                        <a
                          href={salvo.image_url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-medium underline underline-offset-2"
                        >
                          Abrir a foto
                        </a>
                      </dd>
                    </div>
                  ) : null}
                </dl>
              ) : (
                <>
                  <MyProductFields value={form} onChange={setForm} idPrefix="brief" />
                  <label className="flex cursor-pointer items-center gap-2 text-sm">
                    <Checkbox checked={salvar} onChange={(e) => setSalvar(e.target.checked)} />
                    Salvar este produto em “Meus produtos”
                  </label>
                </>
              )}

              {faltaNoKit ? (
                <p role="status" className="rounded-md border bg-muted/40 px-3 py-2 text-sm">
                  {faltaNoKit}{' '}
                  {salvo ? (
                    <Link to="/config" className="font-medium underline" onClick={() => onOpenChange(false)}>
                      Completar em Configurações
                    </Link>
                  ) : null}
                </p>
              ) : null}
            </div>

            <DialogFooter>
              <Button variant="ghost" onClick={() => onOpenChange(false)}>
                Cancelar
              </Button>
              <Button onClick={confirmar} disabled={enfileirando || nomeFaltando || linkInvalido || !!bloqueio}>
                <Sparkle weight="duotone" />
                {enfileirando ? 'Enviando…' : 'Gerar roteiro'}
              </Button>
            </DialogFooter>
            {nomeFaltando ? (
              <p className="-mt-2 text-right text-xs text-muted-foreground">Dê um nome ao produto para continuar.</p>
            ) : linkInvalido ? (
              <p className="-mt-2 text-right text-xs text-muted-foreground">Corrija o link da foto para continuar.</p>
            ) : null}
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
