import { useState } from 'react'
import { Archive, Export, FolderPlus, Waveform, X } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { CollectionPicker } from '@/components/creative/CollectionPicker'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { PathsDialog } from '@/components/common/PathsDialog'
import { Button } from '@/components/ui/button'
import { api, ApiError, apiJson } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import { DURACAO, EASE_RECOLHE, EASE_SAIDA, m, Shimmer, SwapText, useReducedMotion } from '@/lib/motion'

interface BatchBarProps {
  ids: number[]
  onClear: () => void
}

type Acao = 'archive' | 'transcribe' | 'export'

const ROTULO: Record<Acao, { gerundio: string; pronto: string }> = {
  archive: { gerundio: 'Arquivando vídeos…', pronto: 'enviados para arquivar' },
  transcribe: { gerundio: 'Transcrevendo…', pronto: 'enviados para transcrever' },
  export: { gerundio: 'Exportando fichas…', pronto: 'fichas exportadas' },
}

/**
 * Barra fixa no rodapé com as ações em lote. As chamadas são feitas uma a uma, para não sobrecarregar a API.
 * Entra de baixo (16 px, 300 ms) ao selecionar e sai ao limpar (220 ms, curva de saída): quem usa
 * envolve a barra em `<AnimatePresence>`. O número troca com `SwapText`; a ação rodando ganha varredura.
 */
export function BatchBar({ ids, onClear }: BatchBarProps) {
  const [colecaoAberta, setColecaoAberta] = useState(false)
  const [confirmando, setConfirmando] = useState<Acao | null>(null)
  const [rodando, setRodando] = useState<Acao | null>(null)
  const [caminhos, setCaminhos] = useState<string[]>([])
  const [caminhosAberto, setCaminhosAberto] = useState(false)
  const reduzir = useReducedMotion()

  async function executar(acao: Acao) {
    setRodando(acao)
    let ok = 0
    const falhas: string[] = []
    const gerados: string[] = []
    for (const id of ids) {
      try {
        if (acao === 'export') {
          const r = await apiJson.post<{ path: string }>(`/creatives/${id}/export`)
          if (r?.path) gerados.push(r.path)
        } else {
          await api(`/creatives/${id}/${acao}`, { method: 'POST' })
        }
        ok++
      } catch (err) {
        falhas.push(err instanceof ApiError ? err.detail : 'erro de conexão')
      }
    }
    setRodando(null)

    const n = (v: number) => `${formatNumber(v)} ${v === 1 ? 'criativo' : 'criativos'}`
    if (falhas.length === 0) {
      toast.success(`${n(ok)} ${ROTULO[acao].pronto}.`)
    } else if (ok === 0) {
      toast.error(`Nenhum criativo foi processado. Motivo: ${falhas[0]}`)
    } else {
      toast.warning(`${n(ok)} ${ROTULO[acao].pronto}, ${formatNumber(falhas.length)} com problema. Motivo: ${falhas[0]}`)
    }
    if (acao === 'export' && gerados.length > 0) {
      setCaminhos(gerados)
      setCaminhosAberto(true)
    }
  }

  const quantos = `${formatNumber(ids.length)} ${ids.length === 1 ? 'criativo' : 'criativos'}`

  return (
    <>
      <m.div
        role="region"
        aria-label="Ações em lote"
        className="sticky bottom-3 z-20 mt-4 flex flex-wrap items-center gap-2 rounded-lg border bg-card p-3 shadow-lg"
        initial={{ opacity: 0, y: reduzir ? 0 : 16 }}
        animate={{ opacity: 1, y: 0, transition: { duration: reduzir ? 0.12 : DURACAO.recolhe, ease: EASE_SAIDA } }}
        exit={{ opacity: 0, y: reduzir ? 0 : 16, transition: { duration: reduzir ? 0.08 : 0.22, ease: EASE_RECOLHE } }}
      >
        {/* O `aria-live` fica no parágrafo: o SwapText troca só o número, sem anunciar duas vezes. */}
        <p className="mr-auto text-sm font-medium" aria-live="polite">
          <SwapText value={ids.length} className="tabular-nums">{formatNumber(ids.length)}</SwapText>{' '}
          {ids.length === 1 ? 'criativo selecionado' : 'criativos selecionados'}
        </p>
        <Button variant="outline" size="sm" disabled={rodando !== null} onClick={() => setColecaoAberta(true)}>
          <FolderPlus weight="duotone" />
          Adicionar à coleção
        </Button>
        <Button variant="outline" size="sm" className="relative overflow-hidden" disabled={rodando !== null} onClick={() => setConfirmando('archive')}>
          <Shimmer active={rodando === 'archive'} />
          <Archive weight="duotone" />
          {rodando === 'archive' ? ROTULO.archive.gerundio : 'Arquivar vídeo'}
        </Button>
        <Button variant="outline" size="sm" className="relative overflow-hidden" disabled={rodando !== null} onClick={() => setConfirmando('transcribe')}>
          <Shimmer active={rodando === 'transcribe'} />
          <Waveform weight="duotone" />
          {rodando === 'transcribe' ? ROTULO.transcribe.gerundio : 'Transcrever'}
        </Button>
        <Button variant="outline" size="sm" className="relative overflow-hidden" disabled={rodando !== null} onClick={() => executar('export')}>
          <Shimmer active={rodando === 'export'} />
          <Export weight="duotone" />
          {rodando === 'export' ? ROTULO.export.gerundio : 'Exportar fichas'}
        </Button>
        <Button variant="ghost" size="sm" disabled={rodando !== null} onClick={onClear}>
          <X weight="duotone" />
          Limpar seleção
        </Button>
      </m.div>

      {colecaoAberta ? (
        <CollectionPicker
          open
          onOpenChange={setColecaoAberta}
          mode="add"
          creativeIds={ids}
        />
      ) : null}
      <ConfirmDialog
        open={confirmando !== null}
        onOpenChange={(aberto) => {
          if (!aberto) setConfirmando(null)
        }}
        title={confirmando === 'transcribe' ? `Transcrever ${quantos}?` : `Arquivar o vídeo de ${quantos}?`}
        description={
          confirmando === 'transcribe'
            ? 'A transcrição roda no seu computador, um vídeo por vez e sem custo. Só vale para criativos com vídeo arquivado; os outros são pulados.'
            : 'Os vídeos são baixados para o seu computador, um por vez, e o storyboard é gerado em seguida. Criativos sem vídeo são pulados.'
        }
        confirmLabel={confirmando === 'transcribe' ? 'Transcrever' : 'Arquivar'}
        onConfirm={() => {
          const acao = confirmando
          setConfirmando(null)
          if (acao) void executar(acao)
        }}
      />
      <PathsDialog
        open={caminhosAberto}
        onOpenChange={setCaminhosAberto}
        title={`${formatNumber(caminhos.length)} ${caminhos.length === 1 ? 'ficha exportada' : 'fichas exportadas'}`}
        paths={caminhos}
      />
    </>
  )
}
