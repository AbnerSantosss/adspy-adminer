import { useState, type ReactNode } from 'react'
import { ArrowCounterClockwise, ArrowLeft, ArrowsClockwise, CaretRight } from '@phosphor-icons/react'
import { Link, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { ErrorState } from '@/components/common/ErrorState'
import { JobButton } from '@/components/common/JobButton'
import { Skeleton } from '@/components/common/Skeleton'
import { PageHeader } from '@/components/layout/PageHeader'
import { AiStatusCard } from '@/components/settings/AiStatusCard'
import { EmailSection } from '@/components/settings/EmailSection'
import { ExportSection } from '@/components/settings/ExportSection'
import { MyProductsSection } from '@/components/settings/MyProductsSection'
import { SignaturesSection } from '@/components/settings/SignaturesSection'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { useResetSettings, useRescore, useSaveSettings, useSettings } from '@/hooks/useSettings'
import { ApiError } from '@/lib/api'
import type { SettingGroup, SettingItem } from '@/lib/types'

const GRUPOS: { value: SettingGroup; titulo: string; descricao: string }[] = [
  {
    value: 'selos',
    titulo: 'Regras dos selos',
    descricao: 'Quantos dias e quantas variações um criativo precisa ter para ganhar cada selo.',
  },
  {
    value: 'nota',
    titulo: 'Pesos da nota',
    descricao: 'Quanto cada sinal (tempo no ar, variações, crescimento, réplicas) vale na nota de 0 a 100.',
  },
  {
    value: 'coleta',
    titulo: 'Coleta',
    descricao: 'Limites e horários da coleta automática de anúncios.',
  },
  {
    value: 'midia',
    titulo: 'Mídia',
    descricao: 'O que baixar e guardar de imagens e vídeos, e por quanto tempo.',
  },
  {
    value: 'precificacao',
    titulo: 'Precificação',
    descricao:
      'Custos por venda (frete, taxas, imposto, reembolsos) e câmbio usados para calcular preço mínimo, lucro e CPA máximo de cada produto.',
  },
  {
    value: 'oportunidade',
    titulo: 'Opportunity Score',
    descricao:
      'Quanto cada sinal vale na nota de oportunidade do produto, as notas de corte do veredito (Modelar, Validar, Descartar) e as categorias que você quer achar primeiro.',
  },
  {
    value: 'sensiveis',
    titulo: 'Nichos sensíveis',
    descricao:
      'Quanto da coleta vai para impotência, calvície, emagrecimento e afins, em quais países, e a partir de que nota um criativo entra em nicho sensível.',
  },
  {
    value: 'ia',
    titulo: 'Inteligência artificial',
    descricao: 'A IA monta a anatomia do anúncio, traduz e adapta para o Brasil, dá o veredito e o resumo do produto e escreve roteiros. Escolha o fornecedor e cole a chave; cada uso pago conta no teto mensal.',
  },
  {
    value: 'operacao',
    titulo: 'Operação',
    descricao: 'Backups, limpeza automática e outros cuidados de manutenção do sistema.',
  },
]

interface Topico {
  id: string
  titulo: string
  descricao: string
}

const OUTROS: Topico = {
  id: 'outros',
  titulo: 'Outras configurações',
  descricao: 'Ajustes que não se encaixam nos outros tópicos.',
}

/** Tópicos que não vêm da lista de configurações da API. */
const FIXOS: Topico[] = [
  { id: 'email', titulo: 'E-mail', descricao: 'Resumo diário por e-mail e envio de teste.' },
  { id: 'produtos', titulo: 'Meus produtos', descricao: 'Os produtos que você vende, usados pela IA para adaptar anúncios.' },
  {
    id: 'assinaturas',
    titulo: 'Assinaturas',
    descricao: 'Trechos que identificam o checkout, a plataforma e os pixels de uma página de venda.',
  },
  { id: 'exportacao', titulo: 'Exportação', descricao: 'Onde ficam as fichas de criativos e de coleções que você exporta.' },
]

/** Nome do parâmetro da URL que guarda o tópico aberto. */
const PARAMETRO = 'secao'

/** Settings que a seção de IA (`AiStatusCard`) desenha com controles próprios. */
function ehCampoDaSecaoIa(key: string): boolean {
  return key === 'ai_on' || key === 'ai_monthly_cap_usd' || key.startsWith('ai_routing.')
}

type Rascunho =Record<string, string | boolean>

function comoTexto(item: SettingItem): string {
  const v = item.value
  if (item.type === 'json') return JSON.stringify(v ?? null, null, 2)
  if (v === null || v === undefined) return ''
  if (item.type === 'list' && Array.isArray(v)) return v.join(', ')
  return String(v)
}

function valorAtual(item: SettingItem, rascunho: Rascunho): string | boolean {
  if (item.key in rascunho) return rascunho[item.key]
  if (item.type === 'bool') return Boolean(item.value)
  return comoTexto(item)
}

/** Converte o que está na tela no valor que a API espera. Devolve erro em português se não der. */
function converter(item: SettingItem, bruto: string | boolean): { ok: true; valor: unknown } | { ok: false; erro: string } {
  if (item.type === 'bool') return { ok: true, valor: Boolean(bruto) }
  const texto = String(bruto)
  if (item.type === 'number') {
    const n = Number(texto.trim().replace(',', '.'))
    if (texto.trim() === '' || Number.isNaN(n)) return { ok: false, erro: 'Digite um número.' }
    return { ok: true, valor: n }
  }
  if (item.type === 'json') {
    try {
      return { ok: true, valor: JSON.parse(texto) }
    } catch {
      return { ok: false, erro: 'O formato não está certo. Confira as chaves, aspas e vírgulas.' }
    }
  }
  if (item.type === 'list') {
    const itens = texto
      .split(',')
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean)
    return { ok: true, valor: itens }
  }
  return { ok: true, valor: texto }
}

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

export default function Settings() {
  const { data, isPending, isError, error, refetch } = useSettings()
  const recalcular = useRescore()
  const [params] = useSearchParams()

  const conhecidos = GRUPOS.map((g) => g.value as string)
  const outros = (data ?? []).filter((i) => !conhecidos.includes(i.group))

  // Enquanto a API não responde, a lista mostra todos os grupos; depois, só os que têm o que ajustar.
  // A seção de IA sempre aparece: mesmo sem campos ajustáveis, mostra a situação da chave e do gasto.
  const topicos: Topico[] = [
    ...GRUPOS.filter((g) => !data || g.value === 'ia' || data.some((i) => i.group === g.value)).map((g) => ({
      id: g.value as string,
      titulo: g.titulo,
      descricao: g.descricao,
    })),
    ...(outros.length > 0 ? [OUTROS] : []),
    ...FIXOS,
  ]
  const aberto = topicos.find((t) => t.id === params.get(PARAMETRO)) ?? null

  function conteudo(topico: Topico) {
    if (topico.id === 'email') return <EmailSection />
    if (topico.id === 'produtos') return <MyProductsSection />
    if (topico.id === 'assinaturas') return <SignaturesSection />
    if (topico.id === 'exportacao') return <ExportSection />
    if (isError) {
      return <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
    }
    if (isPending) return <Skeleton className="h-40 w-full" />
    if (topico.id === OUTROS.id) {
      return <Secao grupo={{ value: 'coleta', titulo: OUTROS.titulo, descricao: OUTROS.descricao }} itens={outros} />
    }
    const grupo = GRUPOS.find((g) => g.value === topico.id)
    if (!grupo) return null
    // Na IA, interruptor, teto e roteamento são desenhados pelo `AiStatusCard`; o resto (se houver) vira campo.
    const itens = data.filter(
      (i) => i.group === grupo.value && !(grupo.value === 'ia' && ehCampoDaSecaoIa(i.key)),
    )
    return <Secao grupo={grupo} itens={itens} topo={grupo.value === 'ia' ? <AiStatusCard /> : undefined} />
  }

  return (
    <div>
      <PageHeader
        title="Configurações"
        description="Ajuste as regras dos selos, os pesos da nota e a coleta. Depois de mudar regras ou pesos, recalcule as notas e os selos."
        actions={
          <JobButton
            variant="outline"
            onRun={async () => {
              try {
                await recalcular.mutateAsync()
                toast.success('Recálculo colocado na fila. As notas e os selos se atualizam em instantes.')
              } catch (err) {
                toast.error(mensagem(err, 'Não consegui iniciar o recálculo.'))
              }
            }}
          >
            <ArrowsClockwise weight="duotone" />
            Recalcular notas e selos
          </JobButton>
        }
      />

      {aberto ? (
        <div className="grid gap-4">
          <div>
            <Button asChild variant="ghost" size="sm">
              <Link to="/config">
                <ArrowLeft weight="duotone" />
                Voltar para as configurações
              </Link>
            </Button>
          </div>
          {conteudo(aberto)}
        </div>
      ) : (
        <Card>
          <ul className="divide-y">
            {topicos.map((t) => (
              <li key={t.id}>
                <Link
                  to={`?${PARAMETRO}=${t.id}`}
                  className="flex items-center justify-between gap-4 p-4 transition-colors hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:outline-none"
                >
                  <div className="grid gap-1">
                    <span className="text-sm font-semibold">{t.titulo}</span>
                    <span className="text-sm text-muted-foreground">{t.descricao}</span>
                  </div>
                  <CaretRight weight="bold" className="h-4 w-4 shrink-0 text-muted-foreground" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}

function Secao({
  grupo,
  itens,
  topo,
}: {
  grupo: { value: SettingGroup; titulo: string; descricao: string }
  itens: SettingItem[]
  /** Conteúdo extra antes dos campos (ex.: situação da IA). */
  topo?: ReactNode
}) {
  const [rascunho, setRascunho] = useState<Rascunho>({})
  const [confirmando, setConfirmando] = useState(false)
  const salvar = useSaveSettings()
  const restaurar = useResetSettings()

  const editados = itens.filter((i) => i.key in rascunho)
  const erros: Record<string, string> = {}
  for (const i of editados) {
    const r = converter(i, rascunho[i.key])
    if (!r.ok) erros[i.key] = r.erro
  }
  const temErro = Object.keys(erros).length > 0
  const mudou = editados.some((i) => {
    const r = converter(i, rascunho[i.key])
    return !r.ok || JSON.stringify(r.valor) !== JSON.stringify(i.value)
  })

  function editar(item: SettingItem, valor: string | boolean) {
    setRascunho((atual) => ({ ...atual, [item.key]: valor }))
  }

  async function aoSalvar() {
    const corpo: Record<string, unknown> = {}
    for (const i of editados) {
      const r = converter(i, rascunho[i.key])
      if (r.ok) corpo[i.key] = r.valor
    }
    try {
      await salvar.mutateAsync(corpo)
      setRascunho({})
      toast.success(`“${grupo.titulo}” salvo.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar. Confira os valores.'))
    }
  }

  async function aoRestaurar() {
    try {
      await restaurar.mutateAsync(itens.map((i) => i.key))
      setRascunho({})
      setConfirmando(false)
      toast.success(`“${grupo.titulo}” voltou ao padrão.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui restaurar o padrão.'))
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{grupo.titulo}</CardTitle>
        <CardDescription>{grupo.descricao}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        {topo}
        {itens.map((item) => (
          <Campo
            key={item.key}
            item={item}
            valor={valorAtual(item, rascunho)}
            erro={erros[item.key]}
            onChange={(v) => editar(item, v)}
          />
        ))}

        {itens.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2 border-t pt-4">
          <Button onClick={aoSalvar} loading={salvar.isPending} disabled={!mudou || temErro || salvar.isPending}>
            {salvar.isPending ? 'Salvando…' : 'Salvar'}
          </Button>
          <Button variant="ghost" onClick={() => setConfirmando(true)} disabled={restaurar.isPending}>
            <ArrowCounterClockwise weight="duotone" />
            Restaurar padrão
          </Button>
          {mudou ? <span className="text-xs text-muted-foreground">Você tem alterações não salvas.</span> : null}
        </div>
        ) : null}
      </CardContent>

      <Dialog open={confirmando} onOpenChange={setConfirmando}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Restaurar o padrão?</DialogTitle>
            <DialogDescription>
              Todos os campos de “{grupo.titulo}” voltam aos valores originais do sistema. Os valores que você ajustou
              serão perdidos.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setConfirmando(false)}>
              Cancelar
            </Button>
            <Button variant="destructive" onClick={aoRestaurar} loading={restaurar.isPending} disabled={restaurar.isPending}>
              {restaurar.isPending ? 'Restaurando…' : 'Restaurar padrão'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}

function Campo({
  item,
  valor,
  erro,
  onChange,
}: {
  item: SettingItem
  valor: string | boolean
  erro?: string
  onChange: (valor: string | boolean) => void
}) {
  const id = `cfg-${item.key}`
  const ajudaId = `${id}-ajuda`
  const padrao =
    item.type === 'bool'
      ? item.default
        ? 'ligado'
        : 'desligado'
      : item.type === 'json'
        ? null
        : item.default === null || item.default === undefined
          ? null
          : Array.isArray(item.default)
            ? item.default.join(', ')
            : String(item.default)

  const descricao = (
    <>
      {item.description ? (
        <p id={ajudaId} className="text-xs text-muted-foreground">
          {item.description}
        </p>
      ) : null}
      {padrao !== null ? <p className="text-xs text-muted-foreground">Padrão: {padrao}</p> : null}
      {erro ? (
        <p role="alert" className="text-xs text-destructive">
          {erro}
        </p>
      ) : null}
    </>
  )

  if (item.type === 'bool') {
    return (
      <div className="flex items-start justify-between gap-4">
        <div className="grid gap-1">
          <label htmlFor={id} className="text-sm font-medium">
            {item.label}
          </label>
          {descricao}
        </div>
        <Switch id={id} checked={Boolean(valor)} onCheckedChange={onChange} aria-describedby={item.description ? ajudaId : undefined} />
      </div>
    )
  }

  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {item.label}
      </label>
      {item.type === 'json' ? (
        <Textarea
          id={id}
          value={String(valor)}
          onChange={(e) => onChange(e.target.value)}
          rows={6}
          spellCheck={false}
          aria-invalid={!!erro}
          aria-describedby={item.description ? ajudaId : undefined}
          className="font-mono text-xs"
        />
      ) : (
        <Input
          id={id}
          type="text"
          inputMode={item.type === 'number' ? 'decimal' : undefined}
          value={String(valor)}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={!!erro}
          aria-describedby={item.description ? ajudaId : undefined}
          className={item.type === 'number' ? 'max-w-40' : 'max-w-md'}
        />
      )}
      {descricao}
    </div>
  )
}
