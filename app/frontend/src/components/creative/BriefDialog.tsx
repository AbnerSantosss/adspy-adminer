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
import { limparProduto, PRODUTO_VAZIO } from '@/lib/myProducts'
import type { PedidoDeRoteiro } from '@/hooks/useCreativeAi'
import type { MyProductInput } from '@/lib/types'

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

  const lista = produtos ?? []
  // Sem produto salvo, só resta o formulário.
  const usandoSalvo = escolha !== NOVO && lista.some((p) => String(p.id) === escolha)
  const salvo = usandoSalvo ? lista.find((p) => String(p.id) === escolha) : undefined

  const limpo = limparProduto(form)
  const nomeFaltando = !usandoSalvo && limpo.name === ''
  const bloqueio = motivoIaBloqueada ?? (!temAnatomia ? 'Analise o criativo antes de modelar. A análise fica na aba Anatomia.' : null)

  async function confirmar() {
    const pedido: PedidoDeRoteiro = usandoSalvo
      ? { my_product_id: Number(escolha) }
      : { my_product: limpo, save: salvar }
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
                    ] as const
                  ).map(([rotulo, valor]) =>
                    valor ? (
                      <div key={rotulo} className="flex gap-2">
                        <dt className="w-24 shrink-0 text-muted-foreground">{rotulo}</dt>
                        <dd className="min-w-0 break-words">{valor}</dd>
                      </div>
                    ) : null,
                  )}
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
            </div>

            <DialogFooter>
              <Button variant="ghost" onClick={() => onOpenChange(false)}>
                Cancelar
              </Button>
              <Button onClick={confirmar} disabled={enfileirando || nomeFaltando || !!bloqueio}>
                <Sparkle weight="duotone" />
                {enfileirando ? 'Enviando…' : 'Gerar roteiro'}
              </Button>
            </DialogFooter>
            {nomeFaltando ? <p className="-mt-2 text-right text-xs text-muted-foreground">Dê um nome ao produto para continuar.</p> : null}
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
