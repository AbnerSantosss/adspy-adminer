/** Rótulos em português para nomes técnicos que vêm da API. */

const FILAS: Record<string, string> = {
  collect: 'Coleta',
  media: 'Mídia',
  enrich: 'Leitura de páginas',
  analyze: 'Análise e IA',
  ops: 'Manutenção',
}

export function nomeDaFila(queue: string): string {
  return FILAS[queue] ?? queue
}

const TAREFAS: Record<string, string> = {
  collect_keyword: 'Coletar palavra-chave',
  collect_page: 'Coletar página',
  collect_competitor: 'Coletar concorrente',
  fetch_thumb: 'Baixar miniatura',
  archive_video: 'Arquivar vídeo',
  enrich_landing: 'Ler página de venda',
  capture_landing: 'Capturar página de venda',
  transcribe: 'Transcrever',
  storyboard: 'Montar storyboard',
  analyze: 'Analisar com IA',
  rescore: 'Recalcular notas',
  noop: 'Tarefa de teste',
}

export function nomeDaTarefa(kind: string): string {
  return TAREFAS[kind] ?? kind.replace(/_/g, ' ')
}

const CATEGORIAS_ASSINATURA: Record<string, string> = {
  checkout: 'Checkout',
  info_platform: 'Plataforma de infoproduto',
  store_platform: 'Plataforma de loja',
  vsl_player: 'Player de VSL',
  pixel: 'Pixel',
}

export function nomeDaCategoria(cat: string): string {
  return CATEGORIAS_ASSINATURA[cat] ?? cat
}

export const CATEGORIAS_CONHECIDAS = Object.keys(CATEGORIAS_ASSINATURA)

const ONDE_PROCURAR: Record<string, string> = {
  html: 'Código da página',
  url: 'Endereço (link)',
}

export function nomeDoOndeProcurar(v: string): string {
  return ONDE_PROCURAR[v] ?? v
}

export const ONDE_PROCURAR_CONHECIDOS = Object.keys(ONDE_PROCURAR)

export function formatGb(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(v)} GB`
}

export function formatBytes(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  if (v < 1024) return `${v} B`
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1).replace('.', ',')} KB`
  if (v < 1024 ** 3) return `${(v / 1024 ** 2).toFixed(1).replace('.', ',')} MB`
  return `${(v / 1024 ** 3).toFixed(2).replace('.', ',')} GB`
}
