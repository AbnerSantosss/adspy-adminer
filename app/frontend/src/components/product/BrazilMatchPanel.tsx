import { useState, type FormEvent } from 'react'
import { ArrowSquareOut, MagnifyingGlass, Trash } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input, Textarea } from '@/components/ui/input'
import { formatPrice, SEM_DADO } from '@/lib/format'
import type { BrazilMatch, BrazilMatchIn, BrazilTerm } from '@/lib/types'

const SHOPEE = 'https://shopee.com.br/search?keyword='
const MERCADO_LIVRE = 'https://lista.mercadolivre.com.br/'

function semAcento(texto: string): string {
  return texto.normalize('NFD').replace(/[̀-ͯ]/g, '')
}

/** Mesmos links que o servidor monta, para o termo que o usuário digitar. */
function linksDoTermo(termo: string): BrazilTerm {
  const t = termo.trim()
  return {
    term: t,
    shopee_url: SHOPEE + encodeURIComponent(t),
    mercado_livre_url: MERCADO_LIVRE + encodeURIComponent(semAcento(t).replace(/\s+/g, '-')),
  }
}

function LinksDeBusca({ termo }: { termo: BrazilTerm }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2">
      <span className="min-w-0 break-words text-sm">{termo.term}</span>
      <span className="flex shrink-0 gap-1.5">
        <Button asChild variant="outline" size="sm">
          <a href={termo.shopee_url} target="_blank" rel="noreferrer">
            Shopee
            <ArrowSquareOut weight="bold" className="size-3" />
          </a>
        </Button>
        <Button asChild variant="ghost" size="sm">
          <a href={termo.mercado_livre_url} target="_blank" rel="noreferrer">
            Mercado Livre
            <ArrowSquareOut weight="bold" className="size-3" />
          </a>
        </Button>
      </span>
    </li>
  )
}

function numeroOuNull(texto: string): number | null {
  const limpo = texto.replace(/[^\d,.-]/g, '').replace(/\.(?=\d{3}(\D|$))/g, '').replace(',', '.')
  if (!limpo) return null
  const n = Number(limpo)
  return Number.isFinite(n) ? n : null
}

function Comparacao({
  precoOrigem,
  moedaOrigem,
  precoBr,
}: {
  precoOrigem: number | null
  moedaOrigem: string | null
  precoBr: number | null | undefined
}) {
  const mesmaMoeda = (moedaOrigem ?? 'BRL').toUpperCase() === 'BRL'
  const temOsDois = precoOrigem !== null && precoBr !== null && precoBr !== undefined
  return (
    <dl className="mt-3 grid grid-cols-2 gap-3 rounded-md bg-muted/40 p-3 sm:grid-cols-3">
      <div>
        <dt className="text-xs text-muted-foreground">Preço no anúncio</dt>
        <dd className="font-semibold tabular-nums">{formatPrice(precoOrigem, moedaOrigem)}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">Preço no Brasil</dt>
        <dd className="font-semibold tabular-nums">
          {precoBr !== null && precoBr !== undefined ? formatPrice(precoBr, 'BRL') : SEM_DADO}
        </dd>
      </div>
      <div className="col-span-2 sm:col-span-1">
        <dt className="text-xs text-muted-foreground">Diferença</dt>
        <dd className="font-semibold tabular-nums">
          {!temOsDois ? (
            <span className="text-sm font-normal text-muted-foreground">{SEM_DADO}</span>
          ) : mesmaMoeda ? (
            <>
              {formatPrice(precoOrigem - precoBr, 'BRL')}
              {precoBr > 0 ? (
                <span className="ml-1 text-xs font-normal text-muted-foreground">
                  ({precoOrigem >= precoBr ? '+' : ''}
                  {Math.round(((precoOrigem - precoBr) / precoBr) * 100)}%)
                </span>
              ) : null}
            </>
          ) : (
            <span className="text-sm font-normal text-muted-foreground">
              moedas diferentes; converta por conta própria
            </span>
          )}
        </dd>
      </div>
    </dl>
  )
}

interface BrazilMatchPanelProps {
  termos: BrazilTerm[]
  salvo: BrazilMatch | null | undefined
  precoOrigem: number | null
  moedaOrigem: string | null
  salvando: boolean
  onSalvar: (body: BrazilMatchIn) => Promise<boolean>
  onLimpar: () => Promise<boolean>
}

/**
 * "Semelhante no Brasil": termos de busca prontos para a Shopee e o Mercado Livre, campo para
 * um termo próprio, e o produto escolhido à mão (link, título, preço em R$) com a comparação
 * de preço ao lado do preço do anúncio.
 */
export function BrazilMatchPanel({
  termos,
  salvo,
  precoOrigem,
  moedaOrigem,
  salvando,
  onSalvar,
  onLimpar,
}: BrazilMatchPanelProps) {
  const [termoProprio, setTermoProprio] = useState('')
  const [editando, setEditando] = useState(false)
  const [url, setUrl] = useState('')
  const [titulo, setTitulo] = useState('')
  const [preco, setPreco] = useState('')
  const [nota, setNota] = useState('')

  const mostrarFormulario = editando || !salvo

  function comecarEdicao() {
    setUrl(salvo?.url ?? '')
    setTitulo(salvo?.title ?? '')
    setPreco(salvo?.price_brl !== null && salvo?.price_brl !== undefined ? String(salvo.price_brl).replace('.', ',') : '')
    setNota(salvo?.note ?? '')
    setEditando(true)
  }

  async function enviar(e: FormEvent) {
    e.preventDefault()
    const ok = await onSalvar({
      url: url.trim(),
      title: titulo.trim() || null,
      price_brl: numeroOuNull(preco),
      note: nota.trim() || null,
    })
    if (ok) {
      setEditando(false)
      setUrl('')
      setTitulo('')
      setPreco('')
      setNota('')
    }
  }

  const proprio = termoProprio.trim() ? linksDoTermo(termoProprio) : null

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div>
        <p className="mb-1 text-sm font-medium">1. Procure um produto parecido</p>
        <p className="mb-2 text-xs text-muted-foreground">
          Termos montados a partir do nome do produto e da página de venda. Clique para abrir a busca em outra aba.
        </p>
        {termos.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Ainda não há nome de produto para montar os termos. Use o campo abaixo.
          </p>
        ) : (
          <ul className="divide-y rounded-md border px-3">
            {termos.map((t) => (
              <LinksDeBusca key={t.term} termo={t} />
            ))}
          </ul>
        )}
        <div className="mt-3">
          <label className="grid gap-1 text-xs font-medium text-muted-foreground">
            Buscar com outro termo
            <div className="relative">
              <MagnifyingGlass weight="duotone" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={termoProprio}
                onChange={(e) => setTermoProprio(e.target.value)}
                placeholder="ex.: corretor postural magnético"
                className="pl-9"
              />
            </div>
          </label>
          {proprio ? (
            <ul className="px-1">
              <LinksDeBusca termo={proprio} />
            </ul>
          ) : null}
        </div>
      </div>

      <div>
        <p className="mb-1 text-sm font-medium">2. Guarde o que você escolheu</p>
        {salvo && !mostrarFormulario ? (
          <div className="rounded-md border p-3">
            <a
              href={salvo.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex max-w-full items-center gap-1 font-medium hover:underline"
            >
              <span className="truncate">{salvo.title || salvo.url}</span>
              <ArrowSquareOut weight="bold" className="size-3 shrink-0" />
            </a>
            {salvo.title ? <p className="truncate text-xs text-muted-foreground">{salvo.url}</p> : null}
            {salvo.note ? <p className="mt-2 whitespace-pre-wrap text-sm">{salvo.note}</p> : null}
            <Comparacao precoOrigem={precoOrigem} moedaOrigem={moedaOrigem} precoBr={salvo.price_brl} />
            <p className="mt-2 text-xs text-muted-foreground">
              Salvo em {new Date(salvo.saved_at).toLocaleString('pt-BR')}
            </p>
            <div className="mt-3 flex gap-2">
              <Button variant="outline" size="sm" disabled={salvando} onClick={comecarEdicao}>
                Editar
              </Button>
              <Button variant="ghost" size="sm" loading={salvando} disabled={salvando} onClick={() => void onLimpar()}>
                <Trash weight="duotone" />
                Esquecer
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={enviar} className="grid gap-3 rounded-md border p-3">
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Link do produto na Shopee (ou Mercado Livre)
              <Input
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://shopee.com.br/..."
                required
                inputMode="url"
              />
            </label>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Nome do produto (opcional)
              <Input value={titulo} onChange={(e) => setTitulo(e.target.value)} placeholder="como aparece na loja" />
            </label>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Preço em reais (opcional)
              <Input value={preco} onChange={(e) => setPreco(e.target.value)} placeholder="ex.: 39,90" inputMode="decimal" />
            </label>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">
              Observação (opcional)
              <Textarea
                value={nota}
                onChange={(e) => setNota(e.target.value)}
                placeholder="fornecedor, prazo de entrega, variação escolhida…"
                className="min-h-[60px]"
              />
            </label>
            <div className="flex gap-2">
              <Button type="submit" size="sm" loading={salvando} disabled={salvando || !url.trim()}>
                {salvando ? 'Salvando…' : 'Salvar produto semelhante'}
              </Button>
              {salvo ? (
                <Button type="button" variant="ghost" size="sm" disabled={salvando} onClick={() => setEditando(false)}>
                  Cancelar
                </Button>
              ) : null}
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
