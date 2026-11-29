import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowsClockwise, Eye, Power, Sparkle, Target, Warning } from '@phosphor-icons/react'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { JobButton } from '@/components/common/JobButton'
import { VisaoDoVideo } from '@/components/creative/VisaoDoVideo'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { SituacaoIa } from '@/hooks/useAiStatus'
import { blocosDaEstrutura, corDoBloco } from '@/lib/anatomy'
import { formatClock, formatDateTime, formatUsd } from '@/lib/format'
import type { Anatomy, CreativeAnalysis, MediaItem } from '@/lib/types'
import { cn } from '@/lib/utils'

const AVISO = 'A anatomia vem da transcrição, do texto do anúncio e da página de venda, sem ver o vídeo. O visual fica no bloco “O que aparece no vídeo”, acima.'

interface AnatomyTabProps {
  creativeId: number
  media: MediaItem[] | null
  analysis: CreativeAnalysis | null
  situacaoIa: SituacaoIa
  analisando: boolean
  /** Pedido em andamento na API (antes de a tarefa entrar na fila). */
  enfileirando: boolean
  onAnalisar: (force: boolean) => Promise<boolean>
  /** Pula o vídeo para o instante. Devolve false se não há vídeo para tocar. */
  onSeek: (segundos: number) => boolean
}

const texto = (v: string | null | undefined) => (v && v.trim() ? v.trim() : null)
const lista = (v: string[] | null | undefined) => (v ?? []).map((x) => x?.trim()).filter(Boolean) as string[]

function Campo({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{rotulo}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  )
}

function Lista({ itens }: { itens: string[] }) {
  return (
    <ul className="grid list-disc gap-1 pl-5 text-sm">
      {itens.map((it, i) => (
        <li key={i}>{it}</li>
      ))}
    </ul>
  )
}

function Secao({ titulo, children, className }: { titulo: string; children: ReactNode; className?: string }) {
  return (
    <Card className={className}>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{titulo}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3">{children}</CardContent>
    </Card>
  )
}

function LinhaDoTempo({ a, onSeek }: { a: Anatomy; onSeek: (s: number) => boolean }) {
  const { blocos } = blocosDaEstrutura(a.estrutura)
  const [aberto, setAberto] = useState<number | null>(null)
  if (blocos.length === 0) return null
  const sel = aberto !== null ? blocos[aberto] : null
  return (
    <Secao titulo="Estrutura do vídeo, bloco a bloco">
      <p className="text-xs text-muted-foreground">
        O tamanho de cada bloco é proporcional ao tempo dele. Clique para ver o que acontece e pular o vídeo até lá.
      </p>
      <ol className="flex w-full gap-0.5" aria-label="Linha do tempo da estrutura">
        {blocos.map((b, i) => (
          <li key={i} style={{ flexGrow: b.duracao, flexBasis: 0 }} className="min-w-7">
            <button
              type="button"
              onClick={() => {
                setAberto(i)
                onSeek(b.inicio_s)
              }}
              title={`${b.bloco}: ${formatClock(b.inicio_s)} a ${formatClock(b.fim_s)}`}
              aria-pressed={aberto === i}
              className={cn(
                'flex h-12 w-full flex-col items-start justify-center overflow-hidden rounded px-1.5 text-left text-2xs font-semibold leading-tight transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                corDoBloco(b.bloco),
                aberto !== null && aberto !== i && 'opacity-60',
              )}
            >
              <span className="w-full truncate">{b.bloco}</span>
              <span className="font-normal opacity-80">{formatClock(b.inicio_s)}</span>
            </button>
          </li>
        ))}
      </ol>
      <div className="flex justify-between text-2xs text-muted-foreground">
        <span>{formatClock(blocos[0].inicio_s)}</span>
        <span>{formatClock(blocos[blocos.length - 1].fim_s)}</span>
      </div>
      {sel ? (
        <div className="rounded-md border bg-muted/40 p-3 text-sm">
          <p className="font-medium">
            {sel.bloco}{' '}
            <span className="font-normal text-muted-foreground">
              · {formatClock(sel.inicio_s)} a {formatClock(sel.fim_s)}
            </span>
          </p>
          {texto(sel.o_que_acontece) ? <p className="mt-1">{sel.o_que_acontece}</p> : null}
          <Button variant="outline" size="sm" className="mt-2" onClick={() => onSeek(sel.inicio_s)}>
            Ir para {formatClock(sel.inicio_s)} no vídeo
          </Button>
        </div>
      ) : null}
    </Secao>
  )
}

function Conteudo({ a, onSeek }: { a: Anatomy; onSeek: (s: number) => boolean }) {
  const gancho = a.gancho
  const oferta = a.oferta
  const provas = lista(a.prova)
  const objecoes = lista(a.objecoes_tratadas)
  const modelar = lista(a.o_que_modelar)
  const alertas = lista(a.alertas)
  const bonus = lista(oferta?.bonus)
  const temOferta = !!(texto(oferta?.preco) || bonus.length || texto(oferta?.garantia) || texto(oferta?.urgencia))
  const campos: [string, string | null][] = [
    ['Ângulo', texto(a.angulo)],
    ['Público', texto(a.publico)],
    ['Nível de consciência', texto(a.nivel_consciencia)],
    ['Dor principal', texto(a.dor_principal)],
    ['Promessa', texto(a.promessa)],
    ['Chamada para ação', texto(a.chamada)],
  ]

  return (
    <div className="grid gap-4">
      {texto(a.resumo) || texto(a.formato) ? (
        <Secao titulo="Resumo">
          {texto(a.resumo) ? <p className="text-sm">{a.resumo}</p> : null}
          <div className="flex flex-wrap gap-2">
            {texto(a.formato) ? <Badge variant="secondary">Formato: {a.formato}</Badge> : null}
            {texto(a.idioma_original) ? <Badge variant="outline">Idioma original: {a.idioma_original}</Badge> : null}
          </div>
        </Secao>
      ) : null}

      {gancho && (texto(gancho.texto) || texto(gancho.tipo) || texto(gancho.por_que_funciona)) ? (
        <Secao titulo="Gancho" className="border-aviso/40">
          {texto(gancho.texto) ? (
            <blockquote className="border-l-2 border-aviso pl-3 text-base font-medium">“{gancho.texto}”</blockquote>
          ) : null}
          {texto(gancho.tipo) ? (
            <div>
              <Badge variant="warning">{gancho.tipo}</Badge>
            </div>
          ) : null}
          {texto(gancho.por_que_funciona) ? (
            <Campo rotulo="Por que funciona">{gancho.por_que_funciona}</Campo>
          ) : null}
        </Secao>
      ) : null}

      {campos.some(([, v]) => v) ? (
        <Secao titulo="Estratégia">
          <dl className="grid gap-3 sm:grid-cols-2">
            {campos.map(([rotulo, valor]) => (valor ? <Campo key={rotulo} rotulo={rotulo}>{valor}</Campo> : null))}
          </dl>
        </Secao>
      ) : null}

      {provas.length > 0 || objecoes.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2">
          {provas.length > 0 ? (
            <Secao titulo="Provas usadas">
              <Lista itens={provas} />
            </Secao>
          ) : null}
          {objecoes.length > 0 ? (
            <Secao titulo="Objeções tratadas">
              <Lista itens={objecoes} />
            </Secao>
          ) : null}
        </div>
      ) : null}

      {temOferta ? (
        <Secao titulo="Oferta">
          <dl className="grid gap-3 sm:grid-cols-2">
            {texto(oferta?.preco) ? <Campo rotulo="Preço">{oferta?.preco}</Campo> : null}
            {texto(oferta?.garantia) ? <Campo rotulo="Garantia">{oferta?.garantia}</Campo> : null}
            {texto(oferta?.urgencia) ? <Campo rotulo="Urgência">{oferta?.urgencia}</Campo> : null}
          </dl>
          {bonus.length > 0 ? (
            <div className="grid gap-1">
              <p className="text-xs font-medium text-muted-foreground">Bônus</p>
              <Lista itens={bonus} />
            </div>
          ) : null}
        </Secao>
      ) : null}

      <LinhaDoTempo a={a} onSeek={onSeek} />

      {modelar.length > 0 ? (
        <Secao titulo="O que vale modelar" className="border-success/40">
          <ul className="grid gap-1.5 text-sm">
            {modelar.map((m, i) => (
              <li key={i} className="flex gap-2">
                <Target weight="duotone" className="mt-0.5 size-4 shrink-0 text-success" />
                <span>{m}</span>
              </li>
            ))}
          </ul>
        </Secao>
      ) : null}

      {alertas.length > 0 ? (
        <Card className="border-aviso/50 bg-aviso/5">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <Warning weight="duotone" className="size-4 text-aviso" />
              Alertas de política
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Lista itens={alertas} />
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}

export function AnatomyTab({ creativeId, media, analysis, situacaoIa, analisando, enfileirando, onAnalisar, onSeek }: AnatomyTabProps) {
  const [confirmando, setConfirmando] = useState(false)
  const anatomia = analysis?.anatomy ?? null
  const iaBloqueada = situacaoIa === 'desligada' || situacaoIa === 'teto'

  const aviso = (
    <p className="flex items-start gap-2 rounded-md border bg-muted/40 px-3 py-2 text-sm">
      <Eye weight="duotone" className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
      <span>{AVISO}</span>
    </p>
  )

  const visao = <VisaoDoVideo creativeId={creativeId} media={media} onSeek={onSeek} />

  if (!anatomia) {
    return (
      <div className="grid gap-4">
        {visao}
        {aviso}
        {iaBloqueada ? (
          <EmptyState
            icon={Power}
            title={situacaoIa === 'teto' ? 'Teto mensal de IA atingido' : 'IA desligada'}
            description={
              situacaoIa === 'teto'
                ? 'O gasto do mês chegou ao limite que você definiu. Aumente o teto em Configurações para analisar mais anúncios.'
                : 'Para analisar anúncios, adicione a chave da IA em Configurações. Enquanto isso, o restante da tela funciona normalmente.'
            }
            action={
              <Button asChild>
                <Link to="/config">Abrir Configurações</Link>
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={Sparkle}
            title="Este anúncio ainda não foi analisado"
            description="A IA monta a anatomia do anúncio: gancho, promessa, provas, oferta e a estrutura bloco a bloco. Cada análise custa uns poucos centavos."
            action={
              <JobButton
                busy={analisando}
                kind="analyze_creative"
                onRun={() => onAnalisar(false)}
              >
                <Sparkle weight="duotone" />
                Analisar com IA
              </JobButton>
            }
          />
        )}
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      {visao}
      {aviso}
      <Conteudo a={anatomia} onSeek={onSeek} />

      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
        <p className="text-xs text-muted-foreground">
          {analysis?.model ? `Modelo: ${analysis.model}` : null}
          {analysis?.model ? ' · ' : null}
          Custo: {formatUsd(analysis?.cost_usd ?? 0)}
          {analysis?.analyzed_at ? ` · analisado em ${formatDateTime(analysis.analyzed_at)}` : null}
        </p>
        {iaBloqueada ? (
          <Button asChild variant="outline" size="sm">
            <Link to="/config">{situacaoIa === 'teto' ? 'Teto atingido: ajustar em Configurações' : 'IA desligada: ver Configurações'}</Link>
          </Button>
        ) : (
          <JobButton
            variant="outline"
            size="sm"
            busy={analisando}
            kind="analyze_creative"
            onRun={async () => setConfirmando(true)}
            disabled={enfileirando}
          >
            <ArrowsClockwise weight="duotone" />
            Analisar de novo
          </JobButton>
        )}
      </div>

      <ConfirmDialog
        open={confirmando}
        onOpenChange={setConfirmando}
        title="Analisar de novo?"
        description="A IA lê o anúncio outra vez e substitui a anatomia atual. Isso gera um novo custo, de alguns centavos."
        confirmLabel="Analisar de novo"
        pending={enfileirando}
        onConfirm={async () => {
          const ok = await onAnalisar(true)
          if (ok) setConfirmando(false)
        }}
      />
    </div>
  )
}
