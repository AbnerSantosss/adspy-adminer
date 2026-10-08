import type { Tracking } from './types'

export const TRACKING_LABEL: Record<Tracking, string> = {
  none: 'Não acompanhar',
  watch: 'Acompanhar de perto',
  auto: 'Automática',
}

export const TRACKING_HELP: Record<Tracking, string> = {
  none: 'A página só aparece quando uma palavra-chave a encontra.',
  watch: 'Coleta completa todos os dias, com prioridade máxima. É o modo dos concorrentes.',
  auto: 'O sistema decide quando coletar. Se a lista automática encher, as páginas mais fracas saem.',
}

export const TRACKING_OPTIONS: { value: Tracking; label: string }[] = [
  { value: 'none', label: TRACKING_LABEL.none },
  { value: 'watch', label: TRACKING_LABEL.watch },
  { value: 'auto', label: TRACKING_LABEL.auto },
]

export function trackingLabel(value: string | null | undefined): string {
  if (!value) return '—'
  return TRACKING_LABEL[value as Tracking] ?? value
}

/** Opções de intervalo de coleta, em horas. */
export const INTERVAL_OPTIONS: { value: number; label: string }[] = [
  { value: 6, label: 'A cada 6 horas' },
  { value: 12, label: 'A cada 12 horas' },
  { value: 24, label: 'Uma vez por dia' },
  { value: 48, label: 'A cada 2 dias' },
  { value: 168, label: 'Uma vez por semana' },
]
