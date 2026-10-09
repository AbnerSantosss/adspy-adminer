import { useState } from 'react'
import { Eye, EyeOff, KeyRound, PlugZap, Save, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useAiKey, useDeleteAiKey, useSaveAiKey, useTestAiKey } from '@/hooks/useSettings'
import { ApiError } from '@/lib/api'

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

/** Chave da API da IA: situação atual, campo para colar uma nova, testar, salvar e remover. */
export function AiKeyForm() {
  const { data, isPending } = useAiKey()
  const salvar = useSaveAiKey()
  const remover = useDeleteAiKey()
  const testar = useTestAiKey()
  const [chave, setChave] = useState('')
  const [mostrar, setMostrar] = useState(false)

  const ocupado = salvar.isPending || remover.isPending || testar.isPending
  const digitada = chave.trim()

  async function aoTestar() {
    try {
      const r = await testar.mutateAsync(digitada)
      if (r.model_available) toast.success(r.message)
      else toast.warning(r.message)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui testar a chave.'))
    }
  }

  async function aoSalvar() {
    if (!digitada) return
    try {
      const r = await salvar.mutateAsync(digitada)
      setChave('')
      setMostrar(false)
      toast.success(`Chave salva (${r.masked}). A IA já pode ser usada.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar a chave.'))
    }
  }

  async function aoRemover() {
    try {
      const r = await remover.mutateAsync()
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
    data?.source === 'app' ? 'gravada aqui no app' : data?.source === 'env' ? 'do arquivo .env' : null

  return (
    <div className="grid gap-3 rounded-md border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 font-medium">
          <KeyRound className="size-4" />
          Chave da API (DeepSeek)
        </p>
        {isPending ? (
          <span className="text-muted-foreground">…</span>
        ) : data?.configured ? (
          <span className="flex items-center gap-2">
            <code className="rounded bg-muted px-1">{data.masked}</code>
            <Badge variant="secondary">{origem}</Badge>
          </span>
        ) : (
          <Badge variant="secondary">nenhuma chave</Badge>
        )}
      </div>

      <p className="text-muted-foreground">
        Pegue a chave em <span className="font-medium text-foreground">platform.deepseek.com</span> (API Keys) e cole
        abaixo. Ela fica guardada no banco do app, só no seu computador, e vale na hora: não precisa reiniciar nada.
        {data?.source === 'env' ? ' Uma chave gravada aqui tem prioridade sobre a do arquivo .env.' : ''}
      </p>

      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-[16rem] flex-1">
          <Input
            type={mostrar ? 'text' : 'password'}
            value={chave}
            onChange={(e) => setChave(e.target.value)}
            placeholder={data?.configured ? 'Cole uma chave nova para trocar' : 'sk-…'}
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
            {mostrar ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        </div>
        <Button onClick={aoSalvar} disabled={!digitada || ocupado}>
          <Save />
          {salvar.isPending ? 'Salvando…' : 'Salvar'}
        </Button>
        <Button
          variant="outline"
          onClick={aoTestar}
          disabled={ocupado || (!digitada && !data?.configured)}
          title={digitada ? 'Testa a chave digitada' : 'Testa a chave em uso'}
        >
          <PlugZap />
          {testar.isPending ? 'Testando…' : digitada ? 'Testar esta chave' : 'Testar conexão'}
        </Button>
        {data?.source === 'app' ? (
          <Button variant="ghost" onClick={aoRemover} disabled={ocupado}>
            <Trash2 />
            {remover.isPending ? 'Removendo…' : 'Remover'}
          </Button>
        ) : null}
      </div>
    </div>
  )
}
