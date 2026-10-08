import { DEFAULT_FILTERS, filtersToApiParams, parseFilters, type CreativeFilters } from './filters'

/** Parâmetros guardados na receita (nomes da API) → filtros da tela. A página volta à 1. */
export function receitaParaFiltros(params: Record<string, unknown>, ordem?: CreativeFilters['sort']): CreativeFilters {
  const sp = new URLSearchParams()
  for (const [chave, valor] of Object.entries(params ?? {})) {
    if (valor === null || valor === undefined || valor === '' || valor === false) continue
    if (chave === 'page' || chave === 'page_size') continue
    if (Array.isArray(valor)) valor.forEach((v) => sp.append(chave, String(v)))
    else sp.set(chave, String(valor))
  }
  const filtros = parseFilters(sp)
  // Receita que não fala de ordem mantém a ordem que a pessoa já estava usando.
  if (!sp.has('sort') && ordem) filtros.sort = ordem
  return { ...filtros, page: 1 }
}

/** Filtros da tela → parâmetros que a receita guarda (sem página nem tamanho da página). */
export function filtrosParaReceita(f: CreativeFilters): Record<string, string | number | boolean | string[]> {
  const params = filtersToApiParams(f)
  delete params.page
  delete params.page_size
  if (f.sort === DEFAULT_FILTERS.sort) delete params.sort
  return params
}
