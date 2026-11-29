import { useState } from 'react'
import {
  ArrowsClockwise,
  Eye,
  EyeSlash,
  FloppyDisk,
  Key,
  ListMagnifyingGlass,
  PlugsConnected,
  Trash,
} from '@phosphor-icons/react'
import { toast } from 'sonner'
import { AiModelPicker } from '@/components/settings/AiModelPicker'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useSaveAiProviderConfig } from '@/hooks/useAiConfig'
import { useAiModels, useDeleteAiKey, useLoadAiModels, useSaveAiKey, useTestAiKey } from '@/hooks/useSettings'
import { ApiError } from '@/lib/api'
import { AnimatePresence, CheckPop, m, useDuracoes, useRecibo } from '@/lib/motion'
import type { AiKeyStatus, AiProvider, AiProviderId } from '@/lib/types'

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

const NOME_DO_MODELO: Record<string, string> = {
  'deepseek-v4-flash': 'DeepSeek V4 Flash (mais barato e rápido)',
  'deepseek-v4-pro': 'DeepSeek V4 Pro (mais caprichado)',
  'deepseek-chat': 'DeepSeek Chat',
}

/** Texto curto ao lado de cada fornecedor na lista. */
function rotuloNaLista(p: AiProvider): string {
  if (p.needs_key === false) return `${p.label} · grátis, no seu computador`
  return p.configured ? `${p.label} · com chave` : p.label
}

/**
 * IA de texto: fornecedor, modelo, endereço (quando o fornecedor deixa trocar) e a chave de cada
 * fornecedor. Tudo vale na hora e fica guardado no banco do app, só neste computador. A chave
 * inteira nunca volta para a tela: só a versão mascarada.
 */
export function AiKeyForm({ data }: { data: AiKeyStatus }) {
  const salvar = useSaveAiKey()
  const remover = useDeleteAiKey()
  const testar = useTestAiKey()
  const configurar = useSaveAiProviderConfig()
  const carregar = useLoadAiModels()
  const duracoes = useDuracoes()
  // Recibo (check curto) ao lado dos botões que continuam na tela depois de salvar.
  const modeloSalvo = useRecibo()
  const enderecoSalvo = useRecibo()

  const ativo: AiProviderId = data.provider
  const fornecedor: AiProvider | undefined = data.providers.find((p) => p.id === ativo)
  const usaChave = fornecedor?.needs_key !== false
  const temChave = usaChave && !!fornecedor?.masked

  const [chave, setChave] = useState('')
  const [mostrar, setMostrar] = useState(false)
  const [trocandoChave, setTrocandoChave] = useState(false)
  // Rascunho do que está sendo digitado; `null` = mostra o que está gravado.
  const [modeloDigitado, setModelo] = useState<string | null>(null)
  const [enderecoDigitado, setEndereco] = useState<string | null>(null)
  const modelo = modeloDigitado ?? fornecedor?.model ?? ''
  const endereco = enderecoDigitado ?? fornecedor?.base_url ?? ''

  // Lista de modelos carregada do fornecedor (vazia até o primeiro "carregar modelos").
  const catalogo = useAiModels(ativo).data
  const temCatalogo = (catalogo?.items.length ?? 0) > 0

  const ocupado =
    salvar.isPending || remover.isPending || testar.isPending || configurar.isPending || carregar.isPending
  const digitada = chave.trim()
  const campoChaveAberto = usaChave && (!temChave || trocandoChave)
  const modelos = fornecedor?.models ?? []
  const modeloMudou = modelo.trim() !== '' && modelo.trim() !== fornecedor?.model
  const enderecoMudou = !!fornecedor?.base_url_editable && endereco.trim() !== (fornecedor?.base_url ?? '')

  function limparChave() {
    setChave('')
    setMostrar(false)
    setTrocandoChave(false)
  }

  async function aoTrocarFornecedor(provider: AiProviderId) {
    if (provider === ativo) return
    limparChave()
    setModelo(null)
    setEndereco(null)
    try {
      const r = await configurar.mutateAsync({ provider })
      const novo = r.providers.find((p) => p.id === provider)
      const nome = novo?.label ?? provider
      toast.success(
        novo?.configured
          ? `Agora a IA usa ${nome} (${r.model}).`
          : novo?.needs_key === false
            ? `Fornecedor trocado para ${nome}. Confira o endereço e clique em Testar conexão.`
            : `Fornecedor trocado para ${nome}. Cole a chave dele abaixo para ligar a IA.`,
      )
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui trocar o fornecedor.'))
    }
  }

  async function aoSalvarModelo(valor = modelo) {
    try {
      const r = await configurar.mutateAsync({ provider: ativo, model: valor.trim() })
      setModelo(null)
      modeloSalvo.disparar()
      toast.success(`Modelo trocado para ${r.model}.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui trocar o modelo.'))
    }
  }

  async function aoSalvarEndereco() {
    try {
      await configurar.mutateAsync({ provider: ativo, base_url: endereco.trim() })
      setEndereco(null)
      enderecoSalvo.disparar()
      toast.success(endereco.trim() ? 'Endereço salvo.' : 'Endereço voltou ao padrão.')
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar o endereço.'))
    }
  }

  async function aoTestar() {
    try {
      const r = await testar.mutateAsync({ key: digitada, provider: ativo })
      if (r.model_available) toast.success(r.message)
      else toast.warning(r.message)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui testar a conexão.'))
    }
  }

  /** Confere a chave (a digitada ou a gravada), grava se for nova e traz a lista de modelos. */
  async function aoCarregar() {
    try {
      const r = await carregar.mutateAsync({ key: digitada, provider: ativo })
      if (r.key_saved) limparChave()
      if (r.loaded) toast.success(r.message)
      else toast.warning(r.message)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui carregar os modelos.'))
    }
  }

  async function aoSalvarChave() {
    if (!digitada) return
    try {
      const r = await salvar.mutateAsync({ key: digitada, provider: ativo })
      limparChave()
      const gravada = r.providers.find((p) => p.id === ativo)?.masked ?? r.masked
      toast.success(`Chave salva (${gravada}). A IA já pode ser usada.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar a chave.'))
    }
  }

  async function aoRemover() {
    try {
      const r = await remover.mutateAsync(ativo)
      limparChave()
      const ainda = r.providers.find((p) => p.id === ativo)
      toast.success(
        ainda?.configured
          ? 'Chave gravada no app removida. Agora vale a chave do arquivo .env.'
          : 'Chave removida. A IA deste fornecedor fica desligada até você gravar outra.',
      )
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui remover a chave.'))
    }
  }

  const origem = fornecedor?.source === 'app' ? 'Gravada no app' : fornecedor?.source === 'env' ? 'Do arquivo .env' : null
  const listaId = `ai-modelos-${ativo}`

  return (
    <div className="grid gap-4 rounded-md border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 font-medium">
          <Key weight="duotone" className="size-4" />
          Fornecedor e chave da IA
        </p>
        {!usaChave ? (
          <Badge variant="success">Não usa chave</Badge>
        ) : temChave ? (
          <span className="flex items-center gap-2">
            <code className="rounded bg-muted px-1" aria-label="Chave mascarada">
              {fornecedor?.masked}
            </code>
            {origem ? <Badge variant="secondary">{origem}</Badge> : null}
          </span>
        ) : (
          <Badge variant="secondary">Nenhuma chave</Badge>
        )}
      </div>

      {/* Fornecedor */}
      <div className="grid gap-1.5">
        <label htmlFor="ai-fornecedor" className="text-xs text-muted-foreground">
          Fornecedor
        </label>
        <Select
          id="ai-fornecedor"
          value={ativo}
          disabled={ocupado}
          onChange={(e) => void aoTrocarFornecedor(e.target.value as AiProviderId)}
          className="max-w-md"
        >
          {data.providers.map((p) => (
            <option key={p.id} value={p.id}>
              {rotuloNaLista(p)}
            </option>
          ))}
        </Select>
        {fornecedor?.description ? <p className="text-muted-foreground">{fornecedor.description}</p> : null}
      </div>

      {/* Modelo */}
      <div className="grid gap-1.5">
        <label htmlFor="ai-modelo" className="text-xs text-muted-foreground">
          Modelo
        </label>
        {fornecedor?.free_model ? (
          <div className="flex flex-wrap gap-2">
            <Input
              id="ai-modelo"
              value={modelo}
              list={modelos.length > 0 ? listaId : undefined}
              onChange={(e) => {
                setModelo(e.target.value)
                modeloSalvo.limpar()
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && modeloMudou) void aoSalvarModelo()
              }}
              placeholder={modelos[0] ?? 'nome do modelo'}
              autoComplete="off"
              spellCheck={false}
              className="max-w-md flex-1"
            />
            {modelos.length > 0 ? (
              <datalist id={listaId}>
                {modelos.map((nome) => (
                  <option key={nome} value={nome}>
                    {NOME_DO_MODELO[nome] ?? nome}
                  </option>
                ))}
              </datalist>
            ) : null}
            <Button variant="outline" onClick={() => void aoSalvarModelo()} loading={configurar.isPending && configurar.variables?.model !== undefined} disabled={!modeloMudou || ocupado}>
              <FloppyDisk weight="duotone" />
              Usar este modelo
            </Button>
            <CheckPop show={modeloSalvo.ativo} label="Modelo salvo" className="self-center" />
          </div>
        ) : temCatalogo ? (
          <p id="ai-modelo" className="font-mono font-medium">
            {fornecedor?.model ?? '—'}
          </p>
        ) : modelos.length > 1 ? (
          <Select
            id="ai-modelo"
            value={fornecedor?.model ?? modelos[0]}
            disabled={ocupado}
            onChange={(e) => void aoSalvarModelo(e.target.value)}
            className="max-w-md"
          >
            {modelos.map((nome) => (
              <option key={nome} value={nome}>
                {NOME_DO_MODELO[nome] ?? nome}
              </option>
            ))}
          </Select>
        ) : (
          <p id="ai-modelo" className="font-medium">
            {fornecedor?.model ?? '—'}
          </p>
        )}
        {temCatalogo && catalogo ? (
          <AiModelPicker
            lista={catalogo}
            emUso={fornecedor?.model ?? ''}
            ocupado={ocupado}
            onEscolher={(id) => void aoSalvarModelo(id)}
          />
        ) : (
          <p className="text-xs text-muted-foreground">
            {fornecedor?.free_model
              ? 'Escolha uma sugestão ou digite o nome exato do modelo, como aparece no site do fornecedor. '
              : ''}
            {usaChave && !temChave
              ? 'Para ver todos os modelos deste fornecedor, cole a chave abaixo e clique em "Adicionar chave e carregar modelos".'
              : 'Para ver todos os modelos deste fornecedor, clique em "Carregar modelos" abaixo.'}
          </p>
        )}
      </div>

      {/* Endereço (compatível com OpenAI e Ollama) */}
      {fornecedor?.base_url_editable ? (
        <div className="grid gap-1.5">
          <label htmlFor="ai-endereco" className="text-xs text-muted-foreground">
            Endereço da API
          </label>
          <div className="flex flex-wrap gap-2">
            <Input
              id="ai-endereco"
              value={endereco}
              onChange={(e) => {
                setEndereco(e.target.value)
                enderecoSalvo.limpar()
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && enderecoMudou) void aoSalvarEndereco()
              }}
              placeholder={ativo === 'ollama' ? 'http://localhost:11434/v1' : 'https://openrouter.ai/api/v1'}
              autoComplete="off"
              spellCheck={false}
              inputMode="url"
              className="max-w-md flex-1"
            />
            <Button variant="outline" onClick={() => void aoSalvarEndereco()} loading={configurar.isPending && configurar.variables?.base_url !== undefined} disabled={!enderecoMudou || ocupado}>
              <FloppyDisk weight="duotone" />
              Salvar endereço
            </Button>
            <CheckPop show={enderecoSalvo.ativo} label="Endereço salvo" className="self-center" />
          </div>
          <p className="text-xs text-muted-foreground">
            {ativo === 'ollama'
              ? 'Endereço do Ollama no seu computador. Deixe vazio para usar o padrão.'
              : 'Endereço base da API, terminando em /v1 (está no site do fornecedor).'}
          </p>
        </div>
      ) : null}

      {/* Chave */}
      {usaChave ? (
        <div className="grid gap-2">
          {!temChave ? (
            <p className="text-muted-foreground">
              Cole sua chave para ligar a análise por IA. Sem chave, o app funciona com o veredito por regras.
            </p>
          ) : null}
          <p className="text-muted-foreground">
            Pegue a chave em{' '}
            <span className="font-medium text-foreground">{fornecedor?.site || 'no site do fornecedor'}</span>. Ela
            fica guardada no banco do app, só no seu computador, e vale na hora. Cada fornecedor tem a sua chave;
            trocar de fornecedor não apaga a do outro.
            {fornecedor?.source === 'env' ? ' Uma chave gravada aqui tem prioridade sobre a do arquivo .env.' : ''}
          </p>

          <AnimatePresence initial={false} mode="popLayout">
            {campoChaveAberto ? (
              <m.div
                key="campo"
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0, transition: { duration: duracoes.estado } }}
                exit={{ opacity: 0, transition: { duration: duracoes.rapida } }}
                className="flex flex-wrap gap-2"
              >
                <div className="relative min-w-[16rem] flex-1">
                  <Input
                    type={mostrar ? 'text' : 'password'}
                    value={chave}
                    onChange={(e) => setChave(e.target.value)}
                    placeholder={
                      temChave
                        ? 'Cole a chave nova'
                        : `Chave do ${fornecedor?.label ?? 'fornecedor'}${fornecedor?.key_hint ? ` (${fornecedor.key_hint})` : ''}`
                    }
                    autoComplete="off"
                    spellCheck={false}
                    aria-label="Chave da API da IA"
                    className="pr-10"
                    autoFocus={trocandoChave}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && digitada && !ocupado) void aoCarregar()
                      if (e.key === 'Escape' && trocandoChave) limparChave()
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
                <Button
                  onClick={aoCarregar}
                  loading={carregar.isPending}
                  disabled={!digitada || ocupado}
                  title="Confere a chave no fornecedor, grava e traz a lista de modelos. Não gasta saldo."
                >
                  <ListMagnifyingGlass weight="duotone" />
                  {carregar.isPending ? 'Conferindo a chave…' : 'Adicionar chave e carregar modelos'}
                </Button>
                <Button
                  variant="ghost"
                  onClick={aoSalvarChave}
                  loading={salvar.isPending}
                  disabled={!digitada || ocupado}
                  title="Grava a chave sem conferir no fornecedor"
                >
                  <FloppyDisk weight="duotone" />
                  {salvar.isPending ? 'Salvando…' : 'Só salvar'}
                </Button>
                {trocandoChave ? (
                  <Button variant="ghost" onClick={limparChave} disabled={ocupado}>
                    Cancelar
                  </Button>
                ) : null}
              </m.div>
            ) : null}
          </AnimatePresence>
        </div>
      ) : (
        <p className="text-muted-foreground">
          O Ollama roda no seu computador: não usa chave e não tem custo. Abra o Ollama, baixe o modelo
          (<code className="rounded bg-muted px-1">ollama pull {fornecedor?.model || 'nome-do-modelo'}</code>) e clique
          em Testar conexão.
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {(!usaChave || temChave) && !digitada ? (
          <Button
            variant="outline"
            onClick={aoCarregar}
            loading={carregar.isPending}
            disabled={ocupado}
            title="Busca a lista de modelos do fornecedor. Não gasta saldo."
          >
            <ListMagnifyingGlass weight="duotone" />
            {carregar.isPending ? 'Carregando…' : temCatalogo ? 'Atualizar lista de modelos' : 'Carregar modelos'}
          </Button>
        ) : null}
        <Button
          variant="outline"
          onClick={aoTestar}
          loading={testar.isPending}
          disabled={ocupado || (usaChave && !digitada && !temChave)}
          title={digitada ? 'Testa a chave digitada, sem gravar' : 'Testa a conexão com o que está gravado'}
        >
          <PlugsConnected weight="duotone" />
          {testar.isPending ? 'Testando…' : digitada ? 'Testar esta chave' : 'Testar conexão'}
        </Button>
        {temChave && !trocandoChave ? (
          <Button variant="outline" onClick={() => setTrocandoChave(true)} disabled={ocupado}>
            <ArrowsClockwise weight="duotone" />
            Trocar chave
          </Button>
        ) : null}
        {fornecedor?.source === 'app' ? (
          <Button variant="ghost" onClick={aoRemover} loading={remover.isPending} disabled={ocupado}>
            <Trash weight="duotone" />
            {remover.isPending ? 'Removendo…' : 'Remover chave'}
          </Button>
        ) : null}
      </div>
    </div>
  )
}
