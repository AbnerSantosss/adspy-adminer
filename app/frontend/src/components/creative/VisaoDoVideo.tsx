import { useState } from 'react'
import { CaretDown, CaretUp, Eye, FilmStrip } from '@phosphor-icons/react'
import { ErrorState } from '@/components/common/ErrorState'
import { SkeletonBlock } from '@/components/common/Skeleton'
import { BlocoIa } from '@/components/opportunity/BlocoIa'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useAiResults, useRunVision } from '@/hooks/useAiTasks'
import { situacaoDaTarefaIa } from '@/lib/aiTaskState'
import { formatClock } from '@/lib/format'
import type { AiVisionOutput, MediaItem } from '@/lib/types'

const ETAPAS = [
  { key: 'montar', label: 'Juntar os quadros', frases: ['Montando a folha com os quadros do vídeo…'] },
  { key: 'ver', label: 'Olhar quadro a quadro', frases: ['Lendo o que aparece em cada quadro…', 'Anotando o texto na tela…'] },
  { key: 'resumir', label: 'Dizer como filmar' },
]

/** Cenas à vista antes de abrir a lista: o gancho e o começo do vídeo. */
const CENAS_A_VISTA = 3

const texto = (v: string | null | undefined) => (v && v.trim() ? v.trim() : null)

function Saida({
  o,
  quadros,
  onSeek,
}: {
  o: AiVisionOutput
  quadros: MediaItem[]
  onSeek: (segundos: number) => boolean
}) {
  const campos: [string, string | null][] = [
    ['Cenário', texto(o.cenario)],
    ['Quem aparece', texto(o.pessoas)],
    ['Como o produto aparece', texto(o.produto_visivel)],
    ['Gancho visual (primeiro quadro)', texto(o.gancho_visual)],
  ]
  const filmar = (o.como_filmar ?? []).filter((t) => t?.trim())
  const cenas = o.cenas ?? []
  const [todas, setTodas] = useState(false)
  const cenasVisiveis = todas ? cenas : cenas.slice(0, CENAS_A_VISTA)

  return (
    <div className="grid gap-4">
      {texto(o.resumo_visual) ? <p className="text-sm leading-relaxed">{o.resumo_visual}</p> : null}
      {texto(o.estilo_label) ? (
        <div>
          <Badge variant="secondary">Estilo: {o.estilo_label}</Badge>
        </div>
      ) : null}

      {campos.some(([, v]) => v) ? (
        <dl className="grid gap-3 sm:grid-cols-2">
          {campos.map(([rotulo, valor]) =>
            valor ? (
              <div key={rotulo} className="grid content-start gap-0.5">
                <dt className="text-xs font-medium text-muted-foreground">{rotulo}</dt>
                <dd className="text-sm">{valor}</dd>
              </div>
            ) : null,
          )}
        </dl>
      ) : null}

      {filmar.length > 0 ? (
        <section className="grid gap-1">
          <h3 className="text-sm font-semibold">Como filmar o seu</h3>
          <ul className="grid list-disc gap-1 pl-5 text-sm">
            {filmar.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {cenas.length > 0 ? (
        <section className="grid gap-2">
          <h3 className="text-sm font-semibold">Cena a cena</h3>
          <ol id="cenas-do-video" className="grid gap-2">
            {cenasVisiveis.map((c) => {
              const quadro = quadros[c.quadro - 1]
              const tempo = typeof c.tempo_s === 'number' ? c.tempo_s : null
              return (
                <li key={c.quadro} className="flex gap-3 rounded-md border bg-muted/30 p-2.5">
                  {quadro?.url ? (
                    <img
                      src={quadro.url}
                      alt={`Quadro ${c.quadro} do vídeo`}
                      loading="lazy"
                      className="h-24 w-14 shrink-0 rounded object-cover"
                    />
                  ) : null}
                  <div className="grid min-w-0 flex-1 content-start gap-1 text-sm">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      {tempo !== null ? (
                        <button
                          type="button"
                          onClick={() => onSeek(tempo)}
                          title={`Ir para ${formatClock(tempo)} no vídeo`}
                          className="rounded border bg-background px-1.5 text-xs font-semibold tabular-nums leading-5 transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {formatClock(tempo)}
                        </button>
                      ) : (
                        <span className="text-xs font-semibold text-muted-foreground">Quadro {c.quadro}</span>
                      )}
                      {texto(c.enquadramento) ? (
                        <span className="text-xs text-muted-foreground">{c.enquadramento}</span>
                      ) : null}
                    </div>
                    {texto(c.o_que_aparece) ? <p>{c.o_que_aparece}</p> : null}
                    {texto(c.produto) ? (
                      <p className="text-muted-foreground">
                        <span className="font-medium text-foreground">Produto:</span> {c.produto}
                      </p>
                    ) : null}
                    {texto(c.texto_na_tela) ? (
                      <p className="text-muted-foreground">
                        <span className="font-medium text-foreground">Texto na tela:</span> “{c.texto_na_tela}”
                      </p>
                    ) : null}
                  </div>
                </li>
              )
            })}
          </ol>
          {cenas.length > CENAS_A_VISTA ? (
            <div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-expanded={todas}
                aria-controls="cenas-do-video"
                onClick={() => setTodas((v) => !v)}
              >
                {todas ? <CaretUp weight="bold" /> : <CaretDown weight="bold" />}
                {todas ? 'Mostrar só o começo' : `Ver as ${cenas.length} cenas`}
              </Button>
            </div>
          ) : null}
        </section>
      ) : null}

      <p className="flex items-start gap-2 text-xs text-muted-foreground">
        <Eye weight="duotone" className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <span>
          {o.aviso}
          {o.quadros_vistos ? ` Quadros vistos: ${o.quadros_vistos}.` : ''}
        </span>
      </p>
    </div>
  )
}

/**
 * Bloco "O que aparece no vídeo" da aba Anatomia (plano v6, E2). A IA recebe os quadros do
 * storyboard numa imagem só e descreve cena a cena. Sem storyboard, o bloco explica o que falta
 * em vez de oferecer o botão. O roteiro de gravação passa a usar essa descrição quando ela existe.
 */
export function VisaoDoVideo({
  creativeId,
  media,
  onSeek,
}: {
  creativeId: number
  media: MediaItem[] | null
  onSeek: (segundos: number) => boolean
}) {
  const ai = useAiResults('creative', creativeId, 'vision')
  const run = useRunVision(creativeId)
  const situacao = situacaoDaTarefaIa<AiVisionOutput>(ai.data, 'vision')
  const quadros = (media ?? [])
    .filter((m) => m.kind === 'storyboard' && m.status === 'ok' && !!m.url)
    .sort((a, b) => a.position - b.position)
  const semQuadros = quadros.length === 0 && !situacao.resultado

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-sm">
          <FilmStrip weight="duotone" className="size-4 text-primary" aria-hidden="true" />
          O que aparece no vídeo
        </CardTitle>
      </CardHeader>
      <CardContent>
        {semQuadros ? (
          <p className="text-sm text-muted-foreground">
            Este anúncio ainda não tem os quadros do vídeo (storyboard). Baixe a mídia do criativo, no painel ao
            lado, para a IA poder olhar.
          </p>
        ) : ai.isPending ? (
          <SkeletonBlock variant="analise" label="Carregando a leitura do vídeo…" />
        ) : ai.isError ? (
          <ErrorState compact error={ai.error} onRetry={() => void ai.refetch()} />
        ) : (
          <BlocoIa<AiVisionOutput>
            situacao={situacao}
            habilitada={ai.data?.enabled}
            onPedir={(force) => run.mutateAsync({ force })}
            pedindo={run.isPending}
            erroPedido={run.error}
            etapas={ETAPAS}
            rotuloPedir="Ver o vídeo com a IA"
            rotuloRefazer="Ver de novo"
            tituloAndamento="IA olhando os quadros do vídeo"
            convite={`A IA olha ${quadros.length} ${quadros.length === 1 ? 'quadro' : 'quadros'} do vídeo e descreve cenário, enquadramento, como o produto aparece e o texto na tela.`}
            notaDoBotao="Cada leitura custa perto de um centavo."
          >
            {(o) => <Saida o={o} quadros={quadros} onSeek={onSeek} />}
          </BlocoIa>
        )}
      </CardContent>
    </Card>
  )
}
