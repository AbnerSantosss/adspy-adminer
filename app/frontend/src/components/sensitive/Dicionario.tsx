import { memo, useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import {
  ArrowsClockwise,
  BookOpenText,
  Check,
  Flask,
  Lightbulb,
  MagnifyingGlass,
  PencilSimple,
  Plus,
  Trash,
  X,
} from '@phosphor-icons/react'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { Skeleton } from '@/components/common/Skeleton'
import { FilterPending } from '@/components/feedback/FilterPending'
import { DetalhesDaClassificacao } from '@/components/sensitive/BlocoSensivel'
import { EsqueletoDeLinhas, ErroDaVisao, Etiqueta, LinhaDoTotal, Numero } from '@/components/sensitive/Comuns'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  useAcceptSuggestion,
  useCreateLexiconTerm,
  useDeleteLexiconTerm,
  useLexiconSuggestions,
  useLexiconTerms,
  useLexiconTree,
  useReclassifyLexicon,
  useRejectSuggestion,
  useTestLexicon,
  useUpdateLexiconTerm,
} from '@/hooks/useLexicon'
import { ApiError, type LexiconSuggestionsParams, type LexiconTermsParams } from '@/lib/api'
import { formatDate, formatNumber, formatRelative } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'
import {
  chavesDaDimensao,
  DIMENSOES_LEXICO,
  GRUPOS_NICHO,
  humanizar,
  IDIOMAS,
  mensagemDaApi,
  NICHOS,
  ORIGENS_TERMO,
  rotuloChaveDaDimensao,
  rotuloNicho,
  rotuloSubnicho,
  TIPOS_TERMO,
  vistaDoTeste,
} from '@/lib/sensitive'
import type {
  LexiconSuggestion,
  LexiconSuggestionStatus,
  LexiconTerm,
  LexiconTermIn,
  LexiconTermPatch,
  LexiconTreeOut,
} from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Visão "Dicionário": os termos que decidem se um anúncio é de nicho sensível, as sugestões que a
 * mineração achou nos anúncios e um teste de texto (nada é gravado). Mudou o dicionário, a versão
 * sobe; os anúncios novos já usam a versão nova e "Reclassificar tudo" passa os antigos de novo.
 * As abas e os filtros ficam só na tela (fora do endereço). Ver [[dicionario-nichos-sensiveis]],
 * [[plano-v5-nichos-sensiveis]] e [[contrato-api]].
 */

type Aba = 'termos' | 'sugestoes' | 'testar'

const POR_PAGINA = 50

/** Peso padrão de cada tipo (o mesmo do servidor; peso vazio = este). */
const PESO_PADRAO: Record<string, number> = {
  forte: 1,
  medio: 0.6,
  baixo: 0.3,
  remedio: 1,
  truque: 0.6,
  produto: 1,
  ingrediente: 0.3,
  negativo: 1,
  emoji: 0.3,
}

/** Origens que um termo pode ter (as de sugestão ficam em ORIGENS_SUGESTAO). */
const ORIGENS_DO_TERMO = ['semente', 'minerado', 'usuario', 'coleta'] as const
const ORIGENS_SUGESTAO = ['mineracao', 'feedback', 'produto'] as const

const STATUS_SUGESTAO: { value: LexiconSuggestionStatus | 'todas'; label: string }[] = [
  { value: 'pendente', label: 'Pendentes' },
  { value: 'aceita', label: 'Aceitas' },
  { value: 'recusada', label: 'Recusadas' },
  { value: 'todas', label: 'Todas' },
]

const ETIQUETA_STATUS_SUGESTAO: Record<LexiconSuggestionStatus, { label: string; tom: 'aviso' | 'sucesso' | 'neutro' }> = {
  pendente: { label: 'Pendente', tom: 'aviso' },
  aceita: { label: 'Aceita', tom: 'sucesso' },
  recusada: { label: 'Recusada', tom: 'neutro' },
}

function semRota(err: unknown): boolean {
  return err instanceof ApiError && err.status === 404
}

function numeroOuNada(texto: string): number | null | 'invalido' {
  const t = texto.trim().replace(',', '.')
  if (!t) return null
  const n = Number(t)
  if (!Number.isFinite(n) || n < 0 || n > 2) return 'invalido'
  return n
}

function rotuloDaChave(dimensao: string): string {
  switch (dimensao) {
    case 'nicho':
      return 'Subnicho (opcional)'
    case 'risco':
      return 'Bandeira de risco'
    case 'funil':
      return 'Caminho da venda'
    default:
      return DIMENSOES_LEXICO[dimensao] ?? humanizar(dimensao)
  }
}

// ------------------------------------------------------------------ pedaços comuns

/** Campo com rótulo em cima (filtros e formulários). */
function Campo({ rotulo, children, className }: { rotulo: string; children: ReactNode; className?: string }) {
  return (
    <label className={cn('grid min-w-0 content-start gap-1 text-xs font-medium text-muted-foreground', className)}>
      {rotulo}
      {children}
    </label>
  )
}

/** Nichos agrupados (com a contagem de termos ligados quando a árvore já chegou). */
function OpcoesDeNicho({ arvore, valorAtual }: { arvore: LexiconTreeOut | undefined; valorAtual?: string }) {
  const grupos: { grupo: string; nichos: { key: string; termos?: number }[] }[] = arvore
    ? arvore.groups.map((g) => ({
        grupo: g,
        nichos: arvore.niches.filter((n) => n.group === g).map((n) => ({ key: n.niche, termos: n.terms })),
      }))
    : GRUPOS_NICHO.map((g) => ({
        grupo: g,
        nichos: NICHOS.filter((n) => n.grupo === g).map((n) => ({ key: n.key })),
      }))
  const conhecido = !valorAtual || grupos.some((g) => g.nichos.some((n) => n.key === valorAtual))
  return (
    <>
      {conhecido ? null : <option value={valorAtual}>{rotuloNicho(valorAtual)}</option>}
      {grupos
        .filter((g) => g.nichos.length)
        .map((g) => (
          <optgroup key={g.grupo} label={g.grupo}>
            {g.nichos.map((n) => (
              <option key={n.key} value={n.key}>
                {rotuloNicho(n.key)}
                {typeof n.termos === 'number' ? ` (${formatNumber(n.termos)})` : ''}
              </option>
            ))}
          </optgroup>
        ))}
    </>
  )
}

/** Opções de um mapa de rótulos. */
function OpcoesDe({ rotulos, chaves }: { rotulos: Record<string, string>; chaves?: readonly string[] }) {
  return (
    <>
      {(chaves ?? Object.keys(rotulos)).map((k) => (
        <option key={k} value={k}>
          {rotulos[k] ?? humanizar(k)}
        </option>
      ))}
    </>
  )
}

/** Busca com espera de 400 ms (Enter busca na hora). */
function BuscaDeTermo({ valor, onChange }: { valor: string; onChange: (q: string) => void }) {
  const [texto, setTexto] = useState(valor)
  const [anterior, setAnterior] = useState(valor)
  if (valor !== anterior) {
    setAnterior(valor)
    setTexto(valor)
  }
  useEffect(() => {
    if (texto.trim() === valor) return
    const t = window.setTimeout(() => onChange(texto.trim()), 400)
    return () => window.clearTimeout(t)
  }, [texto, valor, onChange])

  return (
    <div className="relative min-w-0 flex-1">
      <MagnifyingGlass
        weight="duotone"
        className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
        aria-hidden="true"
      />
      <Input
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') onChange(texto.trim())
          if (e.key === 'Escape') e.currentTarget.blur()
        }}
        placeholder="Buscar termo…"
        aria-label="Buscar no termo ou no nome mostrado"
        className="pl-9"
      />
    </div>
  )
}

function ErroDoFormulario({ error, padrao }: { error: unknown; padrao: string }) {
  if (!error) return null
  return (
    <p role="alert" className="rounded-md border border-perigo/30 bg-perigo/10 px-3 py-2 text-sm text-perigo">
      {mensagemDaApi(error, padrao)}
    </p>
  )
}

// ------------------------------------------------------------------ topo

function Topo({
  arvore,
  carregando,
  erro,
  onTentarDeNovo,
}: {
  arvore: LexiconTreeOut | undefined
  carregando: boolean
  erro: boolean
  onTentarDeNovo: () => void
}) {
  const [confirmar, setConfirmar] = useState(false)
  const reclassificar = useReclassifyLexicon()

  const resumo = useMemo(() => {
    if (!arvore) return null
    const ligadosNicho = arvore.niches.reduce((s, n) => s + n.terms, 0)
    const desligados = arvore.niches.reduce((s, n) => s + n.inactive, 0)
    const ligadosOutros = arvore.dimensions.reduce((s, d) => s + d.terms, 0)
    return {
      ligados: ligadosNicho + ligadosOutros,
      desligados,
      nichos: arvore.niches.filter((n) => n.terms > 0).length,
    }
  }, [arvore])

  function confirmarReclassificacao() {
    reclassificar.mutate(undefined, {
      onSuccess: (r) => {
        setConfirmar(false)
        if (r.queued) {
          toast.success('Reclassificação na fila', {
            description: 'Roda em segundo plano. As listas se atualizam quando terminar.',
          })
        } else {
          toast.info('Já há uma reclassificação na fila com esta versão do dicionário.')
        }
      },
      onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui pôr a reclassificação na fila. Tente de novo.')),
    })
  }

  return (
    <div className="flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-3">
      <div className="flex min-w-0 items-center gap-3">
        <BookOpenText weight="duotone" className="size-6 shrink-0 text-primary" aria-hidden="true" />
        {erro && !arvore ? (
          <p className="flex min-w-0 flex-wrap items-center gap-x-2 text-sm text-muted-foreground" role="alert">
            Não consegui carregar o resumo do dicionário.
            <Button variant="link" size="xs" className="h-auto p-0" onClick={onTentarDeNovo}>
              Tentar de novo
            </Button>
          </p>
        ) : carregando || !arvore || !resumo ? (
          <div className="grid gap-1.5" role="status" aria-label="Carregando o resumo do dicionário…">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-3 w-56" />
          </div>
        ) : (
          <div className="grid min-w-0 gap-0.5">
            <p className="text-sm font-semibold">Dicionário versão {formatNumber(arvore.version)}</p>
            <p className="text-xs text-muted-foreground">
              <span className="tabular-nums">{formatNumber(resumo.ligados)}</span> termos ligados ·{' '}
              <span className="tabular-nums">{formatNumber(resumo.desligados)}</span> desligados ·{' '}
              <span className="tabular-nums">{formatNumber(resumo.nichos)}</span> nichos com termos
            </p>
          </div>
        )}
      </div>
      <div className="grid justify-items-start gap-1 sm:justify-items-end">
        <Button variant="outline" size="sm" onClick={() => setConfirmar(true)} loading={reclassificar.isPending} disabled={reclassificar.isPending}>
          <ArrowsClockwise weight="bold" className="size-4" aria-hidden="true" />
          Reclassificar tudo
        </Button>
        <p className="max-w-xs text-2xs text-muted-foreground sm:text-right">
          Os anúncios novos já usam o dicionário de agora. Use isto para passar os antigos de novo.
        </p>
      </div>

      <ConfirmDialog
        open={confirmar}
        onOpenChange={setConfirmar}
        title="Reclassificar todos os anúncios?"
        description={`Todos os criativos passam de novo pelo dicionário de agora${
          arvore ? ` (versão ${formatNumber(arvore.version)})` : ''
        }. Roda em segundo plano e pode levar alguns minutos. As correções que você fez à mão continuam valendo.`}
        confirmLabel="Reclassificar"
        pending={reclassificar.isPending}
        onConfirm={confirmarReclassificacao}
      />
    </div>
  )
}

// ------------------------------------------------------------------ aba Termos

interface FiltrosTermos {
  dimension: string
  niche: string
  kind: string
  lang: string
  source: string
  /** '' = todos, 'sim' = só ligados, 'nao' = só desligados. */
  active: '' | 'sim' | 'nao'
  /** '' = todos, 'sim' = só os que viram palavra de coleta. */
  collect: '' | 'sim' | 'nao'
  q: string
  page: number
}

const FILTROS_TERMOS: FiltrosTermos = {
  dimension: '',
  niche: '',
  kind: '',
  lang: '',
  source: '',
  active: '',
  collect: '',
  q: '',
  page: 1,
}

function paramsDosTermos(f: FiltrosTermos): LexiconTermsParams {
  const p: LexiconTermsParams = { page: f.page, page_size: POR_PAGINA }
  if (f.dimension) p.dimension = f.dimension
  if (f.niche && (!f.dimension || f.dimension === 'nicho')) p.niche = f.niche
  if (f.kind) p.kind = f.kind
  if (f.lang) p.lang = f.lang
  if (f.source) p.source = f.source
  if (f.active) p.active = f.active === 'sim'
  if (f.collect) p.collect = f.collect === 'sim'
  if (f.q) p.q = f.q
  return p
}

const CartaoTermo = memo(function CartaoTermo({
  t,
  mudandoAtivo,
  onAtivo,
  onEditar,
  onApagar,
}: {
  t: LexiconTerm
  mudandoAtivo: boolean
  onAtivo: (t: LexiconTerm, ativo: boolean) => void
  onEditar: (t: LexiconTerm) => void
  onApagar: (t: LexiconTerm) => void
}) {
  const nome = t.display || t.term
  const chave = rotuloChaveDaDimensao(t.dimension, t.key)
  return (
    <article
      className={cn(
        'grid min-w-0 gap-3 rounded-lg border bg-card p-3 shadow-sm sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center',
        !t.active && 'bg-muted/30',
      )}
    >
      <div className="grid min-w-0 gap-1.5">
        <div className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <h3
            className={cn('min-w-0 break-words text-sm font-semibold', !t.active && 'text-muted-foreground line-through')}
          >
            {nome}
          </h3>
          {t.display && t.display !== t.term ? (
            <span className="min-w-0 break-all text-xs text-muted-foreground" title="Como o termo é guardado">
              {t.term}
            </span>
          ) : null}
        </div>
        <div className="flex min-w-0 flex-wrap items-center gap-1">
          <Etiqueta tom="primario">
            {t.dimension === 'nicho' ? rotuloNicho(t.niche) : DIMENSOES_LEXICO[t.dimension] ?? humanizar(t.dimension)}
          </Etiqueta>
          {chave ? <Etiqueta tom="primario">{chave}</Etiqueta> : null}
          <Etiqueta tom={t.kind === 'negativo' ? 'perigo' : 'neutro'}>{TIPOS_TERMO[t.kind] ?? humanizar(t.kind)}</Etiqueta>
          <Etiqueta>{IDIOMAS[t.lang] ?? t.lang}</Etiqueta>
          {t.collect ? (
            <Etiqueta tom="info" title="Também é buscado na Biblioteca de Anúncios.">
              Palavra de coleta
            </Etiqueta>
          ) : null}
          {t.verified ? <Etiqueta tom="sucesso">Conferido</Etiqueta> : null}
          {t.exact_phrase ? <Etiqueta title="Só bate com a frase inteira, nesta ordem.">Frase exata</Etiqueta> : null}
          {t.is_prefix ? (
            <Etiqueta title="Bate também com palavras que começam assim.">Começo de palavra</Etiqueta>
          ) : null}
        </div>
        <p className="text-xs text-muted-foreground">
          <span className="font-medium text-foreground tabular-nums">{formatNumber(t.hits_7d)}</span>{' '}
          {t.hits_7d === 1 ? 'criativo' : 'criativos'} nos últimos 7 dias
          {t.last_hit_at ? ` · último ${formatRelative(t.last_hit_at)}` : ''} · peso{' '}
          {t.weight.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} · {ORIGENS_TERMO[t.source] ?? humanizar(t.source)}
        </p>
      </div>

      <div className="flex items-center justify-between gap-2 sm:justify-end">
        <label className="flex cursor-pointer items-center gap-2 text-xs font-medium">
          <Switch
            checked={t.active}
            disabled={mudandoAtivo}
            onCheckedChange={(v) => onAtivo(t, v)}
            aria-label={`${t.active ? 'Desligar' : 'Ligar'} o termo ${nome}`}
          />
          <span className={cn(!t.active && 'text-muted-foreground')}>{t.active ? 'Ligado' : 'Desligado'}</span>
        </label>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" onClick={() => onEditar(t)} aria-label={`Editar o termo ${nome}`}>
            <PencilSimple weight="bold" className="size-4" aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => onApagar(t)}
            aria-label={`${t.source === 'semente' ? 'Desligar' : 'Apagar'} o termo ${nome}`}
            className="text-muted-foreground hover:text-perigo"
          >
            <Trash weight="bold" className="size-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </article>
  )
})

/** Formulário de criar ou editar termo (montado só com a janela aberta: os campos recomeçam a cada abertura). */
function FormularioTermo({
  termo,
  arvore,
  onFechar,
}: {
  termo: LexiconTerm | null
  arvore: LexiconTreeOut | undefined
  onFechar: () => void
}) {
  const editando = !!termo
  const criar = useCreateLexiconTerm()
  const salvar = useUpdateLexiconTerm()
  const mutacao = editando ? salvar : criar

  const [texto, setTexto] = useState(termo?.display || termo?.term || '')
  const [display, setDisplay] = useState(termo?.display ?? '')
  const [dimensao, setDimensao] = useState(termo?.dimension ?? 'nicho')
  const [nichoEscolhido, setNicho] = useState(termo?.niche ?? '')
  const [chave, setChave] = useState(termo?.key ?? '')
  const [tipo, setTipo] = useState(termo?.kind ?? 'medio')
  const [idioma, setIdioma] = useState(termo?.lang ?? 'pt')
  const [peso, setPeso] = useState(termo ? String(termo.weight) : '')
  const [coleta, setColeta] = useState(termo?.collect ?? false)
  const [fraseExata, setFraseExata] = useState(termo?.exact_phrase ?? false)
  const [prefixo, setPrefixo] = useState(termo?.is_prefix ?? false)
  const [conferido, setConferido] = useState(termo?.verified ?? true)
  const [tentou, setTentou] = useState(false)

  const ehNicho = dimensao === 'nicho'
  const chaves = chavesDaDimensao(dimensao, nichoEscolhido)
  const chaveConhecida = !chave || chaves.some((c) => c.value === chave)
  const pesoLido = numeroOuNada(peso)
  const erros: string[] = []
  if (!texto.trim()) erros.push('Escreva o termo.')
  if (ehNicho && !nichoEscolhido) erros.push('Escolha o nicho.')
  if (!ehNicho && !chave) erros.push(`Escolha ${rotuloDaChave(dimensao).toLowerCase()}.`)
  if (pesoLido === 'invalido') erros.push('O peso vai de 0 a 2 (ou deixe vazio).')

  function trocarTipo(novo: string) {
    // Se o peso era o padrão do tipo antigo, passa a valer o do novo.
    if (peso.trim() && numeroOuNada(peso) === PESO_PADRAO[tipo]) setPeso('')
    setTipo(novo)
  }

  function enviar(e: FormEvent) {
    e.preventDefault()
    setTentou(true)
    if (erros.length || pesoLido === 'invalido') return
    const termoLimpo = texto.trim()
    const displayLimpo = display.trim() || null
    const chaveLimpa = chave || null
    if (!termo) {
      const corpo: LexiconTermIn = {
        dimension: dimensao,
        niche: ehNicho ? nichoEscolhido : null,
        key: chaveLimpa,
        lang: idioma,
        term: termoLimpo,
        display: displayLimpo,
        kind: tipo,
        weight: pesoLido,
        is_prefix: prefixo,
        collect: coleta,
        exact_phrase: fraseExata,
        verified: conferido,
      }
      criar.mutate(corpo, {
        onSuccess: (r) => {
          toast.success(`"${r.term.display || r.term.term}" entrou no dicionário`, {
            description: `Versão ${formatNumber(r.lexicon_version)}. Vale para os anúncios novos.`,
          })
          onFechar()
        },
      })
      return
    }
    const patch: LexiconTermPatch = {}
    if (termoLimpo !== (termo.display || termo.term)) patch.term = termoLimpo
    if (displayLimpo !== (termo.display ?? null) && !(displayLimpo === null && !termo.display)) patch.display = displayLimpo
    if (tipo !== termo.kind) patch.kind = tipo
    if (pesoLido !== termo.weight) patch.weight = pesoLido
    if (ehNicho && nichoEscolhido !== (termo.niche ?? '')) patch.niche = nichoEscolhido
    if (chaveLimpa !== (termo.key ?? null)) patch.key = chaveLimpa
    if (prefixo !== termo.is_prefix) patch.is_prefix = prefixo
    if (coleta !== termo.collect) patch.collect = coleta
    if (fraseExata !== termo.exact_phrase) patch.exact_phrase = fraseExata
    if (conferido !== termo.verified) patch.verified = conferido
    if (Object.keys(patch).length === 0) {
      onFechar()
      return
    }
    salvar.mutate(
      { id: termo.id, patch },
      {
        onSuccess: (r) => {
          toast.success('Termo salvo', { description: `Dicionário na versão ${formatNumber(r.lexicon_version)}.` })
          onFechar()
        },
      },
    )
  }

  return (
    <form className="grid gap-4" onSubmit={enviar} noValidate>
      <DialogHeader>
        <DialogTitle>{editando ? 'Editar termo' : 'Novo termo'}</DialogTitle>
        <DialogDescription>
          Palavra ou frase que, quando aparece no anúncio, indica o nicho ou a característica escolhida. Maiúsculas e
          acentos não importam.
        </DialogDescription>
      </DialogHeader>

      <div className="grid gap-3 sm:grid-cols-2">
        <Campo rotulo="Termo" className="sm:col-span-2">
          <Input
            autoFocus
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            placeholder="Ex.: barba falhada"
            maxLength={200}
            aria-invalid={tentou && !texto.trim()}
          />
        </Campo>
        <Campo rotulo="Nome para mostrar (opcional)" className="sm:col-span-2">
          <Input
            value={display}
            onChange={(e) => setDisplay(e.target.value)}
            placeholder="Vazio = o termo como você escreveu"
            maxLength={200}
          />
        </Campo>

        <Campo rotulo="O que ele indica">
          <Select
            value={dimensao}
            disabled={editando}
            title={editando ? 'Não dá para mudar depois de criado. Apague e crie de novo.' : undefined}
            onChange={(e) => {
              setDimensao(e.target.value)
              setChave('')
            }}
          >
            <OpcoesDe rotulos={DIMENSOES_LEXICO} />
          </Select>
        </Campo>
        {ehNicho ? (
          <Campo rotulo="Nicho">
            <Select
              value={nichoEscolhido}
              onChange={(e) => {
                setNicho(e.target.value)
                setChave('')
              }}
              aria-invalid={tentou && !nichoEscolhido}
            >
              <option value="">Escolha o nicho</option>
              <OpcoesDeNicho arvore={arvore} valorAtual={nichoEscolhido} />
            </Select>
          </Campo>
        ) : null}
        <Campo rotulo={rotuloDaChave(dimensao)}>
          <Select
            value={chave}
            onChange={(e) => setChave(e.target.value)}
            disabled={ehNicho && !nichoEscolhido}
            aria-invalid={tentou && !ehNicho && !chave}
          >
            <option value="">{ehNicho ? 'Sem subnicho' : 'Escolha'}</option>
            {chaveConhecida ? null : <option value={chave}>{rotuloChaveDaDimensao(dimensao, chave)}</option>}
            {chaves.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </Select>
        </Campo>
        <Campo rotulo="Tipo">
          <Select value={tipo} onChange={(e) => trocarTipo(e.target.value)}>
            <OpcoesDe rotulos={TIPOS_TERMO} />
          </Select>
        </Campo>
        <Campo rotulo="Idioma">
          <Select value={idioma} onChange={(e) => setIdioma(e.target.value)}>
            <OpcoesDe rotulos={IDIOMAS} />
          </Select>
        </Campo>
        <Campo rotulo="Peso (0 a 2, opcional)">
          <Input
            type="number"
            inputMode="decimal"
            step="0.1"
            min={0}
            max={2}
            value={peso}
            onChange={(e) => setPeso(e.target.value)}
            placeholder={`Padrão do tipo: ${(PESO_PADRAO[tipo] ?? 0.6).toLocaleString('pt-BR')}`}
            aria-invalid={tentou && pesoLido === 'invalido'}
          />
        </Campo>
      </div>

      <fieldset className="grid gap-2 rounded-md border p-3">
        <legend className="px-1 text-xs font-medium text-muted-foreground">Opções</legend>
        <label className="flex items-start gap-2 text-sm">
          <Checkbox checked={coleta} onChange={(e) => setColeta(e.target.checked)} className="mt-0.5" />
          <span>
            Usar também como palavra de coleta
            <span className="block text-xs text-muted-foreground">É buscado na Biblioteca de Anúncios todo dia.</span>
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <Checkbox checked={fraseExata} onChange={(e) => setFraseExata(e.target.checked)} className="mt-0.5" />
          <span>
            Só a frase exata
            <span className="block text-xs text-muted-foreground">As palavras precisam vir juntas e nesta ordem.</span>
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <Checkbox checked={prefixo} onChange={(e) => setPrefixo(e.target.checked)} className="mt-0.5" />
          <span>
            Vale como começo de palavra
            <span className="block text-xs text-muted-foreground">"emagrec" bate com emagrecer, emagrecimento…</span>
          </span>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <Checkbox checked={conferido} onChange={(e) => setConferido(e.target.checked)} className="mt-0.5" />
          <span>Conferido por mim</span>
        </label>
      </fieldset>

      {tentou && erros.length ? (
        <ul role="alert" className="list-disc space-y-0.5 pl-5 text-sm text-perigo">
          {erros.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      ) : null}
      <ErroDoFormulario error={mutacao.error} padrao="Não consegui salvar o termo. Tente de novo." />

      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onFechar}>
          Cancelar
        </Button>
        <Button type="submit" loading={mutacao.isPending} disabled={mutacao.isPending}>
          {mutacao.isPending ? 'Salvando…' : editando ? 'Salvar' : 'Criar termo'}
        </Button>
      </DialogFooter>
    </form>
  )
}

function AbaTermos({ arvore }: { arvore: LexiconTreeOut | undefined }) {
  const [f, setF] = useState<FiltrosTermos>(FILTROS_TERMOS)
  const params = useMemo(() => paramsDosTermos(f), [f])
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useLexiconTerms(params)
  const mudarAtivo = useUpdateLexiconTerm()
  const apagar = useDeleteLexiconTerm()
  const [formulario, setFormulario] = useState<{ aberto: boolean; termo: LexiconTerm | null }>({
    aberto: false,
    termo: null,
  })
  const [apagando, setApagando] = useState<LexiconTerm | null>(null)
  const [confirmarApagar, setConfirmarApagar] = useState(false)

  const mudar = useCallback((patch: Partial<FiltrosTermos>) => {
    setF((atual) => ({ ...atual, ...patch, page: patch.page ?? 1 }))
  }, [])
  const buscar = useCallback((q: string) => mudar({ q }), [mudar])
  const temFiltro = JSON.stringify({ ...f, page: 1 }) !== JSON.stringify(FILTROS_TERMOS)

  const alternarAtivo = useCallback(
    (t: LexiconTerm, ativo: boolean) => {
      mudarAtivo.mutate(
        { id: t.id, patch: { active: ativo } },
        {
          onSuccess: () => toast.success(ativo ? 'Termo ligado.' : 'Termo desligado.'),
          onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui mudar o termo. Tente de novo.')),
        },
      )
    },
    [mudarAtivo],
  )
  const editar = useCallback((t: LexiconTerm) => setFormulario({ aberto: true, termo: t }), [])
  const pedirApagar = useCallback((t: LexiconTerm) => {
    setApagando(t)
    setConfirmarApagar(true)
  }, [])

  function confirmarApagamento() {
    if (!apagando) return
    apagar.mutate(apagando.id, {
      onSuccess: (r) => {
        setConfirmarApagar(false)
        toast.success(r.deactivated ? 'Termo desligado (faz parte do dicionário inicial).' : 'Termo apagado.')
      },
      onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui apagar o termo. Tente de novo.')),
    })
  }

  const daSemente = apagando?.source === 'semente'
  const mudandoId = mudarAtivo.isPending ? mudarAtivo.variables?.id : undefined

  return (
    <div className="grid min-w-0 gap-3">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <BuscaDeTermo valor={f.q} onChange={buscar} />
        <Button onClick={() => setFormulario({ aberto: true, termo: null })}>
          <Plus weight="bold" className="size-4" aria-hidden="true" />
          Novo termo
        </Button>
      </div>

      <div className="grid min-w-0 grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-7">
        <Campo rotulo="O que indica">
          <Select value={f.dimension} onChange={(e) => mudar({ dimension: e.target.value, niche: '' })}>
            <option value="">Tudo</option>
            <OpcoesDe rotulos={DIMENSOES_LEXICO} />
          </Select>
        </Campo>
        {!f.dimension || f.dimension === 'nicho' ? (
          <Campo rotulo="Nicho">
            <Select value={f.niche} onChange={(e) => mudar({ niche: e.target.value })}>
              <option value="">Todos os nichos</option>
              <OpcoesDeNicho arvore={arvore} valorAtual={f.niche} />
            </Select>
          </Campo>
        ) : null}
        <Campo rotulo="Tipo">
          <Select value={f.kind} onChange={(e) => mudar({ kind: e.target.value })}>
            <option value="">Todos</option>
            <OpcoesDe rotulos={TIPOS_TERMO} />
          </Select>
        </Campo>
        <Campo rotulo="Idioma">
          <Select value={f.lang} onChange={(e) => mudar({ lang: e.target.value })}>
            <option value="">Todos</option>
            <OpcoesDe rotulos={IDIOMAS} />
          </Select>
        </Campo>
        <Campo rotulo="Origem">
          <Select value={f.source} onChange={(e) => mudar({ source: e.target.value })}>
            <option value="">Todas</option>
            <OpcoesDe rotulos={ORIGENS_TERMO} chaves={ORIGENS_DO_TERMO} />
          </Select>
        </Campo>
        <Campo rotulo="Situação">
          <Select value={f.active} onChange={(e) => mudar({ active: e.target.value as FiltrosTermos['active'] })}>
            <option value="">Ligados e desligados</option>
            <option value="sim">Só ligados</option>
            <option value="nao">Só desligados</option>
          </Select>
        </Campo>
        <Campo rotulo="Coleta">
          <Select value={f.collect} onChange={(e) => mudar({ collect: e.target.value as FiltrosTermos['collect'] })}>
            <option value="">Todos</option>
            <option value="sim">Só palavras de coleta</option>
            <option value="nao">Fora da coleta</option>
          </Select>
        </Campo>
      </div>

      <LinhaDoTotal total={data?.total} singular="termo" plural="termos" pendente={isPlaceholderData}>
        {temFiltro ? (
          <Button variant="ghost" size="sm" onClick={() => setF(FILTROS_TERMOS)}>
            <X weight="bold" className="size-4" aria-hidden="true" />
            Limpar filtros
          </Button>
        ) : null}
      </LinhaDoTotal>

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={6} rotulo="Carregando os termos…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="o dicionário" />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={BookOpenText}
              title={temFiltro ? 'Nenhum termo com esses filtros' : 'O dicionário está vazio'}
              description={
                temFiltro
                  ? 'Tente tirar algum filtro ou buscar outra palavra.'
                  : 'Crie o primeiro termo ou aceite sugestões da aba Sugestões.'
              }
              action={
                temFiltro ? (
                  <Button variant="outline" onClick={() => setF(FILTROS_TERMOS)}>
                    Limpar filtros
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <FilterPending pending={isPlaceholderData}>
              <Stagger className="grid gap-2" itemClassName="grid min-w-0">
                {data.items.map((t) => (
                  <CartaoTermo
                    key={t.id}
                    t={t}
                    mudandoAtivo={mudandoId === t.id}
                    onAtivo={alternarAtivo}
                    onEditar={editar}
                    onApagar={pedirApagar}
                  />
                ))}
              </Stagger>
              <div className="mt-4">
                <Pagination
                  page={data.page}
                  pageSize={data.page_size}
                  total={data.total}
                  onChange={(page) => mudar({ page })}
                />
              </div>
            </FilterPending>
          )
        }
      </SkeletonSwap>

      <Dialog open={formulario.aberto} onOpenChange={(aberto) => setFormulario((atual) => ({ ...atual, aberto }))}>
        <DialogContent className="max-w-xl">
          {formulario.aberto ? (
            <FormularioTermo
              key={formulario.termo?.id ?? 'novo'}
              termo={formulario.termo}
              arvore={arvore}
              onFechar={() => setFormulario((atual) => ({ ...atual, aberto: false }))}
            />
          ) : null}
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={confirmarApagar}
        onOpenChange={setConfirmarApagar}
        title={daSemente ? 'Desligar este termo?' : 'Apagar este termo?'}
        description={
          apagando
            ? daSemente
              ? `"${apagando.display || apagando.term}" faz parte do dicionário inicial, então ele será só desligado. Dá para ligar de novo depois.`
              : `"${apagando.display || apagando.term}" sai do dicionário. Isso não tem volta.`
            : ''
        }
        confirmLabel={daSemente ? 'Desligar' : 'Apagar'}
        destructive={!daSemente}
        pending={apagar.isPending}
        onConfirm={confirmarApagamento}
      />
    </div>
  )
}

// ------------------------------------------------------------------ aba Sugestões

interface FiltrosSugestoes {
  status: LexiconSuggestionStatus | 'todas'
  niche: string
  origin: string
  page: number
}

const FILTROS_SUGESTOES: FiltrosSugestoes = { status: 'pendente', niche: '', origin: '', page: 1 }

const CartaoSugestao = memo(function CartaoSugestao({
  s,
  recusando,
  onAceitar,
  onRecusar,
}: {
  s: LexiconSuggestion
  recusando: boolean
  onAceitar: (s: LexiconSuggestion) => void
  onRecusar: (s: LexiconSuggestion) => void
}) {
  const st = ETIQUETA_STATUS_SUGESTAO[s.status] ?? { label: humanizar(s.status), tom: 'neutro' as const }
  const exemplos = s.examples.slice(0, 6)
  return (
    <article className="grid min-w-0 gap-2.5 rounded-lg border bg-card p-3 shadow-sm">
      <div className="flex min-w-0 flex-wrap items-start justify-between gap-2">
        <div className="grid min-w-0 gap-1">
          <h3 className="min-w-0 break-words text-sm font-semibold">"{s.display || s.term}"</h3>
          <div className="flex min-w-0 flex-wrap items-center gap-1">
            {s.niche_guess ? <Etiqueta tom="primario">{rotuloNicho(s.niche_guess)}</Etiqueta> : null}
            {s.key_guess ? <Etiqueta tom="primario">{rotuloSubnicho(s.key_guess)}</Etiqueta> : null}
            {s.kind_guess ? <Etiqueta>{TIPOS_TERMO[s.kind_guess] ?? humanizar(s.kind_guess)}</Etiqueta> : null}
            {s.lang ? <Etiqueta>{IDIOMAS[s.lang] ?? s.lang}</Etiqueta> : null}
            <span className="text-2xs text-muted-foreground">{ORIGENS_TERMO[s.origin] ?? humanizar(s.origin)}</span>
          </div>
        </div>
        <Etiqueta tom={st.tom}>{st.label}</Etiqueta>
      </div>

      <div className="grid grid-cols-3 gap-2 sm:max-w-md">
        <Numero rotulo="criativos" valor={formatNumber(s.support)} />
        <Numero rotulo="anunciantes" valor={formatNumber(s.pages)} />
        <Numero
          rotulo="mais comum no nicho"
          valor={typeof s.lift === 'number' ? `${s.lift.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}×` : '—'}
          title="Quantas vezes o termo aparece mais nos anúncios do nicho do que nos outros."
        />
      </div>

      <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-muted-foreground">
        {s.countries.length ? <CountryTags codes={s.countries} max={5} /> : null}
        {exemplos.length ? (
          <span className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-0.5">
            Exemplos:
            {exemplos.map((id) => (
              <Link
                key={id}
                to={`/criativos/${id}`}
                className="rounded font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                #{id}
              </Link>
            ))}
          </span>
        ) : null}
      </div>

      {s.status === 'pendente' ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => onAceitar(s)}>
            <Check weight="bold" className="size-4" aria-hidden="true" />
            Aceitar
          </Button>
          <Button size="sm" variant="outline" onClick={() => onRecusar(s)} disabled={recusando}>
            <X weight="bold" className="size-4" aria-hidden="true" />
            {recusando ? 'Recusando…' : 'Recusar'}
          </Button>
        </div>
      ) : s.decided_at ? (
        <p className="text-xs text-muted-foreground">
          {s.status === 'aceita' ? 'Aceita' : 'Recusada'} em {formatDate(s.decided_at)}
        </p>
      ) : null}
    </article>
  )
})

function FormularioAceite({
  s,
  arvore,
  onFechar,
}: {
  s: LexiconSuggestion
  arvore: LexiconTreeOut | undefined
  onFechar: () => void
}) {
  const aceitar = useAcceptSuggestion()
  const [nichoEscolhido, setNicho] = useState(s.niche_guess ?? '')
  const [chave, setChave] = useState(s.key_guess ?? '')
  const [tipo, setTipo] = useState(s.kind_guess ?? 'medio')
  const [idioma, setIdioma] = useState(s.lang ?? 'pt')
  const [display, setDisplay] = useState(s.display ?? s.term)
  const [coleta, setColeta] = useState(false)
  const [tentou, setTentou] = useState(false)
  const chaves = chavesDaDimensao('nicho', nichoEscolhido)
  const chaveConhecida = !chave || chaves.some((c) => c.value === chave)

  function enviar(e: FormEvent) {
    e.preventDefault()
    setTentou(true)
    if (!nichoEscolhido) return
    aceitar.mutate(
      {
        id: s.id,
        body: {
          dimension: 'nicho',
          niche: nichoEscolhido,
          key: chave || null,
          kind: tipo,
          lang: idioma,
          display: display.trim() || null,
          collect: coleta,
        },
      },
      {
        onSuccess: (r) => {
          if (r.term) {
            toast.success(`"${r.term.display || r.term.term}" entrou no dicionário`, {
              description: `Versão ${formatNumber(r.lexicon_version)}. Vale para os anúncios novos.`,
            })
          } else {
            toast.success('Sugestão aceita', { description: 'O termo já existia no dicionário; nada mudou nele.' })
          }
          onFechar()
        },
      },
    )
  }

  return (
    <form className="grid gap-4" onSubmit={enviar} noValidate>
      <DialogHeader>
        <DialogTitle>Aceitar "{s.display || s.term}"</DialogTitle>
        <DialogDescription>
          O termo entra no dicionário com o que você escolher aqui. O palpite da mineração já vem preenchido.
        </DialogDescription>
      </DialogHeader>

      <div className="grid gap-3 sm:grid-cols-2">
        <Campo rotulo="Nicho">
          <Select
            value={nichoEscolhido}
            onChange={(e) => {
              setNicho(e.target.value)
              setChave('')
            }}
            aria-invalid={tentou && !nichoEscolhido}
          >
            <option value="">Escolha o nicho</option>
            <OpcoesDeNicho arvore={arvore} valorAtual={nichoEscolhido} />
          </Select>
        </Campo>
        <Campo rotulo="Subnicho (opcional)">
          <Select value={chave} onChange={(e) => setChave(e.target.value)} disabled={!nichoEscolhido}>
            <option value="">Sem subnicho</option>
            {chaveConhecida ? null : <option value={chave}>{rotuloSubnicho(chave)}</option>}
            {chaves.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </Select>
        </Campo>
        <Campo rotulo="Tipo">
          <Select value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <OpcoesDe rotulos={TIPOS_TERMO} />
          </Select>
        </Campo>
        <Campo rotulo="Idioma">
          <Select value={idioma} onChange={(e) => setIdioma(e.target.value)}>
            <OpcoesDe rotulos={IDIOMAS} />
          </Select>
        </Campo>
        <Campo rotulo="Nome para mostrar" className="sm:col-span-2">
          <Input value={display} onChange={(e) => setDisplay(e.target.value)} maxLength={200} />
        </Campo>
      </div>

      <label className="flex items-start gap-2 text-sm">
        <Checkbox checked={coleta} onChange={(e) => setColeta(e.target.checked)} className="mt-0.5" />
        <span>
          Usar também como palavra de coleta
          <span className="block text-xs text-muted-foreground">É buscado na Biblioteca de Anúncios todo dia.</span>
        </span>
      </label>

      {tentou && !nichoEscolhido ? (
        <p role="alert" className="text-sm text-perigo">
          Escolha o nicho.
        </p>
      ) : null}
      <ErroDoFormulario error={aceitar.error} padrao="Não consegui aceitar a sugestão. Tente de novo." />

      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onFechar}>
          Cancelar
        </Button>
        <Button type="submit" loading={aceitar.isPending} disabled={aceitar.isPending}>
          {aceitar.isPending ? 'Aceitando…' : 'Aceitar'}
        </Button>
      </DialogFooter>
    </form>
  )
}

function AbaSugestoes({ arvore }: { arvore: LexiconTreeOut | undefined }) {
  const [f, setF] = useState<FiltrosSugestoes>(FILTROS_SUGESTOES)
  const params = useMemo<LexiconSuggestionsParams>(() => {
    const p: LexiconSuggestionsParams = { status: f.status, page: f.page, page_size: POR_PAGINA }
    if (f.niche) p.niche = f.niche
    if (f.origin) p.origin = f.origin
    return p
  }, [f])
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useLexiconSuggestions(params)
  const recusar = useRejectSuggestion()
  const [aceitando, setAceitando] = useState<LexiconSuggestion | null>(null)
  const [aceiteAberto, setAceiteAberto] = useState(false)

  const mudar = useCallback((patch: Partial<FiltrosSugestoes>) => {
    setF((atual) => ({ ...atual, ...patch, page: patch.page ?? 1 }))
  }, [])
  const temFiltro = !!(f.niche || f.origin)

  const abrirAceite = useCallback((s: LexiconSuggestion) => {
    setAceitando(s)
    setAceiteAberto(true)
  }, [])
  const recusarSugestao = useCallback(
    (s: LexiconSuggestion) => {
      recusar.mutate(s.id, {
        onSuccess: () => toast.success(`"${s.display || s.term}" recusada.`),
        onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui recusar a sugestão. Tente de novo.')),
      })
    },
    [recusar],
  )
  const recusandoId = recusar.isPending ? recusar.variables : undefined

  return (
    <div className="grid min-w-0 gap-3">
      <div className="flex min-w-0 flex-wrap items-end justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-1.5" role="group" aria-label="Situação das sugestões">
          {STATUS_SUGESTAO.map((st) => (
            <Chip key={st.value} ativo={f.status === st.value} onClick={() => mudar({ status: st.value })}>
              {st.label}
            </Chip>
          ))}
        </div>
        <div className="grid min-w-0 grid-cols-2 gap-2 sm:w-[28rem]">
          <Campo rotulo="Nicho">
            <Select value={f.niche} onChange={(e) => mudar({ niche: e.target.value })}>
              <option value="">Todos os nichos</option>
              <OpcoesDeNicho arvore={arvore} valorAtual={f.niche} />
            </Select>
          </Campo>
          <Campo rotulo="De onde veio">
            <Select value={f.origin} onChange={(e) => mudar({ origin: e.target.value })}>
              <option value="">Todas as origens</option>
              <OpcoesDe rotulos={ORIGENS_TERMO} chaves={ORIGENS_SUGESTAO} />
            </Select>
          </Campo>
        </div>
      </div>

      <LinhaDoTotal total={data?.total} singular="sugestão" plural="sugestões" pendente={isPlaceholderData} />

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={5} rotulo="Carregando as sugestões…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="as sugestões do dicionário" />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={Lightbulb}
              title={
                temFiltro
                  ? 'Nenhuma sugestão com esses filtros'
                  : f.status === 'pendente'
                    ? 'Nenhuma sugestão esperando você'
                    : 'Nenhuma sugestão aqui'
              }
              description={
                temFiltro
                  ? 'Tente tirar o filtro de nicho ou de origem.'
                  : 'A mineração procura palavras que se repetem nos anúncios sensíveis e manda para cá. Volte depois das próximas coletas.'
              }
              action={
                temFiltro ? (
                  <Button variant="outline" onClick={() => mudar({ niche: '', origin: '' })}>
                    Limpar filtros
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <FilterPending pending={isPlaceholderData}>
              <Stagger className="grid gap-2" itemClassName="grid min-w-0">
                {data.items.map((s) => (
                  <CartaoSugestao
                    key={s.id}
                    s={s}
                    recusando={recusandoId === s.id}
                    onAceitar={abrirAceite}
                    onRecusar={recusarSugestao}
                  />
                ))}
              </Stagger>
              <div className="mt-4">
                <Pagination
                  page={data.page}
                  pageSize={data.page_size}
                  total={data.total}
                  onChange={(page) => mudar({ page })}
                />
              </div>
            </FilterPending>
          )
        }
      </SkeletonSwap>

      <Dialog open={aceiteAberto} onOpenChange={setAceiteAberto}>
        <DialogContent className="max-w-xl">
          {aceiteAberto && aceitando ? (
            <FormularioAceite key={aceitando.id} s={aceitando} arvore={arvore} onFechar={() => setAceiteAberto(false)} />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  )
}

// ------------------------------------------------------------------ aba Testar

const LIMITE_TEXTO = 20_000

function AbaTestar() {
  const testar = useTestLexicon()
  const [texto, setTexto] = useState('')
  const [url, setUrl] = useState('')
  const [idioma, setIdioma] = useState('')
  const [pagina, setPagina] = useState('')
  const [descricao, setDescricao] = useState('')

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (!texto.trim()) return
    testar.mutate({
      text: texto,
      url: url.trim() || null,
      lang: idioma || null,
      page_name: pagina.trim() || null,
      link_description: descricao.trim() || null,
    })
  }

  return (
    <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
      <form className="grid min-w-0 gap-3 rounded-lg border bg-card p-3" onSubmit={enviar} noValidate>
        <div className="grid gap-0.5">
          <h3 className="text-sm font-semibold">Testar um texto</h3>
          <p className="text-xs text-muted-foreground">
            Cole o texto de um anúncio para ver o que o dicionário acharia dele. Nada é gravado.
          </p>
        </div>
        <Campo rotulo="Texto do anúncio">
          <Textarea
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            maxLength={LIMITE_TEXTO}
            rows={8}
            placeholder="Ex.: Descubra o truque do sal azul que está ajudando homens acima dos 40…"
          />
          <span className="justify-self-end text-2xs font-normal tabular-nums">
            {formatNumber(texto.length)} de {formatNumber(LIMITE_TEXTO)}
          </span>
        </Campo>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo rotulo="Endereço da página de venda (opcional)" className="sm:col-span-2">
            <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" inputMode="url" />
          </Campo>
          <Campo rotulo="Nome do anunciante (opcional)">
            <Input value={pagina} onChange={(e) => setPagina(e.target.value)} />
          </Campo>
          <Campo rotulo="Idioma">
            <Select value={idioma} onChange={(e) => setIdioma(e.target.value)}>
              <option value="">Descobrir sozinho</option>
              <OpcoesDe rotulos={IDIOMAS} chaves={Object.keys(IDIOMAS).filter((k) => k !== '*')} />
            </Select>
          </Campo>
          <Campo rotulo="Descrição do link (opcional)" className="sm:col-span-2">
            <Input value={descricao} onChange={(e) => setDescricao(e.target.value)} />
          </Campo>
        </div>
        <ErroDoFormulario error={testar.error} padrao="Não consegui testar o texto. Tente de novo." />
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" loading={testar.isPending} disabled={!texto.trim() || testar.isPending}>
            <Flask weight="bold" className="size-4" aria-hidden="true" />
            {testar.isPending ? 'Testando…' : 'Testar'}
          </Button>
          {texto || url || pagina || descricao ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setTexto('')
                setUrl('')
                setPagina('')
                setDescricao('')
                testar.reset()
              }}
            >
              Limpar
            </Button>
          ) : null}
        </div>
      </form>

      <section className="grid min-w-0 gap-3 rounded-lg border bg-card p-3" aria-live="polite">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-sm font-semibold">Resultado</h3>
          {typeof testar.data?.lexicon_version === 'number' ? (
            <span className="text-2xs text-muted-foreground">
              dicionário versão {formatNumber(testar.data.lexicon_version)}
            </span>
          ) : null}
        </div>
        {testar.isPending ? (
          <div className="grid gap-2" role="status" aria-label="Testando o texto…">
            <Skeleton className="h-5 w-2/3" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-16 w-full" />
          </div>
        ) : testar.data ? (
          <DetalhesDaClassificacao v={vistaDoTeste(testar.data)} />
        ) : (
          <p className="text-sm text-muted-foreground">
            O resultado aparece aqui: nicho, certeza, risco, caminho da venda e os termos que bateram.
          </p>
        )}
      </section>
    </div>
  )
}

// ------------------------------------------------------------------ a visão

export function Dicionario() {
  const [aba, setAba] = useState<Aba>('termos')
  const arvore = useLexiconTree()

  if (arvore.isError && semRota(arvore.error)) {
    return <ErroDaVisao error={arvore.error} onRetry={() => void arvore.refetch()} oQue="o dicionário" />
  }

  return (
    <div className="grid min-w-0 gap-4">
      <Topo
        arvore={arvore.data}
        carregando={arvore.isPending}
        erro={arvore.isError}
        onTentarDeNovo={() => void arvore.refetch()}
      />

      <Tabs value={aba} onValueChange={(v) => setAba(v as Aba)} className="grid min-w-0 gap-3">
        <div className="max-w-full overflow-x-auto">
          <TabsList aria-label="Partes do dicionário">
            <TabsTrigger value="termos">Termos</TabsTrigger>
            <TabsTrigger value="sugestoes">Sugestões</TabsTrigger>
            <TabsTrigger value="testar">Testar texto</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="termos" className="mt-0 min-w-0">
          <AbaTermos arvore={arvore.data} />
        </TabsContent>
        <TabsContent value="sugestoes" className="mt-0 min-w-0">
          <AbaSugestoes arvore={arvore.data} />
        </TabsContent>
        <TabsContent value="testar" className="mt-0 min-w-0">
          <AbaTestar />
        </TabsContent>
      </Tabs>
    </div>
  )
}
