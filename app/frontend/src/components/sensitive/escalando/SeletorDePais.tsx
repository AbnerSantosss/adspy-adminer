import { GlobeHemisphereWest } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { countryName } from '@/lib/format'
import { ordenarPaises, PAISES_FIXOS, type HotCountry } from '@/lib/sensitiveHot'

/**
 * Seletor de país da visão "Escalando agora": um país por vez, nunca "todos" (regra do usuário).
 * EUA e França vêm primeiro mesmo sem nada coletado; depois Brasil; depois do maior para o menor.
 */
export function SeletorDePais({
  paises,
  atual,
  onEscolher,
  carregando,
}: {
  /** `overview.countries`; undefined enquanto carrega. */
  paises: HotCountry[] | undefined
  atual: string
  onEscolher: (pais: string) => void
  carregando?: boolean
}) {
  const lista = paises ? ordenarPaises(paises) : null
  // O país da URL pode não estar na lista (nada coletado lá): mostra assim mesmo, com zero.
  const comAtual =
    lista && !lista.some((c) => c.country.toUpperCase() === atual)
      ? [...lista, { country: atual, creatives: 0, offers: 0, active_ads: 0 }]
      : lista

  return (
    <section aria-labelledby="escalando-pais" className="rounded-lg border bg-card p-3 shadow-sm sm:p-4">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id="escalando-pais" className="flex items-center gap-2 text-sm font-semibold">
          <GlobeHemisphereWest weight="duotone" className="size-4 text-primary" aria-hidden="true" />
          Escolha o país
        </h2>
        <p className="text-xs text-muted-foreground">Tudo abaixo mostra só o país escolhido. O número é de ofertas.</p>
      </div>

      {comAtual ? (
        <div role="group" aria-label="País" className="flex flex-wrap gap-2">
          {comAtual.map((c) => {
            const sigla = c.country.toUpperCase()
            const ativo = sigla === atual
            const fixo = (PAISES_FIXOS as readonly string[]).includes(sigla)
            return (
              <Chip
                key={sigla}
                ativo={ativo}
                onClick={() => {
                  if (!ativo) onEscolher(sigla)
                }}
                contagem={c.offers}
                title={`${countryName(sigla)}: ${c.offers} ofertas, ${c.active_ads} anúncios no ar`}
                className={fixo && !ativo ? 'border-primary/40' : undefined}
                icone={
                  <span className="rounded-sm bg-muted px-1 text-2xs font-semibold uppercase leading-4 text-muted-foreground">
                    {sigla}
                  </span>
                }
              >
                {countryName(sigla)}
              </Chip>
            )
          })}
        </div>
      ) : carregando ? (
        <div className="flex flex-wrap gap-2" role="status" aria-label="Carregando os países…">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-8 w-28 rounded-full" />
          ))}
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {PAISES_FIXOS.map((sigla) => (
            <Chip key={sigla} ativo={sigla === atual} onClick={() => onEscolher(sigla)}>
              {countryName(sigla)}
            </Chip>
          ))}
        </div>
      )}
    </section>
  )
}
