import { useState } from 'react'
import { Eye, PencilSimple, ThumbsDown, ThumbsUp } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { SeloVeredito } from '@/components/creative/SeloVeredito'
import { BandeirasDeRisco, Certeza, SeloDisfarce, SeloNaoModelar } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select } from '@/components/ui/select'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useSensitiveFeedback } from '@/hooks/useSensitive'
import { formatNumber } from '@/lib/format'
import {
  GRUPOS_NICHO,
  mensagemDaApi,
  motivosNaoModelar,
  nicho as acharNicho,
  nichoESubnicho,
  NICHOS,
  porQueCaiuAqui,
  rotuloCampo,
  termosQueBateram,
  VEREDITOS,
} from '@/lib/sensitive'
import type { CreativeSensitiveBlock, SensitiveCreativeItem, SensitiveVerdict } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Pé do cartão de criativo sensível: nicho e subnicho, certeza, "não modelar", bandeiras de risco,
 * o "por que caiu aqui", o anunciante e a correção do usuário. Ver [[plano-v5-nichos-sensiveis]].
 */
export function RodapeSensivel({ item }: { item: SensitiveCreativeItem }) {
  const b = item.sensitive
  const motivos = b.do_not_model ? motivosNaoModelar(b) : []
  const porque = porQueCaiuAqui(b.matched)
  const termos = termosQueBateram(b.matched, 8)
  const acompanhado = item.page_tracking === 'watch' || item.page_tracking === 'auto'
  const fora = b.status === 'fora'

  return (
    <div className={cn('grid gap-1.5 border-t px-3 py-2 text-xs', fora && 'opacity-60')}>
      <div className="flex min-w-0 items-center justify-between gap-2">
        <span className="min-w-0 truncate font-semibold" title={nichoESubnicho(b)}>
          {fora ? 'Fora dos nichos sensíveis' : nichoESubnicho(b)}
        </span>
        <Certeza bloco={b} className="shrink-0" />
      </div>

      {b.do_not_model || b.obfuscated || b.risk_flags?.length || item.verdict ? (
        <div className="flex flex-wrap items-center gap-1">
          {/* "Não modelar" usa os motivos do bloco sensível; os outros dois níveis vêm do veredito. */}
          {b.do_not_model ? <SeloNaoModelar motivos={motivos} /> : <SeloVeredito veredito={item.verdict} />}
          {b.obfuscated ? <SeloDisfarce /> : null}
          <BandeirasDeRisco flags={b.risk_flags} max={b.do_not_model ? 1 : 2} />
        </div>
      ) : null}

      {porque ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <p tabIndex={0} className="cursor-help truncate text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <span className="font-medium text-foreground">Por que caiu aqui:</span> {porque}
            </p>
          </TooltipTrigger>
          <TooltipContent className="max-w-xs">
            <p className="font-medium">Termos do dicionário que bateram</p>
            <ul className="mt-1 grid gap-0.5">
              {termos.map((m) => (
                <li key={`${m.term}|${m.field}`}>
                  "{m.term}" em {rotuloCampo(m.field)}
                  {m.via_deobfuscation ? ' (escrita disfarçada)' : ''}
                  {m.kind === 'negativo' ? ' (tira do nicho)' : ''}
                </li>
              ))}
            </ul>
          </TooltipContent>
        </Tooltip>
      ) : null}

      {typeof item.page_sens_ads === 'number' && item.page_sens_ads > 1 ? (
        <p className="flex items-center gap-1 text-muted-foreground">
          <span>
            Anunciante com <span className="font-medium tabular-nums text-foreground">{formatNumber(item.page_sens_ads)}</span>{' '}
            anúncios sensíveis
          </span>
          {acompanhado ? (
            <span className="inline-flex items-center gap-0.5 font-medium text-success">
              <Eye weight="bold" className="size-3" aria-hidden="true" />
              acompanhado
            </span>
          ) : null}
        </p>
      ) : acompanhado ? (
        <p className="inline-flex items-center gap-1 font-medium text-success">
          <Eye weight="bold" className="size-3" aria-hidden="true" />
          Anunciante acompanhado
        </p>
      ) : null}

      <CorrecaoSensivel id={item.id} bloco={b} />
    </div>
  )
}

const BOTAO_CORRECAO =
  'inline-flex min-h-7 items-center gap-1 rounded-md border px-2 text-2xs font-medium transition-colors duration-rapida ease-saida hover:border-primary/50 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

/** Certo / Nicho errado / Não é sensível. A mudança aparece na hora; se falhar, volta. */
export function CorrecaoSensivel({
  id,
  bloco,
  className,
}: {
  id: number
  bloco: Pick<CreativeSensitiveBlock, 'user_verdict' | 'primary_niche' | 'primary_subniche' | 'status'>
  className?: string
}) {
  const feedback = useSensitiveFeedback()
  const [nichoAberto, setNichoAberto] = useState(false)
  const [mudando, setMudando] = useState(false)
  const veredito = bloco.user_verdict

  function enviar(verdict: SensitiveVerdict, niche?: string, subniche?: string | null) {
    // "Certo" sem nicho (criativo ainda sem classificação) pede o nicho, como "Nicho errado".
    if (verdict === 'certo' && !bloco.primary_niche) {
      setNichoAberto(true)
      return
    }
    feedback.mutate(
      { id, body: { verdict, niche: niche ?? (verdict === 'certo' ? bloco.primary_niche : undefined), subniche } },
      {
        onSuccess: () => {
          setMudando(false)
          setNichoAberto(false)
          toast.success(
            verdict === 'certo'
              ? 'Anotado: a classificação está certa.'
              : verdict === 'nicho_errado'
                ? 'Nicho corrigido. O dicionário aprende com isso.'
                : 'Anotado: não é sensível. Ele sai da lista na próxima atualização.',
          )
        },
        onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui salvar a correção. Tente de novo.')),
      },
    )
  }

  if (veredito && !mudando) {
    return (
      <div className={cn('flex flex-wrap items-center gap-x-2 gap-y-1 text-2xs text-muted-foreground', className)}>
        <span>
          Você marcou: <span className="font-medium text-foreground">{VEREDITOS[veredito] ?? veredito}</span>
        </span>
        <button
          type="button"
          onClick={() => setMudando(true)}
          className="rounded underline-offset-2 hover:text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          Mudar
        </button>
      </div>
    )
  }

  return (
    <>
      <div className={cn('flex flex-wrap items-center gap-1', className)} role="group" aria-label="Corrigir a classificação">
        <button type="button" className={BOTAO_CORRECAO} disabled={feedback.isPending} onClick={() => enviar('certo')}>
          <ThumbsUp weight="duotone" className="size-3.5 text-success" aria-hidden="true" />
          Certo
        </button>
        <button type="button" className={BOTAO_CORRECAO} disabled={feedback.isPending} onClick={() => setNichoAberto(true)}>
          <PencilSimple weight="duotone" className="size-3.5 text-primary" aria-hidden="true" />
          Nicho errado
        </button>
        <button type="button" className={BOTAO_CORRECAO} disabled={feedback.isPending} onClick={() => enviar('nao_sensivel')}>
          <ThumbsDown weight="duotone" className="size-3.5 text-perigo" aria-hidden="true" />
          Não é sensível
        </button>
      </div>
      <NichoErradoDialog
        open={nichoAberto}
        onOpenChange={setNichoAberto}
        nichoAtual={bloco.primary_niche}
        subnichoAtual={bloco.primary_subniche}
        pendente={feedback.isPending}
        semClassificacao={!bloco.primary_niche}
        onConfirmar={(n, sub) => enviar(bloco.primary_niche ? 'nicho_errado' : 'certo', n, sub)}
      />
    </>
  )
}

/** Escolha do nicho certo (e do subnicho, se houver). */
function NichoErradoDialog({
  open,
  onOpenChange,
  nichoAtual,
  subnichoAtual,
  pendente,
  semClassificacao,
  onConfirmar,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  nichoAtual: string | null
  subnichoAtual: string | null
  pendente: boolean
  semClassificacao: boolean
  onConfirmar: (nicho: string, subnicho: string | null) => void
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>{semClassificacao ? 'De qual nicho é este anúncio?' : 'Qual é o nicho certo?'}</DialogTitle>
          <DialogDescription>
            A correção fica gravada e a reclassificação automática não desfaz. O dicionário usa isso para aprender.
          </DialogDescription>
        </DialogHeader>
        {/* O formulário só monta com a janela aberta: cada abertura começa do nicho atual. */}
        <FormNicho
          nichoAtual={nichoAtual}
          subnichoAtual={subnichoAtual}
          pendente={pendente}
          onCancelar={() => onOpenChange(false)}
          onConfirmar={onConfirmar}
        />
      </DialogContent>
    </Dialog>
  )
}

function FormNicho({
  nichoAtual,
  subnichoAtual,
  pendente,
  onCancelar,
  onConfirmar,
}: {
  nichoAtual: string | null
  subnichoAtual: string | null
  pendente: boolean
  onCancelar: () => void
  onConfirmar: (nicho: string, subnicho: string | null) => void
}) {
  const [escolhido, setEscolhido] = useState(nichoAtual ?? '')
  const [sub, setSub] = useState(subnichoAtual ?? '')
  const subs = acharNicho(escolhido)?.subs ?? []
  const mesmo = escolhido === (nichoAtual ?? '') && sub === (subnichoAtual ?? '')

  return (
    <form
      className="grid gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (escolhido) onConfirmar(escolhido, sub || null)
      }}
    >
      <label className="grid gap-1 text-xs font-medium text-muted-foreground">
        Nicho
        <Select
          value={escolhido}
          onChange={(e) => {
            setEscolhido(e.target.value)
            setSub('')
          }}
          required
        >
          <option value="" disabled>
            Escolha o nicho
          </option>
          {GRUPOS_NICHO.map((g) => (
            <optgroup key={g} label={g}>
              {NICHOS.filter((n) => n.grupo === g).map((n) => (
                <option key={n.key} value={n.key}>
                  {n.label}
                </option>
              ))}
            </optgroup>
          ))}
        </Select>
      </label>
      {subs.length ? (
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Subnicho (opcional)
          <Select value={sub} onChange={(e) => setSub(e.target.value)}>
            <option value="">Sem subnicho</option>
            {subs.map((x) => (
              <option key={x.key} value={x.key}>
                {x.label}
              </option>
            ))}
          </Select>
        </label>
      ) : null}
      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onCancelar}>
          Cancelar
        </Button>
        <Button type="submit" disabled={!escolhido || pendente || (mesmo && !!nichoAtual)}>
          {pendente ? 'Salvando…' : 'Salvar correção'}
        </Button>
      </DialogFooter>
    </form>
  )
}
