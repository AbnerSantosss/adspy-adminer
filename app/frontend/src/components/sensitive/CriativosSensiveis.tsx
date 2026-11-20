import { memo } from 'react'
import { FirstAidKit, FunnelX } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { CreativeCard, CreativeCardSkeletonGrid } from '@/components/creative/CreativeCard'
import { FilterPending } from '@/components/feedback/FilterPending'
import { ErroDaVisao, LinhaDoTotal } from '@/components/sensitive/Comuns'
import { RodapeSensivel } from '@/components/sensitive/RodapeSensivel'
import { Button } from '@/components/ui/button'
import { useSensitiveCreatives } from '@/hooks/useSensitive'
import { formatNumber } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'
import {
  contagemDe,
  filtrosParaApi,
  TAMANHO_DA_PAGINA,
  temAlgumFiltro,
  type FiltrosSensiveis,
} from '@/lib/sensitive'
import type { SensitiveCreativeItem, SensitiveFacetsOut } from '@/lib/types'

/**
 * Visão "Criativos": a grade de sempre, com o pé sensível em cada cartão (nicho, certeza,
 * "não modelar", risco, por que caiu aqui e a correção). Ver [[plano-v5-nichos-sensiveis]].
 */

/** Cartão memorizado: corrigir um cartão ou digitar na busca não redesenha os outros. */
const CartaoSensivel = memo(function CartaoSensivel({ item }: { item: SensitiveCreativeItem }) {
  return <CreativeCard creative={item} footer={<RodapeSensivel item={item} />} />
})

export function CriativosSensiveis({
  f,
  facets,
  atualizar,
  onLimpar,
  onPagina,
}: {
  f: FiltrosSensiveis
  facets: SensitiveFacetsOut | undefined
  atualizar: (patch: Partial<FiltrosSensiveis>) => void
  onLimpar: () => void
  onPagina: (p: number) => void
}) {
  const q = useSensitiveCreatives(filtrosParaApi(f, true))
  const { data, isPending, isError, error, isPlaceholderData, refetch } = q
  const temFiltro = temAlgumFiltro(f)
  const duvidososEscondidos = !f.liga.duvidosos ? (contagemDe(facets, 'status', 'duvidoso') ?? 0) : 0

  return (
    <div className="min-w-0">
      <LinhaDoTotal
        total={data?.total}
        singular="criativo sensível"
        plural="criativos sensíveis"
        pendente={isPlaceholderData}
      />

      <SkeletonSwap
        loading={isPending}
        skeleton={
          <div className="creative-grid">
            <CreativeCardSkeletonGrid count={12} />
          </div>
        }
      >
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a lista de criativos sensíveis" />
          ) : !data ? null : data.items.length === 0 ? (
            temFiltro ? (
              <EmptyState
                icon={FunnelX}
                title="Nenhum criativo sensível com esses filtros"
                description={
                  duvidososEscondidos > 0
                    ? `Há ${formatNumber(duvidososEscondidos)} duvidosos escondidos. Ligue "Incluir os duvidosos" ou tire algum filtro.`
                    : 'Tente tirar algum filtro, trocar de nicho ou olhar "No ar e fora do ar".'
                }
                action={
                  <div className="flex flex-wrap justify-center gap-2">
                    {duvidososEscondidos > 0 ? (
                      <Button variant="outline" onClick={() => atualizar({ liga: { ...f.liga, duvidosos: true } })}>
                        Incluir os duvidosos
                      </Button>
                    ) : null}
                    {!f.activity ? (
                      <Button variant="outline" onClick={() => atualizar({ activity: 'all' })}>
                        Ver também os fora do ar
                      </Button>
                    ) : null}
                    <Button variant="outline" onClick={onLimpar}>
                      Limpar filtros
                    </Button>
                  </div>
                }
              />
            ) : (
              <EmptyState
                icon={FirstAidKit}
                title="Ainda nenhum anúncio de nicho sensível"
                description="Os anúncios aparecem aqui depois que a coleta dos nichos sensíveis roda e o dicionário classifica cada um."
                steps={[
                  'Confira em Configurações se a coleta e a classificação dos nichos sensíveis estão ligadas.',
                  'A coleta roda todo dia nos 15 países, com as palavras do dicionário.',
                  'Veja na aba Cobertura se cada nicho e país já teve coleta.',
                ]}
                action={
                  <Button variant="outline" onClick={() => atualizar({ visao: 'cobertura' })}>
                    Ver a cobertura
                  </Button>
                }
              />
            )
          ) : (
            <>
              <FilterPending pending={isPlaceholderData}>
                <Stagger key={data.page ?? f.page} className="creative-grid" itemClassName="grid min-w-0">
                  {data.items.map((it) => (
                    <CartaoSensivel key={it.id} item={it} />
                  ))}
                </Stagger>
              </FilterPending>
              <div className="mt-5">
                <Pagination
                  page={data.page ?? f.page}
                  pageSize={data.page_size ?? TAMANHO_DA_PAGINA}
                  total={data.total}
                  onChange={onPagina}
                />
              </div>
            </>
          )
        }
      </SkeletonSwap>
    </div>
  )
}
