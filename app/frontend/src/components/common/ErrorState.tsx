import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { Icon as PhosphorIcon } from '@phosphor-icons/react'
import { ArrowClockwise, ChartBar, GearSix, Robot, WifiSlash, Warning, WarningCircle } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api'
import { FadeIn } from '@/lib/motion'
import { cn } from '@/lib/utils'

/**
 * Tipo do erro:
 * - `api`: o servidor respondeu com erro (padrão).
 * - `rede`: o app não alcançou o servidor (ApiError com status 0).
 * - `ia`: a análise de IA não rodou (chave, saldo, teto do mês ou IA desligada).
 * - `parcial`: parte dos dados veio, parte não (prefira `ResultState` quando há conteúdo para mostrar).
 * - `insuficiente`: não há dados bastantes para calcular (não é falha, é falta de base).
 */
export type ErrorKind = 'api' | 'ia' | 'rede' | 'parcial' | 'insuficiente'

/** Motivo de um erro de IA. `outro` = mensagem genérica da IA. */
export type MotivoIa = 'chave' | 'saldo' | 'teto' | 'desligada' | 'outro'

interface ErrorStateProps {
  /** Mensagem vinda da API (`detail`) ou do erro. Mantida para os usos antigos. */
  message?: string
  onRetry?: () => void
  className?: string
  /** Tipo do erro. Sem ele, é deduzido de `error` (status 0 = `rede`); se não der, `api`. */
  kind?: ErrorKind
  /** O próprio erro (ex.: `query.error`). Serve para deduzir `kind` e a mensagem. */
  error?: unknown
  /** Título no lugar do padrão de cada tipo. */
  title?: string
  /** Texto técnico do erro (ex.: `detail` da API). No tipo `ia`, é dele que sai o motivo. */
  detail?: string
  /** Motivo do erro de IA, quando quem chama já sabe (ex.: `useAiStatus().situacao`). */
  iaReason?: MotivoIa
  /** Tipo `insuficiente`/`parcial`: o que falta (vira uma lista curta). */
  missing?: string[]
  /** Ações extras ao lado de "Tentar de novo". */
  action?: ReactNode
  /** Versão compacta, sem o ícone grande (para dentro de cartões e abas). */
  compact?: boolean
}

/** Deduz o motivo de um erro de IA pelo texto (heurística; a API devolve frases em pt-BR ou inglês). */
export function motivoDoErroIa(texto: string | undefined, status?: number): MotivoIa {
  const t = (texto ?? '').toLowerCase()
  if (status === 401 || status === 403 || /chave|api key|api_key|\bkey\b|unauthori[sz]ed|invalid.*token/.test(t)) return 'chave'
  if (status === 402 || /saldo|cr[eé]dito|credit|insufficient|quota|billing|payment/.test(t)) return 'saldo'
  if (/teto|limite mensal|or[cç]amento|budget|\bcap\b|cap_reached|monthly/.test(t)) return 'teto'
  if (/desligad|desativad|disabled|turned off|ai_enabled/.test(t)) return 'desligada'
  return 'outro'
}

const TEXTO_IA: Record<MotivoIa, { titulo: string; texto: string }> = {
  chave: {
    titulo: 'A chave da IA não foi aceita',
    texto: 'A chave cadastrada está errada ou foi revogada. Cole uma chave válida em Configurações e tente de novo.',
  },
  saldo: {
    titulo: 'A conta da IA está sem crédito',
    texto: 'O provedor recusou o pedido por falta de saldo. Coloque crédito na conta do provedor e tente de novo.',
  },
  teto: {
    titulo: 'O teto de gasto do mês foi atingido',
    texto: 'Para não passar do limite que você definiu, novas análises ficam paradas até o mês virar ou até você aumentar o teto.',
  },
  desligada: {
    titulo: 'A IA está desligada',
    texto: 'As análises com IA estão desativadas. Ligue a IA em Configurações para usar este recurso.',
  },
  outro: {
    titulo: 'A análise de IA não rodou',
    texto: 'O provedor de IA devolveu um erro. Tente de novo em instantes; se continuar, confira a chave e o saldo em Configurações.',
  },
}

const PADRAO: Record<Exclude<ErrorKind, 'ia'>, { titulo: string; texto: string; icone: PhosphorIcon }> = {
  api: { titulo: 'Algo deu errado', texto: 'Não foi possível carregar esta tela.', icone: Warning },
  rede: {
    titulo: 'Sem conexão com o servidor',
    texto: 'O app não conseguiu falar com o servidor local. Confira se ele está aberto (abrir.cmd) e tente de novo.',
    icone: WifiSlash,
  },
  parcial: {
    titulo: 'Parte dos dados não carregou',
    texto: 'O que apareceu está certo, mas está incompleto. Tente de novo para buscar o resto.',
    icone: WarningCircle,
  },
  insuficiente: {
    titulo: 'Ainda não há dados suficientes',
    texto: 'Não dá para calcular com segurança com o que foi coletado até agora. Volte depois de mais algumas coletas.',
    icone: ChartBar,
  },
}

/** Cores por tipo: vermelho para falha, amarelo para parcial/IA, neutro para falta de dados. */
const TOM: Record<ErrorKind, { caixa: string; icone: string }> = {
  api: { caixa: 'border-danger/30 bg-danger-bg', icone: 'bg-danger/10 text-danger' },
  rede: { caixa: 'border-danger/30 bg-danger-bg', icone: 'bg-danger/10 text-danger' },
  ia: { caixa: 'border-warning/30 bg-warning-bg', icone: 'bg-warning/10 text-warning' },
  parcial: { caixa: 'border-warning/30 bg-warning-bg', icone: 'bg-warning/10 text-warning' },
  insuficiente: { caixa: 'border-dashed bg-estimado-bg', icone: 'bg-estimado/10 text-estimado' },
}

/**
 * Estado de erro de uma tela ou bloco. Compatível com o uso antigo (`message`, `onRetry`, `className`).
 * No tipo `ia`, mostra a causa provável e o atalho "Abrir Configurações".
 * Entra uma vez, como o `EmptyState`: ícone primeiro, texto 60 ms depois.
 */
export function ErrorState({
  message,
  onRetry,
  className,
  kind,
  error,
  title,
  detail,
  iaReason,
  missing,
  action,
  compact,
}: ErrorStateProps) {
  const apiErr = error instanceof ApiError ? error : undefined
  // Com `ai_error` no corpo, a API já disse que é erro de IA e o motivo (`rede` vira `outro`).
  const motivoApi: MotivoIa | undefined = apiErr?.aiError ? (apiErr.aiError === 'rede' ? 'outro' : apiErr.aiError) : undefined
  const tipo: ErrorKind = kind ?? (apiErr?.status === 0 ? 'rede' : motivoApi ? 'ia' : 'api')
  const textoErro = detail ?? apiErr?.detail ?? (error instanceof Error ? error.message : undefined)

  let titulo: string
  let texto: string
  let Icone: PhosphorIcon
  let config = false
  if (tipo === 'ia') {
    const motivo = iaReason ?? motivoApi ?? motivoDoErroIa(textoErro ?? message, apiErr?.status)
    titulo = TEXTO_IA[motivo].titulo
    texto = message || TEXTO_IA[motivo].texto
    Icone = Robot
    config = true
  } else {
    titulo = PADRAO[tipo].titulo
    // No tipo `api`, a mensagem da API é o melhor texto; nos outros, o texto do tipo explica mais.
    texto = message || (tipo === 'api' ? textoErro : undefined) || PADRAO[tipo].texto
    Icone = PADRAO[tipo].icone
  }
  titulo = title ?? titulo
  // Detalhe técnico só aparece quando acrescenta algo ao texto principal.
  const tecnico = tipo === 'ia' && textoErro && textoErro !== texto ? textoErro : undefined

  return (
    <div
      role={tipo === 'insuficiente' ? 'status' : 'alert'}
      className={cn(
        'flex flex-col items-center justify-center gap-3 rounded-lg border text-center',
        compact ? 'px-4 py-6' : 'px-6 py-12',
        TOM[tipo].caixa,
        className,
      )}
    >
      {compact ? null : (
        <FadeIn duracao="estado" y={6} className={cn('flex size-12 items-center justify-center rounded-full', TOM[tipo].icone)}>
          <Icone weight="duotone" className="size-6" />
        </FadeIn>
      )}
      <FadeIn duracao="estado" y={6} delay={compact ? 0 : 0.06} className="flex flex-col items-center gap-3">
        <h2 className="text-base font-semibold">{titulo}</h2>
        <p className="max-w-md text-sm text-muted-foreground">{texto}</p>
        {missing && missing.length > 0 ? (
          <ul className="max-w-md space-y-1 text-left text-sm text-muted-foreground">
            {missing.map((item) => (
              <li key={item} className="flex gap-2">
                <span aria-hidden="true">·</span>
                {item}
              </li>
            ))}
          </ul>
        ) : null}
        {tecnico ? <p className="max-w-md break-words text-corpo text-muted-foreground/80">Detalhe: {tecnico}</p> : null}
        {onRetry || config || action ? (
          <div className="mt-1 flex flex-wrap items-center justify-center gap-2">
            {onRetry ? (
              <Button variant="outline" size="sm" onClick={onRetry}>
                <ArrowClockwise weight="duotone" />
                Tentar de novo
              </Button>
            ) : null}
            {config ? (
              <Button variant={onRetry ? 'ghost' : 'outline'} size="sm" asChild>
                <Link to="/config?secao=ia">
                  <GearSix weight="duotone" />
                  Abrir Configurações
                </Link>
              </Button>
            ) : null}
            {action}
          </div>
        ) : null}
      </FadeIn>
    </div>
  )
}
