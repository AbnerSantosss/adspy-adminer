import type { MyProduct, MyProductInput } from './types'

export const PRODUTO_VAZIO: MyProductInput = {
  name: '',
  audience: '',
  promise: '',
  price: '',
  proof: '',
  notes: '',
  appearance: '',
  image_url: '',
}

/** Converte um produto salvo (campos podem ser nulos) em texto editável. */
export function produtoParaFormulario(p: Partial<MyProduct> | null | undefined): MyProductInput {
  return {
    name: p?.name ?? '',
    audience: p?.audience ?? '',
    promise: p?.promise ?? '',
    price: p?.price ?? '',
    proof: p?.proof ?? '',
    notes: p?.notes ?? '',
    appearance: p?.appearance ?? '',
    image_url: p?.image_url ?? '',
  }
}

/** Remove espaços das pontas antes de enviar. */
export function limparProduto(p: MyProductInput): MyProductInput {
  return {
    name: (p.name ?? '').trim(),
    audience: (p.audience ?? '').trim(),
    promise: (p.promise ?? '').trim(),
    price: (p.price ?? '').trim(),
    proof: (p.proof ?? '').trim(),
    notes: (p.notes ?? '').trim(),
    appearance: (p.appearance ?? '').trim(),
    image_url: (p.image_url ?? '').trim(),
  }
}

/** Maior link de foto que a API aceita. */
const LINK_DA_FOTO_MAX = 2000

/**
 * Confere o link da foto do produto antes de enviar (a API só responde "dados inválidos").
 * Devolve a frase para mostrar no campo, ou `null` quando está vazio ou certo.
 */
export function erroDoLinkDaFoto(valor: string | null | undefined): string | null {
  const link = (valor ?? '').trim()
  if (!link) return null
  if (!/^https?:\/\/\S+$/i.test(link)) return 'O link precisa começar com http:// ou https:// e não ter espaços.'
  if (link.length > LINK_DA_FOTO_MAX) return 'Este link é longo demais. Use o link direto da imagem.'
  return null
}
