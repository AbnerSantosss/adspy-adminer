import { GlobeHemisphereWest } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { Secao } from '@/components/layout/Secao'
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
    <Secao
      tom="filtros"
      compacta
      titulo="Escolha o país"
      descricao="Tudo abaixo mostra só o país escolhido. O número é de ofertas."
      icone={<GlobeHemisphereWest weight="duotone" size={18} />}
    >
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
    </Secao>
  )
}
