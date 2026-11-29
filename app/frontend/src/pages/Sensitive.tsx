import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { SlidersHorizontal } from '@phosphor-icons/react'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { AngulosSensiveis } from '@/components/sensitive/AngulosSensiveis'
import { AnunciantesSensiveis } from '@/components/sensitive/AnunciantesSensiveis'
import { CoberturaSensivel } from '@/components/sensitive/CoberturaSensivel'
import { CriativosSensiveis } from '@/components/sensitive/CriativosSensiveis'
import { Dicionario } from '@/components/sensitive/Dicionario'
import { Escalando } from '@/components/sensitive/Escalando'
import { FiltrosDoTopo, PainelDeFiltros } from '@/components/sensitive/FiltrosSensiveis'
import { LaForaBrasil } from '@/components/sensitive/LaForaBrasil'
import { OfertasSensiveis } from '@/components/sensitive/OfertasSensiveis'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useSensitiveFacets } from '@/hooks/useSensitive'
import { CHAVES_HOT } from '@/lib/sensitiveHot'
import {
  contarFiltrosDoPainel,
  filtrosParaApi,
  gravarFiltros,
  lerFiltros,
  limparPainel,
  limparTudo,
  VISOES,
  VISOES_COM_FILTROS,
  type FiltrosSensiveis,
  type VisaoSensivel,
} from '@/lib/sensitive'

/**
 * Nichos sensíveis (plano v5): saúde e bem-estar com regra mais dura na Meta. Sete visões na mesma
 * tela; visão, filtros, ordem e página ficam no endereço (dá para guardar e voltar). Os filtros
 * comuns valem para Criativos, Ofertas, Anunciantes e Ângulos. Ver [[plano-v5-nichos-sensiveis]],
 * [[dicionario-nichos-sensiveis]] e [[contrato-api]].
 */
/** A visão "Escalando agora" guarda país e filtros em chaves próprias: trocar de aba não as apaga. */
function comChavesHot(novo: URLSearchParams, atual: URLSearchParams): URLSearchParams {
  for (const c of CHAVES_HOT) {
    const v = atual.get(c)
    if (v !== null) novo.set(c, v)
  }
  return novo
}

export default function Sensitive() {
  const [searchParams, setSearchParams] = useSearchParams()
  const f = useMemo(() => lerFiltros(searchParams), [searchParams])
  const [painel, setPainel] = useState(false)
  const comFiltros = VISOES_COM_FILTROS.includes(f.visao)

  // Sem página e sem ordem: trocar de página não pede as contagens de novo.
  const paramsDasFacetas = useMemo(() => filtrosParaApi(f), [f])
  const { data: facets } = useSensitiveFacets(paramsDasFacetas, comFiltros)

  const atualizar = useCallback(
    (patch: Partial<FiltrosSensiveis>) => {
      setSearchParams((atual) => {
        const antes = lerFiltros(atual)
        const proximo = { ...antes, ...patch }
        if (patch.page === undefined) proximo.page = 1
        // Cada visão tem as suas ordens: trocar de visão volta para a ordem padrão.
        if (patch.visao && patch.visao !== antes.visao && patch.sort === undefined) proximo.sort = ''
        return comChavesHot(gravarFiltros(proximo), atual)
      })
    },
    [setSearchParams],
  )

  const limparDoPainel = useCallback(() => {
    setSearchParams((atual) => comChavesHot(gravarFiltros(limparPainel(lerFiltros(atual))), atual))
  }, [setSearchParams])
  const limparTodos = useCallback(() => {
    setSearchParams((atual) => comChavesHot(gravarFiltros(limparTudo(lerFiltros(atual))), atual))
  }, [setSearchParams])

  const irParaPagina = useCallback(
    (p: number) => {
      atualizar({ page: p })
      document.querySelector('main')?.scrollTo({ top: 0 })
    },
    [atualizar],
  )

  const ligados = contarFiltrosDoPainel(f)

  function conteudo(visao: VisaoSensivel): ReactNode {
    switch (visao) {
      case 'escalando':
        return <Escalando />
      case 'criativos':
        return <CriativosSensiveis f={f} facets={facets} atualizar={atualizar} onLimpar={limparTodos} onPagina={irParaPagina} />
      case 'ofertas':
        return <OfertasSensiveis f={f} facets={facets} atualizar={atualizar} onLimpar={limparTodos} onPagina={irParaPagina} />
      case 'anunciantes':
        return (
          <AnunciantesSensiveis f={f} facets={facets} atualizar={atualizar} onLimpar={limparTodos} onPagina={irParaPagina} />
        )
      case 'angulos':
        return <AngulosSensiveis f={f} facets={facets} atualizar={atualizar} onLimpar={limparTodos} />
      case 'lafora':
        return <LaForaBrasil f={f} atualizar={atualizar} />
      case 'cobertura':
        return <CoberturaSensivel atualizar={atualizar} />
      case 'dicionario':
        return <Dicionario />
    }
  }

  return (
    <div className="min-w-0">
      <PageHeader
        title="Nichos sensíveis"
        description='Saúde e bem-estar com regra mais dura na Meta: emagrecimento, potência, próstata, cabelo, dor e outros. Veja o que está no ar, as ofertas, quem anuncia e o que ainda não chegou ao Brasil. Os marcados "não modelar" servem só para estudo.'
      />

      <Tabs value={f.visao} onValueChange={(v) => atualizar({ visao: v as VisaoSensivel })} className="min-w-0">
        <div className="mb-4 max-w-full overflow-x-auto pb-1">
          <TabsList aria-label="Visões dos nichos sensíveis">
            {VISOES.map((v) => (
              <TabsTrigger key={v.id} value={v.id}>
                {v.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>

        {VISOES.map((v) => (
          <TabsContent key={v.id} value={v.id} className="mt-0 min-w-0 focus-visible:outline-none">
            {VISOES_COM_FILTROS.includes(v.id) ? (
              <>
                <FiltrosDoTopo
                  f={f}
                  facets={facets}
                  atualizar={atualizar}
                  botaoFiltros={
                    <Button variant="outline" className="xl:hidden" onClick={() => setPainel(true)} aria-haspopup="dialog">
                      <SlidersHorizontal weight="duotone" aria-hidden="true" />
                      Filtros
                      {ligados > 0 ? (
                        <span className="rounded bg-primary/10 px-1.5 text-xs font-semibold tabular-nums text-primary">
                          {ligados}
                        </span>
                      ) : null}
                    </Button>
                  }
                />
                <ComFundo semFundo={v.id === 'ofertas'} rotulo={v.label}>
                <div className="grid min-w-0 gap-4 xl:grid-cols-[17rem_minmax(0,1fr)] xl:items-start">
                  <aside
                    aria-label="Filtros"
                    className="hidden rounded-lg border bg-card p-4 xl:sticky xl:top-0 xl:block xl:max-h-[calc(100dvh-7rem)] xl:overflow-y-auto"
                  >
                    <PainelDeFiltros f={f} facets={facets} atualizar={atualizar} onLimpar={limparDoPainel} />
                  </aside>
                  <div className="min-w-0">{conteudo(v.id)}</div>
                </div>
                </ComFundo>
              </>
            ) : (
              <ComFundo semFundo={v.id === 'escalando'} rotulo={v.label}>
                {conteudo(v.id)}
              </ComFundo>
            )}
          </TabsContent>
        ))}
      </Tabs>

      <Sheet open={painel && comFiltros} onOpenChange={setPainel}>
        <SheetContent className="max-w-sm sm:max-w-md">
          <SheetHeader className="sr-only">
            <SheetTitle>Filtros</SheetTitle>
            <SheetDescription>Cada mudança vale na hora. Feche o painel para ver a lista.</SheetDescription>
          </SheetHeader>
          {/* pr-8: o cabeçalho do painel não passa por baixo do botão de fechar. */}
          <PainelDeFiltros
            f={f}
            facets={facets}
            atualizar={atualizar}
            onLimpar={limparDoPainel}
            className="[&>div:first-child]:pr-8"
          />
          <SheetFooter>
            <Button onClick={() => setPainel(false)}>Ver a lista</Button>
          </SheetFooter>
        </SheetContent>
      </Sheet>
    </div>
  )
}

/** Fundo de seção para as abas; as que já desenham as próprias seções ficam sem. */
function ComFundo({ semFundo, rotulo, children }: { semFundo: boolean; rotulo: string; children: ReactNode }) {
  if (semFundo) return <>{children}</>
  return (
    <Secao tom="faixa" aria-label={rotulo}>
      {children}
    </Secao>
  )
}
