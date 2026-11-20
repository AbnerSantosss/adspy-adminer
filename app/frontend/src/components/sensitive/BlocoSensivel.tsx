import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, FirstAidKit, ProhibitInset } from '@phosphor-icons/react'
import { Etiqueta } from '@/components/sensitive/Comuns'
import { CorrecaoSensivel } from '@/components/sensitive/RodapeSensivel'
import { BotaoRoteiroConforme } from '@/components/sensitive/RoteiroConforme'
import { BandeirasDeRisco, Certeza, SeloDisfarce } from '@/components/sensitive/SensitiveBits'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDateTime } from '@/lib/format'
import {
  FORMATOS,
  FUNIS,
  FUNIS_AJUDA,
  GANCHOS,
  humanizar,
  METODOS,
  nichoESubnicho,
  OFERTAS,
  porcentoDaCerteza,
  PUBLICOS,
  ROTULO_NIVEL,
  rotuloCampo,
  rotuloChaveDaDimensao,
  rotuloConceito,
  rotuloNicho,
  STATUS_SENSIVEL,
  termosQueBateram,
  TIPOS_TERMO,
  TOM_STATUS,
  vistaDoBloco,
  type ClassificacaoVista,
} from '@/lib/sensitive'
import type { CreativeSensitiveBlock, SensitiveMatch } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Classificação sensível por inteiro: nicho, certeza, risco, "não modelar", caminho da venda,
 * formatos, ganchos, ofertas, público, ingredientes, mecanismos e os termos que bateram.
 * `DetalhesDaClassificacao` serve ao dossiê do criativo e ao teste de texto do dicionário.
 * Ver [[plano-v5-nichos-sensiveis]] e [[dicionario-nichos-sensiveis]].
 */

function Linha({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="grid min-w-0 gap-1 sm:grid-cols-[9rem_minmax(0,1fr)] sm:gap-3">
      <dt className="text-xs font-medium text-muted-foreground sm:pt-0.5">{rotulo}</dt>
      <dd className="flex min-w-0 flex-wrap items-center gap-1">{children}</dd>
    </div>
  )
}

function Etiquetas({ itens, rotulos }: { itens: string[]; rotulos?: Record<string, string> }) {
  return (
    <>
      {itens.map((x) => (
        <Etiqueta key={x}>{rotulos?.[x] ?? humanizar(x)}</Etiqueta>
      ))}
    </>
  )
}

/** Um termo que bateu: o texto, onde bateu e o que ele indica. */
function TermoQueBateu({ m }: { m: SensitiveMatch }) {
  const negativo = m.kind === 'negativo'
  const indica =
    m.dimension === 'nicho'
      ? [rotuloNicho(m.niche), m.key ? rotuloChaveDaDimensao('nicho', m.key) : ''].filter(Boolean).join(' · ')
      : m.dimension
        ? rotuloChaveDaDimensao(m.dimension, m.key) || humanizar(m.dimension)
        : ''
  const tipo = m.kind ? (TIPOS_TERMO[m.kind] ?? humanizar(m.kind)) : m.field === 'ia' ? 'sugerido pela IA' : 'sem tipo'
  return (
    <li
      className={cn(
        'flex min-w-0 flex-wrap items-baseline gap-x-1.5 gap-y-0.5 rounded-md border px-2 py-1 text-xs',
        negativo ? 'border-perigo/30 bg-perigo/5' : 'bg-muted/30',
      )}
      title={`Tipo: ${tipo}. Peso ${m.weight.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}.`}
    >
      <span className={cn('font-semibold', negativo && 'text-perigo line-through decoration-perigo/60')}>"{m.term}"</span>
      <span className="text-muted-foreground">em {rotuloCampo(m.field)}</span>
      {indica ? <span className="text-muted-foreground">→ {indica}</span> : null}
      {negativo ? <span className="font-medium text-perigo">(tira do nicho)</span> : null}
      {m.via_deobfuscation ? <span className="font-medium text-aviso">(escrita disfarçada)</span> : null}
    </li>
  )
}

/** Detalhes de uma classificação (do criativo ou do teste de texto). */
export function DetalhesDaClassificacao({ v, className }: { v: ClassificacaoVista; className?: string }) {
  const termos = termosQueBateram(v.matched, 24)
  const fora = v.status === 'fora'
  const caracteristicas: { rotulo: string; itens: string[]; rotulos?: Record<string, string>; conceito?: boolean }[] = [
    { rotulo: 'Formato', itens: v.formats, rotulos: FORMATOS },
    { rotulo: 'Gancho', itens: v.hooks, rotulos: GANCHOS },
    { rotulo: 'Oferta', itens: v.offer_flags, rotulos: OFERTAS },
    { rotulo: 'Público', itens: v.audience, rotulos: PUBLICOS },
    { rotulo: 'Ingredientes', itens: v.ingredients },
    { rotulo: 'Mecanismos e produtos', itens: v.concepts, conceito: true },
  ]

  return (
    <div className={cn('grid min-w-0 gap-4', className)}>
      <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1.5">
        <Etiqueta tom={TOM_STATUS[v.status] ?? 'neutro'}>{STATUS_SENSIVEL[v.status] ?? humanizar(v.status)}</Etiqueta>
        <p className="min-w-0 text-base font-semibold leading-snug">
          {fora ? 'Fora dos nichos sensíveis' : nichoESubnicho(v)}
        </p>
        <span className="text-sm tabular-nums text-muted-foreground">{porcentoDaCerteza(v.score)} de certeza</span>
        {v.obfuscated ? <SeloDisfarce /> : null}
      </div>

      {v.do_not_model ? (
        <div className="grid gap-1.5 rounded-md border border-perigo/30 bg-perigo/10 px-3 py-2.5 text-sm">
          <p className="flex items-center gap-1.5 font-semibold text-perigo">
            <ProhibitInset weight="bold" className="size-4" aria-hidden="true" />
            Não modelar
          </p>
          {v.motivos.length ? (
            <ul className="list-disc space-y-0.5 pl-5 marker:text-perigo">
              {v.motivos.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          ) : (
            <p>Tem uma bandeira de risco grave.</p>
          )}
        </div>
      ) : null}

      <dl className="grid min-w-0 gap-3">
        {v.outrosNichos.length ? (
          <Linha rotulo="Também parece">
            {v.outrosNichos.map((n) => (
              <Etiqueta key={n.niche} tom="primario">
                {rotuloNicho(n.niche)}
                {typeof n.score === 'number' ? ` · ${porcentoDaCerteza(n.score)}` : ''}
              </Etiqueta>
            ))}
          </Linha>
        ) : null}

        <Linha rotulo="Risco">
          {v.reg_risk ? (
            <span className="mr-1 text-sm">{ROTULO_NIVEL[v.reg_risk].replace(/^r/, 'R')}</span>
          ) : (
            <span className="mr-1 text-sm text-muted-foreground">Sem bandeira de risco</span>
          )}
          <BandeirasDeRisco flags={v.risk_flags} max={12} />
        </Linha>

        <Linha rotulo="Caminho da venda">
          {v.funnel_type ? (
            <Etiqueta tom="info" title={FUNIS_AJUDA[v.funnel_type]}>
              {FUNIS[v.funnel_type] ?? humanizar(v.funnel_type)}
            </Etiqueta>
          ) : (
            <span className="text-sm text-muted-foreground">Ainda não identificado</span>
          )}
          {v.funnel_signals.length ? (
            <span className="w-full text-xs text-muted-foreground">Sinais: {v.funnel_signals.join(' · ')}</span>
          ) : null}
        </Linha>

        {caracteristicas
          .filter((c) => c.itens.length)
          .map((c) =>
            c.conceito ? (
              <Linha key={c.rotulo} rotulo={c.rotulo}>
                {c.itens.map((x) => (
                  <Etiqueta key={x} tom="primario">
                    {rotuloConceito(x)}
                  </Etiqueta>
                ))}
              </Linha>
            ) : (
              <Linha key={c.rotulo} rotulo={c.rotulo}>
                <Etiquetas itens={c.itens} rotulos={c.rotulos} />
              </Linha>
            ),
          )}
      </dl>

      <div className="grid min-w-0 gap-1.5">
        <p className="text-xs font-medium text-muted-foreground">
          {termos.length ? 'Termos do dicionário que bateram' : 'Nenhum termo do dicionário bateu.'}
        </p>
        {termos.length ? (
          <ul className="flex min-w-0 flex-wrap gap-1.5">
            {termos.map((m) => (
              <TermoQueBateu key={`${m.term}|${m.field}|${m.dimension}|${m.kind}`} m={m} />
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  )
}

/** Cartão "Nicho sensível" do dossiê do criativo. */
export function BlocoSensivel({
  creativeId,
  bloco,
  className,
}: {
  creativeId: number
  bloco: CreativeSensitiveBlock
  className?: string
}) {
  const v = vistaDoBloco(bloco)
  const metodo = METODOS[bloco.method]
  return (
    <Card className={className}>
      <CardHeader className="gap-1">
        <CardTitle className="flex items-center gap-2 text-base">
          <FirstAidKit weight="duotone" className="size-5 text-primary" aria-hidden="true" />
          Nicho sensível
        </CardTitle>
        <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground">
          <Certeza bloco={bloco} />
          {metodo || bloco.classified_at ? (
            <span>
              Classificado{metodo ? ` ${metodo}` : ''}
              {bloco.classified_at ? ` em ${formatDateTime(bloco.classified_at)}` : ''}
              {typeof bloco.lexicon_version === 'number' ? ` (dicionário versão ${bloco.lexicon_version})` : ''}.
            </span>
          ) : null}
        </p>
      </CardHeader>
      <CardContent className="grid gap-4">
        <DetalhesDaClassificacao v={v} />

        <div className="grid gap-2 border-t pt-3">
          <p className="text-xs font-medium text-muted-foreground">A classificação está certa?</p>
          <CorrecaoSensivel id={creativeId} bloco={bloco} />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          {bloco.primary_niche ? (
            <Link
              to={`/sensiveis?niche=${encodeURIComponent(bloco.primary_niche)}`}
              className="inline-flex items-center gap-1 rounded text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Ver outros anúncios de {rotuloNicho(bloco.primary_niche)}
              <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
            </Link>
          ) : (
            <span />
          )}
          {bloco.do_not_model ? <BotaoRoteiroConforme creativeId={creativeId} motivos={v.motivos} /> : null}
        </div>
      </CardContent>
    </Card>
  )
}
