/**
 * Movimento do app (plano v4, T3; regras em wiki/plano/auditoria-v4/auditoria-ux.md §4-5).
 *
 * - Lib `motion` carregada com `LazyMotion` + `domAnimation` (só o necessário para animar entrada,
 *   saída, variantes e molas). Por isso, nos componentes, use sempre `m.div`, `m.li`... importados
 *   daqui, nunca `motion.div` (o modo `strict` acusa o erro).
 * - Só transform e opacidade (a exceção é a altura do `Collapse`, que não tem como abrir sem ela).
 * - Curva de saída `cubic-bezier(0.16, 1, 0.3, 1)`, sem bounce: as molas são amortecidas (não passam
 *   do alvo).
 * - Movimento reduzido reduz, não zera: `MotionConfig reducedMotion="user"` tira os deslocamentos e
 *   mantém a opacidade; aqui as durações também encurtam.
 * - Primitivas do lote 1 de wiki/plano/v4-entregas/movimento-hyperframes.md (§4): RouteTransition,
 *   Reveal, SwapText, SkeletonSwap, CheckPop, Shimmer, LivePing, useTabIndicator e PresenceItem.
 *   O pacote `domAnimation` não traz `layout`/`layoutId`: o indicador de aba é medido à mão.
 */
import {
  Children,
  isValidElement,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
  type RefObject,
} from 'react'
import {
  AnimatePresence,
  domAnimation,
  LazyMotion,
  m,
  MotionConfig,
  useInView,
  useMotionValue,
  useReducedMotion,
  useSpring,
  useTransform,
  type MotionValue,
  type SpringOptions,
} from 'motion/react'
import { Check } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'

export { AnimatePresence, m, useReducedMotion }

/**
 * Mesmos valores dos tokens `--dur-*` do index.css, em segundos. `recolhe` (~75% do layout) fecha
 * painel e sheet; `numero` é a referência da contagem de número herói (a mola chega perto disso).
 */
export const DURACAO = { rapida: 0.16, estado: 0.22, layout: 0.42, recolhe: 0.3, numero: 0.9 } as const
/** Curva de entrada (expo-out, desacelera). Atenção ao nome: "saída" aqui é *ease-out*. */
export const EASE_SAIDA = [0.16, 1, 0.3, 1] as const
/** Curva de saída (≈ power2.in, acelera): overlay, item e toast que vão embora. */
export const EASE_RECOLHE = [0.55, 0, 1, 0.45] as const
/** Curva de troca (≈ sine.inOut): crossfade e movimento dentro da tela. */
export const EASE_TROCA = [0.37, 0, 0.63, 1] as const
/** Durações com movimento reduzido. */
const DURACAO_REDUZIDA = { rapida: 0.08, estado: 0.12, layout: 0.16, recolhe: 0.12, numero: 0.16 } as const

/**
 * Molas, todas com amortecimento ζ ≥ 0,8 (no máximo ~1% de passagem do alvo, sem bounce):
 * - `numero` 90/22 (ζ ≈ 1,16): contagem de número;
 * - `indicador` 420/40 (ζ ≈ 0,98): borda da frente do indicador de aba;
 * - `indicadorAtraso` 260/32 (ζ ≈ 0,99): borda de trás, que chega depois (efeito líquido);
 * - `pop` 500/38 (ζ ≈ 0,85): check de sucesso.
 */
export const MOLA = {
  numero: { stiffness: 90, damping: 22, restDelta: 0.01 },
  indicador: { stiffness: 420, damping: 40 },
  indicadorAtraso: { stiffness: 260, damping: 32 },
  pop: { stiffness: 500, damping: 38 },
} satisfies Record<string, SpringOptions>

/** Envolve o app inteiro (main.tsx). */
export function MotionProvider({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={domAnimation} strict>
      <MotionConfig reducedMotion="user" transition={{ duration: DURACAO.layout, ease: EASE_SAIDA }}>
        {children}
      </MotionConfig>
    </LazyMotion>
  )
}

/** Durações já ajustadas à preferência de movimento reduzido. */
export function useDuracoes() {
  return useReducedMotion() ? DURACAO_REDUZIDA : DURACAO
}

type Tag = 'div' | 'li' | 'section' | 'article' | 'span' | 'ul' | 'ol' | 'p' | 'tr'
const TAGS = { div: m.div, li: m.li, section: m.section, article: m.article, span: m.span, ul: m.ul, ol: m.ol, p: m.p, tr: m.tr }

/**
 * Atraso de cada item numa entrada em cascata: `min(0,06 s, 0,5 s / N)`, só nos `max` primeiros
 * (os seguintes entram junto com o último), para a cascata inteira nunca passar de meio segundo.
 */
export function staggerDelay(index: number, total: number, max = 12): number {
  const n = Math.max(1, Math.min(total, max))
  const passo = Math.min(0.06, 0.5 / n)
  return Math.min(index, n - 1) * passo
}

interface FadeInProps {
  children?: ReactNode
  /** Elemento HTML (padrão `div`). */
  as?: Tag
  /** Atraso em segundos. */
  delay?: number
  /** Subida em px (8 a 12; padrão 10). Some com movimento reduzido. */
  y?: number
  /** Duração: `layout` (420 ms, padrão: bloco grande) ou `estado` (220 ms: item de lista, estado vazio). */
  duracao?: 'estado' | 'layout'
  /** `false` monta já no lugar, sem animar (item que chegou depois da primeira leva de uma lista). */
  animar?: boolean
  /** Ao sair (dentro de `AnimatePresence`): opacidade + escala 0,98 em 160 ms, como o `PresenceItem`. */
  saida?: boolean
  className?: string
  style?: CSSProperties
  id?: string
}

/** Entra com opacidade + subida curta. Anima só ao montar. */
export function FadeIn({
  children,
  as = 'div',
  delay = 0,
  y = 10,
  duracao = 'layout',
  animar = true,
  saida = false,
  className,
  style,
  id,
}: FadeInProps) {
  const reduzir = useReducedMotion()
  const dur = reduzir ? DURACAO_REDUZIDA : DURACAO
  const Comp = TAGS[as] as typeof m.div
  return (
    <Comp
      id={id}
      className={className}
      style={style}
      initial={animar ? { opacity: 0, y: reduzir ? 0 : y } : false}
      animate={{ opacity: 1, y: 0 }}
      exit={
        saida
          ? { opacity: 0, scale: reduzir ? 1 : 0.98, transition: { duration: dur.rapida, ease: EASE_RECOLHE } }
          : undefined
      }
      transition={{ duration: dur[duracao], ease: EASE_SAIDA, delay }}
    >
      {children}
    </Comp>
  )
}

interface StaggerProps {
  children: ReactNode
  /** Elemento do contêiner (padrão `div`). Ex.: `ul` com `itemAs="li"`. */
  as?: Tag
  /** Elemento que envolve cada filho (padrão `div`). */
  itemAs?: Tag
  className?: string
  itemClassName?: string
  /** Quantos itens animam (padrão 12). */
  max?: number
  /** Subida de cada item em px (padrão 10). */
  y?: number
  /** Item removido sai com opacidade + escala 0,98 (coleção, palavra-chave). Os vizinhos pulam (sem FLIP). */
  removivel?: boolean
}

/**
 * Lista ou grade que entra em cascata (220 ms por item, cascata inteira ≤ 0,5 s). Só os `max` (12)
 * primeiros animam; os seguintes, quase sempre abaixo da dobra, já montam no lugar.
 * Só a primeira leva anima: itens que chegam depois (filtro trocado, refetch, item novo) montam já no
 * lugar, e os que continuam (mesma `key`) nem remontam. Para a paginação reanimar, quem usa troca a
 * `key` do próprio `Stagger` (ex.: `key={pagina}`).
 * Cada filho ganha um invólucro (`itemClassName`): numa grade, use `grid` para o cartão de dentro
 * esticar até a altura da linha. O invólucro só usa opacidade e 10 px de subida: a miniatura continua
 * visível para o IntersectionObserver de `useEnsureThumbs`.
 */
export function Stagger({ children, as = 'div', itemAs = 'div', className, itemClassName, max = 12, y, removivel = false }: StaggerProps) {
  const itens = Children.toArray(children).filter(isValidElement)
  const Comp = TAGS[as] as typeof m.div
  // Depois do primeiro quadro pintado, a primeira leva está montada: o resto entra sem animar.
  const [assentou, setAssentou] = useState(false)
  useEffect(() => {
    const quadro = requestAnimationFrame(() => setAssentou(true))
    return () => cancelAnimationFrame(quadro)
  }, [])
  const filhos = itens.map((filho, i) => (
    <FadeIn
      key={filho.key ?? i}
      as={itemAs}
      className={itemClassName}
      duracao="estado"
      animar={!assentou && i < max}
      saida={removivel}
      delay={staggerDelay(i, itens.length, max)}
      y={y}
    >
      {filho}
    </FadeIn>
  ))
  return <Comp className={className}>{removivel ? <AnimatePresence initial={false}>{filhos}</AnimatePresence> : filhos}</Comp>
}

const formatoPadrao = (v: number) => Math.round(v).toLocaleString('pt-BR')

interface AnimatedNumberProps {
  value: number
  /** Como o número vira texto (padrão: inteiro com separador de milhar). */
  format?: (v: number) => string
  /** De onde a contagem parte na primeira vez (padrão 0). Depois, parte do valor anterior. */
  from?: number
  className?: string
}

/**
 * Número que conta até o valor (mola amortecida, sem passar do alvo). `tabular-nums` para os
 * dígitos não dançarem. Leitores de tela recebem só o valor final.
 */
export function AnimatedNumber({ value, format = formatoPadrao, from = 0, className }: AnimatedNumberProps) {
  const reduzir = useReducedMotion()
  const mola = useSpring(reduzir ? value : from, MOLA.numero)
  const texto = useTransform(mola, (v) => format(v))
  useEffect(() => {
    if (reduzir) mola.jump(value)
    else mola.set(value)
  }, [mola, value, reduzir])
  return (
    <span className={cn('tabular-nums', className)}>
      <m.span aria-hidden="true">{texto}</m.span>
      <span className="sr-only">{format(value)}</span>
    </span>
  )
}

export type FaixaDeNota = 'alta' | 'media' | 'baixa' | 'estimada'

/** Faixa de uma nota 0-100. Padrão: 70+ alta, 50+ média (iguais ao Modelar/Validar do plano v4). */
export function faixaDaNota(valor: number, limites: { alta: number; media: number } = { alta: 70, media: 50 }): Exclude<FaixaDeNota, 'estimada'> {
  if (valor >= limites.alta) return 'alta'
  if (valor >= limites.media) return 'media'
  return 'baixa'
}

const COR_DA_FAIXA: Record<FaixaDeNota, string> = {
  alta: 'bg-success',
  media: 'bg-warning',
  baixa: 'bg-danger',
  estimada: 'bg-estimado',
}

interface ScoreBarProps {
  /** Valor entre 0 e `max`. */
  value: number
  max?: number
  /** Nome lido pelo leitor de tela (ex.: "Nota de oportunidade"). */
  label: string
  /** Força a cor; sem ela, a cor vem da faixa do valor. `estimada` = cinza neutro. */
  faixa?: FaixaDeNota
  /** Limites das faixas (em valor 0-100). */
  limites?: { alta: number; media: number }
  /** Altura: `sm` 6 px (padrão), `md` 8 px. */
  size?: 'sm' | 'md'
  /** Atraso da animação em segundos (para casar com uma cascata). */
  delay?: number
  className?: string
}

/**
 * Barra de nota que enche da esquerda (scaleX, ~500 ms) na cor da faixa. Diferente da `ScoreBar`
 * de `components/creative`, esta é só a barra, sem texto: o número fica a cargo de quem usa
 * (por exemplo com `AnimatedNumber`).
 */
export function ScoreBar({ value, max = 100, label, faixa, limites, size = 'sm', delay = 0, className }: ScoreBarProps) {
  const reduzir = useReducedMotion()
  const pct = max > 0 ? Math.max(0, Math.min(1, value / max)) : 0
  const cor = COR_DA_FAIXA[faixa ?? faixaDaNota(pct * 100, limites)]
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.round(value)}
      className={cn('w-full overflow-hidden rounded-full bg-muted', size === 'md' ? 'h-2' : 'h-1.5', className)}
    >
      <m.div
        className={cn('h-full w-full origin-left rounded-full', cor)}
        initial={{ scaleX: reduzir ? pct : 0 }}
        animate={{ scaleX: pct }}
        transition={{ duration: reduzir ? 0 : 0.5, ease: EASE_SAIDA, delay }}
      />
    </div>
  )
}

interface GrowBarProps {
  /** Fração preenchida, de 0 a 1. */
  value: number
  /** Atraso em segundos (para barras em sequência, use `staggerDelay`). */
  delay?: number
  /** Cor e cantos do preenchimento (ex.: `rounded-full bg-primary`). */
  className?: string
  style?: CSSProperties
}

/**
 * Preenchimento de uma barra que já existe (trilho, cor e texto continuam com quem usa): cresce da
 * esquerda (scaleX 0 → valor, 500 ms, curva de saída) na primeira vez que entra na tela e, depois,
 * anda do valor antigo ao novo. O pai precisa de `overflow-hidden`. Com movimento reduzido, já nasce
 * no valor. Usado no termômetro, no funil, no rendimento, no alcance e no detalhe da nota.
 */
export function GrowBar({ value, delay = 0, className, style }: GrowBarProps) {
  const reduzir = useReducedMotion()
  const v = Math.max(0, Math.min(1, value))
  // `useInView` (e não `whileInView`) para o valor novo de um refetch também animar depois de visto.
  const ref = useRef<HTMLSpanElement>(null)
  const visto = useInView(ref, { once: true, margin: '0px 0px -8% 0px' })
  return (
    <m.span
      ref={ref}
      aria-hidden="true"
      className={cn('block h-full w-full origin-left', className)}
      style={style}
      initial={{ scaleX: reduzir ? v : 0 }}
      animate={{ scaleX: visto || reduzir ? v : 0 }}
      transition={{ duration: reduzir ? 0 : 0.5, ease: EASE_SAIDA, delay }}
    />
  )
}

/** Propriedades de animação do recharts para quem usa `useChartReveal`. */
export const ANIMACAO_DO_GRAFICO = { animationDuration: 600, animationEasing: 'ease-out' } as const

/**
 * Gráfico que só anima quando entra na tela: o recharts desenha ao montar, então o gráfico monta na
 * primeira vez que o contêiner (que já guarda a altura) aparece. `animar` vem desligado com movimento
 * reduzido, para passar em `isAnimationActive`.
 */
export function useChartReveal<T extends Element = HTMLDivElement>() {
  const ref = useRef<T>(null)
  const visto = useInView(ref, { once: true, margin: '0px 0px -8% 0px' })
  const reduzir = useReducedMotion()
  return { ref, visto, animar: !reduzir }
}

interface CollapseProps {
  open: boolean
  children: ReactNode
  className?: string
  id?: string
}

/**
 * Abre e fecha um bloco (abrir ~0,42 s, fechar ~0,26 s). Enquanto fechado, o conteúdo sai da página.
 * Única exceção à regra "só transform/opacidade": a altura anima porque o bloco empurra o resto.
 */
export function Collapse({ open, children, className, id }: CollapseProps) {
  const reduzir = useReducedMotion()
  const abrir = reduzir ? DURACAO_REDUZIDA.layout : DURACAO.layout
  const fechar = reduzir ? DURACAO_REDUZIDA.estado : 0.26
  return (
    <AnimatePresence initial={false}>
      {open ? (
        <m.div
          key="conteudo"
          id={id}
          className="overflow-hidden"
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1, transition: { duration: abrir, ease: EASE_SAIDA } }}
          exit={{ height: 0, opacity: 0, transition: { duration: fechar, ease: EASE_SAIDA } }}
        >
          <div className={className}>{children}</div>
        </m.div>
      ) : null}
    </AnimatePresence>
  )
}

/* ---------- Primitivas do movimento-hyperframes (lote 1) ---------- */

interface RouteTransitionProps {
  children: ReactNode
  className?: string
}

/**
 * Entrada da rota: opacidade + subida de 6 px em 220 ms. Só entrada, sem saída (a rota nova não
 * espera a velha sair). Quem usa põe `key={pathname}`, NUNCA o search: trocar filtro (`?q=`) não
 * pode reanimar a página. Com movimento reduzido, só a opacidade, em 120 ms.
 */
export function RouteTransition({ children, className }: RouteTransitionProps) {
  const reduzir = useReducedMotion()
  return (
    <m.div
      className={className}
      initial={{ opacity: 0, y: reduzir ? 0 : 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduzir ? DURACAO_REDUZIDA.estado : DURACAO.estado, ease: EASE_SAIDA }}
    >
      {children}
    </m.div>
  )
}

interface RevealProps {
  as?: Tag
  /** Subida em px (padrão 10). */
  y?: number
  /**
   * Quanto do bloco precisa estar na tela para revelar. Padrão `'some'` (qualquer pedaço, já 8% acima
   * da borda de baixo): um número como 0,2 nunca dispara num bloco mais alto que 5 telas.
   */
  amount?: number | 'some' | 'all'
  delay?: number
  className?: string
  id?: string
  children: ReactNode
}

/** Revela uma vez ao entrar na tela (blocos da Hoje, seções do dossiê, gráficos). Nunca reanima ao voltar. */
export function Reveal({ as = 'div', y = 10, amount = 'some', delay = 0, className, id, children }: RevealProps) {
  const reduzir = useReducedMotion()
  const Comp = TAGS[as] as typeof m.div
  return (
    <Comp
      id={id}
      className={className}
      initial={{ opacity: 0, y: reduzir ? 0 : y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount, margin: '0px 0px -8% 0px' }}
      transition={{ duration: reduzir ? DURACAO_REDUZIDA.estado : DURACAO.estado, ease: EASE_SAIDA, delay }}
    >
      {children}
    </Comp>
  )
}

interface SwapTextProps {
  /** O que muda. A troca anima só quando este valor muda. */
  value: string | number
  as?: Tag
  className?: string
  /** O que mostrar (padrão: o próprio `value`). */
  children?: ReactNode
}

/**
 * Troca de texto ou selo: o antigo sai subindo 4 px (160 ms, curva de saída) e o novo entra de baixo
 * (220 ms). Sem blur. O `aria-live`, se houver, fica no contêiner de fora, para não anunciar duas vezes.
 */
export function SwapText({ value, as = 'span', className, children }: SwapTextProps) {
  const reduzir = useReducedMotion()
  const dur = reduzir ? DURACAO_REDUZIDA : DURACAO
  const Comp = TAGS[as] as typeof m.span
  return (
    <AnimatePresence mode="wait" initial={false}>
      <Comp
        key={String(value)}
        className={cn(as === 'span' && 'inline-block', className)}
        initial={{ opacity: 0, y: reduzir ? 0 : 4 }}
        animate={{ opacity: 1, y: 0, transition: { duration: dur.estado, ease: EASE_SAIDA } }}
        exit={{ opacity: 0, y: reduzir ? 0 : -4, transition: { duration: dur.rapida, ease: EASE_RECOLHE } }}
      >
        {children ?? value}
      </Comp>
    </AnimatePresence>
  )
}

interface SkeletonSwapProps {
  loading: boolean
  skeleton: ReactNode
  /**
   * O conteúdo. Pode ser uma função, chamada só quando `loading` é falso: assim o conteúdo lê o dado
   * (`data.items`) sem quebrar enquanto ele ainda não chegou.
   */
  children: ReactNode | (() => ReactNode)
  className?: string
}

/**
 * Esqueleto → conteúdo em crossfade: o esqueleto sai em 100 ms (só opacidade) e o conteúdo entra em
 * 220 ms. Se o dado já estava em cache, o conteúdo aparece sem animar. Não usar em refetch com
 * `placeholderData` (aí vale o `FilterPending`).
 */
export function SkeletonSwap({ loading, skeleton, children, className }: SkeletonSwapProps) {
  const reduzir = useReducedMotion()
  const dur = reduzir ? DURACAO_REDUZIDA : DURACAO
  return (
    <AnimatePresence mode="wait" initial={false}>
      {loading ? (
        <m.div
          key="esqueleto"
          className={className}
          exit={{ opacity: 0, transition: { duration: reduzir ? 0.06 : 0.1, ease: EASE_RECOLHE } }}
        >
          {skeleton}
        </m.div>
      ) : (
        <m.div
          key="conteudo"
          className={className}
          initial={{ opacity: 0, y: reduzir ? 0 : 4 }}
          animate={{ opacity: 1, y: 0, transition: { duration: dur.estado, ease: EASE_SAIDA } }}
        >
          {typeof children === 'function' ? children() : children}
        </m.div>
      )}
    </AnimatePresence>
  )
}

interface CheckPopProps {
  show: boolean
  /** Lado do ícone em px (padrão 16). */
  size?: number
  className?: string
  /** Texto para leitor de tela (ex.: "Salvo"). Sem ele, o ícone é decorativo. */
  label?: string
}

/**
 * Check de sucesso, o "recibo" no fim de um trabalho: escala 0,6 → 1 + opacidade na mola `pop`
 * (sem rotação, sem bounce). Some em 160 ms. Com movimento reduzido, só a opacidade.
 */
export function CheckPop({ show, size = 16, className, label }: CheckPopProps) {
  const reduzir = useReducedMotion()
  return (
    <AnimatePresence>
      {show ? (
        <m.span
          key="check"
          role={label ? 'img' : undefined}
          aria-label={label}
          aria-hidden={label ? undefined : true}
          className={cn('inline-flex shrink-0 items-center justify-center text-success', className)}
          initial={{ opacity: 0, scale: reduzir ? 1 : 0.6 }}
          animate={{
            opacity: 1,
            scale: 1,
            transition: reduzir ? { duration: DURACAO_REDUZIDA.estado } : { type: 'spring', ...MOLA.pop },
          }}
          exit={{ opacity: 0, transition: { duration: reduzir ? DURACAO_REDUZIDA.rapida : DURACAO.rapida, ease: EASE_RECOLHE } }}
        >
          <Check weight="bold" style={{ width: size, height: size }} />
        </m.span>
      ) : null}
    </AnimatePresence>
  )
}

/**
 * Liga um `CheckPop` por 1,6 s (o "recibo" de salvo/adicionado). `disparar` reinicia o tempo mesmo
 * se o check já estiver aceso; `limpar` apaga na hora (ex.: o usuário voltou a editar).
 */
export function useRecibo(ms = 1600) {
  const [marca, setMarca] = useState<number | null>(null)
  useEffect(() => {
    if (marca === null) return
    const id = window.setTimeout(() => setMarca(null), ms)
    return () => window.clearTimeout(id)
  }, [marca, ms])
  const disparar = useCallback(() => setMarca(Date.now()), [])
  const limpar = useCallback(() => setMarca(null), [])
  return { ativo: marca !== null, disparar, limpar }
}

interface ShimmerProps {
  /** Só com trabalho real (job rodando, vídeo baixando). Desligado, não desenha nada. */
  active: boolean
  className?: string
}

/**
 * Varredura de brilho por cima do pai (que precisa de `relative`): uma faixa que corre da esquerda
 * para a direita em 1,6 s, linear, na cor do texto do pai a 16% (pico ≤ 0,45). Com movimento
 * reduzido não aparece: o pai mostra o texto de status ou o `.pulso-suave`.
 */
export function Shimmer({ active, className }: ShimmerProps) {
  const reduzir = useReducedMotion()
  if (!active || reduzir) return null
  return <span aria-hidden="true" className={cn('varredura', className)} />
}

const COR_DO_PING = { primary: 'bg-primary', success: 'bg-success', warning: 'bg-warning' } as const

interface LivePingProps {
  /** Só com coleta ou job rodando. Sem trabalho, o ponto fica parado. */
  active: boolean
  tone?: keyof typeof COR_DO_PING
  /** Classe de fundo que substitui o `tone` (ex.: a cor de saúde do topo). */
  colorClassName?: string
  className?: string
}

/**
 * Ponto "ao vivo": um anel que cresce (1 → 1,8) e some (opacidade 0,45 → 0) a cada 1,6 s, só enquanto
 * `active`. Com movimento reduzido, o ponto fica fixo.
 */
export function LivePing({ active, tone = 'primary', colorClassName, className }: LivePingProps) {
  const reduzir = useReducedMotion()
  const cor = colorClassName ?? COR_DO_PING[tone]
  return (
    <span aria-hidden="true" className={cn('relative inline-flex size-2 shrink-0', className)}>
      {active && !reduzir ? <span className={cn('ping-vivo absolute inset-0 rounded-full', cor)} /> : null}
      <span className={cn('relative inline-flex size-full rounded-full', cor)} />
    </span>
  )
}

/** Posição do indicador de aba, em MotionValues (px, relativos à lista). */
export interface TabIndicatorValues {
  /** Borda esquerda (a menor das duas molas: a de trás quando anda para a direita). */
  left: MotionValue<number>
  /** Borda direita (a maior das duas molas). */
  right: MotionValue<number>
  /** `clip-path` pronto para a camada do indicador. */
  clipPath: MotionValue<string>
  /** Largura total rolável da lista (a camada cobre a lista inteira e é recortada). */
  width: MotionValue<number>
  /** 1 com aba ativa, 0 sem nenhuma. */
  opacity: MotionValue<number>
}

/**
 * Indicador de aba "líquido" sem `layoutId` (que não existe no `domAnimation`). Mede a aba ativa
 * (`[role=tab][data-state=active]`) fora de qualquer `onUpdate`: ao montar, quando a lista ou as abas
 * mudam de tamanho (ResizeObserver) e quando o `data-state` troca (MutationObserver). Cada borda segue
 * o alvo por duas molas, `indicador` e `indicadorAtraso`; a esquerda pega a menor e a direita a maior,
 * então a borda da frente chega primeiro e a de trás alcança depois, nos dois sentidos.
 * A lista precisa de `position: relative`. Com movimento reduzido, pula direto.
 */
export function useTabIndicator(listRef: RefObject<HTMLElement | null>, activeValue?: string): TabIndicatorValues {
  const reduzir = useReducedMotion()
  const reduzirRef = useRef(reduzir)
  useEffect(() => {
    reduzirRef.current = reduzir
  }, [reduzir])

  const alvoEsq = useMotionValue(0)
  const alvoDir = useMotionValue(0)
  const esqRapida = useSpring(alvoEsq, MOLA.indicador)
  const esqLenta = useSpring(alvoEsq, MOLA.indicadorAtraso)
  const dirRapida = useSpring(alvoDir, MOLA.indicador)
  const dirLenta = useSpring(alvoDir, MOLA.indicadorAtraso)
  const left = useTransform([esqRapida, esqLenta], ([a, b]: number[]) => Math.min(a, b))
  const right = useTransform([dirRapida, dirLenta], ([a, b]: number[]) => Math.max(a, b))
  const topo = useMotionValue(0)
  const base = useMotionValue(0)
  const width = useMotionValue(0)
  const opacity = useMotionValue(0)
  const clipPath = useTransform(
    [left, right, topo, base, width],
    ([l, r, t, b, w]: number[]) => `inset(${t}px ${Math.max(0, w - r)}px ${b}px ${l}px round var(--radius-md))`,
  )

  useLayoutEffect(() => {
    const lista = listRef.current
    if (!lista) return
    let primeira = true
    const medir = () => {
      const ativo = lista.querySelector<HTMLElement>('[role="tab"][data-state="active"]')
      if (!ativo) {
        opacity.set(0)
        primeira = true
        return
      }
      const l = ativo.offsetLeft
      const r = l + ativo.offsetWidth
      width.set(lista.scrollWidth)
      topo.set(ativo.offsetTop)
      base.set(Math.max(0, lista.clientHeight - ativo.offsetTop - ativo.offsetHeight))
      opacity.set(1)
      if (primeira || reduzirRef.current) {
        // Primeira medida (ou movimento reduzido): vai direto, sem deslizar a partir do zero.
        alvoEsq.jump(l)
        alvoDir.jump(r)
        esqRapida.jump(l)
        esqLenta.jump(l)
        dirRapida.jump(r)
        dirLenta.jump(r)
      } else {
        alvoEsq.set(l)
        alvoDir.set(r)
      }
      primeira = false
    }
    const tamanho = new ResizeObserver(medir)
    const observarAbas = () => lista.querySelectorAll('[role="tab"]').forEach((aba) => tamanho.observe(aba))
    medir()
    tamanho.observe(lista)
    observarAbas()
    const estado = new MutationObserver(() => {
      observarAbas()
      medir()
    })
    estado.observe(lista, { attributes: true, attributeFilter: ['data-state'], subtree: true, childList: true })
    return () => {
      tamanho.disconnect()
      estado.disconnect()
    }
  }, [listRef, activeValue, alvoEsq, alvoDir, esqRapida, esqLenta, dirRapida, dirLenta, topo, base, width, opacity])

  return { left, right, clipPath, width, opacity }
}

interface TabIndicatorProps {
  listRef: RefObject<HTMLElement | null>
  className?: string
}

/**
 * Camada do indicador (fica dentro da lista, antes das abas). Cobre a lista inteira e é recortada por
 * `clip-path` na aba ativa: exceção documentada à regra "só transform/opacidade" (elemento pequeno,
 * só durante a troca). Sem sombra, porque o recorte a cortaria.
 */
export function TabIndicator({ listRef, className }: TabIndicatorProps) {
  const { clipPath, width, opacity } = useTabIndicator(listRef)
  return (
    <m.span
      aria-hidden="true"
      className={cn('pointer-events-none absolute left-0 top-0 h-full bg-background', className)}
      style={{ clipPath, width, opacity }}
    />
  )
}

interface PresenceItemProps {
  as?: Tag
  className?: string
  children: ReactNode
}

/**
 * Item removível de lista (coleção, palavra-chave, lote): ao sair, opacidade + escala 0,98 em 160 ms
 * com a curva de saída. Entra sem animar. Usar dentro de `<AnimatePresence initial={false}>`, com a
 * `key` do item no próprio `PresenceItem`. Os vizinhos pulam para o lugar (sem FLIP): aceito.
 */
export function PresenceItem({ as = 'div', className, children }: PresenceItemProps) {
  const reduzir = useReducedMotion()
  const Comp = TAGS[as] as typeof m.div
  return (
    <Comp
      className={className}
      initial={false}
      exit={{
        opacity: 0,
        scale: reduzir ? 1 : 0.98,
        transition: { duration: reduzir ? DURACAO_REDUZIDA.rapida : DURACAO.rapida, ease: EASE_RECOLHE },
      }}
    >
      {children}
    </Comp>
  )
}
