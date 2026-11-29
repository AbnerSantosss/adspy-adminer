import { useState } from 'react'
import { CaretDown, Info, TrendDown, TrendUp, Warning } from '@phosphor-icons/react'
import { AnimatedNumber, Collapse, ScoreBar, faixaDaNota } from '@/lib/motion'
import { FAIXAS_OPORTUNIDADE } from '@/lib/categories'
import { formatPercent } from '@/lib/format'
import type { BrBarrier, EvidenceLevel, FactorBrief, OpportunityDetail, OpportunityFactor } from '@/lib/types'
import { cn } from '@/lib/utils'

const fmtNota = (v: number) => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 }).format(v)
const fmtDelta = (v: number) =>
  `${v > 0 ? '+' : v < 0 ? '−' : ''}${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(Math.abs(v))}`

const TOM_DA_NOTA = {
  alta: 'text-success',
  media: 'text-warning',
  baixa: 'text-muted-foreground',
} as const

/** Evidência: "sinal" (só indícios de anúncio) e "venda comprovada" (fonte externa) nunca se confundem. */
export function EvidenciaTag({ level, className }: { level: EvidenceLevel | null | undefined; className?: string }) {
  if (!level) return null
  const comprovada = level === 'comprovada'
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2 text-xs font-medium leading-5',
        comprovada ? 'border-success/30 bg-success-bg text-success' : 'border-info/30 bg-info-bg text-info',
        className,
      )}
      title={
        comprovada
          ? 'Há evidência externa de venda (loja no Brasil com vendas ou alcance publicado pela Meta).'
          : 'Só sinais de anúncio (tempo no ar, variações, anunciantes). Ainda não é venda comprovada.'
      }
    >
      {comprovada ? 'Venda comprovada' : 'Só sinal de anúncio'}
    </span>
  )
}

/** Etiquetas curtas "Anatel" e "Inmetro" (uma por órgão), para os cartões da lista. */
export function BarreirasTags({ barreiras }: { barreiras: BrBarrier[] | null | undefined }) {
  const porOrgao = new Map<string, BrBarrier[]>()
  for (const b of barreiras ?? []) porOrgao.set(b.body, [...(porOrgao.get(b.body) ?? []), b])
  return (
    <>
      {[...porOrgao.entries()].map(([orgao, lista]) => (
        <span
          key={orgao}
          className="inline-flex items-center gap-1 rounded-full border border-warning/30 bg-warning-bg px-2 text-xs font-medium leading-5 text-warning"
          title={lista.map((b) => b.label).join(' · ')}
        >
          <Warning weight="bold" className="size-3" aria-hidden="true" />
          {orgao}
        </span>
      ))}
    </>
  )
}

/** Barreiras para vender no Brasil, com o motivo e o que foi achado no título. */
function Barreiras({ barreiras }: { barreiras: BrBarrier[] }) {
  if (!barreiras.length) return null
  return (
    <section aria-labelledby="titulo-barreiras" className="grid gap-2 rounded-md border border-warning/30 bg-warning-bg/50 p-3">
      <h4 id="titulo-barreiras" className="flex items-center gap-1.5 text-sm font-semibold">
        <Warning weight="duotone" className="size-4 shrink-0 text-warning" aria-hidden="true" />
        Antes de vender no Brasil
      </h4>
      <ul className="grid gap-2.5">
        {barreiras.map((b) => (
          <li key={b.key} className="grid gap-0.5 text-sm">
            <p className="font-medium">{b.label}</p>
            <p className="text-muted-foreground">{b.reason}</p>
            {b.terms.length ? (
              <p className="text-xs text-muted-foreground">Achado no título: {b.terms.join(', ')}</p>
            ) : null}
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">
        Aviso à parte: não muda a nota nem tira o produto de nenhuma lista.
      </p>
    </section>
  )
}

function Medida({ rotulo, valor, ajuda }: { rotulo: string; valor: string; ajuda?: string }) {
  return (
    <div className="min-w-0" title={ajuda}>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className="text-sm font-semibold tabular-nums">{valor}</dd>
    </div>
  )
}

function LinhaFator({ f, estimado }: { f: FactorBrief | OpportunityFactor; estimado?: boolean }) {
  const subiu = f.delta > 0
  const baixou = f.delta < 0
  const Icone = subiu ? TrendUp : TrendDown
  return (
    <li className="flex items-start gap-2 py-1.5 text-sm">
      {estimado ? (
        <Info weight="duotone" className="mt-0.5 size-4 shrink-0 text-estimado" aria-hidden="true" />
      ) : (
        <Icone
          weight="bold"
          className={cn('mt-0.5 size-4 shrink-0', subiu ? 'text-success' : baixou ? 'text-danger' : 'text-muted-foreground')}
          aria-hidden="true"
        />
      )}
      <span className="min-w-0 flex-1">
        <span className="font-medium">{f.label}</span>
        {f.explain ? <span className="text-muted-foreground"> · {f.explain}</span> : null}
        {estimado ? (
          <span className="ml-1.5 rounded-full border border-dashed border-estimado/40 bg-estimado-bg px-1.5 text-2xs text-estimado">
            estimado
          </span>
        ) : null}
      </span>
      <span
        className={cn(
          'shrink-0 text-xs font-semibold tabular-nums',
          estimado ? 'text-muted-foreground' : subiu ? 'text-success' : baixou ? 'text-danger' : 'text-muted-foreground',
        )}
        aria-label={estimado ? 'sem dado, contou neutro' : subiu ? `subiu ${fmtDelta(f.delta)} pontos` : `baixou ${fmtDelta(f.delta)} pontos`}
      >
        {estimado ? '0' : fmtDelta(f.delta)}
      </span>
    </li>
  )
}

/**
 * Nota de oportunidade do produto (0 a 100): número animado, barra, confiança, evidência e os
 * fatores que subiram e baixaram a nota. Fator sem dado entra neutro e aparece como "estimado".
 * Ver [[plano-v4-inteligencia-de-oportunidades]].
 */
export function OpportunityScore({ data, className }: { data: OpportunityDetail; className?: string }) {
  const [todos, setTodos] = useState(false)
  const nota = data.opportunity
  const estimados = data.factors.filter((f) => f.estimated)
  const ordenados = [...data.factors].sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))

  if (nota === null) {
    return (
      <div className={cn('rounded-md border border-dashed bg-estimado-bg p-4 text-sm', className)}>
        <p className="font-medium">A nota ainda não foi calculada.</p>
        <p className="mt-1 text-muted-foreground">
          Ela sai na próxima rodada de cálculo (depois da coleta do dia). Com mais dias de coleta, ela fica mais confiável.
        </p>
      </div>
    )
  }

  const faixa = faixaDaNota(nota, FAIXAS_OPORTUNIDADE)
  return (
    <div className={cn('grid gap-4', className)}>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div>
          <p className="text-xs text-muted-foreground">Nota de oportunidade</p>
          <p className={cn('flex items-baseline gap-1 font-semibold tabular-nums', TOM_DA_NOTA[faixa])}>
            <AnimatedNumber value={nota} format={fmtNota} className="text-4xl leading-none" />
            <span className="text-sm text-muted-foreground">/ 100</span>
          </p>
        </div>
        <dl className="grid flex-1 grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
          <Medida
            rotulo="Confiança"
            valor={data.confidence === null ? '—' : formatPercent(data.confidence * 100)}
            ajuda="Quanto da nota veio de dado real. O resto entrou neutro (estimado). Sobe com mais dias de coleta."
          />
          <Medida
            rotulo="Adequação ao Brasil"
            valor={data.br_fit === null ? '—' : formatPercent(data.br_fit * 100)}
            ajuda={data.br_fit_reasons.join(' · ') || undefined}
          />
          <Medida
            rotulo="Saturação"
            valor={data.saturation === null ? '—' : formatPercent(data.saturation * 100)}
            ajuda="Quanto o produto já está sendo anunciado por muita gente. Menor é melhor."
          />
          <Medida
            rotulo="Anunciantes"
            valor={typeof data.inputs?.pages === 'number' ? String(data.inputs.pages) : '—'}
            ajuda="Anunciantes distintos com este produto. Mais de um valida a ideia; muitos indicam saturação."
          />
        </dl>
      </div>

      <ScoreBar value={nota} limites={FAIXAS_OPORTUNIDADE} size="md" label="Nota de oportunidade" />

      <div className="flex flex-wrap items-center gap-2">
        <EvidenciaTag level={data.evidence_level} />
        {estimados.length > 0 ? (
          <span className="rounded-full border border-dashed border-estimado/40 bg-estimado-bg px-2 text-xs leading-5 text-estimado">
            {estimados.length} {estimados.length === 1 ? 'fator estimado' : 'fatores estimados'} (sem dado ainda)
          </span>
        ) : null}
      </div>

      <Barreiras barreiras={data.br_barriers ?? []} />

      <div className="grid gap-4 md:grid-cols-2">
        <section aria-label="O que subiu a nota">
          <h4 className="text-sm font-semibold">O que subiu a nota</h4>
          {data.ups.length ? (
            <ul className="divide-y">
              {data.ups.map((f) => (
                <LinhaFator key={f.key} f={f} />
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-sm text-muted-foreground">Nenhum fator puxou para cima ainda.</p>
          )}
        </section>
        <section aria-label="O que baixou a nota">
          <h4 className="text-sm font-semibold">O que baixou a nota</h4>
          {data.downs.length ? (
            <ul className="divide-y">
              {data.downs.map((f) => (
                <LinhaFator key={f.key} f={f} />
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-sm text-muted-foreground">Nenhum fator puxou para baixo.</p>
          )}
        </section>
      </div>

      {ordenados.length ? (
        <div>
          <button
            type="button"
            className="inline-flex min-h-9 items-center gap-1 text-sm font-medium text-primary hover:underline"
            aria-expanded={todos}
            aria-controls="fatores-da-nota"
            onClick={() => setTodos((v) => !v)}
          >
            <CaretDown weight="bold" className={cn('size-3.5 transition-transform duration-rapida ease-saida', todos && 'rotate-180')} />
            {todos ? 'Esconder a conta' : `Ver a conta completa (${ordenados.length} fatores)`}
          </button>
          <Collapse open={todos} id="fatores-da-nota">
            <p className="mt-2 text-xs text-muted-foreground">
              A nota parte de 50. Cada fator soma ou tira pontos conforme o peso. Sem dado, o fator conta neutro (0).
            </p>
            <ul className="divide-y">
              {ordenados.map((f) => (
                <LinhaFator key={f.key} f={f} estimado={f.estimated} />
              ))}
            </ul>
          </Collapse>
        </div>
      ) : null}
    </div>
  )
}
