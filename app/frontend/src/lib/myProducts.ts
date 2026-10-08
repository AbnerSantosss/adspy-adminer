import type { MyProduct, MyProductInput } from './types'

export const PRODUTO_VAZIO: MyProductInput = {
  name: '',
  audience: '',
  promise: '',
  price: '',
  proof: '',
  notes: '',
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
  }
}
