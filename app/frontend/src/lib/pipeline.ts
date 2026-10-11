import type { PipelineBoard, PipelineCard, PipelinePriority, PipelineStageKey } from './types'

export const ETAPAS: { key: PipelineStageKey; label: string; ajuda: string }[] = [
  { key: 'minerado', label: 'Minerado', ajuda: 'Achados que merecem um olhar.' },
  { key: 'em_analise', label: 'Em análise', ajuda: 'Você está estudando o produto e os anúncios.' },
  { key: 'criativos_prontos', label: 'Criativos prontos', ajuda: 'Os seus criativos já foram feitos.' },
  { key: 'subido', label: 'Subido', ajuda: 'Já está rodando como anúncio seu.' },
  { key: 'validado', label: 'Validado', ajuda: 'Deu resultado.' },
  { key: 'descartado', label: 'Descartado', ajuda: 'Não vale a pena seguir.' },
]

export const PRIORIDADES: { value: PipelinePriority; label: string; curto: string; classe: string }[] = [
  { value: 'baixa', label: 'Prioridade baixa', curto: 'Baixa', classe: 'bg-zinc-500/15 text-zinc-600 dark:text-zinc-300' },
  { value: 'media', label: 'Prioridade média', curto: 'Média', classe: 'bg-amber-500/15 text-amber-700 dark:text-amber-400' },
  { value: 'alta', label: 'Prioridade alta', curto: 'Alta', classe: 'bg-red-500/15 text-red-600 dark:text-red-400' },
]

export function infoDaPrioridade(p: PipelinePriority | string | null | undefined) {
  return PRIORIDADES.find((x) => x.value === p) ?? PRIORIDADES[1]
}

export function nomeDaEtapa(key: string): string {
  return ETAPAS.find((e) => e.key === key)?.label ?? key
}

/** Título que aparece no cartão da esteira: produto primeiro, depois criativo. */
export function tituloDoCartao(c: PipelineCard): string {
  const produto = c.product?.name?.trim()
  if (produto) return produto
  const criativo = c.creative?.title?.trim()
  if (criativo) return criativo
  if (c.product) return `Produto ${c.product.id}`
  if (c.creative) return `Criativo ${c.creative.id}`
  return 'Item sem nome'
}

/** Move um cartão para outra etapa/posição (para a atualização otimista do arrastar e soltar). */
export function moverNoQuadro(
  quadro: PipelineBoard,
  cardId: number,
  etapa: PipelineStageKey,
  posicao: number,
): PipelineBoard {
  let achado: PipelineCard | undefined
  const semCartao = quadro.stages.map((s) => {
    const cartao = s.cards.find((c) => c.id === cardId)
    if (cartao) achado = cartao
    return { ...s, cards: s.cards.filter((c) => c.id !== cardId) }
  })
  if (!achado) return quadro
  const movido: PipelineCard = { ...achado, stage: etapa }
  return {
    ...quadro,
    stages: semCartao.map((s) => {
      if (s.key !== etapa) return { ...s, count: s.cards.length }
      const cards = [...s.cards]
      cards.splice(Math.max(0, Math.min(posicao, cards.length)), 0, movido)
      return { ...s, cards: cards.map((c, i) => ({ ...c, position: i })), count: cards.length }
    }),
  }
}
