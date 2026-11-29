import { useState, type FormEvent } from 'react'
import { ArrowSquareOut, MagnifyingGlass, Trash } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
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

/** "1,2 mil", "10mil+", "1.234" → número de vendidos. */
function vendidosOuNull(texto: string): number | null {
  const t = texto.toLowerCase().trim()
  if (!t) return null
  if (t.includes('mil')) {
    const n = numeroOuNull(t.split('mil')[0])
    return n === null ? null : Math.round(n * 1000)
  }
  const digitos = t.replace(/\D/g, '')
  return digitos ? Number(digitos) : null
}

const paraCampo = (v: number | null | undefined) => (v !== null && v !== undefined ? String(v).replace('.', ',') : '')
const inteiro = new Intl.NumberFormat('pt-BR')

interface Ficha {
  url: string
  titulo: string
  preco: string
  custo: string
  vendidos: string
  avaliacao: string
  foto: string
  nota: string
  criarMeuProduto: boolean
}

const FICHA_VAZIA: Ficha = {
  url: '',
  titulo: '',
  preco: '',
  custo: '',
  vendidos: '',
  avaliacao: '',
  foto: '',
  nota: '',
  criarMeuProduto: false,
}

const ROTULO = 'grid gap-1 text-xs font-medium text-muted-foreground'

function Foto({ url }: { url: string }) {
  const [quebrada, setQuebrada] = useState(false)
  if (quebrada) return null
  return (
    <img
      src={url}
      alt="Foto do produto no fornecedor"
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setQuebrada(true)}
      className="size-16 shrink-0 rounded-md border object-cover"
    />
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
 * Ficha do fornecedor no Brasil (plano v6, E3): termos de busca prontos para abrir a loja em outra
 * aba e, ao lado, a ficha preenchida à mão (link, preço, custo, vendidos, nota, foto). Um salvar
 * só grava o fornecedor, leva o custo para a precificação e, se marcado, cria o "Meu produto".
 * Os números são os que o usuário viu; o app não confere na loja.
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
  const [f, setF] = useState<Ficha>(FICHA_VAZIA)
  const [erro, setErro] = useState<string | null>(null)
  const muda = (campo: keyof Ficha) => (e: { target: { value: string } }) =>
    setF((antes) => ({ ...antes, [campo]: e.target.value }))

  const mostrarFormulario = editando || !salvo
  const jaTemMeuProduto = !!salvo?.my_product_id

  function comecarEdicao() {
    setF({
      url: salvo?.url ?? '',
      titulo: salvo?.title ?? '',
      preco: paraCampo(salvo?.price_brl),
      custo: paraCampo(salvo?.supplier_cost_brl),
      vendidos: salvo?.sold_count !== null && salvo?.sold_count !== undefined ? String(salvo.sold_count) : '',
      avaliacao: paraCampo(salvo?.rating),
      foto: salvo?.image_url ?? '',
      nota: salvo?.note ?? '',
      criarMeuProduto: jaTemMeuProduto,
    })
    setErro(null)
    setEditando(true)
  }

  async function enviar(e: FormEvent) {
    e.preventDefault()
    const preco = numeroOuNull(f.preco)
    const avaliacao = numeroOuNull(f.avaliacao)
    if (avaliacao !== null && (avaliacao < 0 || avaliacao > 5)) {
      setErro('A nota da loja vai de 0 a 5 (ex.: 4,8).')
      return
    }
    setErro(null)
    const ok = await onSalvar({
      url: f.url.trim(),
      title: f.titulo.trim() || null,
      price_brl: preco,
      // custo vazio: vale o preço que você viu na loja
      supplier_cost_brl: numeroOuNull(f.custo) ?? preco,
      sold_count: vendidosOuNull(f.vendidos),
      rating: avaliacao,
      image_url: f.foto.trim() || null,
      note: f.nota.trim() || null,
      create_my_product: f.criarMeuProduto,
    })
    if (ok) {
      setEditando(false)
      setF(FICHA_VAZIA)
    }
  }

  const proprio = termoProprio.trim() ? linksDoTermo(termoProprio) : null
  const temVendidos = !!salvo?.sold_count

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div>
        <p className="mb-1 text-sm font-medium">1. Procure o produto</p>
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
          <label className={ROTULO}>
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
        <p className="mb-1 text-sm font-medium">2. Preencha a ficha do fornecedor</p>
        {salvo && !mostrarFormulario ? (
          <div className="rounded-md border p-3">
            <div className="flex gap-3">
              {salvo.image_url ? <Foto url={salvo.image_url} /> : null}
              <div className="min-w-0 flex-1">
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
                <p className="mt-1 text-xs text-muted-foreground">
                  {temVendidos ? 'Venda comprovada pelos vendidos da loja. ' : ''}
                  Números informados por você; o app não confere na loja.
                </p>
              </div>
            </div>
            <dl className="mt-3 grid grid-cols-3 gap-3 rounded-md bg-muted/40 p-3">
              <div>
                <dt className="text-xs text-muted-foreground">Custo por unidade</dt>
                <dd className="font-semibold tabular-nums">
                  {salvo.supplier_cost_brl !== null && salvo.supplier_cost_brl !== undefined
                    ? formatPrice(salvo.supplier_cost_brl, 'BRL')
                    : SEM_DADO}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Vendidos</dt>
                <dd className="font-semibold tabular-nums">
                  {salvo.sold_count !== null && salvo.sold_count !== undefined
                    ? inteiro.format(salvo.sold_count)
                    : SEM_DADO}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">Nota da loja</dt>
                <dd className="font-semibold tabular-nums">
                  {salvo.rating !== null && salvo.rating !== undefined
                    ? `${String(salvo.rating).replace('.', ',')} de 5`
                    : SEM_DADO}
                </dd>
              </div>
            </dl>
            {salvo.note ? <p className="mt-2 whitespace-pre-wrap text-sm">{salvo.note}</p> : null}
            <Comparacao precoOrigem={precoOrigem} moedaOrigem={moedaOrigem} precoBr={salvo.price_brl} />
            <p className="mt-2 text-xs text-muted-foreground">
              Salvo em {new Date(salvo.saved_at).toLocaleString('pt-BR')}
              {jaTemMeuProduto ? '. Está em “Meus produtos” (Configurações), pronto para o kit de anúncio.' : ''}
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
            <label className={ROTULO}>
              Link do produto na Shopee
              <Input
                value={f.url}
                onChange={muda('url')}
                placeholder="https://shopee.com.br/..."
                required
                inputMode="url"
              />
            </label>
            <label className={ROTULO}>
              Nome do produto (opcional)
              <Input value={f.titulo} onChange={muda('titulo')} placeholder="como aparece na loja" />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className={ROTULO}>
                Preço na loja, em reais
                <Input value={f.preco} onChange={muda('preco')} placeholder="ex.: 39,90" inputMode="decimal" />
              </label>
              <label className={ROTULO}>
                Seu custo por unidade
                <Input value={f.custo} onChange={muda('custo')} placeholder="vazio: usa o preço na loja" inputMode="decimal" />
              </label>
              <label className={ROTULO}>
                Vendidos
                <Input value={f.vendidos} onChange={muda('vendidos')} placeholder="ex.: 1200 ou 1,2 mil" />
              </label>
              <label className={ROTULO}>
                Nota da loja (0 a 5)
                <Input value={f.avaliacao} onChange={muda('avaliacao')} placeholder="ex.: 4,8" inputMode="decimal" />
              </label>
            </div>
            <label className={ROTULO}>
              Link da foto do produto (opcional)
              <Input value={f.foto} onChange={muda('foto')} placeholder="https://..." inputMode="url" />
              <span className="font-normal">Na loja, clique com o botão direito na foto e copie o endereço da imagem.</span>
            </label>
            <label className={ROTULO}>
              Observação (opcional)
              <Textarea
                value={f.nota}
                onChange={muda('nota')}
                placeholder="prazo de entrega, variação escolhida…"
                className="min-h-[60px]"
              />
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <Checkbox
                checked={f.criarMeuProduto}
                onChange={(e) => setF((antes) => ({ ...antes, criarMeuProduto: e.target.checked }))}
              />
              {jaTemMeuProduto ? 'Atualizar também em “Meus produtos”' : 'Criar em “Meus produtos” (para o kit de anúncio)'}
            </label>
            <p className="text-xs text-muted-foreground">
              Os números são os que você viu na loja. O app não confere na Shopee nem atualiza sozinho.
            </p>
            {erro ? (
              <p role="alert" className="text-sm text-destructive">
                {erro}
              </p>
            ) : null}
            <div className="flex gap-2">
              <Button type="submit" size="sm" loading={salvando} disabled={salvando || !f.url.trim()}>
                {salvando ? 'Salvando…' : 'Salvar ficha do fornecedor'}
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
