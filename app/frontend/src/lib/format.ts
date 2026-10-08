export const SEM_DADO = 'sem dado ainda'

function toDate(value: string | Date | null | undefined): Date | null {
  if (!value) return null
  // Data sem hora ("2026-10-04") é um dia do calendário: lê como dia local, senão recua um dia no fuso do Brasil.
  const soData = typeof value === 'string' ? /^(\d{4})-(\d{2})-(\d{2})$/.exec(value) : null
  if (soData) return new Date(Number(soData[1]), Number(soData[2]) - 1, Number(soData[3]))
  const d = value instanceof Date ? value : new Date(value)
  return Number.isNaN(d.getTime()) ? null : d
}

const pad = (n: number) => String(n).padStart(2, '0')

/** 04/10/2026 */
export function formatDate(value: string | Date | null | undefined): string {
  const d = toDate(value)
  if (!d) return SEM_DADO
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`
}

/** 04/10 */
export function formatDayMonth(value: string | Date | null | undefined): string {
  const d = toDate(value)
  if (!d) return SEM_DADO
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}`
}

/** 08:12 */
export function formatTime(value: string | Date | null | undefined): string {
  const d = toDate(value)
  if (!d) return SEM_DADO
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** 04/10/2026 08:12 */
export function formatDateTime(value: string | Date | null | undefined): string {
  const d = toDate(value)
  if (!d) return SEM_DADO
  return `${formatDate(d)} ${formatTime(d)}`
}

/** "há 3 dias", "há 5 minutos", "agora há pouco" */
export function formatRelative(
  value: string | Date | null | undefined,
  now: Date = new Date(),
): string {
  const d = toDate(value)
  if (!d) return SEM_DADO
  const diffMs = now.getTime() - d.getTime()
  const future = diffMs < 0
  const s = Math.abs(diffMs) / 1000
  const plural = (n: number, um: string, varios: string) => (n === 1 ? um : varios)
  if (s < 45) return future ? 'daqui a pouco' : 'agora há pouco'
  let texto: string
  const min = Math.round(s / 60)
  if (min < 60) {
    texto = `${min} ${plural(min, 'minuto', 'minutos')}`
  } else {
    const h = Math.round(min / 60)
    if (h < 24) {
      texto = `${h} ${plural(h, 'hora', 'horas')}`
    } else {
      const dias = Math.round(h / 24)
      if (dias < 30) {
        texto = `${dias} ${plural(dias, 'dia', 'dias')}`
      } else if (dias < 365) {
        const m = Math.round(dias / 30)
        texto = `${m} ${plural(m, 'mês', 'meses')}`
      } else {
        const a = Math.round(dias / 365)
        texto = `${a} ${plural(a, 'ano', 'anos')}`
      }
    }
  }
  return future ? `daqui a ${texto}` : `há ${texto}`
}

/** Duração entre dois instantes: "42 s", "3 min 05 s", "1 h 12 min". */
export function formatDuration(
  start: string | Date | null | undefined,
  end: string | Date | null | undefined,
): string {
  const a = toDate(start)
  const b = toDate(end)
  if (!a || !b) return '—'
  const total = Math.max(0, Math.round((b.getTime() - a.getTime()) / 1000))
  if (total < 60) return `${total} s`
  const min = Math.floor(total / 60)
  if (min < 60) return `${min} min ${pad(total % 60)} s`
  return `${Math.floor(min / 60)} h ${pad(min % 60)} min`
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  return new Intl.NumberFormat('pt-BR').format(value)
}

export function formatPercent(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  const n = new Intl.NumberFormat('pt-BR', {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(value)
  return `${n}%`
}

/** Moeda conforme o campo `currency` (padrão BRL). */
export function formatMoney(
  value: number | null | undefined,
  currency: string | null | undefined,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  const code = (currency || 'BRL').toUpperCase()
  try {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: code }).format(value)
  } catch {
    return `${new Intl.NumberFormat('pt-BR').format(value)} ${code}`
  }
}

/** Preço para cartões: sem os centavos quando o valor é redondo ("R$ 97", "US$ 49,90"). */
export function formatPrice(
  value: number | null | undefined,
  currency: string | null | undefined,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  const code = (currency || 'BRL').toUpperCase()
  const inteiro = Number.isInteger(value)
  try {
    return new Intl.NumberFormat('pt-BR', {
      style: 'currency',
      currency: code,
      minimumFractionDigits: inteiro ? 0 : 2,
      maximumFractionDigits: 2,
    }).format(value)
  } catch {
    return `${new Intl.NumberFormat('pt-BR').format(value)} ${code}`
  }
}

/** Instante de vídeo: 0,5 s · 3 s · 1:05. */
export function formatSeconds(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  if (value < 60) {
    const n = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
    return `${n} s`
  }
  const total = Math.round(value)
  return `${Math.floor(total / 60)}:${pad(total % 60)}`
}

/** Relógio de vídeo: 00:05 · 01:05. */
export function formatClock(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '--:--'
  const total = Math.max(0, Math.floor(value))
  return `${pad(Math.floor(total / 60))}:${pad(total % 60)}`
}

/** Dólar com até 4 casas (custos de IA são centavos de centavo): US$ 0,0021. */
export function formatUsd(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  return new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: value > 0 && value < 0.01 ? 4 : 2,
  }).format(value)
}

const PAISES: Record<string, string> = {
  BR: 'Brasil',
  US: 'Estados Unidos',
  PT: 'Portugal',
  MX: 'México',
  AR: 'Argentina',
  CL: 'Chile',
  CO: 'Colômbia',
  PE: 'Peru',
  ES: 'Espanha',
  GB: 'Reino Unido',
  CA: 'Canadá',
  AU: 'Austrália',
  DE: 'Alemanha',
  FR: 'França',
  IT: 'Itália',
  ALL: 'Todos os países',
  GLOBAL: 'Todos os países',
}

export function countryName(code: string): string {
  return PAISES[code.toUpperCase()] ?? code.toUpperCase()
}

/** Emoji de bandeira a partir do código de país de duas letras. */
export function countryFlag(code: string): string {
  const c = code.toUpperCase()
  if (!/^[A-Z]{2}$/.test(c)) return '🌐'
  return String.fromCodePoint(...[...c].map((ch) => 127397 + ch.charCodeAt(0)))
}

const FORMATOS: Record<string, string> = {
  video: 'Vídeo',
  image: 'Imagem',
  carousel: 'Carrossel',
  dco: 'Dinâmico',
  dpa: 'Catálogo dinâmico',
  multi_images: 'Várias imagens',
  multi_videos: 'Vários vídeos',
  multi_medias: 'Várias mídias',
  page_like: 'Curtir página',
  event: 'Evento',
  text: 'Só texto',
  unknown: 'Desconhecido',
}

/** Nome do formato em português. `rotulos` vem de /meta/options e ganha da lista fixa. */
export function formatName(format: string, rotulos?: Record<string, string>): string {
  const chave = format.toLowerCase()
  return rotulos?.[chave] ?? FORMATOS[chave] ?? format
}

const IDIOMAS: Record<string, string> = {
  pt: 'Português',
  es: 'Espanhol',
  en: 'Inglês',
  it: 'Italiano',
  de: 'Alemão',
  fr: 'Francês',
}

export function languageName(code: string): string {
  return IDIOMAS[code.toLowerCase()] ?? code
}

/** Número curto para cartões: 950 · 12,3 mil · 1,2 mi. */
export function formatCompact(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return SEM_DADO
  return new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 }).format(value)
}

/** Tempo no ar a partir de segundos: "3 dias", "5 horas". */
export function formatActiveTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return SEM_DADO
  const horas = Math.round(seconds / 3600)
  if (horas < 48) return `${horas} ${horas === 1 ? 'hora' : 'horas'}`
  const dias = Math.round(horas / 24)
  return `${dias} dias`
}

const SITUACOES: Record<string, string> = {
  ok: 'Concluída',
  partial: 'Parcial',
  blocked: 'Bloqueada',
  error: 'Com erro',
  running: 'Em andamento',
  queued: 'Na fila',
}

/** Situação de uma execução em português. */
export function runStatusLabel(status: string | null | undefined): string {
  if (!status) return '—'
  return SITUACOES[status] ?? status
}

const KIND_LABEL: Record<string, string> = {
  keyword: 'Palavra-chave',
  page: 'Página',
  competitor: 'Concorrente',
}

export function runKindLabel(kind: string | null | undefined): string {
  if (!kind) return '—'
  return KIND_LABEL[kind] ?? kind
}
