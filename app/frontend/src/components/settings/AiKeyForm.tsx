import { useState } from 'react'
import { Eye, EyeSlash, FloppyDisk, Key, PlugsConnected, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import {
  useAiKey,
  useDeleteAiKey,
  useSaveAiKey,
  useSetAiProvider,
  useTestAiKey,
} from '@/hooks/useSettings'
import { ApiError } from '@/lib/api'
import type { AiProvider, AiProviderId } from '@/lib/types'

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

const NOME_DO_MODELO: Record<string, string> = {
  'deepseek-v4-flash': 'DeepSeek V4 Flash (mais barato e rápido)',
  'deepseek-v4-pro': 'DeepSeek V4 Pro (mais caprichado)',
  'deepseek-chat': 'DeepSeek Chat',
}

/**
 * IA de texto: fornecedor (DeepSeek direto ou muapi.ai), modelo e a chave de cada fornecedor.
 * Tudo vale na hora e fica guardado no banco do app, só neste computador.
 */
export function AiKeyForm() {
  const { data, isPending } = useAiKey()
  const salvar = useSaveAiKey()
  const remover = useDeleteAiKey()
  const testar = useTestAiKey()
  const trocar = useSetAiProvider()
  const [chave, setChave] = useState('')
  const [mostrar, setMostrar] = useState(false)

  const ocupado = salvar.isPending || remover.isPending || testar.isPending || trocar.isPending
  const digitada = chave.trim()
  const ativo: AiProviderId = data?.provider ?? 'deepseek'
  const fornecedor: AiProvider | undefined = data?.providers.find((p) => p.id === ativo)

  async function aoTrocarFornecedor(provider: AiProviderId) {
    if (provider === ativo) return
    setChave('')
    try {
      const r = await trocar.mutateAsync({ provider })
      const novo = r.providers.find((p) => p.id === provider)
      toast.success(
        r.configured
          ? `Agora a IA usa ${novo?.label ?? provider} (${r.model}).`
          : `Fornecedor trocado para ${novo?.label ?? provider}. Cole a chave dele abaixo para ligar a IA.`,
      )
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui trocar o fornecedor.'))
    }
  }

  async function aoTrocarModelo(model: string) {
    try {
      const r = await trocar.mutateAsync({ provider: ativo, model })
      toast.success(`Modelo trocado para ${r.model}.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui trocar o modelo.'))
    }
  }

  async function aoTestar() {
    try {
      const r = await testar.mutateAsync({ key: digitada, provider: ativo })
      if (r.model_available) toast.success(r.message)
      else toast.warning(r.message)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui testar a chave.'))
    }
  }

  async function aoSalvar() {
    if (!digitada) return
    try {
      const r = await salvar.mutateAsync({ key: digitada, provider: ativo })
      setChave('')
      setMostrar(false)
      toast.success(`Chave salva (${r.masked}). A IA já pode ser usada.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar a chave.'))
    }
  }

  async function aoRemover() {
    try {
      const r = await remover.mutateAsync(ativo)
      toast.success(
        r.configured
          ? 'Chave gravada no app removida. Agora vale a chave do arquivo .env.'
          : 'Chave removida. A IA fica desligada até você gravar outra.',
      )
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui remover a chave.'))
    }
  }

  const origem =
    fornecedor?.source === 'app'
      ? 'Gravada no app'
      : fornecedor?.source === 'env'
        ? 'Do arquivo .env'
        : null
  const modelos = fornecedor?.models ?? []

  return (
    <div className="grid gap-3 rounded-md border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 font-medium">
          <Key weight="duotone" className="size-4" />
          Fornecedor e chave da IA
        </p>
        {isPending ? (
          <Skeleton className="h-5 w-28" />
        ) : fornecedor?.configured ? (
          <span className="flex items-center gap-2">
            <code className="rounded bg-muted px-1">{fornecedor.masked}</code>
            <Badge variant="secondary">{origem}</Badge>
          </span>
        ) : (
          <Badge variant="secondary">Nenhuma chave</Badge>
        )}
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1">
          <span className="text-xs text-muted-foreground">Fornecedor</span>
          <Select
            aria-label="Fornecedor da IA"
            value={ativo}
            disabled={isPending || ocupado}
            onChange={(e) => void aoTrocarFornecedor(e.target.value as AiProviderId)}
            className="min-w-[14rem]"
          >
            {(data?.providers ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
                {p.configured ? ' · com chave' : ''}
              </option>
            ))}
          </Select>
        </label>
        {modelos.length > 1 ? (
          <label className="grid gap-1">
            <span className="text-xs text-muted-foreground">Modelo</span>
            <Select
              aria-label="Modelo da IA"
              value={fornecedor?.model ?? modelos[0]}
              disabled={isPending || ocupado}
              onChange={(e) => void aoTrocarModelo(e.target.value)}
              className="min-w-[18rem]"
            >
              {modelos.map((m) => (
                <option key={m} value={m}>
                  {NOME_DO_MODELO[m] ?? m}
                </option>
              ))}
            </Select>
          </label>
        ) : fornecedor ? (
          <p className="pb-2 text-muted-foreground">
            Modelo: <span className="font-medium text-foreground">{fornecedor.model}</span>
          </p>
        ) : null}
      </div>

      <p className="text-muted-foreground">
        Pegue a chave em{' '}
        <span className="font-medium text-foreground">{fornecedor?.site ?? 'no site do fornecedor'}</span> e cole
        abaixo. Ela fica guardada no banco do app, só no seu computador, e vale na hora: não precisa reiniciar nada.
        Cada fornecedor tem a sua chave; trocar de fornecedor não apaga a chave do outro.
        {fornecedor?.source === 'env' ? ' Uma chave gravada aqui tem prioridade sobre a do arquivo .env.' : ''}
      </p>

      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-[16rem] flex-1">
          <Input
            type={mostrar ? 'text' : 'password'}
            value={chave}
            onChange={(e) => setChave(e.target.value)}
            placeholder={
              fornecedor?.configured
                ? 'Cole uma chave nova para trocar'
                : `Chave do ${fornecedor?.label ?? 'fornecedor'} (${fornecedor?.key_hint ?? '…'})`
            }
            autoComplete="off"
            spellCheck={false}
            aria-label="Chave da API da IA"
            className="pr-10"
            onKeyDown={(e) => {
              if (e.key === 'Enter') void aoSalvar()
            }}
          />
          <button
            type="button"
            onClick={() => setMostrar((v) => !v)}
            className="absolute inset-y-0 right-0 flex items-center px-3 text-muted-foreground hover:text-foreground"
            aria-label={mostrar ? 'Esconder a chave' : 'Mostrar a chave'}
          >
            {mostrar ? <EyeSlash weight="duotone" className="size-4" /> : <Eye weight="duotone" className="size-4" />}
          </button>
        </div>
        <Button onClick={aoSalvar} disabled={!digitada || ocupado}>
          <FloppyDisk weight="duotone" />
          {salvar.isPending ? 'Salvando…' : 'Salvar'}
        </Button>
        <Button
          variant="outline"
          onClick={aoTestar}
          disabled={ocupado || (!digitada && !fornecedor?.configured)}
          title={digitada ? 'Testa a chave digitada' : 'Testa a chave em uso'}
        >
          <PlugsConnected weight="duotone" />
          {testar.isPending ? 'Testando…' : digitada ? 'Testar esta chave' : 'Testar conexão'}
        </Button>
        {fornecedor?.source === 'app' ? (
          <Button variant="ghost" onClick={aoRemover} disabled={ocupado}>
            <Trash weight="duotone" />
            {remover.isPending ? 'Removendo…' : 'Remover'}
          </Button>
        ) : null}
      </div>
    </div>
  )
}
