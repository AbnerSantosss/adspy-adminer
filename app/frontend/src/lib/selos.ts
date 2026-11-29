import type { Badge, ScoreBreakdownData } from './types'

export interface SeloInfo {
  value: Badge
  emoji: string
  label: string
  /** Classes Tailwind (cores do plano-frontend §5.1, via variáveis `--selo-*` do tema). */
  className: string
  /** Regra padrão que dá o selo (criativos-campeoes-e-modelagem §4). */
  regra: string
}

export const SELOS: Record<Badge, SeloInfo> = {
  campeao: {
    value: 'campeao',
    emoji: '🏆',
    label: 'Campeão',
    className: 'border-selo-campeao/50 bg-selo-campeao/15 text-selo-campeao',
    regra:
      'Ativo há 14 dias ou mais com 5 ou mais variações; ou 30 dias com 3 variações; ou copiado por 3 páginas e 7 dias ativo.',
  },
  ascensao: {
    value: 'ascensao',
    emoji: '🚀',
    label: 'Em ascensão',
    className: 'border-selo-ascensao bg-selo-ascensao text-[hsl(var(--selo-ascensao-foreground))]',
    regra: 'Ativo há até 10 dias e com 4 ou mais variações (ou crescimento de 50% ou mais).',
  },
  validado: {
    value: 'validado',
    emoji: '✅',
    label: 'Validado',
    className: 'border-selo-validado/50 bg-selo-validado/15 text-selo-validado',
    regra: 'Ativo há 7 dias ou mais e com 2 ou mais variações.',
  },
  teste: {
    value: 'teste',
    emoji: '🧪',
    label: 'Em teste',
    className: 'border-selo-teste/50 bg-selo-teste/15 text-muted-foreground',
    regra: 'Ativo, mas ainda sem prova: não se encaixa em nenhum selo acima.',
  },
  ex_campeao: {
    value: 'ex_campeao',
    emoji: '🏛️',
    label: 'Ex-campeão',
    className: 'border-selo-excampeao/40 bg-selo-excampeao/10 text-selo-excampeao',
    regra: 'Pausado, mas já foi Campeão. Fica no acervo para estudo.',
  },
}

export const SELO_ORDEM: Badge[] = ['campeao', 'ascensao', 'validado', 'teste', 'ex_campeao']

export function isBadge(value: string): value is Badge {
  return value in SELOS
}

export const CONFIANCA: Record<string, string> = {
  alta: 'alta',
  media: 'média',
  baixa: 'baixa',
}

/** Abas rápidas da grade de criativos. Cada uma é um atalho para filtros que moram na URL. */
export type AbaRapida =
  | 'campeoes'
  | 'escalando'
  | 'em_alta'
  | 'ascensao'
  | 'validados'
  | 'agressivas'
  | 'vsl_agressiva'
  | 'todos'
  | 'acervo'

export const ABAS_RAPIDAS: { value: AbaRapida; label: string; ajuda: string }[] = [
  { value: 'campeoes', label: 'Campeões', ajuda: SELOS.campeao.regra },
  {
    value: 'escalando',
    label: 'Escalando agora',
    ajuda:
      'Já passaram do teste e continuam crescendo: no ar há 7 dias ou mais, com 3 ou mais variações, e ganharam variações nos últimos 7 dias ou nas últimas 72 horas. É o sinal mais forte de que o anunciante está pondo mais verba.',
  },
  {
    value: 'em_alta',
    label: 'Em alta',
    ajuda:
      'Novos que cresceram de verdade: ganharam variações nos últimos 7 dias ou nas últimas 72 horas, têm 3 ou mais variações e estão no ar há até 14 dias.',
  },
  { value: 'ascensao', label: 'Em ascensão', ajuda: SELOS.ascensao.regra },
  { value: 'validados', label: 'Validados', ajuda: SELOS.validado.regra },
  {
    value: 'agressivas',
    label: 'Ofertas agressivas',
    ajuda: 'Vídeos de loja (dropshipping) com 5 ou mais variações, no ar entre 3 e 45 dias.',
  },
  {
    value: 'vsl_agressiva',
    label: 'VSL agressiva',
    ajuda: 'Infoprodutos (página com vídeo de vendas ou plataforma de curso) com 3 ou mais variações.',
  },
  { value: 'todos', label: 'Todos', ajuda: 'Todos os criativos ativos, de qualquer selo.' },
  { value: 'acervo', label: 'Acervo', ajuda: 'Criativos pausados, inclusive os ex-campeões. Servem para estudo.' },
]

export function temDecomposicao(b: ScoreBreakdownData | null | undefined): b is ScoreBreakdownData {
  return !!b && Array.isArray(b.signals) && b.signals.length > 0
}
