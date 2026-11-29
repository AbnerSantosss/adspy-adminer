import { CalendarBlank } from '@phosphor-icons/react'
import { CountryTags } from '@/components/common/CountryTag'
import { Lado, TextoDoAtraso } from '@/components/sensitive/Comuns'
import { EtiquetaGap } from '@/components/sensitive/SensitiveBits'
import { countryName } from '@/lib/format'
import type { ProductMarketGap } from '@/lib/types'

const DIA = 86_400_000

/** Dias entre a primeira vez lá fora e no Brasil, quando a API não trouxe (sem situação). */
function diasDeAtraso(g: ProductMarketGap): number | null {
  if (g.gap_days !== null) return g.gap_days
  if (!g.home_first_seen || !g.abroad_first_seen) return null
  return Math.round((Date.parse(g.home_first_seen) - Date.parse(g.abroad_first_seen)) / DIA)
}

/**
 * "Lá fora × Brasil" de um produto: a mesma comparação da tela de nichos sensíveis, contada pelos
 * anúncios do produto em cada país. Ver [[plano-v6-execucao]] (E4).
 */
export function LaForaDoProduto({ gap }: { gap: ProductMarketGap | null }) {
  if (!gap) {
    return (
      <p className="text-sm text-muted-foreground">
        Os anúncios deste produto ainda não têm país. A comparação aparece depois da próxima coleta.
      </p>
    )
  }
  const atraso = { ...gap, gap_days: diasDeAtraso(gap) }
  return (
    <div className="grid gap-3">
      {gap.status ? <EtiquetaGap status={gap.status} className="justify-self-start" /> : null}
      <div className="grid gap-2 sm:grid-cols-2">
        <Lado
          titulo="Lá fora"
          anuncios={gap.abroad_ads_active}
          criativos={gap.abroad_creatives}
          anunciantes={gap.abroad_pages}
          desde={gap.abroad_first_seen}
        >
          {gap.abroad_countries.length ? <CountryTags codes={gap.abroad_countries} max={6} className="text-xs" /> : null}
        </Lado>
        <Lado
          titulo={countryName(gap.home || 'BR')}
          anuncios={gap.home_ads_active}
          criativos={gap.home_creatives}
          anunciantes={gap.home_pages}
          desde={gap.home_first_seen}
        />
      </div>
      <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
        <CalendarBlank weight="duotone" className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <TextoDoAtraso g={atraso} />
      </p>
    </div>
  )
}
