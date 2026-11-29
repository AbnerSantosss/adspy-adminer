import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { BookOpenText, GlobeHemisphereWest } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { SkeletonBlock } from '@/components/common/Skeleton'
import { AvisoClassificacao } from '@/components/digital/AvisoClassificacao'
import { CartaoDigital } from '@/components/digital/CartaoDigital'
import { AbasDeOrigem, FiltrosDaLista, OrdemDigital, SeletorDePais } from '@/components/digital/FiltrosDigitais'
import { FilterPending } from '@/components/feedback/FilterPending'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { ErroDaVisao } from '@/components/sensitive/Comuns'
import { Button } from '@/components/ui/button'
import { useDigitalFacets, useDigitalOffers } from '@/hooks/useDigital'
import {
  filtrosDigitaisParaApi,
  gravarFiltrosDigitais,
  lerFiltrosDigitais,
  limparFiltrosDigitais,
  TAMANHO_DA_PAGINA_DIGITAL,
  temFiltroDigital,
  type FiltrosDigitais,
} from '@/lib/digital'
import { countryName, formatNumber } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'

/**
 * Produtos digitais (plano v7): ofertas que vendem ebook, guia, receita ou desafio, e ângulos de
 * anúncio que viram ebook, ordenados pela chance de modelar e vender rápido. País é filtro: a
 * tela mostra um país por vez (`?pais=US`). Filtros, ordem e página ficam no endereço.
 * Ver [[plano-v7-escalando-e-digitais]] e [[contrato-api]].
 */
export default function Digital() {
  const [searchParams, setSearchParams] = useSearchParams()
  const f = useMemo(() => lerFiltrosDigitais(searchParams), [searchParams])

  const facetas = useDigitalFacets(f.pais)
  const params = useMemo(() => filtrosDigitaisParaApi(f), [f])
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useDigitalOffers(params)

  const atualizar = useCallback(
    (patch: Partial<FiltrosDigitais>) => {
      setSearchParams((atual) => {
        const antes = lerFiltrosDigitais(atual)
        const proximo = { ...antes, ...patch }
        if (patch.pagina === undefined) proximo.pagina = 1
        // Trocar de país limpa os filtros que dependem das contagens daquele país.
        if (patch.pais && patch.pais !== antes.pais) {
          proximo.formato = patch.formato ?? ''
          proximo.nicho = patch.nicho ?? ''
          proximo.plataforma = patch.plataforma ?? ''
          proximo.lingua = patch.lingua ?? ''
        }
        return gravarFiltrosDigitais(proximo)
      })
    },
    [setSearchParams],
  )

  const limpar = useCallback(() => {
    setSearchParams((atual) => gravarFiltrosDigitais(limparFiltrosDigitais(lerFiltrosDigitais(atual))))
  }, [setSearchParams])

  const irParaPagina = useCallback(
    (p: number) => {
      atualizar({ pagina: p })
      document.querySelector('main')?.scrollTo({ top: 0 })
    },
    [atualizar],
  )

  const temFiltro = temFiltroDigital(f)
  const nomeDoPais = countryName(f.pais)

  return (
    <div className="min-w-0">
      <PageHeader
        title="Produtos digitais"
        description="Ofertas que vendem ebook, guia, receita ou desafio — e ângulos de anúncio que dá para transformar em ebook. Modele o criativo e venda o seu."
      />

      <AvisoClassificacao />

      <div className="pilha-de-secoes min-w-0">
        <Secao
          tom="filtros"
          titulo="Escolha o país"
          descricao="Cada lista mostra um país só. Escolha onde quer olhar e filtre as ofertas."
          icone={<GlobeHemisphereWest weight="duotone" size={18} />}
        >
          <div className="grid min-w-0 gap-3">
            <SeletorDePais
              facets={facetas.data}
              carregando={facetas.isPending}
              pais={f.pais}
              onPais={(pais) => atualizar({ pais })}
            />
            <AbasDeOrigem facets={facetas.data} origem={f.origem} onOrigem={(origem) => atualizar({ origem })} />
            <FiltrosDaLista f={f} facets={facetas.data} atualizar={atualizar} />
          </div>
        </Secao>

        <Secao
          tom="destaque"
          className="min-w-0"
          titulo={`Ofertas digitais em ${nomeDoPais}`}
          icone={<BookOpenText weight="duotone" size={18} />}
          contagem={
            data ? (
              <span className={isPlaceholderData ? 'opacity-60' : undefined}>
                {formatNumber(data.total)} {data.total === 1 ? 'oferta' : 'ofertas'}
              </span>
            ) : undefined
          }
          acao={
            <>
              {temFiltro ? (
                <Button variant="ghost" size="sm" onClick={limpar}>
                  Limpar filtros
                </Button>
              ) : null}
              <OrdemDigital ordem={f.ordem} onOrdem={(ordem) => atualizar({ ordem })} />
            </>
          }
        >
          <SkeletonSwap
            loading={isPending}
            skeleton={
              <div className="card-grid-largo">
                <SkeletonBlock variant="card" count={6} label="Carregando as ofertas…" />
              </div>
            }
          >
            {() =>
              isError ? (
                <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a lista de produtos digitais" />
              ) : !data ? null : data.items.length === 0 ? (
                <EmptyState
                  icon={BookOpenText}
                  title={temFiltro ? 'Nenhuma oferta com esses filtros' : `Ainda nenhum produto digital em ${nomeDoPais}`}
                  description={
                    temFiltro
                      ? 'Tente tirar algum filtro ou aumentar o preço máximo.'
                      : 'Escolha outro país acima, ou espere a próxima coleta: as ofertas aparecem quando os anúncios desse país são classificados.'
                  }
                  action={
                    temFiltro ? (
                      <Button variant="outline" onClick={limpar}>
                        Limpar filtros
                      </Button>
                    ) : undefined
                  }
                />
              ) : (
                <>
                  <FilterPending pending={isPlaceholderData}>
                    <Stagger
                      key={`${f.pais}-${data.page ?? f.pagina}`}
                      className="card-grid-largo"
                      itemClassName="grid min-w-0"
                    >
                      {data.items.map((o) => (
                        <CartaoDigital key={o.key} o={o} pais={f.pais} />
                      ))}
                    </Stagger>
                  </FilterPending>
                  <div className="mt-5">
                    <Pagination
                      page={data.page ?? f.pagina}
                      pageSize={data.page_size ?? TAMANHO_DA_PAGINA_DIGITAL}
                      total={data.total}
                      onChange={irParaPagina}
                    />
                  </div>
                </>
              )
            }
          </SkeletonSwap>
        </Secao>
      </div>
    </div>
  )
}
