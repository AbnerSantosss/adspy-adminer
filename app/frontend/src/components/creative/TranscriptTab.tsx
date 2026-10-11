import { useState } from 'react'
import { MicrophoneSlash, SpeakerSlash, Waveform } from '@phosphor-icons/react'
import { CopyButton } from '@/components/common/CopyButton'
import { EmptyState } from '@/components/common/EmptyState'
import { JobButton } from '@/components/common/JobButton'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { formatClock, formatDateTime } from '@/lib/format'
import type { CreativeAnalysis } from '@/lib/types'
import { cn } from '@/lib/utils'

interface TranscriptTabProps {
  analysis: CreativeAnalysis | null
  /** O criativo é um vídeo? Imagens e carrosséis não têm fala. */
  ehVideo: boolean
  /** O vídeo já foi arquivado no disco (a transcrição roda em cima do arquivo). */
  temVideoArquivado: boolean
  transcrevendo: boolean
  enfileirando: boolean
  onTranscrever: () => Promise<boolean>
  onSeek: (segundos: number) => boolean
}

type Versao = 'original' | 'pt'

export function TranscriptTab({
  analysis,
  ehVideo,
  temVideoArquivado,
  transcrevendo,
  enfileirando,
  onTranscrever,
  onSeek,
}: TranscriptTabProps) {
  const [versao, setVersao] = useState<Versao>('original')
  const original = analysis?.transcript?.trim() || null
  const portugues = analysis?.transcript_pt?.trim() || null
  const segmentos = (analysis?.segments ?? []).filter((s) => s.text?.trim())
  const semAudio = analysis?.no_audio === true
  // Vídeo sem faixa de áudio conta como transcrição concluída, mesmo sem data registrada.
  const jaTranscreveu = !!analysis?.transcribed_at || semAudio

  if (!original && !(jaTranscreveu && !transcrevendo)) {
    if (!ehVideo) {
      return (
        <EmptyState
          icon={MicrophoneSlash}
          title="Este criativo não é um vídeo"
          description="Só vídeos têm fala para transcrever. O texto do anúncio aparece na coluna da esquerda."
        />
      )
    }
    return (
      <EmptyState
        icon={Waveform}
        title="A fala deste vídeo ainda não foi transcrita"
        description={
          temVideoArquivado
            ? 'A transcrição roda no seu computador, sem custo. Depois dela dá para clicar numa frase e o vídeo pula para o momento.'
            : 'Baixe o vídeo primeiro (play na coluna da esquerda). A transcrição é feita em cima do arquivo guardado no seu computador.'
        }
        action={
          <JobButton
            busy={transcrevendo}
            queuedLabel={transcrevendo ? 'Processando…' : 'Na fila…'}
            disabled={!temVideoArquivado || enfileirando}
            title={temVideoArquivado ? undefined : 'Baixe o vídeo antes de transcrever.'}
            onRun={onTranscrever}
          >
            <Waveform weight="duotone" />
            Transcrever
          </JobButton>
        }
      />
    )
  }

  if (!original && semAudio) {
    return (
      <EmptyState
        icon={SpeakerSlash}
        title="Vídeo sem áudio"
        description={`Este vídeo não tem faixa de som: só imagem e texto na tela. Não há fala para transcrever${
          analysis?.transcribed_at ? ` (conferido em ${formatDateTime(analysis.transcribed_at)})` : ''
        }. Para modelar, use o storyboard e o texto do anúncio.`}
      />
    )
  }

  if (!original) {
    return (
      <EmptyState
        icon={MicrophoneSlash}
        title="Este vídeo não tem fala."
        description={`A transcrição rodou${
          analysis?.transcribed_at ? ` em ${formatDateTime(analysis.transcribed_at)}` : ''
        } e não encontrou nenhuma voz. Provavelmente é só música ou legenda na tela.`}
      />
    )
  }

  const mostrandoPt = versao === 'pt' && !!portugues
  const textoCompleto = mostrandoPt ? portugues : original

  return (
    <Card>
      <CardContent className="grid gap-4 pt-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            {portugues ? (
              <div role="group" aria-label="Versão do texto" className="inline-flex rounded-md bg-muted p-0.5">
                {(
                  [
                    ['original', 'Original'],
                    ['pt', 'Português'],
                  ] as const
                ).map(([valor, rotulo]) => (
                  <button
                    key={valor}
                    type="button"
                    aria-pressed={versao === valor}
                    onClick={() => setVersao(valor)}
                    className={cn(
                      'rounded px-3 py-1 text-xs font-medium transition-colors',
                      versao === valor ? 'bg-background shadow' : 'text-muted-foreground hover:text-foreground',
                    )}
                  >
                    {rotulo}
                  </button>
                ))}
              </div>
            ) : null}
            {analysis?.language ? <Badge variant="outline">Idioma: {analysis.language}</Badge> : null}
          </div>
          <CopyButton text={textoCompleto ?? ''} label="Copiar tudo" />
        </div>

        {mostrandoPt ? (
          <>
            <p className="text-xs text-muted-foreground">
              A tradução não tem marcação de tempo. Volte para “Original” para clicar nas frases e pular o vídeo.
            </p>
            <p className="whitespace-pre-line text-sm leading-relaxed">{portugues}</p>
          </>
        ) : segmentos.length > 0 ? (
          <>
            <p className="text-xs text-muted-foreground">Clique numa frase para pular o vídeo até esse momento.</p>
            <ol className="grid gap-0.5">
              {segmentos.map((s, i) => (
                <li key={i}>
                  <button
                    type="button"
                    onClick={() => onSeek(s.start)}
                    className="flex w-full items-baseline gap-3 rounded px-2 py-1.5 text-left text-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="w-12 shrink-0 font-mono text-xs text-muted-foreground">{formatClock(s.start)}</span>
                    <span className="min-w-0">{s.text.trim()}</span>
                  </button>
                </li>
              ))}
            </ol>
          </>
        ) : (
          <p className="whitespace-pre-line text-sm leading-relaxed">{original}</p>
        )}
      </CardContent>
    </Card>
  )
}
