import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { MagnifyingGlass, RocketLaunch, X } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { EsqueletoDeLinhas, ErroDaVisao, LinhaDoTotal } from '@/components/sensitive/Comuns'
import { CartaoHot } from '@/components/sensitive/escalando/CartaoHot'
import { NichosQuentes } from '@/components/sensitive/escalando/NichosQuentes'
import { SeletorDePais } from '@/components/sensitive/escalando/SeletorDePais'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { useHotOffers, useHotOverview } from '@/hooks/useSensitiveHot'
import { countryName } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'
import { filtrosPadrao, gravarFiltros, rotuloNicho, type FocoSensivel } from '@/lib/sensitive'
import {
  CHAVES_HOT,
  estadoParaApi,
  gravarEstadoHot,
  lerEstadoHot,
  ORDENS_HOT,
  TAMANHO_DA_PAGINA_HOT,
  VELOCIDADES,
  type EstadoHot,
  type OrdemHot,
} from '@/lib/sensitiveHot'

/**
 * Visão "Escalando agora" da tela `/sensiveis` (plano v7): escolha um país e veja os nichos mais
 * quentes e as ofertas com mais chance de modelar e vender rápido. Guarda o próprio estado na URL
 * (`pais`, `hn`, `hv`, `ho`, `hp`, `hq`, `hm`) sem apagar os outros parâmetros. Um país por vez,
 * nunca "todos" (regra do usuário). Ver [[plano-v7-escalando-e-digitais]].
 */

/** Busca com espera de 400 ms (igual às outras visões). */
function BuscaHot({ valor, onChange }: { valor: string; onChange: (q: string) => void }) {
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
    <div className="relative min-w-0 flex-1 sm:min-w-[14rem]">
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
        placeholder="Buscar oferta, domínio ou anunciante…"
        aria-label="Buscar oferta pelo nome, domínio ou anunciante"
        className="pl-9"
      />
    </div>
  )
}

export function Escalando() {
  const [searchParams, setSearchParams] = useSearchParams()
  const e = useMemo(() => lerEstadoHot(searchParams), [searchParams])
  const paramsApi = useMemo(() => estadoParaApi(e), [e])

  const overview = useHotOverview(e.pais)
  const ofertas = useHotOffers(paramsApi)

  /** Muda o estado da visão; sem `page` no pedido, volta para a página 1. */
  const atualizar = useCallback(
    (patch: Partial<EstadoHot>) => {
      setSearchParams((atual) => {
        const antes = lerEstadoHot(atual)
        const proximo = { ...antes, ...patch }
        if (patch.page === undefined) proximo.page = 1
        // Outro país: o nicho escolhido pode nem existir lá.
        if (patch.pais && patch.pais !== antes.pais && patch.niche === undefined) proximo.niche = ''
        return gravarEstadoHot(atual, proximo)
      })
    },
    [setSearchParams],
  )

  const buscar = useCallback((q: string) => atualizar({ q }), [atualizar])

  const temFiltro = !!(e.niche || e.speed || e.q || !e.esconderNaoModelar)
  const limpar = useCallback(
    () => atualizar({ niche: '', speed: '', q: '', esconderNaoModelar: true }),
    [atualizar],
  )

  /** Leva à visão "Criativos" já filtrada pela oferta e pelo país (guarda o estado desta visão). */
  const verCriativos = useCallback(
    (foco: FocoSensivel) => {
      setSearchParams((atual) => {
        const f = filtrosPadrao()
        f.visao = 'criativos'
        f.foco = foco
        f.listas.country = [lerEstadoHot(atual).pais]
        const sp = gravarFiltros(f)
        for (const c of CHAVES_HOT) {
          const v = atual.get(c)
          if (v !== null) sp.set(c, v)
        }
        return sp
      })
      window.scrollTo({ top: 0, behavior: 'smooth' })
    },
    [setSearchParams],
  )

  const irParaPagina = useCallback(
    (page: number) => {
      atualizar({ page })
      document.getElementById('escalando-ofertas')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    },
    [atualizar],
  )

  const nomePais = countryName(e.pais)
  const { data, isPending, isError, error, isPlaceholderData, refetch } = ofertas

  return (
    <div className="grid min-w-0 gap-5">
      <SeletorDePais
        paises={overview.data?.countries}
        atual={e.pais}
        carregando={overview.isPending}
        onEscolher={(pais) => atualizar({ pais })}
      />

      <NichosQuentes
        pais={e.pais}
        nichos={overview.data?.country === e.pais ? overview.data.niches : undefined}
        carregando={overview.isPending || overview.isPlaceholderData}
        error={overview.isError ? overview.error : null}
        onRetry={() => void overview.refetch()}
        escolhido={e.niche}
        onEscolher={(niche) => atualizar({ niche })}
      />

      <section id="escalando-ofertas" aria-labelledby="escalando-ofertas-titulo" className="min-w-0 scroll-mt-4">
        <div className="mb-3 grid gap-1">
          <h2 id="escalando-ofertas-titulo" className="flex items-center gap-2 text-base font-semibold">
            <RocketLaunch weight="duotone" className="size-5 text-primary" aria-hidden="true" />
            Ofertas para modelar e vender rápido em {nomePais}
          </h2>
          <p className="text-xs text-muted-foreground">
            A nota (0 a 100) junta o quanto a oferta está crescendo, há quanto tempo está no ar e o trabalho para modelar.
            Os números contam só {nomePais}.
          </p>
        </div>

        <div className="mb-3 grid gap-2">
          <div className="flex min-w-0 flex-wrap items-center gap-2" role="group" aria-label="Velocidade para modelar">
            <Chip ativo={!e.speed} onClick={() => atualizar({ speed: '' })}>
              Todas
            </Chip>
            {VELOCIDADES.map((v) => (
              <Chip
                key={v.value}
                ativo={e.speed === v.value}
                onClick={() => atualizar({ speed: e.speed === v.value ? '' : v.value })}
                title={v.ajuda}
              >
                {v.label}
              </Chip>
            ))}
            {e.niche ? (
              <Chip ativo onClick={() => atualizar({ niche: '' })} title="Tirar o filtro de nicho">
                {rotuloNicho(e.niche)}
                <X weight="bold" className="size-3" aria-label="tirar" />
              </Chip>
            ) : null}
          </div>

          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <BuscaHot valor={e.q} onChange={buscar} />
            <Select
              aria-label="Ordem"
              value={e.sort}
              onChange={(ev) => atualizar({ sort: ev.target.value as OrdemHot })}
              className="w-full sm:w-auto"
            >
              {ORDENS_HOT.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <Switch
                checked={e.esconderNaoModelar}
                onCheckedChange={(v) => atualizar({ esconderNaoModelar: v })}
              />
              Esconder "não modelar"
            </label>
          </div>
        </div>

        <LinhaDoTotal total={data?.total} singular="oferta" plural="ofertas" pendente={isPlaceholderData}>
          {temFiltro ? (
            <Button variant="ghost" size="sm" onClick={limpar}>
              Limpar filtros
            </Button>
          ) : null}
        </LinhaDoTotal>

        <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={6} rotulo="Carregando as ofertas…" />}>
          {() =>
            isError ? (
              <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="as ofertas que estão escalando" />
            ) : !data ? null : data.items.length === 0 ? (
              <EmptyState
                icon={RocketLaunch}
                title={temFiltro ? 'Nenhuma oferta com esses filtros' : `Ainda não há oferta sensível coletada em ${nomePais}`}
                description={
                  temFiltro
                    ? 'Tente tirar algum filtro ou escolher outro nicho.'
                    : 'As ofertas aparecem aqui quando a coleta encontra anúncios sensíveis no ar neste país. Escolha outro país acima para ver o que já existe.'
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
                  <Stagger key={`${e.pais}:${data.page ?? e.page}`} className="grid gap-3 2xl:grid-cols-2" itemClassName="grid min-w-0">
                    {data.items.map((o) => (
                      <CartaoHot key={o.key} o={o} pais={e.pais} onVerCriativos={verCriativos} />
                    ))}
                  </Stagger>
                </FilterPending>
                <div className="mt-5">
                  <Pagination
                    page={data.page ?? e.page}
                    pageSize={data.page_size ?? TAMANHO_DA_PAGINA_HOT}
                    total={data.total}
                    onChange={irParaPagina}
                  />
                </div>
              </>
            )
          }
        </SkeletonSwap>
      </section>
    </div>
  )
}
